"""End-to-end tests of the room's API, played the way a real session goes: the page's turns, the helper's replies
(agent.py), the live board, the voice, saving, and grading or study notes. Runs its own server (see helpers.Room).

    python3 tests/test_e2e_api.py -v
"""
import base64
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import FIXTURES, ROOM, Background, Room, day1_code  # noqa: E402

sys.path.insert(0, str(ROOM))


def record(sid, doc, lines, minutes=20):
    """The record the page saves at the end of a call (/api/save)."""
    transcript = [{"who": who, "t": i * 30, "text": text} for i, (who, text) in enumerate(lines)]
    return {"session_id": sid, "final": True, "level": "L4", "elapsed_min": minutes, "end_reason": "test",
            "transcript": transcript, "debrief_transcript": [], "doc": doc, "snapshots": [], "events": []}


class LearningSession(unittest.TestCase):
    """A design learning session: board diagrams, his question, the voice, the goodbye and the study notes."""

    def test_learning_session_end_to_end(self):
        with Room() as room:
            meta = room.session("sd_ratelimiter")
            sid = meta["session_id"]
            self.assertEqual(meta["kind"], "learn")

            # He clicks Join: the page sends a system turn; the helper joins and sees it.
            join_turn = room.page_turn(sid, "The candidate has joined the call. Start now.", kind="system")
            out = room.agent("join", "--timeout", "20")
            self.assertIn(f"JOINED session {sid}", out)

            # The mentor greets him with a D2 diagram on the live board, then waits for his next turn.
            say = room.agent_bg("say", "Hi Rahil, here is where the limiter sits.", "--show-problem",
                                "--board", FIXTURES / "board_shared_counter.d2", "--board-title", "Shared counter",
                                "--timeout", "60")
            join_turn.finish()
            self.assertIn("Hi Rahil", join_turn.text())
            boards = join_turn.actions("board")
            self.assertEqual(len(boards), 1)
            self.assertEqual(boards[0]["args"]["kind"], "svg")
            self.assertIn("<svg", boards[0]["args"]["svg"])
            self.assertTrue(join_turn.actions("show_problem"))

            # He asks a question; the waiting helper receives it.
            question = room.page_turn(sid, "How does Redis keep that counter so fast?")
            heard, _ = say.communicate(timeout=60)
            self.assertIn("How does Redis keep that counter so fast?", heard)

            # The answer comes with a plain-text board.
            text_board = room.sessions / "redis.txt"
            text_board.write_text("REDIS IN ONE LINE\n  all data in RAM -> INCR takes ~0.1 ms\n")
            say = room.agent_bg("say", "Redis keeps everything in memory, so one counter update is tiny.",
                                "--board", text_board, "--board-title", "Inside Redis", "--timeout", "60")
            question.finish()
            self.assertIn("in memory", question.text())
            self.assertEqual(question.actions("board")[0]["args"]["kind"], "text")

            # A broken diagram is refused with a clear error (the helper fixes it and says it again).
            bad = room.sessions / "bad.d2"
            bad.write_text('a -> b: "unterminated\n')
            out = room.agent("say", "oops", "--board", bad, "--timeout", "1", check=False)
            self.assertIn("did not compile", out)

            # The voice: his next sentence is turned into audio.
            pcm = base64.b64decode(room.post("/api/tts", {"session_id": sid, "text": "Let's add a Redis cluster."})["pcm"])
            self.assertGreater(len(pcm) / 2 / 24000, 0.5, "less than half a second of audio")

            # He says goodbye; the mentor ends the call.
            bye = room.page_turn(sid, "Thanks, let's stop here for today.")
            say.communicate(timeout=60)
            room.agent("say", "Great work today, see you tomorrow.", "--end", "--timeout", "2", check=False)
            bye.finish()
            self.assertTrue(bye.actions("end_interview"))

            # The page saves; the room asks the helper for study notes and waits for them.
            room.post("/api/save", record(sid, "Design notes: rate limiter", [("Interviewer", "Hi Rahil"),
                                                                              ("You", "How does Redis work?")]))
            evaluate = Background(room.post, "/api/evaluate", {"session_id": sid})
            brief = room.agent("grade", "--timeout", "60")
            self.assertIn("SESSION TRANSCRIPT", brief)
            room.agent("notes-submit", FIXTURES / "notes_day1.md")
            notes = evaluate.finish(120)
            self.assertEqual(notes["kind"], "learn")
            self.assertTrue(notes["notes"].startswith("#"))
            for suffix in ("_notes.md", "_feedback.json", "_board_01.svg", "_board_01.src", "_board_02.src"):
                self.assertTrue((room.sessions / f"{sid}{suffix}").exists(), suffix)


class CodingSession(unittest.TestCase):
    """A coding mock: the problem, his C++ code, hidden tests and the interviewer's verdict."""

    def test_coding_session_end_to_end(self):
        with Room() as room:
            sid = room.session("validfirst")["session_id"]
            turn = room.page_turn(sid, "The candidate has joined the call. Start now.", kind="system")
            room.agent("join", "--timeout", "20")
            room.agent("say", "Hi Rahil, I'm pasting the question now.", "--show-problem", "--timeout", "1")
            turn.finish()
            self.assertTrue(turn.actions("show_problem"))

            # The sample Day 1 code with its planted bug removed must pass every hidden C++ test.
            room.post("/api/save", record(sid, day1_code(fixed=True), [("You", "I'm done")], minutes=40))
            evaluate = Background(room.post, "/api/evaluate", {"session_id": sid})
            brief = room.agent("grade", "--timeout", "240")
            self.assertIn("C++", brief)
            room.agent("grade-submit", FIXTURES / "day1_feedback.json")
            fb = evaluate.finish(300)
            tests = fb["tests"]
            self.assertEqual(tests["language"], "C++")
            self.assertGreater(tests["base_total"], 100)
            self.assertEqual(tests["base_passed"], tests["base_total"], "the fixed sample code should pass every test")
            self.assertTrue((room.sessions / f"{sid}_feedback.md").exists())

    def test_buggy_day1_code_fails_some_hidden_tests(self):
        import evaluator
        info = evaluator.run_tests_for({"problem": "validfirst", "level": "L4"}, day1_code(fixed=False))
        self.assertLess(info["base_passed"], info["base_total"], "the planted bug must break some tests")
        self.assertGreater(info["base_passed"], 0)


class HelperJoin(unittest.TestCase):
    """A second helper must not take over a session someone already joined (unless asked to resume it)."""

    def test_join_claims_a_session_once(self):
        with Room() as room:
            sid = room.session("sd_ratelimiter")["session_id"]
            self.assertIn(sid, room.agent("join", "--timeout", "5"))
            self.assertIn("Nobody has joined yet", room.agent("join", "--timeout", "2"))
            self.assertIn(sid, room.agent("join", "--timeout", "5", "--resume"))


if __name__ == "__main__":
    unittest.main()

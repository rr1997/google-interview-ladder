"""Fast checks of everything (about a minute): the code compiles, every problem module is well formed, the sheets
and plan agree, the daily planner works, the voice turns text into sounds without dropping words, and the live
board renders diagrams.

    python3 tests/test_smoke.py -v
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import FIXTURES, PY, REPO, ROOM  # noqa: E402

sys.path.insert(0, str(ROOM))
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests" / "validators"))
import problems  # noqa: E402
import server  # noqa: E402

CODING = [p for p in problems.IDS if problems.kind(problems.get(p)) != "learn"]
LEARN = [p for p in problems.IDS if problems.kind(problems.get(p)) == "learn"]
# Modules built before the C++ runner existed: their hidden tests run on Python code only, until their C++ adapters
# land (then remove them here; the test fails if a module on this list gains an adapter).
NO_CPP_YET = set()
SHEETS = ["30_Day_Interview_Plan.pdf", "Google_L4_L5_LeetCode_Ladder.pdf", "Google_30_Day_Interview_Sheet.pdf",
          "Google_30_Day_Sheet.pdf", "System_Design_AI_Ladder.pdf"]


class Code(unittest.TestCase):
    def test_every_python_file_compiles(self):
        for f in REPO.rglob("*.py"):
            if "tools" in f.relative_to(REPO).parts:
                continue
            with self.subTest(str(f.relative_to(REPO))):
                compile(f.read_text(), str(f), "exec")

    def test_page_and_browser_scripts_parse(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        for f in [ROOM / "static" / "app.js", *sorted((REPO / "tests").rglob("*.mjs"))]:
            with self.subTest(f.name):
                subprocess.run([node, "--check", str(f)], check=True, capture_output=True)


class ProblemModules(unittest.TestCase):
    def test_every_module_file_is_registered(self):
        files = {p.stem for p in (ROOM / "problems").glob("*.py")} - {"__init__", "common"}
        self.assertEqual(files - set(problems.IDS), set(), "built but not registered in problems/__init__.py")
        self.assertEqual(set(problems.IDS) - files, set(), "registered but missing")

    def test_coding_modules_have_consistent_hidden_tests(self):
        persona = server.PERSONAS[0]
        for pid in CODING:
            mod = problems.get(pid)
            with self.subTest(pid):
                tests = mod.hidden_tests()
                self.assertGreater(len(tests), 50)
                self.assertEqual([t["label"] for t in tests], [t["label"] for t in mod.hidden_tests()],
                                 "hidden tests must be the same every run (fair, repeatable grading)")
                for t in tests:
                    self.assertIn(t["scope"], ("base", "followup"), t["label"])
                    self.assertTrue(mod.check(t["expected"], t)[0], f"{t['label']}: its own answer fails check()")
                ids = [c["id"] for c in mod.CASES]
                self.assertEqual(len(ids), len(set(ids)), "duplicate test-case ids")
                for c in mod.CASES:
                    self.assertTrue({"id", "label", "doc", "expected", "catches"} <= set(c), c.get("id"))
                if pid in NO_CPP_YET:
                    self.assertFalse(hasattr(mod, "CPP"), f"{pid} has a C++ adapter now: remove it from NO_CPP_YET")
                else:
                    self.assertIn("base", mod.CPP, "no C++ adapter")
                prompt = server.build_prompt({"problem": pid, "level": "L4", "persona": persona, "session_id": "t"})
                self.assertNotRegex(prompt, r"\{\{[A-Z_]+\}\}", "unfilled placeholder in the interviewer brief")

    def test_learning_modules(self):
        import validate_learn
        for pid in LEARN:
            with self.subTest(pid):
                self.assertTrue(validate_learn.check(pid), f"{pid} failed validate_learn (see output above)")


class SheetsAndPlan(unittest.TestCase):
    def test_all_sheets_are_real_pdfs(self):
        for name in SHEETS:
            with self.subTest(name):
                data = (REPO / "sheets" / name).read_bytes()
                self.assertTrue(data.startswith(b"%PDF"))
                self.assertGreater(len(data), 50_000)

    def test_daily_plan_matches_the_design_ladder(self):
        plan = json.loads((REPO / "daily.json").read_text())
        design = json.loads((REPO / "sysdesign" / "data" / "plan.json").read_text())["days"]
        self.assertEqual(len(plan["days"]), 30)
        self.assertEqual([d["design"]["topic"] for d in plan["days"]], [d["topic"] for d in design])
        ready = [d for d in plan["days"] if d["dsa"]["module"] in problems.IDS]
        self.assertGreaterEqual(len(ready), 6, "at least the first week of coding mocks should be built")


class Planner(unittest.TestCase):
    """daily.py on a copy of the plan, so your real progress never changes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.plan = Path(self.tmp.name) / "daily.json"
        shutil.copy(REPO / "daily.json", self.plan)
        self.env = dict(os.environ, DAILY_PLAN=str(self.plan))

    def tearDown(self):
        self.tmp.cleanup()

    def daily(self, *args):
        p = subprocess.run([PY, "daily.py", *args], cwd=REPO, env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def test_status_next_and_queue(self):
        self.assertEqual(len([l for l in self.daily("status").splitlines() if re.match(r"\s*\d+ 20\d\d-", l)]), 30)
        self.assertIn("module", self.daily("next", "dsa"))
        self.assertIn("module", self.daily("next", "design"))
        self.assertIn("dsa:", self.daily("queue", "2"))

    def test_builder_and_helper_prompts_point_at_this_repo(self):
        import daily
        for track, day in (("dsa", 7), ("design", 7), ("design", 9)):
            text = self.daily("builder", track, str(day))
            with self.subTest(f"builder {track} {day}"):
                self.assertIn(str(REPO), text)
                self.assertNotRegex(text, r"\{(root|room|files|day|module|track|topic)\}")
        plan = json.loads(self.plan.read_text())
        for track in ("dsa", "design"):
            text = daily.helper_prompt(plan["days"][0], track)
            with self.subTest(f"helper {track}"):
                self.assertIn(f"cd {ROOM} && python3 agent.py", text)
                self.assertNotRegex(text, r"\{(room|day|module|title|week|style)\}")

    def test_done_counts_a_design_day_across_sessions(self):
        # Two sessions of day 1's design module (40 + 45 minutes) together finish the day (75 minutes needed).
        sess = Path(self.tmp.name) / "sessions"
        sess.mkdir()
        module = json.loads(self.plan.read_text())["days"][0]["design"]["module"]
        for sid, mins in (("20260101-090000-aaaaaa", 40), ("20260102-090000-bbbbbb", 45)):
            (sess / f"{sid}_meta.json").write_text(json.dumps({"session_id": sid, "problem": module, "kind": "learn"}))
            (sess / f"{sid}.json").write_text(json.dumps({"elapsed_min": mins}))
        (sess / "20260102-090000-bbbbbb_notes.md").write_text("# Notes\n")
        self.env["ROOM_SESSIONS"] = str(sess)
        out = self.daily("done", "design", "20260102-090000-bbbbbb")
        self.assertIn("Recorded day 1 design", out)
        self.assertIn("85 min", out)
        self.assertIn("Next: day 2", out)

    def test_plan_pdf_builds(self):
        import daily
        daily.PLAN, daily.PDF = self.plan, Path(self.tmp.name) / "plan.pdf"
        daily.cmd_pdf(None)
        self.assertTrue(daily.PDF.read_bytes().startswith(b"%PDF"))


class Voice(unittest.TestCase):
    """The text step of the Kokoro voice: every word must turn into sounds (Kokoro alone skips unknown words)."""

    def setUp(self):
        import kokoro_tts
        if not (kokoro_tts.MODEL_DIR / "lexicon-us-en.txt").exists():
            self.skipTest("voice model not downloaded (scripts/setup.sh)")
        self.k = kokoro_tts

    def test_tech_words_numbers_and_code_are_spoken(self):
        k = self.k
        self.assertEqual(k.normalize("O(n log n) with n up to 10^6 in 50ms"),
                         "O of n log n with n up to ten to the six in fifty milliseconds")
        self.assertIn("unordered map of string, int", k.normalize("unordered_map<string, int>"))
        self.assertIn("one hundred thousand requests per second", k.normalize("100k requests/sec"))
        for sentence in ("Redis, Kafka and DynamoDB behind an API with gRPC.", "The hashmap cached retrying requests.",
                         "Rahil, isValid(words[j]) returns 429 for p99 latency."):
            with self.subTest(sentence):
                words = re.findall(r"[A-Za-z0-9][A-Za-z0-9_'\-]*", k.normalize(sentence))
                for w in words:
                    for part in k._split_identifier(w.strip("'-_")):
                        self.assertTrue(k.word_phonemes(part)[0], f"no sounds for {part!r}")
        self.assertEqual(k.word_phonemes("API")[1], "letters")
        self.assertEqual(k.word_phonemes("Redis")[1], "list")

    def test_worker_speaks(self):
        if not self.k.available():
            self.skipTest("voice worker not built (scripts/setup.sh)")
        pcm = self.k.tts("Hello Rahil, can you hear me clearly?")
        self.assertGreater(len(pcm) / 2 / 24000, 1.0)
        self.k._worker.stop()


class Board(unittest.TestCase):
    def test_diagrams_render_and_broken_ones_are_refused(self):
        if not os.path.exists(server.D2):
            self.skipTest("d2 is not installed (brew install d2)")
        self.assertIn("<svg", server.render_d2((FIXTURES / "board_shared_counter.d2").read_text()))
        with self.assertRaises(ValueError):
            server.render_d2('a -> b: "unterminated\n')


if __name__ == "__main__":
    unittest.main()

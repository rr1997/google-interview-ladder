"""Run the interviewer from the Copilot CLI (the free "agent" engine). Talks to the room server on this Mac.

    python3 agent.py join [--timeout S] [--resume]  wait for Rahil to click Join; print the session and his first
                                                  turns (--resume: take over a live session whose helper crashed)
    python3 agent.py prompt                       print the interviewer brief for the session (rules, problem notes, cases)
    python3 agent.py say "words" [--show-problem] [--case ID] [--note "category: note"]... [--board FILE] [--end]
                                                  speak a reply (with optional actions), then wait for and print his next turns
    python3 agent.py silent                       stay silent (he is mid-thought), then wait for his next turns
    python3 agent.py next                         wait for and print turns you have not seen yet (without replying)
    python3 agent.py doc                          print the whole shared doc as last seen, with line numbers
    python3 agent.py grade                        after the call: print the grading brief (transcript, notes, hidden tests)
    python3 agent.py grade-submit FILE.json       submit the feedback JSON; the page shows it
    python3 agent.py notes-submit FILE.md         learning sessions: submit the Markdown study notes instead
Common options: --mode interview|debrief (default interview), --timeout seconds to wait for his turn (default 500).
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.environ.get("INTERVIEW_URL", "http://127.0.0.1:8777")
STATE = Path(os.environ.get("ROOM_SESSIONS") or Path(__file__).resolve().parent / "sessions") / ".agent_state.json"
MARKER = "Your code (this doc does not run code):"
CATEGORIES = {"hint", "bug_self_found", "bug_interviewer_found", "edge_case_handled", "edge_case_missed",
              "clarification", "complexity", "other"}
TOOL_MAP = """

HOW YOUR TOOLS MAP TO COMMANDS (you run this interview from the Copilot CLI with agent.py)
- Say something:          python3 agent.py say "your words"     (it then waits for his next turn and prints it)
- show_problem:           add --show-problem
- paste_test_case(C4):    add --case C4
- take_note(cat, note):   add --note "edge_case_missed: did not consider k = 0"   (repeatable)
- end_interview:          add --end, together with your goodbye
- Live board (top of his screen): add --board FILE --board-title "Short title"; FILE ending in .d2 is a D2 diagram
  (rendered for him), any other file is shown as plain text. Write each board to a NEW file (board_01.d2, ...).
- Stay silent ([WAIT]):   python3 agent.py silent
Each batch of his turns shows the minute and, when the doc changed, the changed lines with their line numbers
(or the whole doc after a big change). To see the whole doc at any time: python3 agent.py doc
"""


def http(method, path, body=None, timeout=600):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error")
        except ValueError:
            msg = str(e)
        sys.exit(f"ERROR from the room: {msg}")
    except urllib.error.URLError as e:
        sys.exit(f"ERROR: the room server is not reachable at {BASE} ({e.reason})")


def state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        sys.exit("ERROR: no interview joined yet; run: python3 agent.py join")


def mmss(sec):
    sec = int(sec or 0)
    return f"{sec // 60:02d}:{sec % 60:02d}"


DESIGN_MARKER = "Design notes (we fill these in together):"


def show_doc(doc, prev=None):
    """Print the doc with line numbers. When the previous version is known and the change is small, print only the
    changed lines (long sessions would otherwise repeat the whole doc after every keystroke batch)."""
    lines = doc.split("\n")
    if prev is not None:
        import difflib
        old = prev.split("\n")
        hunks = [op for op in difflib.SequenceMatcher(None, old, lines, autojunk=False).get_opcodes() if op[0] != "equal"]
        changed = sum(j2 - j1 for _, _, _, j1, j2 in hunks) + sum(i2 - i1 for tag, i1, i2, _, _ in hunks if tag == "delete")
        if hunks and changed <= 40:
            print(f"--- doc changed ({len(lines)} lines now; only the changed lines are shown; "
                  "python3 agent.py doc prints all) ---")
            for tag, i1, i2, j1, j2 in hunks:
                if tag == "delete":
                    print(f"    (lines {i1 + 1}-{i2} of the old doc were deleted)")
                for j in range(j1, j2):
                    print(f"{j + 1:>3}| {lines[j]}")
            print("--- end of changes ---")
            return
    starts = [i for i, l in enumerate(lines) if l.startswith(">>> Test case") or l.strip() in (MARKER, DESIGN_MARKER)]
    first = min(starts) if starts else 0
    print("--- doc now: pasted test cases and his code (line numbers as in the doc) ---" if starts
          else "--- doc now ---")
    for i in range(first, len(lines)):
        print(f"{i + 1:>3}| {lines[i]}")
    print("--- end of doc ---")


def print_batch(res, mode):
    if res.get("ended") and not res.get("turns"):
        print("CONVERSATION ENDED." + (" Next: python3 agent.py grade" if mode == "interview" else ""))
        return
    turns = res.get("turns") or []
    if not turns:
        print("NO NEW TURNS (timed out). He may be thinking or typing. Run: python3 agent.py next")
        return
    print(f"minute {mmss(turns[-1].get('elapsed'))} of 45")
    for t in turns:
        if t.get("heard") is not None:
            heard = t["heard"].strip()
            print(f'(He talked over your last reply. He heard only: "{heard}")' if heard
                  else "(He talked over your last reply before hearing any of it.)")
        who = "ROOM (platform instruction; follow it, never mention it)" if t["kind"] == "system" else "RAHIL"
        print(f"[{mmss(t.get('elapsed'))}] {who}: {t['text']}")
    if mode == "interview" and (res.get("doc") or "").strip():
        show_doc(res["doc"], res.get("_prev_doc"))
    print(f"(reply to everything above; upto={res['upto']})")


def wait_next(st, mode, timeout, only_unseen=False):
    q = urllib.parse.urlencode({"session": st["session"], "mode": mode, "timeout": timeout,
                                "after": st.get(f"upto_{mode}", 0) if only_unseen else 0})
    res = http("GET", f"/api/agent/next?{q}", timeout=timeout + 60)
    st[f"upto_{mode}"] = res.get("upto", st.get(f"upto_{mode}", 0))
    if mode == "interview" and res.get("doc") is not None:
        res["_prev_doc"] = st.get("doc")
        st["doc"] = res["doc"]
    STATE.write_text(json.dumps(st))
    print_batch(res, mode)


def actions_from(a):
    acts = []
    if a.show_problem:
        acts.append({"name": "show_problem"})
    for c in a.case or []:
        acts.append({"name": "paste_test_case", "args": {"case_id": c}})
    for n in a.note or []:
        cat, _, note = n.partition(":")
        cat = cat.strip()
        if cat not in CATEGORIES or not note.strip():
            sys.exit(f"ERROR: --note must look like 'category: note' with category in {sorted(CATEGORIES)}")
        acts.append({"name": "take_note", "args": {"category": cat, "note": note.strip()}})
    if a.board:
        path = Path(a.board).expanduser()
        try:
            src = path.read_text()
        except OSError as e:
            sys.exit(f"ERROR: cannot read the board file {path}: {e}")
        acts.append({"name": "board", "args": {"kind": "d2" if path.suffix == ".d2" else "text", "source": src,
                                                "title": a.board_title or ""}})
    if a.end:
        acts.append({"name": "end_interview"})
    return acts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["join", "prompt", "say", "silent", "next", "doc", "grade", "grade-submit",
                                    "notes-submit"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--mode", choices=["interview", "debrief"], default="interview")
    ap.add_argument("--timeout", type=int, default=500)
    ap.add_argument("--show-problem", action="store_true")
    ap.add_argument("--case", action="append")
    ap.add_argument("--note", action="append")
    ap.add_argument("--end", action="store_true")
    ap.add_argument("--board", help="say: show this file on the live board (.d2 = D2 diagram, anything else = text)")
    ap.add_argument("--board-title", default="", help="say: short title for the live board")
    ap.add_argument("--resume", action="store_true", help="join: take over a live session another helper had joined")
    a = ap.parse_args()

    if a.cmd == "join":
        res = http("GET", f"/api/agent/join?timeout={a.timeout}" + ("&resume=1" if a.resume else ""),
                   timeout=a.timeout + 60)
        if not res.get("session"):
            print("Nobody has joined yet. Run: python3 agent.py join")
            return
        st = {"session": res["session"]}
        STATE.write_text(json.dumps(st))
        m = res["meta"]
        print(f"JOINED session {res['session']}: you are {m['persona']['name']} ({m['persona']['team']}), "
              f"{m['level']} interview, problem '{m['problem']}'. Brief: python3 agent.py prompt")
        wait_next(st, "interview", 30)
        return
    st = state()
    if a.cmd == "prompt":
        res = http("GET", f"/api/agent/prompt?session={st['session']}")
        print(res["prompt"] + TOOL_MAP)
    elif a.cmd in ("say", "silent"):
        text = "[WAIT]" if a.cmd == "silent" else (a.arg or "").strip()
        acts = actions_from(a)
        if not text and not acts:
            sys.exit("ERROR: say needs the words to speak")
        res = http("POST", "/api/agent/reply", {"session_id": st["session"], "mode": a.mode,
                                                "upto": st.get(f"upto_{a.mode}", 0), "text": text, "actions": acts})
        if res.get("stale"):
            print("NOT SPOKEN: he said more while you were thinking. Answer this instead:")
            wait_next(st, a.mode, 5)
            return
        if a.end:
            print("Goodbye sent; the call ends when it finishes playing. Next: python3 agent.py grade")
            return
        wait_next(st, a.mode, a.timeout)
    elif a.cmd == "next":
        wait_next(st, a.mode, a.timeout, only_unseen=True)
    elif a.cmd == "doc":
        if st.get("doc"):
            show_doc(st["doc"])
        else:
            print("No doc seen yet in this session.")
    elif a.cmd == "grade":
        res = http("GET", f"/api/agent/grade_prompt?session={st['session']}&timeout={a.timeout}", timeout=a.timeout + 60)
        if not res.get("prompt"):
            print("The interview has not ended yet (no grading brief). Run: python3 agent.py grade")
            return
        print(res["prompt"])
        if res["prompt"].startswith("NOTES BRIEF"):
            print("\nWrite the Markdown study notes to the path named in the brief, then run: python3 agent.py notes-submit FILE.md")
        else:
            print("\nWrite ONLY the JSON object above to a file, then run: python3 agent.py grade-submit FILE.json")
    elif a.cmd == "notes-submit":
        try:
            text = Path(a.arg or "").read_text().strip()
        except OSError as e:
            sys.exit(f"ERROR: could not read the notes file: {e}")
        if text.startswith("```"):  # tolerate a fenced block
            text = text.strip("`").split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        res = http("POST", "/api/agent/notes", {"session_id": st["session"], "notes": text})
        print("Notes submitted; the page shows them now." if res.get("ok") else res)
    elif a.cmd == "grade-submit":
        try:
            text = Path(a.arg or "").read_text().strip()
            text = text[text.find("{"):text.rfind("}") + 1] if "{" in text else text  # tolerate fences or stray text
            fb = json.loads(text)
        except (OSError, ValueError) as e:
            sys.exit(f"ERROR: could not read the JSON file: {e}")
        res = http("POST", "/api/agent/feedback", {"session_id": st["session"], "feedback": fb})
        print("Feedback submitted; the page shows it now." if res.get("ok") else res)


if __name__ == "__main__":
    main()

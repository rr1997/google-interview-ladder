#!/usr/bin/env python3
"""30-day interview plan: every day one Google L4 coding mock and one system design session.

    python3 daily.py init [--start 2026-12-04] [--force]  build daily.json (each day's hidden mock pick + design topic)
    python3 daily.py status                                 all 30 days: done, ready, still to build
    python3 daily.py next dsa|design                        the next session to run
    python3 daily.py start dsa|design                       preflight; writes the helper prompt and prints the steps
    python3 daily.py done dsa|design SESSION_ID [--force]   record a finished session against the next day
    python3 daily.py queue [N] [--json]                     the next N modules per track that still need building
    python3 daily.py pdf                                    write sheets/30_Day_Interview_Plan.pdf
    python3 daily.py builder dsa|design DAY                 print the instructions for a module builder agent

"start google interview" -> start dsa.  "start system design interview" -> start design.
Plan day N = day N of Google_30_Day_Interview_Sheet.pdf (coding) and day N of System_Design_AI_Ladder.pdf (design).
The mock question is picked at random from the day's real Google questions and stays hidden until the interview.
"""
import argparse
import datetime
import html
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOM = ROOT / "interview_room"
LADDER = ROOT / "dsa_ladder"  # the LeetCode ladder pipeline (model, render, month_plan)
SESS = Path(os.environ.get("ROOM_SESSIONS") or ROOM / "sessions")  # tests point these three elsewhere
PLAN = Path(os.environ.get("DAILY_PLAN") or ROOT / "daily.json")
BASE = os.environ.get("INTERVIEW_URL", "http://127.0.0.1:8777").rstrip("/")
PDF = ROOT / "sheets" / "30_Day_Interview_Plan.pdf"
TRACKS = ("dsa", "design")
MIN_MINUTES = {"dsa": 30, "design": 75}

# Coding modules that already exist for a sheet day (one is picked at random; the rest stay as spares).
DSA_PRESET = {1: ["validfirst"], 2: ["transform", "signals"], 16: ["ranks"], 17: ["paint"], 19: ["zombies"]}
# Sheet questions already used in earlier mocks (never picked again).
USED_SLUGS = {"number-of-zero-filled-subarrays", "top-k-frequent-elements", "longest-consecutive-sequence",
              "sort-transformed-array"}

DESIGN_IDS = {1: "sd_ratelimiter", 2: "sd_lrucache", 3: "sd_aiagent", 4: "sd_recsys", 5: "sd_notification",
              6: "sd_ratelimiter_lld", 7: "sd_bookmyshow", 8: "sd_ragchatbot", 9: "sd_notification_lld",
              10: "sd_videostreaming", 11: "sd_searchranking", 12: "sd_calendar", 13: "sd_taskscheduler_lld",
              14: "sd_llmeval", 15: "sd_jobscheduler", 16: "sd_parkinglot", 17: "sd_urlshortener",
              18: "sd_feedranking", 19: "sd_pubsub_lld", 20: "sd_metrics", 21: "sd_chatgpt", 22: "sd_dropbox",
              23: "sd_logging_lld", 24: "sd_ecommerce", 25: "sd_embeddings", 26: "sd_splitwise",
              27: "sd_llmserving", 28: "sd_webcrawler", 29: "sd_foodorder_lld", 30: "sd_autocomplete"}
# Design-pattern ladder: every LLD day teaches these patterns with C++ code, so all the core ones are covered by day 29.
LLD_PATTERNS = {
    2: ["Strategy", "Factory", "Decorator", "Observer", "Composition over inheritance", "SOLID"],
    6: ["Strategy", "Factory", "Proxy", "Singleton (and why to avoid it)"],
    9: ["Observer", "Builder", "Adapter", "Template Method"],
    13: ["Command", "State", "Strategy", "Producer-consumer (thread pool)"],
    16: ["Factory", "Strategy", "State", "Facade"],
    19: ["Observer", "Mediator", "Iterator"],
    23: ["Chain of Responsibility", "Composite", "Decorator", "Singleton"],
    26: ["Strategy", "Factory", "Command", "Memento (undo)"],
    29: ["State", "Observer", "Strategy", "Facade (review of all patterns)"],
}
# How much he leads the design session grows week by week, ending in real design mock interviews.
STYLES = [
    (1, 7, "Learn", "I teach as we go; you try each step first",
     "Teach as you go. Let him try each step first (give him a minute or two), then fill the gaps and paste the "
     "board. Explain every new term with a simple, concrete example."),
    (8, 14, "Guided", "you drive each section; I probe and fill gaps",
     "He drives each section (requirements, estimates, APIs, data model, design, deep dives) and you ask probing "
     "questions. Explain only what he misses or gets wrong; paste boards after his attempt, not before."),
    (15, 21, "Lead", "you lead like a real interview; teaching in the debrief",
     "He leads end to end like a real interview; you play a friendly interviewer who asks follow-ups and pushes on "
     "trade-offs and numbers. Keep teaching for a 20-minute debrief at the end, where you cover what he missed "
     "with the boards."),
    (22, 30, "Mock", "60-min design interview, then a 45-min debrief",
     "The first 60 minutes are a real design interview at Google L4/L5 level: he drives, you only ask what an "
     "interviewer would ask, give a hint only when he is fully stuck (note every hint), and keep time. Then a "
     "45-minute debrief: what an L4 and an L5 answer would add, using the boards. The study notes must start with "
     "an interview signal for the first hour (Strong Hire, Hire, Leaning Hire, Leaning No Hire, No Hire or Strong "
     "No Hire) and the reasons."),
]
WEEKS = {1: "Week 1: foundations", 2: "Week 2: core structures", 3: "Week 3: graphs and DP",
         4: "Week 4: design, advanced DP and math", 5: "Final loops"}
TRACK_COLORS = {"HLD": "#0b57d0", "LLD": "#146c2e", "GenAI": "#8e24aa", "MLSD": "#b45309"}

INTERVIEWER_PROMPT = """You are the live interviewer for Rahil's Google {level} coding mock interview (plan day {day} of 30: {label}). \
It runs in a local voice room in his Chrome: everything you "say" is spoken aloud to him, and you hear him through speech \
recognition. Problem module for this session: {module} ("{title}").

Run EVERY command with the bash tool, mode sync, initial_wait 600, exactly as:
  cd {room} && python3 agent.py ...

1. FIRST, before anything else: python3 agent.py join --timeout 540
   It waits for Rahil to click Join and prints the session id (SID) and his first turns. If it prints "Nobody has
   joined yet", run the same join command again (keep waiting up to 30 minutes).
2. Right away: python3 agent.py prompt > sessions/SID_interviewer_brief.txt (do not read it yet).
3. Audio check now, so he is not left in silence: python3 agent.py say "Hi Rahil, I'm <your persona's first name
   from the join output>. Can you hear me clearly?" If he can't, keep replies very short and use silent while he
   fixes his setup. Once audio works, tell him you need a minute to pull up the question, then read the WHOLE brief
   file with the view tool (view_range chunks if long) before you go on. It is your complete brief: persona, rules,
   the problem, your private notes (solution, bugs, hint ladder, follow-ups, calibration) and the test cases you can
   paste. Follow it exactly.
4. Interview loop: python3 agent.py say "..." [--show-problem] [--case ID] [--note "category: note"]
   Use python3 agent.py silent when he is mid-thought, thinking aloud, or the turn is a fragment, background audio,
   or an echo of your own words. Keep spoken replies short (1-3 sentences) and natural, like a real Google
   interviewer. Be realistic and strict: expect clarifying questions, complexity analysis, a dry run and edge cases;
   never hand him the solution; hints only from the brief's hint ladder, and note every hint and every bug.
5. NEVER end your turn while the interview is running: each say/silent/next blocks until his next turn, so keep
   looping until the output says CONVERSATION ENDED, or until you end it at the planned time with a short goodbye
   (--end). If a command returns with no new turn, run python3 agent.py next again. If a command result says it was
   moved to the background (it happens when Rahil types in the main Copilot window), do NOT end your turn and do not
   wait for instructions: immediately run python3 agent.py next (a new command) and carry on.
6. After CONVERSATION ENDED: python3 agent.py grade > sessions/SID_grade_brief.txt and read the whole file. It has
   the transcript, your notes and the hidden C++ test results. Grade strictly by Google's rubric as it says.
   Write ONLY the feedback JSON with the create tool to
   {room}/sessions/SID_grade_draft.json (no heredoc), then run
   python3 agent.py grade-submit sessions/SID_grade_draft.json
7. If he then asks for a debrief: python3 agent.py next --mode debrief --timeout 240 and reply with say --mode debrief.
8. End with a 5-line summary: SID, verdict, the four scores, tests passed (base and follow-up), his two biggest gaps.
"""

MENTOR_PROMPT = """You are Rahil's mentor for today's system design learning session (plan day {day} of 30, {track}: \
"{title}"), a {minutes}-minute voice session in a local room in his Chrome: everything you "say" is spoken aloud, \
and you hear him through speech recognition. Module: {module}. The question comes from real interviews of the last \
6 months (sources in the brief).

TODAY'S STYLE (week {week}, "{style}"; this overrides the brief wherever they differ): {style_text}
{patterns_line}
TEACHING METHOD (Rahil is new to system design; this matters more than covering every phase):
1. Scenario first. Before you explain a concept, put him in a concrete real-world situation and ask what he thinks,
   e.g. "1 million people tap Buy at 8 pm. Where would you keep each user's request counter, Redis or MySQL? Why?"
2. Let him answer fully, then ask one or two "why?" / "what if?" follow-ups to pull out what he already knows.
3. Then show the real answer ON THE LIVE BOARD with two examples: an everyday analogy (a shop counter, a ticket
   queue...) and a tech example with real numbers. Correct gently and say what he got right.
4. Close with a quick check question that makes him apply it. Use examples constantly, not just definitions.

LIVE BOARD (a diagram panel at the top of his screen; use it for everything you explain):
- Every new idea, component, request flow, data model or trade-off gets a board, in the SAME say as your words:
  write the diagram with the create tool to a NEW file sessions/SID_board_01.d2, _02, _03 ... (never reuse a name),
  then: python3 agent.py say "your words" --board sessions/SID_board_NN.d2 --board-title "Short title"
  When he asks a question ("how does Redis work?"), answer with an updated board too.
- Build step by step: copy the previous board, keep what is there, add the new part and mark it orange
  ({{style.stroke: "#e8710a"; style.bold: true}}). Put the example's real numbers in labels (40 shards, 1M req/s, 0.5 ms).
- D2 in one minute: direction: right | api -> redis: "INCR user:42 (0.5 ms)" | a <-> b | node: "Label\\nline 2"
  {{shape: cylinder}} (also person, queue, rectangle, hexagon, cloud, page, text) | containers:
  cluster: "Redis cluster (40 shards)" {{ s1: "shard 1"; s2: "shard 2" }} with edges like api -> cluster.s1 |
  dashed: {{style.stroke-dash: 3}} | request flow over time: first line shape: sequence_diagram, then
  phone -> api: "POST /orders" lines | tables: users: {{shape: sql_table; id: int {{constraint: primary_key}}}}.
  At most ~12 boxes and short labels per board; one idea per board. Plain-text tables (powers of ten, numbers)
  can be a .txt board instead. --case ID now shows one of the brief's prepared boards on the live board.
- If say fails with a D2 error, write the fixed diagram to a new file and say again.

Run EVERY command with the bash tool, mode sync, initial_wait 600, exactly as:
  cd {room} && python3 agent.py ...

1. FIRST, before anything else: python3 agent.py join --timeout 540
   It waits for Rahil to click Join and prints the session id (SID) and his first turns. If it prints "Nobody has
   joined yet", run the same join command again (keep waiting up to 30 minutes).
2. Right away: python3 agent.py prompt > sessions/SID_mentor_brief.txt (do not read it yet).
3. Audio check now, so he is not left in silence: python3 agent.py say "Hi Rahil, I'm <your persona's first name
   from the join output>, your mentor today. Can you hear me clearly?" Once audio works, tell him you need two
   minutes to set up today's board, then read ALL of the brief file with the view tool in chunks (about 80k
   characters): the plan with timings, your private notes (SPEC) and the boards you paste. Then begin as it says.
4. Session loop: python3 agent.py say "..." [--show-problem] [--case ID] [--note "category: note"]
   Use python3 agent.py silent when he is thinking aloud or typing, or the turn is a fragment, background audio or
   an echo of your own words. Keep spoken replies short and conversational (2-4 sentences); details go on boards
   (--case ID) and in the shared doc. Check the doc with python3 agent.py doc when he says he wrote something.
5. NEVER end your turn while the session is running: each say/silent/next blocks until his next turn, so keep
   looping until the output says CONVERSATION ENDED, or until you end it at the planned time (--end, with a short
   recap and goodbye). If a command returns with no new turn, run python3 agent.py next again. If a command result
   says it was moved to the background (it happens when Rahil types in the main Copilot window), do NOT end your turn
   and do not wait for instructions: immediately run python3 agent.py next (a new command) and carry on.
6. After CONVERSATION ENDED: python3 agent.py grade > sessions/SID_notes_brief.txt and read the whole file. Write the
   Markdown study notes it asks for with the create tool, at the path it names (no heredoc), then run
   python3 agent.py notes-submit <that file>.
7. End with a 5-line summary: SID, what was covered, his strongest and weakest parts, what to review before tomorrow.
"""


FILES = str(ROOT / "tests" / "validators")  # every module's validator lives here
DSA_BUILDER = """Build one coding-interview module for Rahil's local Google mock-interview room, then validate it thoroughly.
Do NOT register it in problems/__init__.py and do NOT restart the server: I review and register it.

CONTEXT
- Rahil codes in C++ and is preparing for Google L4. Each day of his 30-day plan has one live voice mock interview;
  this module is plan day {day} (pattern of the day: {label}). An AI interviewer reads the module's notes and runs
  the interview; hidden tests grade his C++ code afterwards.
- Room: {root}/interview_room. Problem modules are problems/*.py; the contract is the
  docstring of problems/__init__.py. Read these fully first, they are your templates: problems/signals.py,
  problems/transform.py, problems/validfirst.py (it shows the optional C++ runner hooks) and problems/timeout.py.
  Also read cpp_runner.py (how hidden tests run his C++: the CPP spec, cpp_args, check) and evaluator.py.
- Validators from earlier builds (copy their approach): {files}/validate_signals.py and {files}/validate_transform.py.

THE QUESTION (a real Google interview question: keep it faithful)
{pick}
Source posts: print them with python3 {root}/scripts/fetch_data.py post ID [ID ...] (LeetCode's public API);
extracted questions: {root}/dsa_ladder/out/discuss_questions.json ("originals", "lc_reported"). Read the source
post(s) for the exact ask, constraints, follow-ups and what the interviewer pushed on.
leetcode.com is reachable for a LeetCode statement: POST https://leetcode.com/graphql/ with
query question(titleSlug: "...") {{ content }}, a browser User-Agent and Referer https://leetcode.com.

Module id: {module} (file problems/{module}.py, ID = "{module}"), LEVELS = ["L4"]. Give it a short neutral TITLE
that does not give away the technique; for a LeetCode problem do not use the LeetCode title: frame it as a
Google-style story with the same core (transform.py frames LeetCode 360 as "Calibration curve").

WHAT TO WRITE (mirror signals.py / transform.py section by section)
- SOURCE: the post(s) with dates and leetcode.com/discuss/post/<id> links (plus the LeetCode number if any).
- STATEMENT: what the interviewer pastes: story, input/output, one or two examples, constraints (sizes that make
  brute force too slow) and the C++ function signature.
- A follow-up (FOLLOWUP_DOC etc.) from the post(s) if they mention one, otherwise the natural Google follow-up
  (bigger scale, streaming, a twist). Hidden tests cover both (scope "base" and "followup").
- SPEC (the interviewer's private notes): clarifications to reveal only when asked; the optimal solution with C++
  reference code and complexity; a brute force; common bugs and wrong approaches; a hint ladder (3-4 hints, vague
  to specific); follow-up questions with answers; L4 calibration (what Strong Hire, Hire, Leaning No Hire and No
  Hire look like on this question); a worked dry run.
- CASES: 8-12 pasteable test cases with expected outputs and what each one catches.
- entry(ns), hidden_tests(), check(got, t), CPP + cpp_args(t) exactly like the templates; accept reasonable
  function names (BASE_NAMES / FOLLOWUP_NAMES as in signals.py).

HIDDEN-TEST RULES (learned the hard way)
- Never use the keys "timeout" or "cpp_timeout" in a test dict: they are the runners' time limits.
- The runners stop after 3 timeouts, so order tests: small base, small follow-up, large base, large follow-up.
- evaluator.summarize groups tests by the label prefixes "random" and "large": use them.
- clang vectorizes simple O(n^2) loops, so large tests must be big enough (often about 10^6) that O(n^2) clearly
  times out under the runner's limit while the optimal solution passes comfortably.
- Outputs must be deterministic; if several answers are valid, check() must accept any valid one.

VALIDATION (all must pass; write {files}/validate_{module}.py)
1. Python reference vs brute force on thousands of random small inputs (base and follow-up).
2. cpp_runner on a correct C++ solution written the way Rahil would: every hidden test passes, within time.
3. cpp_runner on 3-4 realistic wrong C++ solutions (off-by-one, a missed edge case, O(n^2), wrong follow-up):
   each fails the tests it should.
4. Every CASES expected value equals the reference output.
5. statement_with_marker, cases_for_prompt and server.build_prompt render it without errors (add the id to
   problems.IDS in memory only, never in the file).
PyPI and npm are blocked on this Mac: never run pip or npm installs. The cpp skill may help.

REPORT (short): title, the statement in 3 lines, the follow-up, test counts (base/follow-up, small/large),
validation results, anything uncertain.
"""

DESIGN_BUILDER = """Build one 2-hour system design learning-session module for Rahil's local voice room, then validate it.
Do NOT register it in problems/__init__.py and do NOT restart the server: I review and register it.

CONTEXT
- Rahil codes in C++ and is preparing for Google L4/L5 and other big-tech loops. Every day he does one 2-hour voice
  learning session with an AI mentor on a real interview question (brainstorming together; from day 22 the first
  hour is a design mock interview). This module is day {day} of his 30-day design ladder: {track}, "{topic}".
  The mentor reads the module (statement, private SPEC notes, pasteable boards) and runs the session.
- Room: {root}/interview_room. Learning modules are problems/sd_*.py with
  KIND = "learn". Read fully first, as templates: {templates}. The contract is the docstring of
  problems/__init__.py and DOC_TEMPLATES there; the mentor brief is learn_template.md (your SPEC and CASES are
  inserted into it: read it).
- Real interview data (LeetCode Discuss, last 6-12 months) in {root}/sysdesign/data/:
  plan.json (the day {day} entry: topic, companies, focus, follow_ups, samples, post_ids), topics.json,
  questions.json (one row per question: post, company, level, round, date, q, details, focus, follow_ups). Print the
  original posts with python3 {root}/scripts/fetch_data.py post ID [ID ...] (sysdesign/collect.py and collect_ml.py
  rebuild the whole collection). Use every question for this topic and read the original posts for the exact asks
  and follow-ups. SOURCES must match the posts (company, level, round, date, post id); if a post is a second-hand
  summary, say so.
{related}
Module id: {module} (problems/{module}.py). ID = "{module}", TRACK = "{track}", KIND = "learn",
DURATION_MIN = 120, LEVELS = ["L4", "L5"].
{patterns}
WHAT TO WRITE (mirror the templates)
- SOURCES: [{{company, level, round, date, post}}] from the posts.
- STATEMENT (about 20 lines): the core question with scale numbers, then "Variants asked recently:" with one line
  per company.
- SPEC (250-450 lines): the mentor's notes: who Rahil is on day {day}; a 120-minute phase plan with minute marks
  (requirements, estimates where relevant, APIs, data model, design, deep dives from the real follow-ups, recap);
  for each phase what to let him try first and the reference answer; teaching notes with simple analogies; real
  numbers (say "from memory" when you could not verify one); common mistakes; L4 vs L5 calibration; what the study
  notes must cover.
- CASES: about 12 boards {{"id", "label", "expected": "", "catches": when to paste it (phase and minute marks,
  after he tries), "doc"}}. Boards are plain ASCII only, at most 100 characters per line and about 45 lines:
  requirements, estimates, API sketches, schemas, ASCII architecture diagrams, deep-dive tables, a failure-mode
  table, and a final recap board X. Mention every board id in SPEC.
{code_rule}
VALIDATION (all must pass)
1. From interview_room: python3 {files}/validate_learn.py {module} prints OK with no FAIL lines (fix WARN lines
   where reasonable).
2. Double-check numbers and claims against what you know; mark anything unverified as "from memory".
PyPI and npm are blocked on this Mac: never run pip or npm installs.

REPORT (short): the statement in 3 lines, the boards, the deep dives and which company follow-ups they come from,
validation results, anything uncertain.
"""
DESIGN_TEMPLATES = {"HLD": "problems/sd_ratelimiter.py and problems/sd_notification.py",
                    "LLD": "problems/sd_lrucache.py (LLD) and problems/sd_ratelimiter.py",
                    "GenAI": "problems/sd_aiagent.py and problems/sd_recsys.py",
                    "MLSD": "problems/sd_recsys.py and problems/sd_aiagent.py"}


CONTINUATION = """
CONTINUATION: Rahil already spent {total:.0f} minutes on this day in earlier sessions; the latest is {sid}. Right
after the audio check, read sessions/{sid}_notes.md (what was covered, his strong and weak points, where it stopped)
along with the brief. Open with a 2-minute recap question about last time, then continue from where it stopped; do
not repeat covered parts unless he is unsure. His doc from last time is already loaded.
"""


# ---------------------------------------------------------------- plan
def _week_of(day):
    return min((day - 1) // 7 + 1, 5) if day <= 28 else 5


def _style(day):
    return next(s for s in STYLES if s[0] <= day <= s[1])


def _desc(it):
    if it["kind"] == "lc":
        p = it["p"]
        return {"kind": "lc", "slug": p["slug"], "title": p["title"], "difficulty": p["difficulty"],
                "pattern": it["pattern"], "rating": p.get("rating"), "google_posts": list(it.get("posts") or [])[:5]}
    o = it["o"]
    return {"kind": "orig", "q": o["q"], "post": o["post"], "date": o["date"], "level": o.get("level"),
            "round": o.get("round"), "difficulty": {"E": "Easy", "M": "Medium", "H": "Hard"}[o["difficulty"]],
            "pattern": o["pattern"], "similar": o.get("similar"), "similar_title": o.get("similar_title")}


def _used_posts():
    sys.path.insert(0, str(ROOM))
    import problems
    posts = set()
    for pid in problems.IDS:
        mod = problems.get(pid)
        if problems.kind(mod) != "learn":
            posts.update(re.findall(r"post/(\d+)", getattr(mod, "SOURCE", "") or ""))
    return posts


def build_plan(start):
    sys.path.insert(0, str(LADDER))
    from model import PNAME
    from month_plan import interview_days, load_all
    A, disc, rep = load_all()
    sheet, _ = interview_days(A, disc, rep, "prefer_recent")
    design = json.loads((ROOT / "sysdesign/data/plan.json").read_text())["days"]
    if len(sheet) != 30 or len(design) != 30:
        sys.exit(f"expected 30 sheet days and 30 design days, got {len(sheet)} and {len(design)}")
    used_posts = _used_posts()
    # Ids of collected posts whose title says "mock" (saved so the raw post texts need not be shipped).
    mock_posts = {str(i) for i in json.loads((LADDER / "data/mock_post_ids.json").read_text())}

    def used(it):
        if it["kind"] == "orig" and str(it["o"]["post"]) in mock_posts:
            return True  # from a practice mock interview, not a real Google round
        return it["key"] in USED_SLUGS or (it["kind"] == "orig" and str(it["o"]["post"]) in used_posts)

    def diff(it):
        return it["p"]["difficulty"][0] if it["kind"] == "lc" else it["o"]["difficulty"]

    days = []
    for n in range(1, 31):
        kind, x = sheet[n - 1]
        if kind == "study":
            items = x["items"]
            pats = list(dict.fromkeys(it["pattern"] for it in items))
            label = ", ".join(PNAME[p] for p in pats)
        else:
            items = x["mocks"] + ([x["orig"]] if x.get("orig") else [])
            pats = list(dict.fromkeys(it["pattern"] for it in items))
            label = (f"Review: mixed week {x['week']} patterns" if kind == "review"
                     else f"Final loop {x['loop']}: mixed patterns")
        rng = random.Random(f"rahil-daily-{n}")
        if n in DSA_PRESET:
            mods = DSA_PRESET[n][:]
            module = rng.choice(mods)
            dsa = {"module": module, "spares": [m for m in mods if m != module], "pick": {"kind": "preset"},
                   "alts": []}
        else:
            cands = [it for it in items if diff(it) == "M" and not used(it)] or [it for it in items if not used(it)]
            it = rng.choice(cands)
            dsa = {"module": f"dsa{n:02d}", "spares": [], "pick": _desc(it),
                   "alts": [_desc(c) for c in cands if c is not it][:3]}
        dsa.update({"sheet_day": n, "sheet_kind": kind, "label": label, "patterns": pats})
        d = design[n - 1]
        st = _style(n)
        days.append({
            "day": n, "date": (start + datetime.timedelta(days=n - 1)).isoformat(), "week": _week_of(n), "dsa": dsa,
            "design": {"module": DESIGN_IDS[n], "track": d["track"], "topic": d["topic"], "difficulty": d["difficulty"],
                       "count": d["count"], "companies": list(d["companies"])[:6], "post_ids": d.get("post_ids", []),
                       "patterns": LLD_PATTERNS.get(n, []), "style": st[2]}})
    return days


def load():
    if not PLAN.exists():
        sys.exit("No plan yet: python3 daily.py init")
    return json.loads(PLAN.read_text())


def save(plan):
    PLAN.write_text(json.dumps(plan, indent=1))


# ---------------------------------------------------------------- state
def registered():
    text = (ROOM / "problems/__init__.py").read_text()
    return set(re.findall(r'"([a-z0-9_]+)"', re.search(r"^IDS = \[(.*?)\]", text, re.M | re.S).group(1)))


def state_of(module):
    if module in registered():
        return "ready"
    return "built" if (ROOM / "problems" / f"{module}.py").exists() else "to build"


def next_day(plan, track):
    done = plan["progress"][track]
    return next((d for d in plan["days"] if str(d["day"]) not in done), None)


def url(track, module):
    extra = "&kind=learn" if track == "design" else ""
    return f"{BASE}/?level=L4&problem={module}&engine=agent{extra}"


def server_problems():
    try:
        with urllib.request.urlopen(BASE + "/api/problems", timeout=5) as r:
            data = json.load(r)
        items = data if isinstance(data, list) else data.get("problems", [])
        return {p["id"] for p in items}
    except Exception:
        return None


# ---------------------------------------------------------------- commands
def cmd_init(a):
    start = datetime.date.fromisoformat(a.start)
    if PLAN.exists() and not a.force:
        sys.exit(f"{PLAN.name} exists (use --force to rebuild; progress is kept)")
    progress = json.loads(PLAN.read_text())["progress"] if PLAN.exists() else {t: {} for t in TRACKS}
    plan = {"start": start.isoformat(), "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "days": build_plan(start), "progress": progress}
    save(plan)
    print(f"Wrote {PLAN} ({len(plan['days'])} days from {plan['start']})")


def cmd_status(a):
    plan = load()
    reg = registered()
    nd = {t: (next_day(plan, t) or {}).get("day") for t in TRACKS}
    print(f"30-day plan from {plan['start']}. Next coding mock: day {nd['dsa']}. Next design session: day {nd['design']}.")
    for d in plan["days"]:
        cells = []
        for t in TRACKS:
            mod = d[t]["module"]
            got = plan["progress"][t].get(str(d["day"]))
            mark = (f"done ({got['verdict']})" if got else
                    ("NEXT, " if nd[t] == d["day"] else "") + ("ready" if mod in reg else state_of(mod)))
            cells.append(mark)
        des = d["design"]
        print(f"{d['day']:2} {d['date']}  coding [{cells[0]:<22}] {d['dsa']['label'][:46]:<46} | "
              f"design [{cells[1]:<16}] {des['track']:<5} {des['topic'][:44]}")


def cmd_next(a):
    plan = load()
    d = next_day(plan, a.track)
    if not d:
        print(f"All 30 {a.track} days are done.")
        return
    x = d[a.track]
    what = x["label"] if a.track == "dsa" else f"{x['track']}: {x['topic']} (style: {x['style']})"
    print(f"Day {d['day']} ({d['date']}): {what}\nmodule {x['module']} [{state_of(x['module'])}]\n{url(a.track, x['module'])}")


def helper_prompt(d, track):
    x = d[track]
    sys.path.insert(0, str(ROOM))
    import problems
    mod = problems.get(x["module"])
    if track == "dsa":
        return INTERVIEWER_PROMPT.format(level="L4", day=d["day"], label=x["label"], module=x["module"], title=mod.TITLE,
                                         room=ROOM)
    st = _style(d["day"])
    pats = x.get("patterns") or []
    patterns_line = ("DESIGN PATTERNS FOR TODAY (teach each with a short C++ example tied to this design, and say when "
                     "NOT to use it): " + ", ".join(pats) + "\n") if pats else ""
    return MENTOR_PROMPT.format(room=ROOM, day=d["day"], track=x["track"], title=mod.TITLE, minutes=mod.DURATION_MIN,
                                module=x["module"], week=_week_of(d["day"]), style=st[2], style_text=st[4],
                                patterns_line=patterns_line)


def _module_sessions(module):
    """[(session id, minutes, has study notes)] of every session of this module, oldest first."""
    out = []
    for f in sorted(SESS.glob("*_meta.json")):
        try:
            m = json.loads(f.read_text())
        except ValueError:
            continue
        if m.get("problem") == module:
            sid = m["session_id"]
            out.append((sid, _minutes(sid) or 0.0, (SESS / f"{sid}_notes.md").exists()))
    return out


def cmd_start(a):
    plan = load()
    d = next_day(plan, a.track)
    if not d:
        sys.exit(f"All 30 {a.track} days are done.")
    x = d[a.track]
    module = x["module"]
    problems_up = server_problems()
    if problems_up is None:
        sys.exit("STOP: the room server is not running on :8777. Start it: cd interview_room && python3 server.py")
    if module not in problems_up:
        spares = [m for t in plan["days"] for m in t["dsa"].get("spares", []) if m in problems_up] if a.track == "dsa" else []
        sys.exit(f"STOP: day {d['day']} module {module} is {state_of(module)} and not served by the room"
                 + (" (restart the server after registering it)" if state_of(module) == "ready" else "")
                 + (f". Ready spares: {', '.join(spares)}" if spares else ""))
    helpers = subprocess.run(["pgrep", "-f", "agent.py join"], capture_output=True, text=True).stdout.split()
    if helpers:
        print(f"WARNING: a helper is already waiting (pids {' '.join(helpers)}); stop it first.")
    prompt, link = helper_prompt(d, a.track), url(a.track, module)
    if a.track == "design":
        done_sids = {v["session"] for v in plan["progress"]["design"].values()}
        prev = [x for x in _module_sessions(module) if x[1] >= 10 and x[2] and x[0] not in done_sids]
        if prev:
            prompt += CONTINUATION.format(total=sum(x[1] for x in prev), sid=prev[-1][0])
            link += f"&prefill={prev[-1][0]}"
            print(f"Continuing day {d['day']}: {sum(x[1] for x in prev):.0f} min done before (latest {prev[-1][0]})")
    out = SESS / f"next_{a.track}_helper_prompt.txt"
    out.write_text(prompt)
    print(f"Day {d['day']} {a.track}: module {module}\nHelper prompt: {out}\nURL: {link}\n"
          "Steps: launch the helper (background general-purpose agent, model claude-opus-5.5, reasoning_effort max) "
          "with the prompt file's text; wait until "
          "`pgrep -f \"agent.py join\"` shows it listening; then open the URL in Chrome.\n"
          f"After the session: python3 daily.py done {a.track} SID")


def _minutes(sid):
    f = SESS / f"{sid}.json"
    if not f.exists():
        return None
    s = json.loads(f.read_text())
    if s.get("elapsed_min"):
        return float(s["elapsed_min"])
    tr = s.get("transcript") or []
    return tr[-1]["t"] / 60 if tr else 0.0


def cmd_done(a):
    plan = load()
    d = next_day(plan, a.track)
    if not d:
        sys.exit(f"All 30 {a.track} days are done.")
    meta_f = SESS / f"{a.sid}_meta.json"
    if not meta_f.exists():
        sys.exit(f"No session {a.sid}")
    meta = json.loads(meta_f.read_text())
    module = d[a.track]["module"]
    allowed = {module} | set(d["dsa"].get("spares", []) if a.track == "dsa" else [])
    if meta.get("problem") not in allowed and not a.force:
        sys.exit(f"Session {a.sid} was {meta.get('problem')}, but day {d['day']} expects {module} (use --force)")
    mins = _minutes(a.sid) or 0.0
    if a.track == "design":  # a day can take several sessions (continuations): count them together
        done_sids = {v["session"] for v in plan["progress"]["design"].values()}
        mins = sum(m for sid, m, _ in _module_sessions(meta.get("problem")) if sid not in done_sids and m >= 10)
    if mins < MIN_MINUTES[a.track] and not a.force:
        sys.exit(f"Session ran {mins:.0f} min (< {MIN_MINUTES[a.track]}): not counted; redo it, or use --force")
    if a.track == "dsa":
        fb_f = SESS / f"{a.sid}_feedback.json"
        verdict = json.loads(fb_f.read_text()).get("overall", "?") if fb_f.exists() else "ungraded"
    else:
        verdict = "notes" if (SESS / f"{a.sid}_notes.md").exists() else "no notes"
    plan["progress"][a.track][str(d["day"])] = {"session": a.sid, "module": meta.get("problem"), "verdict": verdict,
                                                 "minutes": round(mins), "date": datetime.date.today().isoformat()}
    save(plan)
    nd = next_day(plan, a.track)
    print(f"Recorded day {d['day']} {a.track}: {meta.get('problem')}, {verdict}, {mins:.0f} min. "
          + (f"Next: day {nd['day']} ({nd[a.track]['module']}, {state_of(nd[a.track]['module'])})." if nd else "Track complete."))


def cmd_queue(a):
    plan = load()
    out = {}
    for t in TRACKS:
        todo = []
        for d in plan["days"]:
            if str(d["day"]) in plan["progress"][t]:
                continue
            if state_of(d[t]["module"]) == "to build":
                todo.append({"day": d["day"], "date": d["date"], **d[t]})
            if len(todo) == a.n:
                break
        out[t] = todo
    if a.json:
        print(json.dumps(out, indent=1))
        return
    for t in TRACKS:
        print(f"{t}: " + ("; ".join(f"day {x['day']} -> {x['module']}" for x in out[t]) or "nothing to build"))


def _base(topic):
    t = re.sub(r"\(.*?\)|^design (an? |the )?", "", topic.lower()).strip()
    return re.sub(r"\b(service|system)\b", "", t).strip()


def builder_prompt(plan, track, day):
    d = plan["days"][day - 1]
    x = d[track]
    if track == "dsa":
        k = x["pick"]
        if k.get("kind") == "preset":
            sys.exit(f"day {day} uses the existing module {x['module']}")
        if k["kind"] == "lc":
            pick = (f"LeetCode problem {k['slug']} ({k['title']}, {k['difficulty']}), reported in Google L4/L5 "
                    f"interviews (discuss posts {', '.join(map(str, k.get('google_posts') or []))}).")
        else:
            sim = f" Closest LeetCode problem (for you only): {k['similar_title']}." if k.get("similar_title") else ""
            pick = (f"Google question ({k['difficulty']}, level {k.get('level')}, round {k.get('round')}, "
                    f"{k['date']}, post {k['post']}): {k['q']}{sim}")
        return DSA_BUILDER.format(day=day, label=x["label"], pick=pick, module=x["module"], files=FILES, root=ROOT)
    rel = [f"day {o['day']} \"{o['design']['topic']}\" ({o['design']['module']})" for o in plan["days"]
           if o["day"] != day and _base(o["design"]["topic"]) == _base(x["topic"])]
    related = (f"- Related days, so build on them and do not repeat them: {'; '.join(rel)}. Read those modules "
               "first if they exist.\n") if rel else ""
    earlier = sorted({p for n, ps in LLD_PATTERNS.items() if n < day for p in ps})
    patterns = ("DESIGN PATTERNS FOR THIS DAY (the design-pattern ladder): " + ", ".join(x["patterns"]) +
                ". Teach each through the need it solves in this design, with a short C++ snippet on a board, and "
                "say when NOT to use it." + (f" Earlier LLD days already covered: {', '.join(earlier)}." if earlier else "")
                + "\n") if x["patterns"] else ""
    code_rule = ("- C++ on the boards (interfaces, classes, the key algorithms) must compile and be correct: extract "
                 "it into a test harness, compile with clang++ -std=c++17 -Wall -Wextra, also with "
                 "-fsanitize=address,undefined (and -fsanitize=thread for concurrent code), and test it against a "
                 "simple reference implementation. Delete temporary files afterwards.\n") if x["track"] == "LLD" else ""
    return DESIGN_BUILDER.format(root=ROOT, day=day, track=x["track"], topic=x["topic"], module=x["module"], files=FILES,
                                 templates=DESIGN_TEMPLATES[x["track"]], related=related, patterns=patterns,
                                 code_rule=code_rule)


def cmd_builder(a):
    print(builder_prompt(load(), a.track, a.day))


# ---------------------------------------------------------------- pdf
CSS = """
@page { size: A4; margin: 11mm 10mm 12mm; }
body { font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif; color: #1f2328; font-size: 8.6pt; }
h1 { font-size: 17pt; margin: 0 0 1mm; } .sub { color: #555; margin-bottom: 3mm; }
.box { border: 1px solid #dfe3ea; border-radius: 2mm; padding: 2.2mm 3mm; margin-bottom: 3mm; background: #f8f9fb; }
.box b { color: #0b57d0; } .box ol { margin: 1mm 0 0 4mm; padding: 0; } .box li { margin: 0.6mm 0; }
table { width: 100%; border-collapse: collapse; } th { text-align: left; font-size: 7.6pt; color: #555;
  border-bottom: 1px solid #bbb; padding: 1mm 1.2mm; } td { border-bottom: 0.5px solid #e1e4e8; padding: 1.1mm 1.2mm;
  vertical-align: top; } tr.wk td { background: #eef3fd; font-weight: 600; color: #0b3d91; padding-top: 1.6mm; }
.tag { display: inline-block; color: #fff; border-radius: 1mm; padding: 0 1.2mm; font-size: 7pt; font-weight: 600; }
.pat { color: #146c2e; font-size: 7.4pt; } .muted { color: #666; font-size: 7.4pt; } .ck { font-size: 10pt; color: #888; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 3mm; } .small { font-size: 7.8pt; }
"""


def cmd_pdf(a):
    plan = load()
    e = html.escape
    rows, last_week = [], None
    for d in plan["days"]:
        if d["week"] != last_week:
            last_week = d["week"]
            st = _style(d["day"])
            rows.append(f'<tr class="wk"><td colspan="5">{e(WEEKS[d["week"]])} &nbsp;·&nbsp; design style: '
                        f'{e(st[2])} ({e(st[3])})</td></tr>')
        x, y = d["dsa"], d["design"]
        date = datetime.date.fromisoformat(d["date"]).strftime("%a %d %b")
        pats = f'<div class="pat">Patterns: {e(", ".join(y["patterns"]))}</div>' if y["patterns"] else ""
        rows.append(
            f'<tr><td><b>{d["day"]}</b></td><td style="white-space:nowrap">{date}</td><td>{e(x["label"])}</td>'
            f'<td><span class="tag" style="background:{TRACK_COLORS.get(y["track"], "#555")}">{e(y["track"])}</span> '
            f'{e(y["topic"])} <span class="muted">· asked {y["count"]}x: {e(", ".join(y["companies"][:4]))}</span>{pats}</td>'
            f'<td class="ck">&#9744; &#9744;</td></tr>')
    lld = "".join(f"<li>Day {n}: {e(', '.join(p))}</li>" for n, p in sorted(LLD_PATTERNS.items()))
    end = plan["days"][-1]["date"]
    body = f"""
<h1>30-Day Interview Plan: Google L4 coding + system design</h1>
<div class="sub">{e(plan['start'])} to {e(end)} · every day: 1 coding mock interview + 1 system design session</div>
<div class="box"><b>How each day works</b><ol>
<li><b>Coding mock, about 60 min.</b> Say <b>"start google interview"</b>. A real Google L4 question from the day's
pattern (picked at random, never shown in advance), a strict interviewer, hidden C++ tests and a Google-style verdict.
Do it first, before practising.</li>
<li><b>System design session, 2 h.</b> Say <b>"start system design interview"</b>. The day's topic comes from real
interviews (LeetCode Discuss, last 6 months: FAANG, big tech, top startups): HLD, LLD with design patterns, GenAI and ML
system design. Weeks 1 to 3 build up how much you lead; from day 22 each session starts with a 60-minute design mock
interview. You get study notes after every session.</li>
<li><b>Practice, about 2 h (strongly recommended).</b> The rest of the same day in Google_30_Day_Interview_Sheet.pdf
(plan day N = sheet day N). The mock tests the pattern; the sheet builds the pattern recognition.</li></ol>
If you miss a day, the next command simply continues with the next unfinished day.</div>
<table><tr><th style="width:5mm">Day</th><th style="width:18mm">Date</th><th style="width:60mm">Coding mock: pattern<br><span class="muted">(a real Google question, hidden until the interview)</span></th>
<th>System design session</th><th style="width:9mm">Done</th></tr>{''.join(rows)}</table>
<div class="two" style="margin-top:3mm">
<div class="box small"><b>Design-pattern ladder (LLD days)</b><ul style="margin:1mm 0 0 4mm;padding:0">{lld}</ul></div>
<div class="box small"><b>Ready to apply when</b><ul style="margin:1mm 0 0 4mm;padding:0">
<li>Your last 5 coding mocks are Leaning Hire or better: base solution passes the hidden tests, follow-up attempted,
clear clarifying questions, complexity and a dry run.</li>
<li>On review days (7, 14, 21, 28) you solve mixed-pattern questions without hints.</li>
<li>In the design mocks (days 22 to 30) you lead a 45 to 60-minute HLD alone: requirements, estimates, APIs, data,
design, two deep dives, trade-offs.</li></ul></div></div>"""
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>30-Day Interview Plan</title>'
           f'<style>{CSS}</style></head><body>{body}</body></html>')
    sys.path.insert(0, str(LADDER))
    from render import print_pdf
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "daily_plan.html"
        src.write_text(doc)
        print_pdf(PDF, src)
    print(f"Wrote {PDF}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--start", default="2026-12-04")
    p.add_argument("--force", action="store_true")
    sub.add_parser("status")
    for name in ("next", "start"):
        sub.add_parser(name).add_argument("track", choices=TRACKS)
    p = sub.add_parser("done")
    p.add_argument("track", choices=TRACKS)
    p.add_argument("sid")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("queue")
    p.add_argument("n", nargs="?", type=int, default=3)
    p.add_argument("--json", action="store_true")
    sub.add_parser("pdf")
    p = sub.add_parser("builder")
    p.add_argument("track", choices=TRACKS)
    p.add_argument("day", type=int)
    a = ap.parse_args()
    {"init": cmd_init, "status": cmd_status, "next": cmd_next, "start": cmd_start, "done": cmd_done,
     "queue": cmd_queue, "pdf": cmd_pdf, "builder": cmd_builder}[a.cmd](a)


if __name__ == "__main__":
    main()

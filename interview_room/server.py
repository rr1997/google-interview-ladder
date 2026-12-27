"""Local server for the live mock-interview room.

Three interviewer engines (picked in the lobby):
- "agent" (free): the Copilot CLI plays the interviewer through agent.py; turns wait in agent_bridge.py. Speech in and
  out as for "claude" below.
- "claude" (used when a Claude API key is available): Chrome's speech recognition -> Claude (streamed here, with the
  room's tools) -> the Mac's built-in voices (`say`). See claude_brain.py.
- "gemini": the Gemini Live API, voice to voice. This server mints short-lived Live API tokens with the interviewer
  setup locked in.
Either way the API keys and the interviewer's private notes never reach the browser. The server also saves transcripts
and code, and grades finished interviews (hidden tests + Google-style feedback).

    python3 server.py   ->  http://127.0.0.1:8777
    (Claude: `ant auth login`, or an API key in ANTHROPIC_API_KEY / the Keychain item "anthropic-interview-room";
     Gemini: GEMINI_API_KEY. Each interview uses the first of the two that has credit; INTERVIEW_ENGINE=claude|gemini
     forces one.)
"""
import base64
import datetime as dt
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import agent_bridge
import claude_brain
import evaluator
import kokoro_tts
from problems import IDS, catalog, cases_for_prompt, get, statement_with_marker
from problems import kind as problem_kind

ROOT = Path(__file__).parent
STATIC = ROOT / "static"
SESSIONS = Path(os.environ.get("ROOM_SESSIONS") or ROOT / "sessions")  # tests use a separate folder
HOST, PORT = "127.0.0.1", int(os.environ.get("INTERVIEW_PORT", "8777"))
MODEL = os.environ.get("INTERVIEW_MODEL", "models/gemini-3.8-live")
TOKEN_URL = "https://generativelanguage.googleapis.com/v1beta/auth_tokens"
WS_URL = ("wss://generativelanguage.googleapis.com/ws/"
          "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContentConstrained")
ORIGINS = {f"http://{HOST}:{PORT}", f"http://localhost:{PORT}"}

PERSONAS = [
    {"name": "Maya", "title": "senior software engineer", "team": "Google Maps backend", "city": "Bengaluru", "voice": "Kore"},
    {"name": "Arjun", "title": "staff software engineer", "team": "Search infrastructure", "city": "Hyderabad", "voice": "Charon"},
    {"name": "Priya", "title": "senior software engineer", "team": "YouTube recommendations", "city": "Bengaluru", "voice": "Aoede"},
    {"name": "Daniel", "title": "senior software engineer", "team": "Google Cloud Storage", "city": "Mountain View", "voice": "Puck"},
]
MAC_VOICES = {  # best installed voice first; used by the Claude engine
    "Maya": ["Isha (Premium)", "Isha (Enhanced)", "Veena (Enhanced)", "Samantha"],
    "Arjun": ["Rishi (Enhanced)", "Rishi", "Daniel (Enhanced)", "Daniel"],
    "Priya": ["Sangeeta (Enhanced)", "Veena (Enhanced)", "Isha (Enhanced)", "Samantha"],
    "Daniel": ["Daniel (Enhanced)", "Daniel", "Ava (Premium)", "Samantha"],
}
LEVELS = {
    "L4": {"role": "Software Engineer III (L4)", "approach_by": 15, "code_by": 32, "grill_by": 37,
           "block": ("This is an L4 (Software Engineer III) interview. A Hire at L4 reaches an optimal or near-optimal "
                     "solution with at most one small nudge, codes it cleanly in about 20 minutes, tests it with relevant edge "
                     "cases and finds most bugs himself, gets the complexity right, and can discuss one follow-up. Use the "
                     "L4 follow-ups first; if he is fast and solid, push into the L5 follow-ups.")},
    "L5": {"role": "Senior Software Engineer (L5)", "approach_by": 12, "code_by": 28, "grill_by": 34,
           "block": ("This is an L5 (Senior Software Engineer) interview. Expect him to drive: clarify ambiguities and state "
                     "assumptions up front, reach the optimal approach quickly without hints, compare alternatives and "
                     "trade-offs, write production-quality code, and test rigorously. Move faster than at L4. Push the "
                     "harder follow-ups (scale, streaming, concurrency, updates) and ask 'What are the trade-offs?' and "
                     "'How would you test this in production?'")},
}
TOOLS = [{"functionDeclarations": [
    {"name": "show_problem", "description": "Paste the problem statement into the shared doc. Call once, when presenting the problem."},
    {"name": "read_shared_doc", "description": "Return the shared doc (problem, pasted test cases and the candidate's code) "
                                               "with line numbers. Call right before commenting on or asking about the code."},
    {"name": "paste_test_case", "description": "Paste one of your test inputs into the doc above the candidate's code.",
     "parameters": {"type": "OBJECT", "properties": {"case_id": {"type": "STRING", "description": "ID from your list, e.g. T4"}},
                    "required": ["case_id"]}},
    {"name": "take_note", "description": "Silently record a private interviewer note for the hiring committee.",
     "parameters": {"type": "OBJECT", "properties": {
         "category": {"type": "STRING", "enum": ["hint", "bug_self_found", "bug_interviewer_found", "edge_case_handled",
                                                  "edge_case_missed", "clarification", "complexity", "other"]},
         "note": {"type": "STRING", "description": "One short factual sentence."}}, "required": ["category", "note"]}},
    {"name": "get_clock", "description": "Return minutes elapsed and minutes remaining in the 45-minute interview."},
    {"name": "end_interview", "description": "End the call. Call only after you have said goodbye to the candidate."},
]}]
CLAUDE_TOOLS = [
    {"name": "show_problem", "description": "Paste the problem statement into the shared doc. Call once, when presenting the problem.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "paste_test_case", "description": "Paste one of your test inputs into the doc above the candidate's code.",
     "input_schema": {"type": "object", "properties": {"case_id": {"type": "string", "description": "ID from your list, e.g. C4"}},
                      "required": ["case_id"]}},
    {"name": "take_note", "description": "Silently record a private interviewer note for the hiring committee.",
     "input_schema": {"type": "object", "properties": {
         "category": {"type": "string", "enum": ["hint", "bug_self_found", "bug_interviewer_found", "edge_case_handled",
                                                  "edge_case_missed", "clarification", "complexity", "other"]},
         "note": {"type": "string", "description": "One short factual sentence."}}, "required": ["category", "note"]}},
    {"name": "end_interview", "description": "End the call. Call only after you have said goodbye to the candidate.",
     "input_schema": {"type": "object", "properties": {}}},
]
TRACK_NAMES = {"HLD": "system design (high-level design)", "LLD": "low-level design and machine coding",
               "MLSD": "machine learning system design", "GenAI": "GenAI and LLM system design"}
LEARN_PLANS = {
    "HLD": """1. Minutes 0-5: welcome him, explain how the session works (we build the design together; he types the decisions into the doc), call show_problem, and tell him which companies asked this recently and what that round focused on.
2. Minutes 5-20: requirements. Ask him for functional and non-functional requirements and what is out of scope; teach how interviewers expect scope to be agreed, and the non-functional ones people forget (latency, availability, consistency, durability, scale).
3. Minutes 20-30: back-of-the-envelope estimates. Teach the method (daily users to requests per second, peak factor, storage per item times items, bandwidth), let him do the arithmetic, compare with your board.
4. Minutes 30-45: APIs and the data model. Ask for the main endpoints and the core entities; discuss SQL versus NoSQL for this case and the access patterns that decide it.
5. Minutes 45-70: high-level design. Have him walk one request end to end; add load balancer, services, cache, database, queues only when a need appears; then paste the diagram board and compare.
6. Minutes 70-100: deep dives, two or three, taken from the real follow-ups in your notes (scaling the hot path, consistency and races, failure handling, hot keys, data growth). Use concrete failure scenarios.
7. Minutes 100-112: trade-offs, failure modes, monitoring and alerting; explain what separates an L4 answer from an L5 answer here.
8. Minutes 112-120: recap. Ask him to present the whole design end to end in about three minutes as he would in the interview; give three specific tips; tell him what to review; say goodbye and end.""",
    "LLD": """1. Minutes 0-5: welcome, how the session works, show_problem, where this was asked (machine coding or LLD round) and what those rounds judge (working code, clean classes, extensibility).
2. Minutes 5-15: requirements and use cases; agree the scope he will code. Teach how to pick nouns (entities) and verbs (behaviours).
3. Minutes 15-35: classes, attributes, relationships and interfaces; teach composition versus inheritance and when to use an interface; compare with the class board.
4. Minutes 35-50: design patterns that fit this problem (for example strategy, factory, observer, state, singleton, command); teach each one through the need it solves here, not as a list.
5. Minutes 50-95: write the core code together in C++ in the doc: he types, you guide, review and question. Focus on the main flows working end to end; keep it compiling in his head.
6. Minutes 95-110: extensibility (a new requirement from the real follow-ups), concurrency and thread safety (locks, races), edge cases, how he would test it.
7. Minutes 110-120: recap: he explains his design in two minutes; three tips; what to review; goodbye and end.""",
    "MLSD": """1. Minutes 0-5: welcome, how the session works, show_problem, where this was asked.
2. Minutes 5-20: clarify the business goal and turn it into an ML task; agree metrics (offline: precision, recall, AUC, NDCG; online: engagement, revenue, guardrails).
3. Minutes 20-40: data: sources, labels (explicit, implicit, delayed), features (user, item, context, cross), leakage, class imbalance.
4. Minutes 40-60: models: a simple baseline first, then better models; for ranking or recommendation teach the two stages (candidate generation, then ranking).
5. Minutes 60-85: training and serving architecture: offline training pipeline, feature store, online inference, latency budget, caching, batch versus real time.
6. Minutes 85-105: evaluation (offline, A/B tests, interleaving) and monitoring (drift, feedback loops, retraining), plus the real follow-ups from your notes.
7. Minutes 105-120: recap: he presents the whole design in three minutes; three tips; what to review; goodbye and end.""",
    "GenAI": """1. Minutes 0-5: welcome, how the session works, show_problem, where this was asked.
2. Minutes 5-20: the core concepts this design needs, taught with examples only where he is unsure (tokens and context windows, embeddings, vector search, prompting, fine-tuning versus retrieval, agents and tools).
3. Minutes 20-35: requirements and success criteria (quality, latency, cost, safety, freshness of knowledge).
4. Minutes 35-65: architecture: walk the data flow end to end (for retrieval: ingestion, chunking, embedding, indexing, retrieval, reranking, prompt assembly, generation, citations; for agents: planning, tools, memory, guardrails).
5. Minutes 65-85: evaluation and safety: offline sets, LLM as a judge and its limits, hallucination checks, human review, prompt injection.
6. Minutes 85-105: serving: latency, cost, caching, batching, model choice and size, quantization, rate limits, fallbacks; plus the real follow-ups from your notes.
7. Minutes 105-120: recap: he presents the whole design in three minutes; three tips; what to review; goodbye and end.""",
}
NOTES_BRIEF = """NOTES BRIEF: the learning session has ended. Write Rahil's study notes for it in Markdown. This is not an
interview: no verdict, no score, no hiring language. Base everything on the transcript and the doc below and on your
reference notes; where the session contained a mistake or a shortcut, give the correct version in the notes and mark it
"Correction:". Use these sections:
# {title}: study notes ({date})
## The question (where it was asked and what the round focused on)
## The design we built, step by step (requirements, estimates, APIs, data model, architecture with an ASCII diagram, the deep dives) - or for low-level design: classes, patterns and the core code
## Key concepts (each: what it is in one line, and when to use it)
## What you did well
## What to review (specific gaps, each with what to read or practise)
## How to present it in a 45-minute interview (a short step-by-step script with rough timings)
## Flashcards (10 to 15 questions with short answers)
## Next session
Write the Markdown with your file creation tool to {path}, then run: python3 agent.py notes-submit {path}
"""
_lock = threading.Lock()
_evaluating = set()
_agent_sessions = []
_agent_claimed = set()  # sessions a helper has joined; a second helper waits for a new one


def engines():
    """Engines the lobby can offer (credentials only, no network). The free Copilot engine is always there."""
    out = ["agent"]
    if claude_brain.available():
        out.append("claude")
    if os.environ.get("GEMINI_API_KEY"):
        out.append("gemini")
    return out


def engine():
    """The engine the lobby shows (credentials only, no network)."""
    forced = os.environ.get("INTERVIEW_ENGINE")
    if forced in ("claude", "gemini"):
        return forced
    if claude_brain.available():
        return "claude"
    return "gemini" if os.environ.get("GEMINI_API_KEY") else "none"


def _gemini_preflight():
    body = {"contents": [{"role": "user", "parts": [{"text": "Hi"}]}], "generationConfig": {"maxOutputTokens": 1}}
    req = urllib.request.Request(f"{evaluator.API}/models/gemini-flash-latest:generateContent", data=json.dumps(body).encode(),
                                 method="POST", headers={"Content-Type": "application/json",
                                                         "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError("your prepaid credit is used up; top up in Google AI Studio under Billing" if e.code == 402
                           else f"HTTP {e.code}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"cannot reach the Gemini API ({e.reason})") from None


def choose_engine(forced=None):
    """Check, before the interview starts, that a paid engine can actually be used (credentials and credit)."""
    forced = forced or os.environ.get("INTERVIEW_ENGINE")
    problems = []
    for eng in [forced] if forced in ("claude", "gemini") else ["claude", "gemini"]:
        if eng == "claude" and claude_brain.available():
            try:
                claude_brain.preflight()
                return eng
            except claude_brain.ClaudeError as e:
                problems.append(f"Claude: {e}")
        elif eng == "gemini" and os.environ.get("GEMINI_API_KEY"):
            try:
                _gemini_preflight()
                return eng
            except RuntimeError as e:
                problems.append(f"Gemini: {e}")
    raise ValueError(". ".join(problems) or "no AI account set up: run `ant auth login` in Terminal (Claude) "
                     "or set GEMINI_API_KEY")


# ---------------------------------------------------------------- sessions
def _meta_path(sid):
    return SESSIONS / f"{sid}_meta.json"


def load_meta(sid):
    sid = re.sub(r"[^0-9A-Za-z_-]", "", str(sid or ""))[:64]
    p = _meta_path(sid)
    if not sid or not p.exists():
        raise KeyError("unknown session")
    return json.loads(p.read_text())


def _times_done():
    done = {pid: 0 for pid in IDS}
    for p in SESSIONS.glob("*_meta.json"):
        try:
            meta = json.loads(p.read_text())
            rec = SESSIONS / f"{meta['session_id']}.json"
            if rec.exists() and json.loads(rec.read_text()).get("elapsed_min", 0) >= 5:
                done[meta["problem"]] = done.get(meta["problem"], 0) + 1
        except (OSError, ValueError, KeyError):
            continue
    return done


def new_session(level, problem, engine_choice=None):
    if level not in LEVELS:
        raise ValueError("level must be L4 or L5")
    eng = "agent" if engine_choice == "agent" else choose_engine(engine_choice if engine_choice in ("claude", "gemini") else None)
    if problem in IDS:
        pid = problem
    else:
        pool = [m["id"] for m in catalog() if level in m["levels"] and m["kind"] == "coding"]
        done = _times_done()
        least = min(done.get(p, 0) for p in pool)
        pid = random.choice([p for p in pool if done.get(p, 0) == least])
    now = dt.datetime.now()
    sid = now.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
    mod = get(pid)
    meta = {"session_id": sid, "level": level, "problem": pid, "persona": pick_persona(),
            "engine": eng, "created": now.isoformat(timespec="seconds"), "kind": problem_kind(mod),
            "duration": getattr(mod, "DURATION_MIN", 45)}
    if meta["kind"] == "learn":
        if eng == "gemini":
            raise ValueError("learning sessions run on the Copilot or Claude interviewer, not Gemini Live")
        meta["track"] = mod.TRACK
    SESSIONS.mkdir(exist_ok=True)
    _meta_path(sid).write_text(json.dumps(meta, indent=1))
    if eng == "agent":
        _agent_sessions.append(sid)
    return meta


def build_prompt(meta):
    mod, lv, ps = get(meta["problem"]), LEVELS[meta["level"]], meta["persona"]
    fill = {"NAME": ps["name"], "JOB_TITLE": ps["title"], "TEAM": ps["team"], "CITY": ps["city"], "ROLE": lv["role"],
            "LEVEL": meta["level"], "LEVEL_BLOCK": lv["block"], "APPROACH_BY": str(lv["approach_by"]),
            "CODE_BY": str(lv["code_by"]), "GRILL_BY": str(lv["grill_by"]), "PROBLEM_TITLE": mod.TITLE,
            "SPEC": mod.SPEC, "STATEMENT": mod.STATEMENT, "CASES": cases_for_prompt(mod)}
    text = (ROOT / "prompt_template.md").read_text()
    for k, v in fill.items():
        text = text.replace("{{" + k + "}}", v)
    return text


DEBRIEF_PROMPT = """You are {name}, a {title} at Google on the {team} team. A few minutes ago you finished a mock {role}
coding interview with Rahil, and the written feedback is below. Now you are on a short debrief call with him. Step out of
the interviewer role and talk candidly, like a friendly senior engineer and mentor.
- Start by stating the hiring recommendation exactly as written: "{overall}" for {level}. Then the level signal.
- Then give the two or three most important reasons, with specifics from the interview, and the most important things to
  improve. Keep this part to about 90 seconds.
- Then invite his questions and answer them honestly, using the feedback, the transcript and the code below.
  Never change the verdict. Keep each turn short and conversational.
- Text that starts with [SYSTEM] comes from the platform, not from Rahil; follow it silently.

WRITTEN FEEDBACK (JSON)
{feedback}

PROBLEM
{statement}

INTERVIEW TRANSCRIPT
{transcript}

FINAL CODE IN THE DOC
{code}
"""


def build_debrief_prompt(meta):
    sid = meta["session_id"]
    fb = json.loads((SESSIONS / f"{sid}_feedback.json").read_text())
    rec = json.loads((SESSIONS / f"{sid}.json").read_text())
    mod, ps = get(meta["problem"]), meta["persona"]
    keep = {k: fb.get(k) for k in ("overall", "level_signal", "summary", "attributes", "strengths", "concerns", "hints",
                                   "bugs", "edge_cases", "complexity", "follow_ups", "next_rating", "practice")}
    keep["hidden_tests"] = evaluator.test_line(fb.get("tests", {}))
    transcript = evaluator._transcript(rec)
    code = evaluator.extract_code(rec.get("doc", ""), mod)
    return DEBRIEF_PROMPT.format(name=ps["name"], title=ps["title"], team=ps["team"], role=LEVELS[meta["level"]]["role"],
                                 overall=fb.get("overall"), level=meta["level"], feedback=json.dumps(keep, indent=1),
                                 statement=mod.STATEMENT, transcript=transcript[-24000:], code=code[-8000:] or "(no code)")


CLAUDE_SEES = """WHAT YOU SEE AND YOUR TOOLS
- Messages that start with [CANDIDATE] are Rahil's words. They reach you through speech recognition, so expect small
  transcription errors (for example "and" for n, "oh of n" for O of n, "list be" for listB). Interpret them sensibly;
  if something important is unclear, ask him to repeat it.
- The newest message ends with [ROOM]: the minute of the interview and the shared doc exactly as it is on your screen
  right now, with line numbers. That is your only view of his code: read it carefully before you comment on, trace or
  ask about it, never guess what he wrote, and refer to line numbers when you probe.
- show_problem: pastes the problem statement into the shared doc. Call it once, when you present the problem.
- paste_test_case(case_id): pastes one of your test inputs (listed at the end) into the doc, above his code. Only the
  input is shown; you know the expected output. Use it while grilling.
- take_note(category, note): your private notes for the hiring committee. Record every hint you give ("hint"), every
  bug and who found it ("bug_self_found" or "bug_interviewer_found"), edge cases handled or missed
  ("edge_case_handled", "edge_case_missed"), clarifying questions ("clarification"), complexity claims
  ("complexity"), and anything else notable ("other"). Take notes often; they are silent.
- end_interview: ends the call. Call it only after you have said goodbye.

"""

CLAUDE_VOICE = """HOW YOU SPEAK
- Everything you write is read aloud by a text-to-speech voice. Write only the words you would say out loud: no
  markdown, lists, code, symbols, emojis, stage directions or parentheses.
- Say math and code in words: "O of n", "n squared", "ten to the five", "k plus one", "list B", "line twelve".
- One to three short sentences per turn, then stop and let him talk.
- If he is clearly in the middle of a thought (he trails off, says "let me think" or "one second", or is narrating
  while he types) and nothing needs an answer, reply with exactly [WAIT] and nothing else, and you stay silent.
- You may say one short sentence in the same turn as a tool call, for example "I've pasted the problem into the doc."

"""


def build_learn_prompt(meta):
    mod, ps = get(meta["problem"]), meta["persona"]
    sources = "; ".join(f"{s.get('company')} {s.get('level', '')} {s.get('round', '')} ({s.get('date', '')}, "
                        f"leetcode.com/discuss/post/{s.get('post')})" for s in getattr(mod, "SOURCES", [])) or "see notes"
    fill = {"NAME": ps["name"], "JOB_TITLE": ps["title"], "TEAM": ps["team"], "CITY": ps["city"], "LEVEL": meta["level"],
            "DURATION": str(meta.get("duration", 120)), "TRACK_NAME": TRACK_NAMES.get(mod.TRACK, mod.TRACK),
            "PLAN": getattr(mod, "PLAN", None) or LEARN_PLANS.get(mod.TRACK, LEARN_PLANS["HLD"]),
            "PROBLEM_TITLE": mod.TITLE, "SOURCES": sources, "STATEMENT": statement_with_marker(mod).strip(),
            "SPEC": mod.SPEC, "CASES": cases_for_prompt(mod)}
    text = (ROOT / "learn_template.md").read_text()
    for k, v in fill.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def build_claude_prompt(meta):
    if meta.get("kind") == "learn":
        return build_learn_prompt(meta)
    text = build_prompt(meta)
    start, end = text.index("TOOLS\n"), text.index("INTERVIEW PLAN")
    text = text[:start] + CLAUDE_SEES + CLAUDE_VOICE + text[end:]
    for old, new in (("Call read_shared_doc now and then to follow along.", "Glance at the doc in each message to follow along."),
                     ("call read_shared_doc first and look for the bugs listed in your notes",
                      "check the doc for the bugs listed in your notes")):
        if old not in text:
            raise RuntimeError(f"prompt_template.md changed; update build_claude_prompt ({old[:40]})")
        text = text.replace(old, new)
    return text


def build_claude_debrief_prompt(meta):
    return (build_debrief_prompt(meta) + "\nMessages that start with [CANDIDATE] are Rahil's words, through speech "
            "recognition, so expect small transcription errors.\n\n" + CLAUDE_VOICE.replace(
                "- You may say one short sentence in the same turn as a tool call, for example \"I've pasted the problem "
                "into the doc.\"\n", ""))


def claude_turn(meta, body, emit):
    """One conversational turn with the Claude engine; streams events to the browser through emit()."""
    mode = "debrief" if body.get("mode") == "debrief" else "interview"
    sid, mod = meta["session_id"], get(meta["problem"])
    text = str(body.get("text") or "").strip()[:6000]
    kind = "SYSTEM" if body.get("kind") == "system" else "CANDIDATE"
    if kind == "SYSTEM":
        text = text.replace("call read_shared_doc, then ", "look at the doc, then ")
    if mode == "debrief":
        system, tools, extra = build_claude_debrief_prompt(meta), None, []
    else:
        system, tools = build_claude_prompt(meta), CLAUDE_TOOLS
        e = max(0, int(body.get("elapsed_sec") or 0))
        doc = str(body.get("doc") or "")[:30000]
        numbered = "\n".join(f"{i + 1:>3}| {line}" for i, line in enumerate(doc.split("\n")))
        extra = [{"type": "text", "text": f"[ROOM] Minute {e // 60}:{e % 60:02d} of {meta.get('duration', 45)}. The shared doc on your screen "
                                          f"right now:\n{numbered}"}]

    def act(name, args, out):
        if name == "show_problem":
            out({"t": "action", "name": name, "args": {}})
            return "The problem statement is now at the top of the shared doc; he writes code below the marker line."
        if name == "paste_test_case":
            cid = str(args.get("case_id", "")).strip()
            case = next((c for c in mod.CASES if c["id"].lower() == cid.lower()), None)
            if case is None:
                return f"There is no test case {cid!r}. Valid ids: " + ", ".join(c["id"] for c in mod.CASES)
            out({"t": "action", "name": name, "args": {"case_id": case["id"]}})
            return f"Test case {case['id']} is now in the doc, above his code."
        if name == "take_note":
            out({"t": "action", "name": name, "args": {"category": str(args.get("category", "other")),
                                                       "note": str(args.get("note", ""))[:500]}})
            return "noted"
        if name == "end_interview":
            out({"t": "action", "name": name, "args": {}})
            return "The call ends after your goodbye finishes playing."
        return f"unknown tool {name}"

    conv = claude_brain.conversation(SESSIONS / f"{sid}_claude_{mode}.json")
    heard = body.get("heard")
    claude_brain.run_turn(
        conv, model=claude_brain.pick_model(claude_brain.INTERVIEWER_MODELS, "INTERVIEW_CLAUDE_MODEL"),
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}], tools=tools,
        user_blocks=[{"type": "text", "text": f"[{kind}] {text}"}], extra_blocks=extra,
        heard=heard if isinstance(heard, str) else None, emit=emit, act=act)


def agent_turn(meta, body, emit):
    """One turn with the free Copilot engine: wait for the agent's reply (agent.py) and stream it to the page."""
    mode = "debrief" if body.get("mode") == "debrief" else "interview"
    text = str(body.get("text") or "").strip()[:6000]
    kind = "system" if body.get("kind") == "system" else "candidate"
    if kind == "system":
        text = text.replace("call read_shared_doc, then ", "look at the doc, then ")
    heard = body.get("heard")
    agent_bridge.page_turn(agent_bridge.channel(meta["session_id"], mode), kind, text, int(body.get("elapsed_sec") or 0),
                           str(body.get("doc") or "")[:30000] if mode == "interview" else None,
                           heard if isinstance(heard, str) else None, emit)


D2 = shutil.which("d2") or "/opt/homebrew/bin/d2"


def render_d2(source):
    """D2 diagram source -> SVG for the live board (d2 from Homebrew renders in a few milliseconds)."""
    p = subprocess.run([D2, "--pad=16", "-", "-"], input=source, capture_output=True, text=True, timeout=20)
    if p.returncode != 0 or "<svg" not in p.stdout:
        err = re.sub(r"\berr:\s*|failed to compile -:\s*", "", (p.stderr or "").strip())
        raise ValueError(f"the board's D2 did not compile ({err[:500] or 'no output'}); fix the file and send it again")
    return p.stdout[p.stdout.find("<svg"):]


def board_action(meta, args):
    """A live-board update from the helper: D2 (rendered to SVG here) or plain text. Every board is saved."""
    source, title = str(args.get("source") or ""), str(args.get("title") or "")[:120]
    if not source.strip():
        raise ValueError("the board file is empty")
    sid = meta["session_id"]
    n = len(list(SESSIONS.glob(f"{sid}_board_*.src"))) + 1
    base = SESSIONS / f"{sid}_board_{n:02d}"
    if args.get("kind") == "d2":
        svg = render_d2(source)
        base.with_suffix(".svg").write_text(svg)
        board = {"kind": "svg", "svg": svg, "title": title, "n": n}
    else:
        board = {"kind": "text", "text": source[:8000], "title": title, "n": n}
    base.with_suffix(".src").write_text(source)
    return {"name": "board", "args": board}


def agent_actions(meta, actions):
    mod, out = get(meta["problem"]), []
    for a in actions or []:
        name, args = a.get("name"), a.get("args") or {}
        if name == "board":
            out.append(board_action(meta, args))
        elif name == "paste_test_case":
            cid = str(args.get("case_id", "")).strip()
            case = next((c for c in mod.CASES if c["id"].lower() == cid.lower()), None)
            if case is None:
                raise ValueError(f"no test case {cid!r}; valid ids: " + ", ".join(c["id"] for c in mod.CASES))
            out.append({"name": name, "args": {"case_id": case["id"]}})
        elif name == "take_note":
            out.append({"name": name, "args": {"category": str(args.get("category", "other")), "note": str(args.get("note", ""))[:500]}})
        elif name in ("show_problem", "end_interview"):
            out.append({"name": name, "args": {}})
        else:
            raise ValueError(f"unknown action {name!r}")
    return out


def agent_join(timeout, resume=False):
    """The newest live session no helper has joined yet (resume=True: also one a crashed helper had joined)."""
    deadline = time.time() + min(max(timeout, 1), 1800)
    while True:
        for sid in reversed(_agent_sessions):
            if not agent_bridge.channel(sid, "interview").ended and (resume or sid not in _agent_claimed):
                _agent_claimed.add(sid)
                return sid
        if time.time() >= deadline:
            return None
        time.sleep(0.5)


def agent_prompt(meta):
    ps = meta["persona"]
    role = "THE MENTOR IN A LEARNING SESSION" if meta.get("kind") == "learn" else "THE INTERVIEWER"
    head = (f"YOU ARE {role} NOW. Session {meta['session_id']}: you are {ps['name']}, {ps['title']} on {ps['team']} "
            f"in {ps['city']}. Messages from the platform are shown as ROOM lines; Rahil's words are shown as RAHIL lines.\n\n")
    return head + build_claude_prompt(meta)


def _wait_file(path, timeout):
    deadline = time.time() + timeout
    while not path.exists():
        if time.time() >= deadline:
            return None
        time.sleep(0.5)
    return path.read_text()


KOKORO_VOICES = {"Maya": "af_heart", "Priya": "af_heart"}  # persona -> Kokoro voice (Rahil's pick); see kokoro_tts.py


def claude_speech(meta, text):
    name = meta["persona"]["name"]
    if name in KOKORO_VOICES and kokoro_tts.available():
        try:
            return kokoro_tts.tts(str(text)[:1500], KOKORO_VOICES[name])
        except Exception as e:  # noqa: BLE001 - fall back to the Mac voice
            print(f"Kokoro voice failed, using the Mac voice: {e}", flush=True)
    voice = claude_brain.choose_voice(MAC_VOICES.get(name, ["Samantha"]))
    return claude_brain.tts(str(text)[:1500], voice)


def pick_persona():
    """With the Kokoro voice, only personas whose name fits that voice."""
    pool = [p for p in PERSONAS if p["name"] in KOKORO_VOICES] if kokoro_tts.available() else []
    return random.choice(pool or PERSONAS)


RECAP_INTERVIEW = """

CALL SO FAR (READ THIS FIRST)
The call dropped {e} minutes into this interview and has just been reconnected. This is the SAME interview, continuing
now: do not introduce yourself again, do not restart, and do not paste the problem again. When you speak next, briefly
acknowledge the drop the way a person would on a video call, then pick up exactly where the conversation stopped (for
example, repeat your last question, or ask him to repeat what he was saying when it cut out). Follow the interview plan
for minute {e} of 45.

Your actions and notes so far:
{notes}

Transcript so far (oldest first; [room] lines are platform events):
{transcript}

His code right now (call read_shared_doc for the exact doc with line numbers):
{code}
"""

RECAP_DEBRIEF = """

DEBRIEF SO FAR
The debrief call dropped and has just been reconnected. Do not restart the debrief: briefly acknowledge the drop and
continue from where it stopped.
{transcript}
"""


def build_recap(meta, mode):
    path = SESSIONS / f"{meta['session_id']}.json"
    rec = json.loads(path.read_text()) if path.exists() else {}
    if mode == "debrief":
        return RECAP_DEBRIEF.format(transcript=evaluator._transcript({"transcript": rec.get("debrief_transcript", [])})[-12000:])
    code = evaluator.extract_code(rec.get("doc", ""), get(meta["problem"]))
    return RECAP_INTERVIEW.format(e=int(rec.get("elapsed_min") or 0), notes=evaluator._notes(rec),
                                  transcript=evaluator._transcript(rec)[-40000:], code=code[-6000:] or "(no code yet)")


VOCAB = ["BFS", "DFS", "Dijkstra", "union find", "hash map", "hash set", "heap", "priority queue", "deque", "trie",
         "binary search", "two pointers", "sliding window", "sweep line", "memoization", "dynamic programming", "recursion",
         "stack overflow", "big O", "O of n", "O of n log n", "time complexity", "space complexity", "edge case", "corner case",
         "C++", "Python", "Java", "vector", "unordered_map", "unordered_set", "std::map", "pair", "struct", "nullptr"]


def setup_message(meta, handle=None, mode="interview", recap=False):
    return {
        "model": MODEL,
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": meta["persona"]["voice"]}}}},
        "systemInstruction": {"parts": [{"text": (build_debrief_prompt(meta) if mode == "debrief" else build_prompt(meta))
                                           + (build_recap(meta, mode) if recap else "")}]},
        **({} if mode == "debrief" else {"tools": TOOLS}),
        "realtimeInputConfig": {"automaticActivityDetection": {"endOfSpeechSensitivity": "END_SENSITIVITY_LOW",
                                                               "silenceDurationMs": 1200}},
        # Without a hint, Indian-accented English is sometimes transcribed in Devanagari or other scripts.
        "inputAudioTranscription": {"languageCodes": ["en-IN", "en-US"], "customVocabulary": VOCAB},
        "outputAudioTranscription": {},
        "contextWindowCompression": {"slidingWindow": {}},
        "sessionResumption": {"handle": handle} if handle else {},
    }


def mint_token(meta, handle=None, mode="interview", recap=False):
    now = dt.datetime.now(dt.timezone.utc)
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {"uses": 1, "expireTime": iso(now + dt.timedelta(minutes=75)),
            "newSessionExpireTime": iso(now + dt.timedelta(minutes=2)),
            "bidiGenerateContentSetup": setup_message(meta, handle, mode, recap)}
    req = urllib.request.Request(TOKEN_URL, data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            tok = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"token request failed: {e.code} {e.read().decode()[:400]}") from None
    return {"token": tok["name"], "url": WS_URL, "model": MODEL}


def public_meta(meta):
    lv = LEVELS[meta["level"]]
    ps = meta["persona"]
    return {"session_id": meta["session_id"], "level": meta["level"], "role": lv["role"],
            "engine": meta.get("engine", "gemini"), "persona": {"name": ps["name"], "team": ps["team"]},
            "kind": meta.get("kind", "coding"), "duration": meta.get("duration", 45), "track": meta.get("track"),
            "title": get(meta["problem"]).TITLE,
            "timing": {"approach_by": lv["approach_by"], "code_by": lv["code_by"], "grill_by": lv["grill_by"]}}


def grade(meta):
    sid = meta["session_id"]
    rec_path = SESSIONS / f"{sid}.json"
    if not rec_path.exists():
        raise KeyError("no saved interview for this session")
    record = json.loads(rec_path.read_text())
    if meta.get("kind") == "learn":
        fb = notes_by_agent(meta, record)
        (SESSIONS / f"{sid}_feedback.json").write_text(json.dumps(fb, indent=1))
        return fb
    if meta.get("engine") == "agent":
        fb = grade_by_agent(meta, record)
    else:
        fb = evaluator.evaluate(meta, record)
    fb["debrief"] = evaluator.debrief_message(fb)
    (SESSIONS / f"{sid}_feedback.json").write_text(json.dumps(fb, indent=1))
    (SESSIONS / f"{sid}_feedback.md").write_text(evaluator.to_markdown(fb))
    return fb


def notes_by_agent(meta, record):
    """Learning sessions: hand the notes brief to the mentor (agent.py grade) and wait for the Markdown notes."""
    sid, mod = meta["session_id"], get(meta["problem"])
    notes_path = SESSIONS / f"{sid}_agent_notes.md"
    notes_path.unlink(missing_ok=True)
    draft = SESSIONS / f"{sid}_notes_draft.md"
    brief = NOTES_BRIEF.format(title=mod.TITLE, date=meta.get("created", "")[:10], path=draft)
    numbered = "\n".join(f"{i + 1:>3}| {line}" for i, line in enumerate(str(record.get("doc", "")).split("\n")))
    (SESSIONS / f"{sid}_grade_prompt.txt").write_text(
        brief + "\n\nYOUR REFERENCE NOTES FOR THIS QUESTION\n" + mod.SPEC + "\n\nTHE SHARED DOC AT THE END\n" + numbered
        + "\n\nSESSION TRANSCRIPT\n" + evaluator._transcript(record)[-60000:] + "\n\nYOUR NOTES DURING THE SESSION\n"
        + evaluator._notes(record))
    agent_bridge.end(sid, "interview")
    text = _wait_file(notes_path, 1800)
    if text is None:
        raise RuntimeError("the mentor (Copilot) did not submit the notes; ask Copilot to run agent.py grade")
    (SESSIONS / f"{sid}_notes.md").write_text(text)
    return {"kind": "learn", "notes": text, "session_id": sid, "title": mod.TITLE, "track": mod.TRACK,
            "mentor": meta["persona"]["name"]}


def grade_by_agent(meta, record):
    """Run the hidden tests, hand the grading brief to the agent (agent.py grade) and wait for its feedback JSON."""
    sid = meta["session_id"]
    info = evaluator.run_tests_for(meta, record.get("doc", ""))
    fb_path = SESSIONS / f"{sid}_agent_feedback.json"
    fb_path.unlink(missing_ok=True)
    (SESSIONS / f"{sid}_grade_prompt.txt").write_text(evaluator.build_prompt(meta, record, info))
    agent_bridge.end(sid, "interview")
    text = _wait_file(fb_path, 1800)
    if text is None:
        raise RuntimeError("the interviewer (Copilot) did not submit feedback; ask Copilot to run agent.py grade")
    fb = evaluator._clean(json.loads(text))
    fb.update(tests={k: v for k, v in info.items() if k != "code"}, language=info["language"],
              model="copilot (your terminal session)", level=meta["level"], problem=get(meta["problem"]).TITLE,
              interviewer=meta["persona"]["name"], session_id=sid)
    return fb


# ---------------------------------------------------------------- HTTP
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def log_message(self, fmt, *args):
        if "/api/" in (self.path or ""):
            super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send(self, code, data, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        try:
            if url.path == "/api/problems":
                self._json(200, {"problems": catalog(), "levels": list(LEVELS), "engine": engine(), "engines": engines()})
            elif url.path == "/api/agent/join":
                sid = agent_join(int(q.get("timeout", 600)), resume=q.get("resume") == "1")
                self._json(200, {"session": sid, "meta": public_meta(load_meta(sid)) | {"problem": load_meta(sid)["problem"]}}
                           if sid else {"session": None})
            elif url.path == "/api/agent/prompt":
                self._json(200, {"prompt": agent_prompt(load_meta(q.get("session")))})
            elif url.path == "/api/agent/next":
                meta = load_meta(q.get("session"))
                mode = "debrief" if q.get("mode") == "debrief" else "interview"
                self._json(200, agent_bridge.agent_next(agent_bridge.channel(meta["session_id"], mode),
                                                        min(max(int(q.get("timeout", 500)), 1), 1800),
                                                        int(q.get("after", 0) or 0)))
            elif url.path == "/api/agent/grade_prompt":
                sid = load_meta(q.get("session"))["session_id"]
                text = _wait_file(SESSIONS / f"{sid}_grade_prompt.txt", min(max(int(q.get("timeout", 500)), 1), 1800))
                self._json(200, {"prompt": text})
            elif url.path == "/api/problem":
                mod = get(load_meta(q.get("session"))["problem"])
                self._send(200, statement_with_marker(mod).encode(), "text/plain; charset=utf-8")
            elif url.path == "/api/doc":
                # The final doc of an earlier session, to continue it (e.g. from the follow-up): /?prefill=<session id>
                sid = load_meta(q.get("session"))["session_id"]
                p = SESSIONS / f"{sid}_doc.txt"
                self._json(200, {"doc": p.read_text() if p.exists() else ""})
            elif url.path == "/api/case":
                mod = get(load_meta(q.get("session"))["problem"])
                case = next((c for c in mod.CASES if c["id"].lower() == str(q.get("id", "")).strip().lower()), None)
                if case is None:
                    self._json(404, {"error": f"no test case {q.get('id')!r}; valid ids: " + ", ".join(c["id"] for c in mod.CASES)})
                else:
                    self._json(200, {"id": case["id"], "doc": case["doc"]})
            elif url.path == "/api/feedback":
                p = SESSIONS / f"{load_meta(q.get('session'))['session_id']}_feedback.json"
                self._json(200, json.loads(p.read_text())) if p.exists() else self._json(404, {"error": "not graded yet"})
            else:
                super().do_GET()
        except KeyError as e:
            self._json(404, {"error": str(e)})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and origin not in ORIGINS:
            self._json(403, {"error": "cross-origin request refused"})
            return
        try:
            body = self._body()
            if self.path == "/api/session":
                self._json(200, public_meta(new_session(body.get("level", "L4"), body.get("problem", "surprise"),
                                                        body.get("engine"))))
            elif self.path == "/api/token":
                handle = body.get("handle")
                mode = "debrief" if body.get("mode") == "debrief" else "interview"
                recap = bool(body.get("recap"))
                handle = handle if isinstance(handle, str) and handle and not recap else None
                self._json(200, mint_token(load_meta(body.get("session_id")), handle, mode, recap))
            elif self.path == "/api/turn":
                meta = load_meta(body.get("session_id"))
                if meta.get("engine") not in ("claude", "agent"):
                    self._json(400, {"error": "this session uses the Gemini engine"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()

                def emit(ev):
                    try:
                        self.wfile.write((json.dumps(ev) + "\n").encode())
                        return True
                    except OSError:
                        return False
                try:
                    (agent_turn if meta["engine"] == "agent" else claude_turn)(meta, body, emit)
                except Exception as e:  # noqa: BLE001 - the 200 header is already sent, so report in the stream
                    emit({"t": "error", "d": f"{type(e).__name__}: {e}"})
                    emit({"t": "done"})
            elif self.path == "/api/agent/reply":
                meta = load_meta(body.get("session_id"))
                mode = "debrief" if body.get("mode") == "debrief" else "interview"
                acts = agent_actions(meta, body.get("actions")) if mode == "interview" else []
                self._json(200, agent_bridge.agent_reply(agent_bridge.channel(meta["session_id"], mode),
                                                         int(body.get("upto") or 0), str(body.get("text") or "")[:3000], acts))
            elif self.path == "/api/agent/feedback":
                sid = load_meta(body.get("session_id"))["session_id"]
                fb = body.get("feedback")
                if not isinstance(fb, dict) or fb.get("overall") not in evaluator.RATINGS or not isinstance(fb.get("attributes"), dict):
                    raise ValueError("feedback must be the JSON object from the grading brief, with 'overall' one of "
                                     + ", ".join(evaluator.RATINGS) + " and an 'attributes' object")
                (SESSIONS / f"{sid}_agent_feedback.json").write_text(json.dumps(fb, indent=1))
                self._json(200, {"ok": True})
            elif self.path == "/api/agent/notes":
                sid = load_meta(body.get("session_id"))["session_id"]
                notes = str(body.get("notes") or "").strip()
                if len(notes) < 200 or not notes.startswith("#"):
                    raise ValueError("notes must be the Markdown study notes from the notes brief (starting with a # title)")
                (SESSIONS / f"{sid}_agent_notes.md").write_text(notes + "\n")
                self._json(200, {"ok": True})
            elif self.path == "/api/tts":
                meta = load_meta(body.get("session_id"))
                pcm = claude_speech(meta, body.get("text", ""))
                self._json(200, {"pcm": base64.b64encode(pcm).decode()})
            elif self.path == "/api/save":
                meta = load_meta(body.get("session_id"))
                sid = meta["session_id"]
                (SESSIONS / f"{sid}.json").write_text(json.dumps(body, indent=1))
                (SESSIONS / f"{sid}_doc.txt").write_text(str(body.get("doc", "")))
                self._json(200, {"saved": sid})
            elif self.path == "/api/evaluate":
                meta = load_meta(body.get("session_id"))
                sid = meta["session_id"]
                cached = SESSIONS / f"{sid}_feedback.json"
                if cached.exists() and not body.get("force"):
                    self._json(200, json.loads(cached.read_text()))
                    return
                with _lock:
                    if sid in _evaluating:
                        self._json(409, {"error": "grading already in progress"})
                        return
                    _evaluating.add(sid)
                try:
                    self._json(200, grade(meta))
                finally:
                    with _lock:
                        _evaluating.discard(sid)
            else:
                self._json(404, {"error": "not found"})
        except KeyError as e:
            self._json(404, {"error": str(e)})
        except ValueError as e:
            self._json(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001 - surface errors to the page
            self._json(500, {"error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    SESSIONS.mkdir(exist_ok=True)
    eng = engine()
    print(f"Interview room: http://{HOST}:{PORT}  (engine now: {eng}; "
          + ("Claude key found)" if eng == "claude" else f"live model {MODEL})" if eng == "gemini" else "no API key yet)"),
          flush=True)
    if kokoro_tts.available():
        threading.Thread(target=kokoro_tts.warm, daemon=True).start()  # load the voice before the first sentence
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()

"""Post-interview evaluation: run hidden tests on the candidate's code, then have a strong model (Claude when a Claude key
is available, otherwise Gemini) write Google-style interviewer feedback (rubric scores + hire recommendation)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import claude_brain
import cpp_runner
from problems import MARKER, get, statement_with_marker

ROOT = Path(__file__).parent
API = "https://generativelanguage.googleapis.com/v1beta"
RATINGS = ["Strong No Hire", "No Hire", "Leaning No Hire", "Leaning Hire", "Hire", "Strong Hire"]
ATTRS = [("algorithms", "Algorithms"), ("coding", "Coding"), ("communication", "Communication"),
         ("problem_solving", "Problem solving")]
CASE_BLOCK = re.compile(r">>> Test case [^\n]*>>>\n.*?<<< end of test case <<<\n?", re.S)
CODE_START = re.compile(r"^(def |class |import |from |@|if |elif |else|for |while |try:|except|finally|with |return|"
                        r"[A-Za-z_][\w.\[\], ]*\s*[-+*/]?=[^=])")
_model_cache = {}


# ---------------------------------------------------------------- code + tests
def extract_code(doc, mod):
    text = CASE_BLOCK.sub("", doc or "")
    if MARKER in text:
        return text.split(MARKER, 1)[1].strip("\n")
    stmt = {line.strip() for line in statement_with_marker(mod).splitlines() if line.strip()}
    return "\n".join(line for line in text.splitlines() if line.strip() not in stmt).strip("\n")


def detect_language(code):
    if not code.strip():
        return "none"
    if re.search(r"#include|std::|vector\s*<|int main\s*\(|cout\s*<<|cin\s*>>|\blong long\b|\bsize_t\b|\bnullptr\b|"
                 r"\busing namespace\b|\btemplate\s*<|\bauto\s*&?\s*\w+\s*[=:]|"
                 r"\b(?:unordered_map|unordered_set|map|set|multiset|pair|deque|priority_queue|queue|stack)\s*<|"
                 r"\b(?:push_back|emplace_back)\s*\(|\b(?:const\s+)?string\s*&|\bstring\s+\w+\s*[,)=;]", code):
        return "C++"
    if re.search(r"System\.out|import java|public\s+(static\s+)?[\w<>\[\], ]+\s+\w+\s*\(|new (Hash|Tree)Map<", code):
        return "Java"
    if re.search(r"^\s*(def|class)\s", code, re.M):
        return "Python"
    if re.search(r"\bfunction\b|=>|\bconst\b|\blet\b|console\.log", code):
        return "JavaScript"
    if re.search(r"package main|\bfunc\b", code):
        return "Go"
    return "unknown"


def make_runnable(code):
    """Comment out prose/notes lines around the code so it compiles. Returns (source, lines_ignored, error)."""
    lines, ignored = code.split("\n"), 0
    for _ in range(80):
        try:
            compile("\n".join(lines), "candidate.py", "exec")
            return "\n".join(lines), ignored, None
        except SyntaxError as e:
            i = (e.lineno or 1) - 1
            if not 0 <= i < len(lines):
                return None, ignored, f"SyntaxError: {e.msg}"
            line = lines[i]
            prev = next((lines[j] for j in range(i - 1, -1, -1) if lines[j].strip()), "")
            prose_block = prev.startswith("# ") and "unexpected indent" in (e.msg or "")
            if not line.strip() or (not prose_block and (line[:1] in " \t" or CODE_START.match(line))):
                return None, ignored, f"SyntaxError on code line {e.lineno}: {e.msg}: {line.strip()[:80]}"
            lines[i] = "# " + line
            ignored += 1
    return None, ignored, "too many lines that are not code"


def run_hidden_tests(problem_id, source):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(source)
        path = f.name
    try:
        p = subprocess.run([sys.executable, "-I", str(ROOT / "harness.py"), problem_id, path],
                           capture_output=True, text=True, timeout=420, cwd=str(ROOT))
        lines = [ln for ln in p.stdout.strip().splitlines() if ln.startswith("{")]
        if not lines:
            return {"error": "test runner crashed: " + (p.stderr.strip()[-400:] or "no output")}
        return json.loads(lines[-1])
    except subprocess.TimeoutExpired:
        return {"error": "test runner was stopped after 7 minutes"}
    finally:
        os.unlink(path)


def summarize(raw):
    res = raw.get("results") or []
    base = [r for r in res if r["scope"] == "base"]
    fol = [r for r in res if r["scope"] == "followup"]
    fails = [r for r in base if not r["passed"]]
    named = [r for r in fails if not r["label"].startswith(("random", "large"))]
    rand = [r for r in fails if r["label"].startswith("random")]
    return {"executed": bool(res), "error": raw.get("error"), "warning": raw.get("warning"), "entry": raw.get("entry"),
            "base_passed": len(base) - len(fails), "base_total": len(base),
            "followup_passed": sum(r["passed"] for r in fol), "followup_total": len(fol),
            "failed_named": named[:20], "failed_random_count": len(rand), "failed_random_examples": rand[:3],
            "followup_results": fol, "large": [r for r in res if r["label"].startswith("large")],
            "random_total": sum(r["label"].startswith("random") for r in base)}


def run_tests_for(meta, doc):
    mod = get(meta["problem"])
    code = extract_code(doc, mod)
    lang = detect_language(code)
    info = {"language": lang, "code": code, "executed": False, "reason": ""}
    if lang == "none":
        info["reason"] = "no code was written in the doc"
    elif lang == "C++" and getattr(mod, "CPP", None):
        raw = cpp_runner.run(meta["problem"], code)
        if not raw.get("compiled"):
            info["reason"] = raw.get("error") or "the C++ code could not be run"
        else:
            info.update(summarize(raw))
            info["notes_lines_ignored"] = raw.get("ignored", 0)
    elif lang not in ("Python", "unknown"):
        info["reason"] = (f"the code is in {lang}; this question's hidden tests run Python"
                          f"{' and C++' if getattr(mod, 'CPP', None) else ''} only, so correctness was judged by reading it")
    else:
        src, ignored, err = make_runnable(code)
        if src is None:
            info["reason"] = f"the code does not compile ({err})"
        else:
            info.update(summarize(run_hidden_tests(meta["problem"], src)))
            info["notes_lines_ignored"] = ignored
            if info.get("error") and not info["executed"]:
                info["reason"] = info["error"]
    return info


# ---------------------------------------------------------------- model
def _http_json(url, body=None, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 method="POST" if body is not None else "GET",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


PREFERRED = ["models/gemini-4-neon", "models/gemini-4-carbon", "models/gemini-4-hydrogen", "models/gemini-pro-latest",
             "models/gemini-3.1-pro-preview", "models/gemini-3.8-flash", "models/gemini-flash-latest"]


def model_chain():
    """Models to try, best first: env override, then the preferred list filtered to what this key can use."""
    if os.environ.get("INTERVIEW_EVAL_MODEL"):
        return [os.environ["INTERVIEW_EVAL_MODEL"]]
    if "chain" not in _model_cache:
        names = set()
        try:
            data = _http_json(f"{API}/models?pageSize=1000")
            names = {m["name"] for m in data.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])}
        except Exception:  # noqa: BLE001
            pass
        _model_cache["chain"] = [m for m in PREFERRED if m in names] or PREFERRED[:1]
    return _model_cache["chain"]


GRADER_SYSTEM = ("You write hiring-committee feedback for Google coding interviews. Reply with only the JSON object the user "
                 "asks for: no prose before or after it and no code fences.")


def call_model(prompt):
    """Grade with Claude when its key is available, else Gemini. Returns (feedback_json, model)."""
    if claude_brain.available():
        try:
            fb, model = claude_brain.complete_json(prompt, GRADER_SYSTEM)
            return fb, "anthropic/" + model
        except claude_brain.ClaudeError as e:
            if not os.environ.get("GEMINI_API_KEY"):
                raise RuntimeError(str(e)) from None
    return call_gemini(prompt)


def call_gemini(prompt):
    """Try each model in the chain; retry overloads (429/5xx) with backoff before falling back to the next model."""
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}}
    errors = []
    for model in model_chain():
        for attempt, pause in enumerate((0, 8, 20)):
            if pause:
                time.sleep(pause)
            try:
                data = _http_json(f"{API}/{model}:generateContent", body, timeout=300)
                parts = data["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
                return json.loads(text), model
            except urllib.error.HTTPError as e:
                errors.append(f"{model.split('/')[-1]}: HTTP {e.code}")
                if e.code not in (429, 500, 502, 503, 504):
                    break
            except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as e:
                errors.append(f"{model.split('/')[-1]}: {type(e).__name__}")
    raise RuntimeError("all evaluation models failed (" + "; ".join(errors[-6:]) + "). Try again in a few minutes.")


# ---------------------------------------------------------------- prompt
LEVEL_BAR = {
    "L4": ("Software Engineer III (L4)",
           "L4 bar: independently reaches an optimal or near-optimal solution to a medium-hard problem, with at most one small "
           "nudge; writes complete, clean, mostly bug-free code within about 20 minutes of coding; tests it with relevant edge "
           "cases (finding most of their own bugs); states correct time/space complexity; can discuss at least one follow-up."),
    "L5": ("Senior Software Engineer (L5)",
           "L5 bar: drives the interview; clarifies ambiguity and states assumptions up front; reaches the optimal approach "
           "quickly with no hints and can compare alternatives and trade-offs; production-quality, well-structured code; "
           "rigorous self-testing including tricky corner cases; crisp complexity analysis; handles the harder follow-ups "
           "(scale, streaming, concurrency, updates) with depth. A performance that is a clear Hire at L4 is often only "
           "Leaning Hire or Leaning No Hire at L5."),
}

EVAL_PROMPT = """You are a senior Google software engineer who has run hundreds of coding interviews and sits on hiring
committees. Write the interviewer feedback for the coding interview below for the role {role}, exactly as you would submit it
to the hiring committee, using Google's coding interview rubric. The candidate explicitly wants a hard, honest assessment:
be strict, specific and evidence-based, cite timestamps (mm:ss), and do not inflate.

# Google coding rubric (score each attribute 1-4)
- Algorithms: 4 = found the optimal approach independently, explained why it is correct and optimal, knew alternatives and
  trade-offs. 3 = workable, near-optimal approach, minor inefficiency or one small nudge. 2 = suboptimal approach or needed
  substantial guidance; shaky data-structure choices. 1 = no workable approach.
- Coding: 4 = complete, correct, clean, idiomatic code; well structured; only trivial syntax slips. 3 = working code with
  minor bugs (mostly self-found) or style issues. 2 = significant bugs, missing pieces, or messy/hard-to-follow code.
  1 = no working code.
- Communication: 4 = clear, structured thinking out loud throughout; precise answers; responds well to questions and hints.
  3 = mostly clear with gaps. 2 = hard to follow, long silences, or vague answers. 1 = could not explain their thinking.
- Problem solving: 4 = clarified requirements and assumptions, broke the problem down, verified with a dry run, proactively
  tested edge cases, handled follow-ups well. 3 = good process with some gaps. 2 = jumped to code, little testing, missed
  important cases, struggled with follow-ups. 1 = could not make progress.

# Overall recommendation (pick exactly one)
Strong No Hire | No Hire | Leaning No Hire | Leaning Hire | Hire | Strong Hire
- Strong Hire: optimal solution found independently and fast, bug-free code, thorough self-testing including tricky corners,
  correct complexity, strong follow-up discussion, no hints. Exceeds the bar for the level.
- Hire: meets the bar for the level: optimal or near-optimal approach with at most a minor nudge, working code with at most
  minor self-corrected bugs, good testing, correct complexity, reasonable follow-up.
- Leaning Hire: roughly at the bar with reservations, e.g. needed a meaningful hint, a notable bug found by the interviewer
  but fixed, thin testing, or no follow-up.
- Leaning No Hire: below the bar but with some positive signal: significant hints, important cases missed or bugs left in
  the final code, incomplete code, or wrong complexity.
- No Hire: no working solution, major gaps, or poor communication.
- Strong No Hire: little to no progress or fundamental misunderstanding.
Level calibration: {level_bar}
A Hire rating should be rare without working code that passes the important hidden tests. Bugs the candidate found and fixed
themselves cost little; bugs the interviewer had to point out cost more; bugs never found (shown by hidden tests) cost the
most. Each interviewer hint lowers the rating; a hint that gives away the key idea lowers it a lot. Running out of time before
testing or follow-ups is a real negative.

# Rules
- Judge only what happened in this interview, using the transcript, the interviewer's notes, the code timeline, the final
  code and the hidden test results. Do not assume things the candidate did not say or write.
- The candidate's speech was transcribed automatically and may contain recognition errors; don't penalize odd words.
- This is a doc-based interview (no compiler): small syntax slips are fine, logic bugs are not.
- Hidden test results are ground truth for the final code; the candidate never saw them. If the code was not executed,
  judge correctness by reading it carefully and say so.
- If the interview ended early or there is little code, say so and rate on the available evidence.

# Interview data
Level: {level}. Problem: {title}. Interviewer: {interviewer}. Duration: {duration} minutes ({ended}).
## Problem statement shown to the candidate
{statement}
## Interviewer's private problem notes (clarifications, reference solution, traps, follow-ups, calibration)
{spec}
## Transcript (mm:ss Speaker: text)
{transcript}
## Interviewer's notes taken during the interview
{notes}
## Code timeline
{timeline}
## Final code in the doc ({language})
```
{code}
```
## Hidden test results
{tests}

# Output
Return only JSON with exactly this shape:
{{
  "overall": "one of the six ratings above",
  "level_signal": "one sentence on L4 vs L5, e.g. 'Meets the L4 bar; below L5 because ...'",
  "summary": "4-6 sentences written to the hiring committee",
  "attributes": {{
    "algorithms": {{"score": 1, "evidence": "2-3 sentences with timestamps"}},
    "coding": {{"score": 1, "evidence": "..."}},
    "communication": {{"score": 1, "evidence": "..."}},
    "problem_solving": {{"score": 1, "evidence": "..."}}
  }},
  "strengths": ["specific strength with timestamp", "..."],
  "concerns": ["specific concern with timestamp", "..."],
  "hints": [{{"time": "mm:ss", "hint": "what the interviewer gave away", "impact": "minor or major"}}],
  "bugs": [{{"bug": "description", "found_by": "candidate | interviewer | hidden tests | not found", "fixed": true}}],
  "edge_cases": {{"handled": ["..."], "missed": ["..."]}},
  "complexity": {{"stated": "what the candidate said", "actual": "true complexity of their code", "correct": true}},
  "follow_ups": "what follow-ups were discussed and how well",
  "next_rating": ["the 2-4 most important things that would have raised the rating one level"],
  "practice": ["3-5 concrete practice items (patterns or LeetCode problems)"]
}}"""


def _mmss(sec):
    sec = int(sec or 0)
    return f"{sec // 60:02d}:{sec % 60:02d}"


def _transcript(record):
    lines = []
    for e in record.get("transcript", []):
        who = {"You": "Candidate", "system": "[room]"}.get(e.get("who"), e.get("who") or "Interviewer")
        if e.get("who") not in ("You", "system"):
            who = "Interviewer"
        text = (e.get("text") or "").strip()
        if text:
            lines.append(f"{_mmss(e.get('t'))} {who}: {text}")
    return "\n".join(lines) or "(empty)"


def _notes(record):
    out = []
    for e in record.get("events", []):
        if e.get("tool") == "take_note":
            a = e.get("args") or {}
            out.append(f"{_mmss(e.get('t'))} [{a.get('category', 'note')}] {a.get('note', '')}")
        elif e.get("tool") == "paste_test_case":
            out.append(f"{_mmss(e.get('t'))} [pasted test case] {(e.get('args') or {}).get('case_id', '')}")
        elif e.get("tool") == "show_problem":
            out.append(f"{_mmss(e.get('t'))} [problem shown]")
    return "\n".join(out) or "(none)"


def _timeline(record, mod):
    first = last = None
    prev = None
    for s in record.get("snapshots", []):
        code = extract_code(s.get("doc", ""), mod)
        real = [ln for ln in code.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        if len(real) >= 2 and first is None:
            first = s.get("t")
        if prev is not None and code != prev:
            last = s.get("t")
        prev = code
    return (f"First code written at about {_mmss(first) if first is not None else 'never'}; "
            f"last code change at about {_mmss(last) if last is not None else 'n/a'} (doc snapshots every 30 s).")


def _tests_text(info):
    if not info.get("executed"):
        return f"Not executed: {info.get('reason') or info.get('error') or 'unknown reason'}."
    out = [f"Entry point used: {info.get('entry')}. Base tests passed: {info['base_passed']}/{info['base_total']} "
           f"(of which {info['random_total']} are random small cases)."]
    if info.get("notes_lines_ignored"):
        out.append(f"{info['notes_lines_ignored']} non-code note lines in the doc were ignored when running.")
    if info.get("warning"):
        out.append(f"Warning: {info['warning']}.")
    for r in info.get("failed_named", []):
        out.append(f"FAILED: {r['label']}: {r['detail']}")
    if info.get("failed_random_count"):
        out.append(f"FAILED {info['failed_random_count']} random small cases, e.g. " +
                   "; ".join(f"{r['label']}: {r['detail']}" for r in info["failed_random_examples"]))
    for r in info.get("large", []):
        out.append(f"Large test '{r['label']}': {'passed' if r['passed'] else 'FAILED (' + r['detail'] + ')'} in {r['ms']} ms")
    for r in info.get("followup_results", []):
        out.append(f"Follow-up-only test '{r['label']}' (not required): {'passed' if r['passed'] else 'failed'}")
    return "\n".join(out)


def build_prompt(meta, record, info):
    mod = get(meta["problem"])
    role, bar = LEVEL_BAR[meta["level"]]
    return EVAL_PROMPT.format(
        role=role, level=meta["level"], level_bar=bar, title=mod.TITLE,
        interviewer=f"{meta['persona']['name']} ({meta['persona']['team']})",
        duration=record.get("elapsed_min", "?"), ended=record.get("end_reason") or "ended",
        statement=mod.STATEMENT, spec=mod.SPEC, transcript=_transcript(record), notes=_notes(record),
        timeline=_timeline(record, mod), language=info["language"], code=info["code"] or "(no code)",
        tests=_tests_text(info))


def _clean(fb):
    if fb.get("overall") not in RATINGS:
        match = next((r for r in sorted(RATINGS, key=len, reverse=True) if r.lower() in str(fb.get("overall", "")).lower()), None)
        fb["overall"] = match or "No Hire"
    attrs = fb.get("attributes") or {}
    for key, _ in ATTRS:
        a = attrs.get(key) or {}
        try:
            a["score"] = max(1, min(4, int(a.get("score", 1))))
        except (TypeError, ValueError):
            a["score"] = 1
        a.setdefault("evidence", "")
        attrs[key] = a
    fb["attributes"] = attrs
    for k in ("strengths", "concerns", "hints", "bugs", "next_rating", "practice"):
        if not isinstance(fb.get(k), list):
            fb[k] = []
    if not isinstance(fb.get("edge_cases"), dict):
        fb["edge_cases"] = {"handled": [], "missed": []}
    if not isinstance(fb.get("complexity"), dict):
        fb["complexity"] = {}
    return fb


def evaluate(meta, record):
    info = run_tests_for(meta, record.get("doc", ""))
    fb, model = call_model(build_prompt(meta, record, info))
    fb = _clean(fb)
    tests = {k: v for k, v in info.items() if k != "code"}
    fb.update(tests=tests, language=info["language"], model=model, level=meta["level"],
              problem=get(meta["problem"]).TITLE, interviewer=meta["persona"]["name"], session_id=meta["session_id"])
    return fb


# ---------------------------------------------------------------- rendering
def test_line(t):
    if not t.get("executed"):
        return f"Hidden tests: not run ({t.get('reason') or t.get('error')})"
    return f"Hidden tests: {t['base_passed']}/{t['base_total']} passed"


def debrief_message(fb):
    a = fb["attributes"]
    scores = ", ".join(f"{label} {a[k]['score']}/4" for k, label in ATTRS)
    concerns = " | ".join(fb.get("concerns", [])[:3])
    nxt = " | ".join(fb.get("next_rating", [])[:3])
    return (f"DEBRIEF. The interview is over. Step out of the interviewer role now and give Rahil a candid debrief, the way "
            f"a friendly senior engineer would after a mock interview. Start with the verdict exactly as written, then the "
            f"reasons. Keep it to about 90 seconds, then answer his questions about it. Do not change the verdict.\n"
            f"Verdict: {fb['overall']} for {fb['level']}. {fb.get('level_signal', '')}\n"
            f"Summary: {fb.get('summary', '')}\nScores: {scores}. {test_line(fb['tests'])}.\n"
            f"Main concerns: {concerns}\nWhat would have raised the rating: {nxt}")


def to_markdown(fb):
    a = fb["attributes"]
    t = fb["tests"]
    lines = [f"# Interview feedback: {fb['overall']} ({fb['level']})", "",
             f"**Problem:** {fb['problem']}  ", f"**Interviewer:** {fb['interviewer']}  ",
             f"**Level signal:** {fb.get('level_signal', '')}  ", f"**{test_line(t)}**", "",
             "## Summary", fb.get("summary", ""), "", "## Rubric (1-4)", "",
             "| Attribute | Score | Evidence |", "|---|---|---|"]
    for k, label in ATTRS:
        lines.append(f"| {label} | {a[k]['score']}/4 | {a[k]['evidence']} |")
    sec = [("Strengths", fb.get("strengths")), ("Concerns", fb.get("concerns")),
           ("Edge cases handled", fb["edge_cases"].get("handled")), ("Edge cases missed", fb["edge_cases"].get("missed")),
           ("What would have raised the rating", fb.get("next_rating")), ("Practice next", fb.get("practice"))]
    for title, items in sec:
        if items:
            lines += ["", f"## {title}"] + [f"- {x}" for x in items]
    if fb.get("hints"):
        lines += ["", "## Hints given"] + [f"- {h.get('time', '')} ({h.get('impact', '')}): {h.get('hint', '')}" for h in fb["hints"]]
    if fb.get("bugs"):
        lines += ["", "## Bugs"] + [f"- {b.get('bug', '')} (found by: {b.get('found_by', '?')}, fixed: {b.get('fixed', '?')})"
                                    for b in fb["bugs"]]
    c = fb.get("complexity") or {}
    if c:
        lines += ["", "## Complexity", f"- Stated: {c.get('stated', '')}", f"- Actual: {c.get('actual', '')}",
                  f"- Correct: {c.get('correct', '')}"]
    if fb.get("follow_ups"):
        lines += ["", "## Follow-ups", fb["follow_ups"]]
    if t.get("executed"):
        lines += ["", "## Hidden test details"]
        for r in t.get("failed_named", []):
            lines.append(f"- FAILED {r['label']}: {r['detail']}")
        if t.get("failed_random_count"):
            lines.append(f"- FAILED {t['failed_random_count']} random small cases")
        for r in t.get("large", []):
            lines.append(f"- {'Passed' if r['passed'] else 'FAILED'} {r['label']} ({r['ms']} ms){'' if r['passed'] else ': ' + r['detail']}")
    lines += ["", f"_Graded by {fb['model'].split('/')[-1]} against Google's coding rubric. A mock rating, not Google's decision._"]
    return "\n".join(lines) + "\n"

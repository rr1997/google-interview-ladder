"""Problem bank for the live mock-interview room.

Each problem module defines:
  ID, TITLE, LEVELS (levels it suits), TOPIC, SOURCE
  STATEMENT  - what the interviewer pastes into the shared doc
  SPEC       - secret interviewer notes (clarifications, solution, bugs, hints, follow-ups, calibration)
  CASES      - test inputs the interviewer can paste: [{id, label, doc, expected, catches}]
  entry(ns)  - find the candidate's entry point in their executed code; returns run(test) -> output
  hidden_tests() - [{label, scope: "base"|"followup", expected, ...inputs}]
  check(got, test) - (passed: bool, detail: str)

Learning sessions (system design, low-level design, ML system design, GenAI) are modules with KIND = "learn": they
also define TRACK ("HLD", "LLD", "MLSD" or "GenAI"), DURATION_MIN, SOURCES (the real interview reports), STATEMENT,
SPEC (the mentor's private notes) and CASES (boards the mentor can paste: templates, numbers, ASCII diagrams). They
have no hidden tests; the session ends with study notes instead of a verdict.
"""
from importlib import import_module

IDS = ["timeout", "streak", "topk", "prefix", "zeros", "lakes", "coverage", "ranks", "waitlist", "paint", "zombies", "pairs", "validfirst", "transform", "signals", "dsa03", "dsa04", "dsa05", "dsa06", "sd_ratelimiter", "sd_lrucache", "sd_aiagent", "sd_recsys", "sd_notification", "sd_ratelimiter_lld"]
MARKER = "Your code (this doc does not run code):"
DESIGN_MARKER = "Design notes (we fill these in together):"
DOC_TEMPLATES = {
    "HLD": ["1. Requirements (functional, non-functional, out of scope)", "2. Estimates (users, QPS, storage)",
            "3. APIs", "4. Data model and storage", "5. High-level design (request flow, components)",
            "6. Deep dives", "7. Trade-offs, failures, monitoring"],
    "LLD": ["1. Requirements and use cases", "2. Entities and relationships", "3. Classes and interfaces",
            "4. Design patterns used and why", "5. Code (C++)", "6. Concurrency, extensibility, edge cases"],
    "MLSD": ["1. Business goal and ML objective", "2. Metrics (offline, online)", "3. Data, labels and features",
             "4. Model (baseline, then better)", "5. Training and serving architecture", "6. Evaluation and A/B tests",
             "7. Monitoring, drift, feedback loops"],
    "GenAI": ["1. Requirements and success criteria", "2. Core concepts we need", "3. Architecture (data flow)",
              "4. Retrieval, prompting and models", "5. Evaluation and safety", "6. Serving: latency, cost, scale",
              "7. Failure modes and trade-offs"],
}


def get(pid):
    if pid not in IDS:
        raise KeyError(pid)
    return import_module(f"problems.{pid}")


def kind(mod):
    return getattr(mod, "KIND", "coding")


def catalog():
    return [{"id": m.ID, "title": m.TITLE, "levels": m.LEVELS, "topic": m.TOPIC, "kind": kind(m),
             "track": getattr(m, "TRACK", None), "duration": getattr(m, "DURATION_MIN", 45)} for m in map(get, IDS)]


def statement_with_marker(mod):
    if kind(mod) == "learn":
        sections = getattr(mod, "DOC_TEMPLATE", None) or DOC_TEMPLATES.get(mod.TRACK, DOC_TEMPLATES["HLD"])
        return (mod.STATEMENT.rstrip() + "\n\n" + "-" * 60 + "\n" + DESIGN_MARKER + "\n\n"
                + "\n\n\n".join(sections) + "\n\n")
    return mod.STATEMENT.rstrip() + "\n\n" + "-" * 60 + "\n" + MARKER + "\n\n"


def cases_for_prompt(mod):
    lines = []
    if kind(mod) == "learn":
        for c in mod.CASES:
            lines.append(f"- {c['id']} ({c['label']}). When to paste it: {c.get('catches', '')}\n"
                         f"  Pasted text:\n    " + c["doc"].strip().replace("\n", "\n    "))
        return "\n".join(lines)
    for c in mod.CASES:
        lines.append(f"- {c['id']} ({c['label']}). Expected output: {c['expected']}. Catches: {c['catches']}\n"
                     f"  Input as pasted:\n    " + c["doc"].strip().replace("\n", "\n    "))
    return "\n".join(lines)

#!/usr/bin/env python3
"""Check learning-session modules (KIND = "learn") before registering them.

Usage: python3 validate_learn.py sd_aiagent [sd_lrucache ...]
Prints FAIL lines for hard errors and WARN lines for things to look at. Exit code 1 if any FAIL.
"""
import json
import re
import sys
from importlib import import_module
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOM = REPO / "interview_room"
DATA = REPO / "sysdesign/data"
sys.path.insert(0, str(ROOM))

import problems  # noqa: E402
import server  # noqa: E402

POSTS = {}  # post texts are not in git: sysdesign/collect.py and collect_ml.py rebuild them
for name in ("posts.json", "design_posts.json", "ml_posts.json"):
    if (DATA / name).exists():
        for p in json.loads((DATA / name).read_text()):
            POSTS.setdefault(int(p["id"]), p)
if not POSTS:
    print("NOTE no collected posts in sysdesign/data: SOURCES are not checked against post dates")
QUESTIONS = json.loads((DATA / "questions.json").read_text())
Q_BY_POST = {}
for q in QUESTIONS:
    Q_BY_POST.setdefault(int(q["post"]), []).append(q)


def check(pid):
    fails, warns = [], []
    mod = import_module(f"problems.{pid}")

    def need(cond, msg):
        if not cond:
            fails.append(msg)

    need(getattr(mod, "ID", None) == pid, f"ID is {getattr(mod, 'ID', None)!r}, want {pid!r}")
    need(isinstance(getattr(mod, "TITLE", None), str) and mod.TITLE, "TITLE missing")
    need(set(getattr(mod, "LEVELS", [])) <= {"L3", "L4", "L5", "L6"} and mod.LEVELS, "LEVELS bad")
    need(isinstance(getattr(mod, "TOPIC", None), str), "TOPIC missing")
    need(problems.kind(mod) == "learn", "KIND is not 'learn'")
    need(getattr(mod, "TRACK", None) in problems.DOC_TEMPLATES, f"TRACK {getattr(mod, 'TRACK', None)!r} unknown")
    need(getattr(mod, "DURATION_MIN", None) == 120, f"DURATION_MIN is {getattr(mod, 'DURATION_MIN', None)}")

    for i, s in enumerate(getattr(mod, "SOURCES", [])):
        missing = {"company", "level", "round", "date", "post"} - set(s)
        need(not missing, f"SOURCES[{i}] missing {missing}")
        post = POSTS.get(int(s.get("post", 0)))
        if POSTS and not post:
            fails.append(f"SOURCES[{i}] post {s.get('post')} not in collected posts")
            continue
        if post and str(post.get("date", ""))[:10] != str(s.get("date", ""))[:10]:
            warns.append(f"SOURCES[{i}] date {s.get('date')} vs post date {str(post.get('date'))[:10]}")
        qs = Q_BY_POST.get(int(s["post"]), [])
        if not qs:
            warns.append(f"SOURCES[{i}] post {s['post']} has no extracted question")
        elif not any((q.get("company") or "").lower() in s["company"].lower()
                     or s["company"].lower() in (q.get("company") or "").lower() for q in qs):
            warns.append(f"SOURCES[{i}] company {s['company']!r} vs questions.json "
                         f"{sorted({q.get('company') for q in qs})}")
    need(len(getattr(mod, "SOURCES", [])) >= 1, "no SOURCES")

    st = mod.STATEMENT.strip().splitlines()
    if not 10 <= len(st) <= 30:
        warns.append(f"STATEMENT has {len(st)} lines (aim ~20)")
    wide = [len(x) for x in st if len(x) > 100]
    if wide:
        warns.append(f"STATEMENT has {len(wide)} lines over 100 chars")
    spec = mod.SPEC.strip().splitlines()
    if not 250 <= len(spec) <= 460:
        warns.append(f"SPEC has {len(spec)} lines (aim 250-450)")

    ids = [c.get("id") for c in mod.CASES]
    need(len(ids) == len(set(ids)), f"duplicate board ids {ids}")
    for c in mod.CASES:
        tag = f"board {c.get('id')}"
        missing = {"id", "label", "expected", "catches", "doc"} - set(c)
        need(not missing, f"{tag} missing {missing}")
        need(c.get("expected") == "", f"{tag} expected should be ''")
        need(bool(c.get("catches")), f"{tag} has no 'catches' (when to paste)")
        doc = c.get("doc", "")
        bad = sorted({ch for ch in doc if ord(ch) > 126 or (ord(ch) < 32 and ch != "\n")})
        need(not bad, f"{tag} non-ASCII chars {bad}")
        lines = doc.strip("\n").splitlines()
        longest = max((len(x) for x in lines), default=0)
        need(longest <= 100, f"{tag} line of {longest} chars")
        if not 5 <= len(lines) <= 50:
            warns.append(f"{tag} has {len(lines)} lines")
        if not re.search(rf"\b{re.escape(c['id'])}\b", mod.SPEC):
            warns.append(f"{tag} id never mentioned in SPEC")

    if pid not in problems.IDS:
        problems.IDS.append(pid)
    meta = {"problem": pid, "level": "L4", "persona": server.PERSONAS[0], "duration": mod.DURATION_MIN,
            "kind": "learn"}
    brief = server.build_learn_prompt(meta)
    left = re.findall(r"\{\{[A-Z_]+\}\}", brief)
    need(not left, f"unfilled placeholders {left}")
    need(mod.TITLE in brief and problems.DESIGN_MARKER in brief, "brief missing title or design marker")

    print(f"== {pid}: {mod.TITLE} [{mod.TRACK}, {mod.DURATION_MIN} min, levels {mod.LEVELS}]")
    print(f"   sources {len(mod.SOURCES)}: " + ", ".join(f"{s['company']} {s['date']}" for s in mod.SOURCES))
    print(f"   statement {len(st)} lines, spec {len(spec)} lines, boards {len(mod.CASES)}: {' '.join(ids)}")
    print(f"   mentor brief {len(brief):,} chars")
    for w in warns:
        print("   WARN", w)
    for f in fails:
        print("   FAIL", f)
    print("   OK" if not fails else "   NOT OK")
    return not fails


if __name__ == "__main__":
    ok = all([check(p) for p in sys.argv[1:]])
    sys.exit(0 if ok else 1)

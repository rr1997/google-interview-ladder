"""Prepare Google L4/L5 LeetCode Discuss posts for question extraction."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
WORK = ROOT / "out" / "discuss"

L4 = re.compile(r"\bL\s?-?4\b|\bSWE\s*-?\s*(?:III|3)\b", re.I)
L5 = re.compile(r"\bL\s?-?5\b|\bsenior\s+(?:software\s+engineer|swe|sde)\b", re.I)
SUBSTANCE = re.compile(r"asked|question|problem|given|implement|round|interviewer|array|string|tree|graph|"
                       r"\bfind\b|return|leetcode|\blc\b", re.I)
URL = re.compile(r"leetcode\.com/problems/([a-z0-9-]+)", re.I)
NUM = re.compile(r"\b(?:lc|leetcode)\s*[-#:]?\s*(\d{1,4})\b(?!\s*(?:\+|problems|questions|qs|solved|days|streak))", re.I)
FENCE = re.compile(r"```.*?```", re.S)


def trim_code(m):
    lines = m.group(0).splitlines()
    if len(lines) <= 14:
        return m.group(0)
    return "\n".join(lines[:12] + ["... [code truncated]", "```"])


def clean(text, cap=4500):
    text = FENCE.sub(trim_code, text or "")
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text[:cap] + (" ... [truncated]" if len(text) > cap else "")


def main(posts_file):
    meta = json.load(open(DATA / "lc_problems_meta.json"))
    by_id = {r[0]: r[1] for r in meta["rows"]}
    slugs = {r[1] for r in meta["rows"]}
    posts = json.load(open(posts_file))
    keep = []
    for p in posts:
        body = p.get("content") or ""
        txt = f'{p["title"]}\n{body}'
        lv = [n for n, rx in (("L4", L4), ("L5", L5)) if rx.search(txt)]
        if not lv or len(body) < 250 or not SUBSTANCE.search(body):
            continue
        hints = {s.lower() for s in URL.findall(body) if s.lower() in slugs}
        hints |= {by_id[n] for n in NUM.findall(body) if n in by_id}
        keep.append({"id": p["id"], "date": p["createdAt"][:10], "level": "/".join(lv), "title": p["title"],
                     "hints": sorted(hints), "text": clean(body)})
    keep.sort(key=lambda x: x["date"], reverse=True)
    WORK.mkdir(parents=True, exist_ok=True)
    for f in WORK.glob("batch_*.jsonl"):
        f.unlink()
    batches, cur, size = [], [], 0
    for x in keep:
        n = len(x["text"]) + len(x["title"]) + 120
        if cur and size + n > 120_000:
            batches.append(cur)
            cur, size = [], 0
        cur.append(x)
        size += n
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches, 1):
        with open(WORK / f"batch_{i:02d}.jsonl", "w") as f:
            for x in b:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    json.dump({"n_input": len(posts), "n_kept": len(keep), "batches": len(batches),
               "date_from": keep[-1]["date"], "date_to": keep[0]["date"],
               "levels": {k: sum(1 for x in keep if k in x["level"]) for k in ("L4", "L5")},
               "with_hints": sum(1 for x in keep if x["hints"]), "chars": sum(len(x["text"]) for x in keep)},
              open(WORK / "prep_summary.json", "w"), indent=1)
    print(open(WORK / "prep_summary.json").read())


if __name__ == "__main__":
    main(sys.argv[1])

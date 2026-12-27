"""Split the collected design/AI posts into batches for question extraction.

    python3 prep.py   -> work/batch_NN.jsonl (one post per line: id, date, companies, title, text) + work/prep_summary.json
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA, WORK = ROOT / "data", ROOT / "work"
BATCH_CHARS = 110_000
FENCE = re.compile(r"```.*?```", re.S)


def trim_code(m):
    lines = m.group(0).splitlines()
    return m.group(0) if len(lines) <= 30 else "\n".join(lines[:28] + ["... [code truncated]", "```"])


def clean(text, cap=7000):
    text = FENCE.sub(trim_code, text or "")
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text[:cap] + (" ... [truncated]" if len(text) > cap else "")


def main():
    posts = json.loads((DATA / "design_posts.json").read_text())
    keep = [{"id": p["id"], "date": p["date"], "companies": p["companies"], "title": p["title"],
             "text": clean(p["content"])} for p in posts if len(p.get("content") or "") >= 200]
    keep.sort(key=lambda x: x["date"], reverse=True)
    WORK.mkdir(exist_ok=True)
    for f in WORK.glob("batch_*.jsonl"):
        f.unlink()
    batches, cur, size = [], [], 0
    for x in keep:
        n = len(x["text"]) + len(x["title"]) + 150
        if cur and size + n > BATCH_CHARS:
            batches.append(cur)
            cur, size = [], 0
        cur.append(x)
        size += n
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches, 1):
        with open(WORK / f"batch_{i:02d}.jsonl", "w") as f:
            for x in b:
                f.write(json.dumps(x) + "\n")
    by_co = {}
    for x in keep:
        for c in x["companies"]:
            by_co[c] = by_co.get(c, 0) + 1
    summary = {"posts": len(keep), "batches": len(batches), "chars": sum(len(x["text"]) for x in keep),
               "date_from": keep[-1]["date"] if keep else None, "date_to": keep[0]["date"] if keep else None,
               "by_company": dict(sorted(by_co.items(), key=lambda kv: -kv[1]))}
    (WORK / "prep_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    sys.exit(main())

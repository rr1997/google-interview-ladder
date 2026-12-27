"""Merge the per-batch extractions into topics: one entry per (track, canonical topic) with how often and where it was
asked, the latest date, levels, difficulty, what interviewers probed, the follow-ups and sample questions.

    python3 merge.py   -> data/questions.json (flat), data/topics.json (grouped), prints a summary
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
WORK, DATA = ROOT / "work", ROOT / "data"
TRACKS = ("HLD", "LLD", "MLSD", "GenAI", "Concepts")
DIFF = {"E": 1, "M": 2, "H": 3}


def norm_topic(t):
    t = re.sub(r"\s+", " ", str(t or "").strip()).rstrip(".")
    return t[0].upper() + t[1:] if t else t


def key(t):
    k = re.sub(r"\(.*?\)", " ", t.lower())
    k = re.sub(r"\b(?:design|an?|the|system|service|platform|app|application)\b", " ", k)
    return re.sub(r"[^a-z0-9]+", " ", k).strip()


def main():
    posts, results, missing = {}, {}, []
    for bf in sorted(WORK.glob("batch_*.jsonl")):
        nn = bf.stem.split("_")[1]
        batch = [json.loads(line) for line in open(bf)]
        for p in batch:
            prev = posts.get(p["id"], {})
            # m-batches: 12 months, any company (ML/GenAI only). x-batch: multi-company posts re-checked, so the company
            # named for each round is trusted even outside the target list; its results replace the earlier ones.
            posts[p["id"]] = {**p, "wide": prev.get("wide", nn.startswith("m")),
                              "anyco": nn.startswith(("m", "x")) or prev.get("anyco", False)}
        rf = WORK / f"result_{nn}.json"
        if not rf.exists():
            missing.append(nn)
            continue
        for r in json.loads(rf.read_text()):
            results[r["id"]] = r.get("questions") or []
    flat = []
    for pid, qs in results.items():
        p = posts.get(pid)
        if not p:
            continue
        for q in qs:
            track = q.get("track") if q.get("track") in TRACKS else "Concepts"
            company = q.get("company") if q.get("company") in p["companies"] else (p["companies"] or ["?"])[0]
            if p["anyco"]:
                if not (isinstance(q.get("company"), str) and q["company"].strip()):
                    continue  # the re-check could not tell which company asked it
                company = q["company"].strip()
            if p["wide"] and track in ("HLD", "LLD"):
                continue
            flat.append({"post": pid, "date": p["date"], "title": p["title"], "company": company,
                         "track": track, "topic": norm_topic(q.get("topic")), "q": q.get("q"),
                         "details": q.get("details"), "focus": [f for f in (q.get("focus") or []) if f][:8],
                         "follow_ups": [f for f in (q.get("follow_ups") or []) if f][:5], "level": q.get("level"),
                         "round": q.get("round"), "difficulty": q.get("difficulty") if q.get("difficulty") in DIFF else "M",
                         "wide": p["wide"]})
    # one display name per topic key (the most common spelling)
    names = collections.defaultdict(collections.Counter)
    for x in flat:
        names[(x["track"], key(x["topic"]))][x["topic"]] += 1
    topics = {}
    for x in flat:
        k = (x["track"], key(x["topic"]))
        t = topics.setdefault(k, {"track": x["track"], "topic": names[k].most_common(1)[0][0], "questions": [],
                                  "companies": collections.Counter(), "levels": collections.Counter(),
                                  "difficulty": collections.Counter(), "focus": collections.Counter(),
                                  "follow_ups": [], "posts": set(), "latest": "", "wide": 0})
        t["questions"].append(x)
        t["companies"][x["company"]] += 1
        if x["level"]:
            t["levels"][x["level"]] += 1
        t["difficulty"][x["difficulty"]] += 1
        for f in x["focus"]:
            t["focus"][f.strip().lower()] += 1
        for f in x["follow_ups"]:
            if f not in t["follow_ups"]:
                t["follow_ups"].append(f)
        t["posts"].add(x["post"])
        t["wide"] += x["wide"]
        t["latest"] = max(t["latest"], x["date"])
    out = []
    for t in topics.values():
        qs = sorted(t["questions"], key=lambda x: x["date"], reverse=True)
        diff = max(t["difficulty"].items(), key=lambda kv: (kv[1], DIFF[kv[0]]))[0]
        out.append({"track": t["track"], "topic": t["topic"], "count": len(qs), "posts": len(t["posts"]),
                    "companies": dict(t["companies"].most_common()), "n_companies": len(t["companies"]),
                    "latest": t["latest"], "levels": dict(t["levels"].most_common(6)), "difficulty": diff,
                    "focus": [f for f, _ in t["focus"].most_common(12)], "follow_ups": t["follow_ups"][:10],
                    "samples": [{"q": x["q"], "company": x["company"], "date": x["date"], "level": x["level"],
                                 "post": x["post"], "details": x["details"]} for x in qs[:6]],
                    "post_ids": sorted(t["posts"]), "wide_count": t["wide"]})
    out.sort(key=lambda t: (TRACKS.index(t["track"]), -t["count"], t["topic"]))
    DATA.mkdir(exist_ok=True)
    (DATA / "questions.json").write_text(json.dumps(flat, indent=1))
    (DATA / "topics.json").write_text(json.dumps(out, indent=1))
    by_track = collections.Counter(x["track"] for x in flat)
    print(f"batches missing: {missing or 'none'}; posts with results: {len(results)}/{len(posts)}; "
          f"questions: {len(flat)}; topics: {len(out)}; by track: {dict(by_track)}")
    for tr in TRACKS:
        top = [t for t in out if t["track"] == tr][:12]
        print(f"\n{tr}:")
        for t in top:
            print(f"  {t['count']:>3}x {t['n_companies']:>2} cos  {t['difficulty']}  {t['topic'][:55]:55} "
                  f"{', '.join(list(t['companies'])[:5])}")


if __name__ == "__main__":
    sys.exit(main())

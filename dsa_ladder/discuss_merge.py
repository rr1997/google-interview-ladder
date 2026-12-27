"""Merge per-batch question extractions into out/discuss_questions.json."""
import collections
import difflib
import json
import re
from pathlib import Path

from model import PATTERNS, all_problems

ROOT = Path(__file__).parent
WORK = ROOT / "out" / "discuss"
VALID_P = {k for k, *_ in PATTERNS if k != "P26"}
STOP = set("a an the of to in on and or for with from by is are be given return find each all any that this "
           "which into its it as at you your we our their them then than if not no can should must using use "
           "array list string number numbers integer integers value values".split())
VAGUE = re.compile(r"^\s*(?:an?\s+)?(?:unspecified|unknown|unnamed|undisclosed)\b|details? (?:were |was )?not "
                   r"(?:recalled|given|shared|specified|disclosed|mentioned)|could(?:n't| not) recall|"
                   r"did(?:n't| not) (?:share|specify|mention)", re.I)


def tokens(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 2}


def main():
    A = all_problems()
    titles = {p["title"].lower(): s for s, p in A.items()}
    slugs = list(A)

    def fix(s):
        if not s or not isinstance(s, str):
            return None
        s = s.strip().lower().strip("/").split("/problems/")[-1].split("/")[0]
        if s in A:
            return s
        if s in titles:
            return titles[s]
        s2 = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
        if s2 in A:
            return s2
        m = difflib.get_close_matches(s2, slugs, n=1, cutoff=0.9)
        return m[0] if m else None

    posts = {}
    for f in sorted(WORK.glob("batch_*.jsonl")):
        for line in open(f):
            x = json.loads(line)
            posts[x["id"]] = x

    results = []
    for f in sorted(WORK.glob("result_*.json")):
        results.extend(json.load(open(f)))

    lc = collections.defaultdict(lambda: {"posts": [], "dates": [], "levels": set()})
    orig = []
    n_q, used_posts, bad, n_vague = 0, set(), 0, 0
    pc_all, pc_recent = collections.Counter(), collections.Counter()
    for r in results:
        pid = r.get("id")
        meta = posts.get(pid) or posts.get(str(pid)) or posts.get(int(pid) if str(pid).isdigit() else pid)
        if not meta:
            continue
        for q in r.get("questions") or []:
            exact, sim = fix(q.get("lc")), fix(q.get("similar"))
            if not exact and VAGUE.search(q.get("q") or ""):
                n_vague += 1
                continue
            n_q += 1
            used_posts.add(meta["id"])
            if q.get("lc") and not exact:
                bad += 1
            qp = A[exact]["pattern"] if exact else (q.get("pattern") if q.get("pattern") in VALID_P else None)
            if qp and qp != "P26":
                pc_all[qp] += 1
                if meta["date"] >= "2025-01-01":
                    pc_recent[qp] += 1
            levels = set(meta["level"].split("/"))
            if exact:
                e = lc[exact]
                if meta["id"] not in e["posts"]:
                    e["posts"].append(meta["id"])
                    e["dates"].append(meta["date"])
                e["levels"] |= levels
                continue
            pat = q.get("pattern") if q.get("pattern") in VALID_P else (A[sim]["pattern"] if sim else "P05")
            if pat == "P26":
                pat = "P05"
            d = (q.get("difficulty") or "M")[:1].upper()
            orig.append({"q": (q.get("q") or "").strip(), "pattern": pat, "difficulty": d if d in "EMH" else "M",
                         "similar": sim, "similar_title": A[sim]["title"] if sim else None,
                         "level": "/".join(sorted(levels)), "date": meta["date"], "post": meta["id"],
                         "round": q.get("round") or ""})

    # Collapse near-duplicate originals (same practice problem/pattern and similar wording).
    orig.sort(key=lambda x: x["date"], reverse=True)
    clusters = []
    for x in orig:
        if not x["q"]:
            continue
        tx = tokens(x["q"])
        for c in clusters:
            if c["key"] == (x["similar"] or x["pattern"]):
                inter = len(tx & c["tok"])
                if tx and inter / max(1, len(tx | c["tok"])) >= 0.45:
                    c["n"] += 1
                    c["levels"] |= set(x["level"].split("/"))
                    break
        else:
            clusters.append({**x, "key": x["similar"] or x["pattern"], "tok": tx, "n": 1,
                             "levels": set(x["level"].split("/"))})
    originals = [{k: v for k, v in c.items() if k not in ("key", "tok", "levels")} |
                 {"level": "/".join(sorted(c["levels"]))} for c in clusters]

    lc_reported = sorted(
        ({"slug": s, "mentions": len(e["posts"]), "last": max(e["dates"]), "levels": sorted(e["levels"]),
          "posts": [p for _, p in sorted(zip(e["dates"], e["posts"]), reverse=True)]} for s, e in lc.items()),
        key=lambda x: (-x["mentions"], x["last"]))
    dates = sorted(p["date"] for p in posts.values())
    out = {"n_posts": len(posts), "n_posts_with_questions": len(used_posts), "n_questions": n_q,
           "n_distinct": len(lc_reported) + len(originals),
           "date_from": dates[0], "date_to": dates[-1], "invalid_lc_slugs": bad, "vague_dropped": n_vague,
           "pattern_counts": dict(pc_all), "pattern_counts_recent": dict(pc_recent),
           "lc_reported": lc_reported, "originals": originals}
    json.dump(out, open(ROOT / "out" / "discuss_questions.json", "w"), indent=1)
    print({k: v for k, v in out.items() if k not in ("lc_reported", "originals")},
          "lc problems:", len(lc_reported), "originals:", len(originals))


if __name__ == "__main__":
    main()

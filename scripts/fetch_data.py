#!/usr/bin/env python3
"""Download the third-party data this repository does not redistribute (Python standard library only).

    python3 scripts/fetch_data.py csv [--ref REF]       Google lists from liquidslr/leetcode-company-wise-problems
                                                        -> dsa_ladder/data/gh_*.csv (needed to rebuild the ladder PDFs)
    python3 scripts/fetch_data.py post ID [ID ...]      print LeetCode Discuss posts: title, date, link and text
    python3 scripts/fetch_data.py posts [--limit N]     the most recent Google-tagged Discuss posts (up to 3,000)
                                                        -> dsa_ladder/data/google_discuss_posts.json (for discuss_prep.py)

The design-question posts are rebuilt by sysdesign/collect.py and sysdesign/collect_ml.py. LeetCode's GraphQL API is
public; requests go one at a time and back off on errors (sysdesign/lc.py).
"""
import argparse
import csv
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "dsa_ladder" / "data"
sys.path.insert(0, str(REPO / "sysdesign"))
import lc  # noqa: E402

LISTS = "https://raw.githubusercontent.com/liquidslr/leetcode-company-wise-problems/{ref}/Google/{name}"
# The snapshot the sheets in sheets/ were built from (20 Oct 2026). Use --ref main for the latest lists.
SNAPSHOT = "2b71796266751b4736a7ef180efb6847879166ee"
CSV_FILES = {"1. Thirty Days.csv": "gh_Thirty_Days.csv", "2. Three Months.csv": "gh_Three_Months.csv",
             "3. Six Months.csv": "gh_Six_Months.csv", "4. More Than Six Months.csv": "gh_More_Than_Six_Months.csv",
             "5. All.csv": "gh_All.csv"}
POST_Q = ("query discussPostDetail($topicId: ID!) { ugcArticleDiscussionArticle(topicId: $topicId) "
          "{ title createdAt content } }")


def get_csvs(ref, out):
    out.mkdir(parents=True, exist_ok=True)
    for remote, local in CSV_FILES.items():
        url = LISTS.format(ref=urllib.parse.quote(ref), name=urllib.parse.quote(remote))
        with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "fetch_data.py"}),
                                    timeout=60) as r:
            text = r.read().decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(text)))
        if not rows or "Link" not in rows[0]:
            sys.exit(f"{remote}: unexpected format (no Link column)")
        (out / local).write_text(text)
        print(f"{local}: {len(rows)} problems")


def post(topic_id):
    a = lc.gql(POST_Q, {"topicId": str(topic_id)}, "discussPostDetail")["ugcArticleDiscussionArticle"]
    if not a:
        return None
    return {"id": int(topic_id), "title": a["title"], "createdAt": a["createdAt"], "content": a["content"]}


def print_posts(ids):
    for i, pid in enumerate(ids):
        p = post(pid)
        if i:
            print("\n" + "=" * 100 + "\n")
        if not p:
            print(f"post {pid}: not found (deleted or private)")
            continue
        print(f"{p['title']}\n{p['createdAt'][:10]} · https://leetcode.com/discuss/post/{pid}/\n\n{p['content']}")
        time.sleep(0.3)


def get_posts(limit, out):
    have = {p["id"]: p for p in json.loads(out.read_text())} if out.exists() else {}
    found = []
    for i in range(60):  # LeetCode returns at most 3,000 posts per query (60 pages of 50)
        d = lc.page([], ["google"], i * 50)
        found += [{"id": int(e["node"]["topicId"]), "title": e["node"]["title"], "createdAt": e["node"]["createdAt"],
                   "hits": e["node"].get("hitCount"), "tags": [t["slug"] for t in e["node"]["tags"]]}
                  for e in d["edges"]]
        if not d["pageInfo"]["hasNextPage"] or (limit and len(found) >= limit):
            break
        time.sleep(0.3)
    found = found[:limit] if limit else found
    todo = [p for p in found if p["id"] not in have]
    print(f"{len(found)} posts listed, {len(todo)} to download")
    for n, p in enumerate(todo, 1):
        p["content"] = lc.content(p["id"]) or ""
        have[p["id"]] = p
        if n % 100 == 0 or n == len(todo):
            out.write_text(json.dumps(sorted(have.values(), key=lambda x: x["createdAt"], reverse=True)))
            print(f"  {n}/{len(todo)} saved")
        time.sleep(0.2)
    if not todo:
        out.write_text(json.dumps(sorted(have.values(), key=lambda x: x["createdAt"], reverse=True)))
    print(f"{out.relative_to(REPO) if out.is_relative_to(REPO) else out}: {len(have)} posts")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("csv", help="Google problem lists -> dsa_ladder/data/gh_*.csv")
    c.add_argument("--ref", default=SNAPSHOT, help="git ref of the lists (default: the snapshot the sheets use)")
    c.add_argument("--out", type=Path, default=DATA)
    p = sub.add_parser("post", help="print LeetCode Discuss posts")
    p.add_argument("ids", nargs="+", type=int)
    ps = sub.add_parser("posts", help="Google-tagged posts -> dsa_ladder/data/google_discuss_posts.json")
    ps.add_argument("--limit", type=int, default=0, help="only the N most recent posts")
    ps.add_argument("--out", type=Path, default=DATA / "google_discuss_posts.json")
    a = ap.parse_args()
    if a.cmd == "csv":
        get_csvs(a.ref, a.out)
    elif a.cmd == "post":
        print_posts(a.ids)
    else:
        get_posts(a.limit, a.out)


if __name__ == "__main__":
    main()

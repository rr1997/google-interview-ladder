"""Collect the last 6 months of LeetCode Discuss interview posts for the target companies, keep the ones that talk
about design or AI rounds (HLD, LLD / machine coding, ML system design, GenAI / LLM), and save them for extraction.

    python3 collect.py            -> data/candidates.json, data/posts.json (full text), data/design_posts.json
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import lc

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CUTOFF = "2026-06-03"
COMPANIES = {  # company -> its LeetCode tag (checked: the tag really filters) and title patterns
    "Google": ("google", r"google|alphabet|deepmind"), "Amazon": ("amazon", r"amazon|aws"),
    "Meta": ("facebook", r"\bmeta\b|facebook"), "Apple": ("apple", r"\bapple\b"),
    "Microsoft": ("microsoft", r"microsoft|\bmsft\b"), "Netflix": ("netflix", r"netflix"),
    "Uber": ("uber", r"\buber\b"), "PhonePe": ("phonepe", r"phone\s?pe"), "Flipkart": ("flipkart", r"flipkart"),
    "Atlassian": ("atlassian", r"atlassian"), "Salesforce": ("salesforce", r"salesforce"),
    "Adobe": ("adobe", r"\badobe\b"), "LinkedIn": ("linkedin", r"linked\s?in"),
    "Walmart": ("walmart-labs", r"walmart"), "Swiggy": ("swiggy", r"swiggy"), "Zomato": ("zomato", r"zomato|eternal"),
    "Razorpay": ("razorpay", r"razorpay"), "CRED": ("cred", r"\bcred\b"), "Stripe": ("stripe", r"\bstripe\b"),
    "Airbnb": ("airbnb", r"airbnb"), "Databricks": ("databricks", r"databricks"), "Rippling": ("rippling", r"rippling"),
    "OpenAI": ("openai", r"open\s?ai"), "Anthropic": ("anthropic", r"anthropic"),
}
DESIGN_KEYWORDS = ["system design", "low level design", "high level design", "HLD", "LLD", "machine coding",
                   "design round", "ML system design", "machine learning interview", "GenAI interview", "LLM interview",
                   "AI engineer interview", "applied scientist interview"]
INTERVIEW_TAGS = {"interview", "interview-experience", "interview-question", "onsite", "phone-screen",
                  "online-assessment", "system-design", "machine-learning", "design"}
INTERVIEW_TITLE = re.compile(r"interview|onsite|on-site|phone|screen|round|experience|loop|offer|reject|selected|"
                             r"\bsde\b|\bswe\b|\bl[3-7]\b|\be[3-7]\b|\bic[3-6]\b|\bmts\b|\bsmts\b|design|hld|lld|"
                             r"machine coding|\bml\b|\bai\b|llm|genai|engineer|scientist|questions? asked", re.I)
COMP_ONLY = re.compile(r"\b(?:compensation|offer evaluation|salary|ctc|tc)\b", re.I)
DESIGN_TEXT = re.compile(
    r"system design|high[- ]level design|low[- ]level design|\bhld\b|\blld\b|machine coding|design round|"
    r"object[- ]oriented design|\bood\b|class diagram|design pattern|\bdesign (?:a|an|the)\s+\w+|architecture|"
    r"scalab|ml system design|machine learning system|recommendation system|ranking system|\bllm\b|\brag\b|"
    r"genai|generative ai|embedding|vector (?:db|database)|fine[- ]tun|prompt engineering|transformer", re.I)


def list_query(keywords, tags, label, stats, limit_pages=80):
    found = {}
    for i in range(limit_pages):
        d = lc.page(keywords, tags, i * 50)
        edges = d["edges"]
        old = 0
        for e in edges:
            n = e["node"]
            if n["createdAt"][:10] < CUTOFF:
                old += 1
                continue
            found[int(n["topicId"])] = {"id": int(n["topicId"]), "title": n["title"], "date": n["createdAt"][:10],
                                        "hits": n.get("hitCount"), "tags": [t["slug"] for t in n["tags"]]}
        if not edges or old == len(edges) or not d["pageInfo"]["hasNextPage"]:
            break
        time.sleep(0.25)
    stats[label] = len(found)
    return found


def companies_of(post):
    out = []
    for co, (tag, pat) in COMPANIES.items():
        if tag in post["tags"] or re.search(pat, post["title"], re.I):
            out.append(co)
    return out


def main():
    DATA.mkdir(exist_ok=True)
    stats, cands = {}, {}
    for co, (tag, _) in COMPANIES.items():
        for p in list_query([""], [tag], f"tag:{tag}", stats).values():
            cands.setdefault(p["id"], p)
        print(f"  {co}: tag {stats[f'tag:{tag}']}", flush=True)
        name = co if co not in ("Meta",) else "Meta"
        for p in list_query([name], [], f"kw:{name}", stats, limit_pages=20).values():
            if re.search(COMPANIES[co][1], p["title"], re.I):
                cands.setdefault(p["id"], p)
    for kw in DESIGN_KEYWORDS:
        for p in list_query([kw], [], f"design:{kw}", stats, limit_pages=40).values():
            if companies_of(p):
                cands.setdefault(p["id"], p)
        print(f"  keyword '{kw}': {stats[f'design:{kw}']}", flush=True)
    keep = []
    for p in cands.values():
        p["companies"] = companies_of(p)
        intv = INTERVIEW_TAGS & set(p["tags"]) or INTERVIEW_TITLE.search(p["title"])
        comp_only = "compensation" in p["tags"] and not (INTERVIEW_TAGS - {"design"}) & set(p["tags"]) \
            and COMP_ONLY.search(p["title"]) and not re.search(r"interview|round|design", p["title"], re.I)
        if p["companies"] and intv and not comp_only:
            keep.append(p)
    (DATA / "candidates.json").write_text(json.dumps(sorted(keep, key=lambda x: x["date"], reverse=True), indent=1))
    print(f"candidates: {len(cands)} found, {len(keep)} interview posts for target companies", flush=True)

    have = {}
    if (DATA / "posts.json").exists():
        have = {p["id"]: p for p in json.loads((DATA / "posts.json").read_text()) if p.get("content") is not None}
    todo = [p for p in keep if p["id"] not in have]

    def fetch(p):
        time.sleep(0.15)
        try:
            return {**p, "content": lc.content(p["id"])}
        except Exception as e:  # noqa: BLE001 - keep going, record the failure
            return {**p, "content": None, "error": str(e)[:200]}

    done = 0
    with ThreadPoolExecutor(max_workers=3) as ex:
        for r in ex.map(fetch, todo):
            have[r["id"]] = r
            done += 1
            if done % 100 == 0:
                print(f"  fetched {done}/{len(todo)}", flush=True)
                (DATA / "posts.json").write_text(json.dumps(list(have.values())))
    posts = [have[p["id"]] for p in keep if p["id"] in have]
    (DATA / "posts.json").write_text(json.dumps(posts))
    design = [p for p in posts if p.get("content") and (DESIGN_TEXT.search(p["content"]) or DESIGN_TEXT.search(p["title"]))]
    (DATA / "design_posts.json").write_text(json.dumps(design))
    by_co = {}
    for p in design:
        for c in p["companies"]:
            by_co[c] = by_co.get(c, 0) + 1
    stats.update({"posts_fetched": len(posts), "fetch_errors": sum(1 for p in posts if p.get("content") is None),
                  "design_posts": len(design), "design_by_company": dict(sorted(by_co.items(), key=lambda x: -x[1]))})
    (DATA / "collect_stats.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps({k: stats[k] for k in ("posts_fetched", "fetch_errors", "design_posts", "design_by_company")},
                     indent=1))


if __name__ == "__main__":
    sys.exit(main())

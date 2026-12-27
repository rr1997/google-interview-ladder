"""Second collection for the ML system design and GenAI tracks: the target companies' last-6-month posts had almost
none, so look back 12 months and accept any company, for posts about ML / AI roles and rounds.

    python3 collect_ml.py   -> data/ml_posts.json, work/batch_mNN.jsonl (for extraction with PROMPT_ML.md)
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import lc
from collect import COMPANIES, INTERVIEW_TITLE, companies_of
from prep import BATCH_CHARS, clean

ROOT = Path(__file__).parent
DATA, WORK = ROOT / "data", ROOT / "work"
CUTOFF = "2025-12-03"
KEYWORDS = ["ML system design", "machine learning system design", "ML design round", "machine learning engineer interview",
            "MLE interview", "ML engineer onsite", "applied scientist interview", "data scientist interview",
            "AI engineer interview", "GenAI system design", "LLM system design", "RAG system design",
            "recommendation system design interview", "research engineer interview", "AI/ML interview experience"]
EXTRA_TAGS = ["google", "amazon", "facebook", "microsoft", "apple", "linkedin", "uber", "netflix", "salesforce",
              "adobe", "atlassian", "flipkart", "walmart-labs", "doordash", "pinterest", "snapchat", "tiktok",
              "bytedance", "spotify", "twitter", "instacart", "nvidia", "intuit", "airbnb", "stripe", "databricks"]
TAG_KEYWORDS = ["machine learning", "ML system design", "LLM", "GenAI"]
ML_TITLE = re.compile(r"\bml\b|machine learning|\bmle\b|applied scien|data scien|\bai\b|genai|gen ai|llm|ai/ml|"
                      r"research (?:engineer|scientist)|recommend|ranking", re.I)
ML_TEXT = re.compile(r"ml system design|machine learning system|ml design|recommendation (?:system|engine)|ranking|"
                     r"\bfeatures?\b.*\bmodel|model (?:training|serving|deployment)|precision|recall|\bauc\b|ndcg|"
                     r"a/b test|embedding|\bllm\b|\brag\b|fine[- ]tun|retrieval|vector (?:db|database|search)|"
                     r"transformer|genai|generative ai|prompt", re.I)


def gather(stats):
    found = {}

    def run(keywords, tags, label, pages):
        n = 0
        for i in range(pages):
            d = lc.page(keywords, tags, i * 50)
            edges, old = d["edges"], 0
            for e in edges:
                x = e["node"]
                if x["createdAt"][:10] < CUTOFF:
                    old += 1
                    continue
                p = {"id": int(x["topicId"]), "title": x["title"], "date": x["createdAt"][:10],
                     "tags": [t["slug"] for t in x["tags"]]}
                if INTERVIEW_TITLE.search(p["title"]) and (ML_TITLE.search(p["title"]) or tags):
                    found.setdefault(p["id"], p)
                    n += 1
            if not edges or old == len(edges) or not d["pageInfo"]["hasNextPage"]:
                break
            time.sleep(0.25)
        stats[label] = n

    for kw in KEYWORDS:
        run([kw], [], f"kw:{kw}", 30)
        print(f"  keyword '{kw}': {stats[f'kw:{kw}']}", flush=True)
    for tag in EXTRA_TAGS:
        for kw in TAG_KEYWORDS:
            run([kw], [tag], f"tag:{tag}:{kw}", 6)
        print(f"  tag {tag}: {sum(stats[f'tag:{tag}:{k}'] for k in TAG_KEYWORDS)}", flush=True)
    return found


def main():
    stats = {}
    found = gather(stats)
    seen = {p["id"] for p in json.loads((DATA / "posts.json").read_text())}
    todo = [p for p in found.values() if p["id"] not in seen]
    print(f"ML/AI candidates: {len(found)}; new (not in the 6-month set): {len(todo)}", flush=True)

    def fetch(p):
        time.sleep(0.15)
        try:
            return {**p, "content": lc.content(p["id"])}
        except Exception as e:  # noqa: BLE001
            return {**p, "content": None, "error": str(e)[:200]}

    with ThreadPoolExecutor(max_workers=3) as ex:
        posts = list(ex.map(fetch, todo))
    keep = []
    for p in posts:
        text = p.get("content") or ""
        if len(text) >= 200 and ML_TEXT.search(text):
            p["companies"] = companies_of(p) or [next((t.title() for t in p["tags"] if t in EXTRA_TAGS), "Other")]
            keep.append(p)
    (DATA / "ml_posts.json").write_text(json.dumps(keep))
    rows = sorted(({"id": p["id"], "date": p["date"], "companies": p["companies"], "title": p["title"],
                    "text": clean(p["content"])} for p in keep), key=lambda x: x["date"], reverse=True)
    for f in WORK.glob("batch_m*.jsonl"):
        f.unlink()
    batches, cur, size = [], [], 0
    for x in rows:
        n = len(x["text"]) + len(x["title"]) + 150
        if cur and size + n > BATCH_CHARS:
            batches.append(cur)
            cur, size = [], 0
        cur.append(x)
        size += n
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches, 1):
        with open(WORK / f"batch_m{i:02d}.jsonl", "w") as f:
            for x in b:
                f.write(json.dumps(x) + "\n")
    stats.update({"fetched": len(posts), "kept": len(keep), "batches": len(batches)})
    (DATA / "collect_ml_stats.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps({k: stats[k] for k in ("fetched", "kept", "batches")}))


if __name__ == "__main__":
    sys.exit(main())

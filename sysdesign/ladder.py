"""Turn data/topics.json into the system design and AI ladder: per-track ladders (basic to advanced), a 30-day plan
of daily 2-hour learning sessions, a concepts checklist, and a PDF.

    python3 ladder.py [--start 2026-12-04] [--days 30]   -> data/plan.json, out/ladder.html, ../sheets/System_Design_AI_Ladder.pdf
"""
import argparse
import collections
import re
import datetime as dt
import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA, OUT = ROOT / "data", ROOT / "out"
PDF = ROOT.parent / "sheets" / "System_Design_AI_Ladder.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
TRACKS = ("HLD", "LLD", "MLSD", "GenAI")
TRACK_NAME = {"HLD": "High-level design", "LLD": "Low-level design / machine coding", "MLSD": "ML system design",
              "GenAI": "GenAI / LLM system design", "Concepts": "Concepts asked in design rounds"}
TARGET = {"HLD": 12, "LLD": 9, "MLSD": 4, "GenAI": 5}  # sessions per 30 days; shortfalls go to the other tracks
TIER = {"E": 1, "M": 2, "H": 3}
E = html.escape


TARGETS = {"Google", "Amazon", "Meta", "Apple", "Microsoft", "Netflix", "Uber", "PhonePe", "Flipkart", "Atlassian",
           "Salesforce", "Adobe", "LinkedIn", "Walmart", "Swiggy", "Zomato", "Razorpay", "CRED", "Stripe", "Airbnb",
           "Databricks", "Rippling", "OpenAI", "Anthropic"}


def rank(t):
    """Topics asked at least twice come first (easy/medium before hard, most asked first). One-offs come last: those
    from the target companies first, and meatier (harder) problems before trivial ones."""
    asked = t["count"] >= 2
    group = 0 if asked and t["difficulty"] != "H" else 1 if asked else 2
    neg_date = -int(t["latest"].replace("-", "") or 0)
    if group < 2:
        return (group, -t["count"], -t["n_companies"], neg_date)
    target = 0 if TARGETS & set(t["companies"]) else 1
    return (group, target, -TIER[t["difficulty"]], neg_date)


def base(t):
    return re.sub(r"\s*\((?:LLD|HLD)\)\s*$", "", t["topic"]).lower()


def ladder(topics, track):
    return sorted((t for t in topics if t["track"] == track), key=rank)


def plan(topics, days):
    pools = {tr: ladder(topics, tr) for tr in TRACKS}
    scale = days / sum(TARGET.values())
    quota = {tr: min(len(pools[tr]), round(TARGET[tr] * scale)) for tr in TRACKS}
    while sum(quota.values()) < days and any(quota[tr] < len(pools[tr]) for tr in TRACKS):
        tr = max((t for t in TRACKS if quota[t] < len(pools[t])), key=lambda t: TARGET[t] / (quota[t] + 1))
        quota[tr] += 1
    while sum(quota.values()) > days:
        quota[max(TRACKS, key=lambda t: quota[t] / TARGET[t])] -= 1
    queues = {tr: list(pools[tr][:quota[tr]]) for tr in TRACKS}
    seq, used, last = [], collections.Counter(), []
    order = ["HLD", "LLD", "GenAI", "MLSD"]
    while len(seq) < sum(quota.values()):
        cands = [tr for tr in order if queues[tr]]
        ok = [tr for tr in cands if not (len(last) >= 2 and last[-1] == last[-2] == tr)] or cands
        tr = min(ok, key=lambda t: (used[t] / max(quota[t], 1), order.index(t)))
        q = queues[tr]
        i = next((k for k, t in enumerate(q) if not seq or base(t) != base(seq[-1])), 0)  # no same system twice in a row
        seq.append(q.pop(i))
        used[tr] += 1
        last.append(tr)
    return seq, quota


def companies_text(t, n=6):
    items = list(t["companies"].items())
    more = len(items) - n
    return ", ".join(f"{c} ({k})" if k > 1 else c for c, k in items[:n]) + (f" +{more} more" if more > 0 else "")


def post_links(t, n=4):
    return " ".join(f'<a href="https://leetcode.com/discuss/post/{p}">{p}</a>' for p in t["post_ids"][-n:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-04")
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    topics = json.loads((DATA / "topics.json").read_text())
    stats = json.loads((ROOT / "work" / "prep_summary.json").read_text())
    ml_file = DATA / "collect_ml_stats.json"
    ml_kept = json.loads(ml_file.read_text()).get("kept", 0) if ml_file.exists() else 0
    seq, quota = plan(topics, a.days)
    start = dt.date.fromisoformat(a.start)
    days = [{"day": i + 1, "date": (start + dt.timedelta(days=i)).isoformat(), "track": t["track"], "topic": t["topic"],
             "difficulty": t["difficulty"], "count": t["count"], "companies": t["companies"], "focus": t["focus"][:8],
             "follow_ups": t["follow_ups"][:6], "samples": t["samples"][:4], "post_ids": t["post_ids"]}
            for i, t in enumerate(seq)]
    (DATA / "plan.json").write_text(json.dumps({"start": a.start, "quota": quota, "days": days}, indent=1))

    n_q = sum(t["count"] for t in topics)
    rows = []
    for d in days:
        t = next(x for x in topics if x["topic"] == d["topic"] and x["track"] == d["track"])
        weekday = dt.date.fromisoformat(d["date"]).strftime("%a %d %b")
        rows.append(f"""<tr><td class="c">{d['day']}<br><span class="muted">{weekday}</span></td>
          <td><span class="tag {d['track']}">{d['track']}</span> <b>{E(d['topic'])}</b> <span class="muted">· {d['difficulty']}</span>
          <div class="muted">Asked {t['count']}x: {E(companies_text(t))}</div>
          <div class="sm"><b>Interviewers probed:</b> {E('; '.join(t['focus'][:7]) or '-')}</div>
          {f'<div class="sm"><b>Real follow-ups:</b> {E(" | ".join(t["follow_ups"][:3]))}</div>' if t['follow_ups'] else ''}
          <div class="sm"><b>As asked:</b> {E(t['samples'][0]['q'] or '')} <span class="muted">({E(t['samples'][0]['company'])}, {t['samples'][0]['date']})</span></div>
          </td><td class="c">&#9744;</td></tr>""")
    sections = []
    for tr in TRACKS + ("Concepts",):
        lad = ladder(topics, tr) if tr != "Concepts" else sorted([t for t in topics if t["track"] == "Concepts"],
                                                                 key=lambda t: -t["count"])
        if not lad:
            continue
        trs = "".join(f"""<tr><td class="c">{i}</td><td><b>{E(t['topic'])}</b> <span class="muted">· {t['difficulty']}</span>
            <div class="sm">{E('; '.join(t['focus'][:8]))}</div>
            <div class="sm muted">{E((t['samples'][0]['q'] or '')[:220])}</div></td>
            <td class="c">{t['count']}</td><td class="sm">{E(companies_text(t, 5))}</td><td class="c sm">{t['latest']}</td>
            <td class="sm">{post_links(t)}</td></tr>""" for i, t in enumerate(lad, 1))
        sections.append(f"""<h2>{E(TRACK_NAME[tr])} <span class="muted">({len(lad)} topics, {sum(t['count'] for t in lad)} questions)</span></h2>
          <table class="lad"><thead><tr><th>#</th><th>Topic · what interviewers probed · as asked</th><th>Asked</th>
          <th>Companies</th><th>Latest</th><th>Posts</th></tr></thead><tbody>{trs}</tbody></table>""")
    by_co = stats["by_company"]
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>System Design and AI Ladder</title><style>
      body {{ font: 11px/1.4 -apple-system, Helvetica, Arial, sans-serif; color: #1d1d1f; margin: 28px; }}
      h1 {{ font-size: 22px; margin: 0 0 4px; }} h2 {{ font-size: 15px; margin: 22px 0 8px; page-break-after: avoid; }}
      .muted {{ color: #6e6e73; }} .sm {{ font-size: 10px; margin-top: 2px; }} .c {{ text-align: center; }}
      table {{ border-collapse: collapse; width: 100%; }} th, td {{ border-bottom: 1px solid #e5e5ea; padding: 5px 6px; vertical-align: top; }}
      th {{ text-align: left; background: #f5f5f7; font-size: 10px; }} tr {{ page-break-inside: avoid; }}
      .tag {{ font-size: 9px; padding: 1px 5px; border-radius: 4px; color: #fff; }}
      .HLD {{ background: #0a84ff; }} .LLD {{ background: #30a14e; }} .MLSD {{ background: #bf5af2; }} .GenAI {{ background: #ff9f0a; }}
      a {{ color: #0a66c2; text-decoration: none; }} .box {{ background: #f5f5f7; padding: 10px 12px; border-radius: 8px; }}
    </style></head><body>
    <h1>System design and AI interview ladder</h1>
    <div class="muted">Real questions from {stats['posts']} LeetCode Discuss interview reports at the 24 target companies,
      {stats['date_from']} to {stats['date_to']}, plus {ml_kept} ML/AI-role reports from any company over the last 12 months
      (used only for the ML system design and GenAI tracks, which the 6-month set barely covered) ·
      {n_q} design/AI questions · {len(topics)} topics</div>
    <p class="box">Companies (posts): {E(', '.join(f'{c} {n}' for c, n in by_co.items()))}.<br>
      Each day is one 2-hour voice learning session in the interview room: a mentor and you build the design together,
      step by step, then you get study notes. Ladders go from basic to advanced inside each track; the plan interleaves
      tracks ({', '.join(f'{k} {v}' for k, v in quota.items())} sessions).</p>
    <h2>30-day plan (one session a day, starting {start.strftime('%a %d %b %Y')})</h2>
    <table><thead><tr><th>Day</th><th>Session: topic, where it was asked, what interviewers probed</th><th>Done</th></tr></thead>
    <tbody>{''.join(rows)}</tbody></table>
    {''.join(sections)}
    </body></html>"""
    OUT.mkdir(exist_ok=True)
    src = OUT / "ladder.html"
    src.write_text(page)
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={PDF}",
                    src.as_uri()], check=True, capture_output=True, timeout=120)
    print(f"plan: {quota}; days: {len(days)}; PDF: {PDF}")
    for d in days[:10]:
        print(f"  Day {d['day']:>2} {d['date']} {d['track']:5} {d['topic']} ({d['count']}x)")


if __name__ == "__main__":
    sys.exit(main())

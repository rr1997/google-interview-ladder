"""Build the Google L4/L5 LeetCode ladder as HTML, then print it to PDF with headless Chrome."""
import collections
import datetime
import html
import json
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from model import PATTERNS, PNAME, RUNGS, all_problems

ROOT = Path(__file__).parent
OUT = ROOT / "out"
SHEETS = ROOT.parent / "sheets"  # finished PDFs live here
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DATE = datetime.date.today().strftime("%d %b %Y")
LC_CHECKED = "26 Nov 2026"  # when LeetCode's own Google-tag count was read
TRACKED = True  # build() turns this off when lc_problems_meta.json has no solved/attempted status
PROGRESS_NOTE = """<li><b>Problem data and your progress.</b> Difficulty, acceptance rate, topic tags, Premium status and your
solved/attempted status were read from LeetCode's problem list API in your signed-in Chrome session.</li>"""
PROBLEM_NOTE = """<li><b>Problem data.</b> Difficulty, acceptance rate, topic tags and Premium status come from LeetCode's
problem list API.</li>"""

STAGES = {1: "Stage 1 · Foundations", 2: "Stage 2 · Core structures", 3: "Stage 3 · Graphs",
          4: "Stage 4 · Dynamic programming", 5: "Stage 5 · Specialised", 6: "Not part of the ladder"}
SHORT = {"P05": "Strings / Matrix / Sim.", "P06": "Stack / Monotonic", "P09": "Trees", "P10": "Heap",
         "P11": "Intervals / Sweep", "P15": "Graphs BFS/DFS", "P18": "Shortest Path / Adv. Graph",
         "P20": "DP II: 2-D / Knapsack", "P21": "DP III: Advanced", "P23": "Math / Geometry / Games",
         "P25": "Adv. DS / String Algos", "P26": "SQL / JS / Other"}
PINFO = {k: dict(name=n, stage=s, cue=c, idea=i) for k, n, s, c, i in PATTERNS}
RUNG_INFO = {k: dict(name=n, lo=lo, hi=hi) for k, n, lo, hi in RUNGS}
OBVIOUS = re.compile(r"tree|graph|linked list|list node|interval|window|stack|queue|heap|trie|binary search|"
                     r"subarray sum|prefix|palindrom|bit|matrix|grid|island|path|sort|design|implement|"
                     r"calendar|meeting|union|topolog|course|subsets|permutation|combination|parenthes|"
                     r"word search|dijkstra|kth|median|range sum|iterator|sum query", re.I)


def rung_range(lo, hi):
    if lo == 0:
        return f"below {hi}"
    return f"{lo}+" if hi > 9000 else f"{lo}–{hi - 1}"


def esc(s):
    return html.escape(str(s), quote=True)


def plink(p):
    return f'<a href="https://leetcode.com/problems/{p["slug"]}/">{esc(p["title"])}</a>'


def badges(p):
    b = []
    if p["paid"]:
        b.append('<span class="bd prem">Premium</span>')
        if p.get("freeLink"):
            b.append(f'<a class="bd free" href="{esc(p["freeLink"])}">free copy</a>')
    if p["blind75"]:
        b.append('<span class="bd b75">Blind 75</span>')
    elif p["nc150"]:
        b.append('<span class="bd nc">NC 150</span>')
    return " ".join(b)


def recent(p):
    if p["r30"]:
        return '<span class="rc r30">30d</span>'
    if p["r90"]:
        return '<span class="rc r90">3m</span>'
    if p["r180"]:
        return '<span class="rc r180">6m</span>'
    return ""


def you(p):
    return {"SOLVED": '<span class="yes">✓</span>', "ATTEMPTED": '<span class="try">◐</span>'}.get(p["status"], "")


YOU_HEAD = '<th class="c-you">You</th>'


def you_cell(p):
    return f'<td class="c-you">{you(p)}</td>' if TRACKED else ""


def rating(p):
    return f'<span class="est">~{p["rating"]}</span>' if p["est"] else str(p["rating"])


def freq(p):
    w = max(2, min(100, p["freq"]))
    return f'<span class="fb"><i style="width:{w:.0f}%"></i></span><span class="fv">{p["freq"]:.0f}</span>'


COLS = {
    "box": ("", lambda p, i: '<span class="cb"></span>', "c-box"),
    "n": ("", lambda p, i: str(i), "c-n"),
    "id": ("#", lambda p, i: str(p["id"]), "c-id"),
    "title": ("Problem", lambda p, i: f'{plink(p)} {badges(p)}', "c-title"),
    "diff": ("Level", lambda p, i: f'<span class="d {p["difficulty"][0]}">{p["difficulty"]}</span>', "c-diff"),
    "rating": ("Rating", lambda p, i: rating(p), "c-rating"),
    "pattern": ("Pattern", lambda p, i: esc(SHORT.get(p["pattern"], PNAME[p["pattern"]])), "c-pat"),
    "freq": ("Google freq.", lambda p, i: freq(p), "c-freq"),
    "recent": ("Recent", lambda p, i: recent(p), "c-rec"),
    "you": ("You", lambda p, i: you(p), "c-you"),
}


def table(probs, cols, start=1):
    cols = [c for c in cols if c != "you" or TRACKED]
    head = "".join(f'<th class="{COLS[c][2]}">{COLS[c][0]}</th>' for c in cols)
    body = []
    for i, p in enumerate(probs, start):
        cls = ' class="done"' if p["status"] == "SOLVED" else ""
        body.append(f"<tr{cls}>" + "".join(f'<td class="{COLS[c][2]}">{COLS[c][1](p, i)}</td>' for c in cols) + "</tr>")
    return f'<table class="t"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def solved_count(ps):
    return sum(p["status"] == "SOLVED" for p in ps)


# ---------------------------------------------------------------- selections
def core_track(algo, target=280):
    by = collections.defaultdict(list)
    for p in algo:
        if p["rating"] >= 1230 or p["blind75"] or p["nc150"]:
            by[p["pattern"]].append(p)
    total_f = sum(p["freq"] for ps in by.values() for p in ps)
    picks = {}
    for k, ps in by.items():
        share = sum(p["freq"] for p in ps) / total_f
        q = max(6, min(22, round(share * target)))
        ranked = sorted(ps, key=lambda p: -(p["freq"] * (0.6 if p["paid"] else 1.0)))
        picks[k] = sorted(ranked[:q], key=lambda p: p["rating"])
    return picks


def drills(algo, core_slugs, sets=12, size=10, seed=7):
    pool = [p for p in algo if p["slug"] not in core_slugs and not p["paid"] and p["freq"] >= 12
            and 1350 <= p["rating"] < 2350 and not OBVIOUS.search(p["title"])
            and p["pattern"] not in ("P26",)]
    pool.sort(key=lambda p: p["rating"])
    band = len(pool) / sets
    rng = random.Random(seed)
    out = []
    used = set()
    for s in range(sets):
        chunk = [p for p in pool[int(s * band): int((s + 1) * band)] if p["slug"] not in used]
        by = collections.defaultdict(list)
        for p in sorted(chunk, key=lambda p: -p["freq"]):
            by[p["pattern"]].append(p)
        order = sorted(by, key=lambda k: -by[k][0]["freq"])
        pick = []
        while len(pick) < size and any(by.values()):
            for k in order:
                if by[k] and len(pick) < size:
                    pick.append(by[k].pop(0))
        rng.shuffle(pick)
        used.update(p["slug"] for p in pick)
        out.append(pick)
    return out


# ---------------------------------------------------------------- sections
def cover(probs, algo, disc, n_core):
    n = len(probs)
    diff = collections.Counter(p["difficulty"] for p in probs)
    solved = solved_count(probs)
    recent = sum(1 for p in probs if p["r30"] or p["r90"] or p["r180"])
    last_kpi = (f'<div class="kpi"><b>{solved}</b><span>of these you have already solved ({solved / n:.0%})</span></div>'
                if TRACKED else
                f'<div class="kpi"><b>{recent}</b><span>tagged for Google in the last 6 months</span></div>')
    sources = ("Problem data, your progress and interview posts: leetcode.com via your Chrome session" if TRACKED
               else "Problem data and interview posts: leetcode.com")
    disc_line = ""
    if disc:
        disc_line = (f'<div class="kpi"><b>{disc["n_distinct"]:,}</b><span>distinct coding questions from '
                     f'{disc["n_posts_with_questions"]:,} Google L4/L5 interview posts</span></div>')
    return f"""
<section class="cover">
  <div class="kicker">LeetCode · Google · L4 / L5</div>
  <h1 class="title">The Google Problem Ladder</h1>
  <p class="sub">Every LeetCode problem tagged “Google”, plus the questions people reported from their Google L4/L5
  interviews, arranged from easy to hard and grouped by pattern, so you build problem-solving skill and pattern
  recognition one step at a time.</p>
  <div class="kpis">
    <div class="kpi"><b>{n:,}</b><span>Google-tagged problems ({diff['Easy']} easy · {diff['Medium']} medium · {diff['Hard']} hard)</span></div>
    {disc_line}
    <div class="kpi"><b>25</b><span>patterns, ordered so each builds on the last</span></div>
    <div class="kpi"><b>7</b><span>difficulty rungs, from warm-up to stretch</span></div>
    <div class="kpi"><b>{n_core}</b><span>problems in the core track: the most-asked ones for every pattern</span></div>
    {last_kpi}
  </div>
  <p class="meta">Built {DATE} · Google list: LeetCode company tag (public snapshot of 20 Oct 2026) · {sources}
  · Difficulty ratings: zerotrac contest ratings · Pattern labels: NeetCode roadmap + LeetCode topic tags.</p>
</section>"""


def toc(entries):
    rows = "".join(
        f'<tr class="lv{lv}"><td><a href="#{aid}">{esc(t)}</a></td><td class="pg">{pg or ""}</td></tr>'
        for lv, t, aid, pg in entries)
    return f'<section class="toc"><h1 class="np">Contents</h1><table class="tocT">{rows}</table></section>'


def how_to(algo):
    rungs = "".join(
        f'<tr><td><b>{k}</b></td><td>{esc(v["name"])}</td><td>{rung_range(v["lo"], v["hi"])}</td>'
        f'<td>{sum(p["rung"] == k for p in algo)}</td></tr>' for k, v in RUNG_INFO.items())
    return f"""
<section id="howto"><h1>How to climb this ladder</h1>
<div class="cols2">
<div>
<h3>The plan</h3>
<ol class="plan">
<li><b>Learn the patterns (Part A, stages 1–2).</b> For each pattern, read its “recognise when” cue, then solve the
first problems slowly. After each one, write one line: <i>signal → technique → pitfall</i>.</li>
<li><b>Deepen (Part A, stages 3–5).</b> Same routine for graphs, dynamic programming, design and advanced data
structures.</li>
<li><b>Train recognition (Part B).</b> Mixed sets with the pattern hidden. Give yourself 3 minutes to name the pattern
before you code, then check the answer key.</li>
<li><b>Interview mode (Parts C and D).</b> Questions people were asked in Google L4/L5 loops and problems tagged in the
last 30 days. Solve them under a 45-minute timer, talking aloud, with tests and complexity.</li>
<li><b>Build volume (Part E).</b> Climb the complete list rung by rung. Inside a rung, problems are grouped by
pattern and sorted from easiest to hardest.</li>
</ol>
<h3>Daily routine</h3>
<ul>
<li>2 new problems + 1 review. Timebox: easy 20 min, medium 35–45 min, hard 60 min.</li>
<li>Stuck at the timebox? Read a hint or the editorial, then re-solve from a blank editor the next day. Review again
after 3 and 7 days.</li>
<li>Keep a pattern journal: the cue in the problem statement that should have pointed you to the pattern.</li>
</ul>
<h3>L4 vs L5 (what candidates report)</h3>
<ul>
<li><b>L4:</b> steady on mediums (rungs R3–R4) in about 35 minutes with clean code, edge cases and complexity; some
R5 problems.</li>
<li><b>L5:</b> comfortable through R5–R6, handles follow-ups (scale, streaming, memory limits) and open-ended
“implement this class” questions. Expect system design rounds too, which this ladder does not cover.</li>
</ul>
</div>
<div>
<h3>The rungs</h3>
<table class="mini"><thead><tr><th>Rung</th><th>Name</th><th>Rating</th><th>Problems</th></tr></thead>
<tbody>{rungs}</tbody></table>
<p class="note"><b>Rating</b> is the zerotrac contest rating (an Elo-style score; 1500 ≈ an average contest medium).
A <span class="est">~</span> marks an estimate from LeetCode's difficulty and acceptance rate, used for problems that
never appeared in a contest.</p>
<h3>Legend</h3>
<table class="mini legend"><tbody>
<tr><td><span class="cb"></span></td><td>Tick it off when solved without help</td></tr>
<tr><td><span class="fb"><i style="width:64%"></i></span></td><td>Google frequency score (0–100) from LeetCode's company tag</td></tr>
<tr><td><span class="rc r30">30d</span> <span class="rc r90">3m</span> <span class="rc r180">6m</span></td><td>Tagged for Google in the last 30 days / 3 months / 6 months</td></tr>
{'<tr><td><span class="yes">✓</span> <span class="try">◐</span></td><td>You already solved / attempted it on LeetCode</td></tr>' if TRACKED else ''}
<tr><td><span class="bd prem">Premium</span></td><td>Needs LeetCode Premium (some have a free copy elsewhere)</td></tr>
<tr><td><span class="bd b75">Blind 75</span> <span class="bd nc">NC 150</span></td><td>Also in the Blind 75 / NeetCode 150 lists</td></tr>
</tbody></table>
</div></div>
</section>"""


def pattern_guide(algo):
    by = collections.defaultdict(list)
    for p in algo:
        by[p["pattern"]].append(p)
    rows, cur = [], None
    for k, n, s, c, i in PATTERNS:
        if s == 6:
            continue
        if s != cur:
            rows.append(f'<tr class="stg"><td colspan="5">{STAGES[s]}</td></tr>')
            cur = s
        ps = by[k]
        sv = f'<br><span class="sm">{solved_count(ps)} solved</span>' if TRACKED else ""
        rows.append(f'<tr><td class="pk">{k[1:]}</td><td><b>{esc(n)}</b></td><td>{esc(c)}</td><td>{esc(i)}</td>'
                    f'<td class="num">{len(ps)}{sv}</td></tr>')
    return f"""
<section id="patterns"><h1>The 25 patterns</h1>
<p class="lead">Learn them in this order: each stage uses the ones before it. The cue column is what to look for in a
problem statement; the idea column is the move that usually works.</p>
<table class="guide"><thead><tr><th>#</th><th>Pattern</th><th>Recognise when…</th><th>Core idea</th><th>Google<br>problems</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></section>"""


def heatmap(algo):
    rk = [k for k, *_ in RUNGS]
    cnt = collections.Counter((p["pattern"], p["rung"]) for p in algo)
    sol = collections.Counter((p["pattern"], p["rung"]) for p in algo if p["status"] == "SOLVED")
    mx = max(cnt.values())
    head = "".join(f"<th>{k}</th>" for k in rk)
    rows = []
    for k, n, s, *_ in PATTERNS:
        if s == 6:
            continue
        cells = []
        for r in rk:
            c = cnt[(k, r)]
            a = 0.08 + 0.75 * (c / mx) ** 0.6 if c else 0
            txt = f'{c}<span class="sv">{sol[(k, r)] or ""}</span>' if c else ""
            cells.append(f'<td style="background:rgba(26,115,232,{a:.2f})">{txt}</td>')
        tot = sum(cnt[(k, r)] for r in rk)
        sv = f'<td class="num">{sum(sol[(k, r)] for r in rk)}</td>' if TRACKED else ""
        rows.append(f'<tr><td class="hn">{esc(n)}</td>{"".join(cells)}<td class="num">{tot}</td>{sv}</tr>')
    lead = (" The small green number is how many you have already solved." if TRACKED else "")
    sv_head = "<th>Solved</th>" if TRACKED else ""
    return f"""
<section id="map"><h1>Your map: pattern × rung</h1>
<p class="lead">How many Google problems sit in each cell.{lead} Aim to fill each row from left to right before
moving to the next stage.</p>
<table class="heat"><thead><tr><th>Pattern</th>{head}<th>Total</th>{sv_head}</tr></thead>
<tbody>{"".join(rows)}</tbody></table></section>"""


def part_a(picks):
    n = sum(len(v) for v in picks.values())
    out = [f"""<section id="partA"><h1>Part A · Core track ({n} problems)</h1>
<p class="lead">The most frequently asked Google problems for each pattern, in learning order. Inside each pattern they
go from easiest to hardest. Finish a pattern before starting the next. Premium problems are kept only when they are
asked very often.</p>"""]
    i = 1
    cur = None
    for k, n_, s, c, idea in PATTERNS:
        if k not in picks:
            continue
        if s != cur:
            out.append(f'<h2 class="stage">{STAGES[s]}</h2>')
            cur = s
        ps = picks[k]
        sv = f" · {solved_count(ps)} solved" if TRACKED else ""
        out.append(f'<div class="pat" id="A-{k}"><h3>{k[1:]} · {esc(n_)} <span class="cnt">{len(ps)} problems'
                   f'{sv}</span></h3><p class="cue"><b>Recognise when:</b> {esc(c)} '
                   f'<b>Idea:</b> {esc(idea)}</p>')
        out.append(table(ps, ["box", "n", "id", "title", "diff", "rating", "freq", "recent", "you"], i))
        out.append("</div>")
        i += len(ps)
    out.append("</section>")
    return "\n".join(out)


def part_b(sets):
    out = [f"""<section id="partB"><h1>Part B · Pattern-recognition drills</h1>
<p class="lead">{len(sets)} mixed sets of {len(sets[0])} Google problems, from easier to harder. They are not in Part A,
their titles do not give the pattern away, and they are shuffled. For each one, write down the pattern within 3
minutes, then solve it. Check yourself against the answer key at the end of this part.</p>"""]
    i = 1
    for s, ps in enumerate(sets, 1):
        lo, hi = min(p["rating"] for p in ps), max(p["rating"] for p in ps)
        out.append(f'<div class="drill"><h3>Set {s} <span class="cnt">ratings {lo}–{hi}</span></h3>')
        out.append(table(ps, ["box", "n", "id", "title", "diff", "rating", "freq", "you"], i))
        out.append("</div>")
        i += len(ps)
    out.append('<h2 id="partB-key">Answer key</h2><div class="keycols">')
    i = 1
    for s, ps in enumerate(sets, 1):
        items = "".join(f'<li><b>{i + j}.</b> {esc(PNAME[p["pattern"]])}</li>' for j, p in enumerate(ps))
        out.append(f'<div class="keyset"><b>Set {s}</b><ul>{items}</ul></div>')
        i += len(ps)
    out.append("</div></section>")
    return "\n".join(out)


def part_c(disc, P):
    if not disc:
        return ""
    out = [f"""<section id="partC"><h1>Part C · Asked in Google L4/L5 interviews</h1>
<p class="lead">Source: {disc["n_posts"]:,} Google L4/L5 interview posts on LeetCode Discuss ({disc["date_from"]} to
{disc["date_to"]}), of which {disc["n_posts_with_questions"]:,} describe at least one coding question. C1 lists LeetCode problems people named or linked, easiest first within each pattern.
C2 lists Google-style questions that are not on LeetCode, each with the closest LeetCode problem to practise.</p>"""]
    pa, pr = disc["pattern_counts"], disc["pattern_counts_recent"]
    ta, tr = sum(pa.values()), sum(pr.values())
    bars = []
    for k in sorted(pa, key=lambda k: -pa[k]):
        a, r = pa[k] / ta, pr.get(k, 0) / max(1, tr)
        bars.append(f'<tr><td class="bn">{esc(PNAME[k])}</td><td class="bb"><span class="bar"><i style="width:{min(100, a / 0.14 * 100):.0f}%"></i></span></td>'
                    f'<td class="num">{a:.1%}</td><td class="bb"><span class="bar r"><i style="width:{min(100, r / 0.14 * 100):.0f}%"></i></span></td>'
                    f'<td class="num">{r:.1%}</td></tr>')
    out.append(f'<h2 id="partC-mix">What interviewers asked, by pattern</h2><p class="lead">Share of the {ta:,} reported coding '
               f'questions by main pattern, all years vs. 2025–26 ({tr:,} questions). Use it to weight your practice.</p>'
               f'<table class="mix"><thead><tr><th>Pattern</th><th>All years</th><th></th><th>2025–26</th><th></th></tr></thead>'
               f'<tbody>{"".join(bars)}</tbody></table>')
    lc = [x for x in disc["lc_reported"] if x["slug"] in P and P[x["slug"]]["pattern"] != "P26"]
    top = [x for x in lc if x["mentions"] >= 2][:40]
    if top:
        trs = "".join(
            f'<tr{" class=done" if P[x["slug"]]["status"] == "SOLVED" else ""}><td class="c-box"><span class="cb"></span></td>'
            f'<td class="c-n">{i}</td><td class="c-id">{P[x["slug"]]["id"]}</td><td class="c-title">{plink(P[x["slug"]])} {badges(P[x["slug"]])}</td>'
            f'<td class="c-diff"><span class="d {P[x["slug"]]["difficulty"][0]}">{P[x["slug"]]["difficulty"]}</span></td>'
            f'<td class="c-rating">{rating(P[x["slug"]])}</td><td class="c-pat">{esc(SHORT.get(P[x["slug"]]["pattern"], PNAME[P[x["slug"]]["pattern"]]))}</td>'
            f'<td class="num">{x["mentions"]}</td><td class="c-date">{x["last"]}</td>{you_cell(P[x["slug"]])}</tr>'
            for i, x in enumerate(top, 1))
        out.append(f'<h2 id="partC0">Most reported ({len(top)})</h2><p class="lead">LeetCode problems named in two or more '
                   f'Google L4/L5 interview posts.</p><table class="t"><thead><tr><th class="c-box"></th><th class="c-n"></th>'
                   f'<th class="c-id">#</th><th>Problem</th><th class="c-diff">Level</th><th class="c-rating">Rating</th>'
                   f'<th class="c-pat">Pattern</th><th class="num">Posts</th><th class="c-date">Latest</th>{YOU_HEAD if TRACKED else ""}'
                   f'</tr></thead><tbody>{trs}</tbody></table>')
    out.append(f'<h2 id="partC1">C1 · LeetCode problems reported in interviews ({len(lc)})</h2>')
    by = collections.defaultdict(list)
    for x in lc:
        by[P[x["slug"]]["pattern"]].append(x)
    for k, n_, s, *_ in PATTERNS:
        if not by.get(k):
            continue
        xs = sorted(by[k], key=lambda x: (P[x["slug"]]["rating"], -x["mentions"]))
        rows = []
        for x in xs:
            p = P[x["slug"]]
            posts = ", ".join(f'<a href="https://leetcode.com/discuss/post/{pid}/">{j + 1}</a>'
                              for j, pid in enumerate(x["posts"][:4]))
            rows.append(f'<tr{" class=done" if p["status"] == "SOLVED" else ""}><td class="c-box"><span class="cb"></span></td>'
                        f'<td class="c-id">{p["id"]}</td><td class="c-title">{plink(p)} {badges(p)}</td>'
                        f'<td class="c-diff"><span class="d {p["difficulty"][0]}">{p["difficulty"]}</span></td>'
                        f'<td class="c-rating">{rating(p)}</td><td class="num">{x["mentions"]}</td>'
                        f'<td class="c-lvl">{"/".join(x["levels"])}</td><td class="c-date">{x["last"]}</td>'
                        f'<td class="c-posts">{posts}</td>{you_cell(p)}</tr>')
        out.append(f'<div class="pat"><h3>{esc(n_)} <span class="cnt">{len(xs)}</span></h3>'
                   f'<table class="t"><thead><tr><th class="c-box"></th><th class="c-id">#</th><th>Problem</th>'
                   f'<th class="c-diff">Level</th><th class="c-rating">Rating</th><th class="num">Posts</th>'
                   f'<th class="c-lvl">Lvl</th><th class="c-date">Latest</th><th class="c-posts">Read</th>'
                   f'{YOU_HEAD if TRACKED else ""}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    orig = disc["originals"]
    out.append(f'<h2 id="partC2">C2 · Google-style questions not on LeetCode ({len(orig)})</h2>'
               '<p class="lead">Grouped by pattern, easier first. “Practise” is the closest LeetCode problem.</p>')
    by = collections.defaultdict(list)
    for x in orig:
        by[x["pattern"]].append(x)
    dorder = {"E": 0, "M": 1, "H": 2}
    for k, n_, s, *_ in PATTERNS:
        if not by.get(k):
            continue
        xs = sorted(sorted(by[k], key=lambda x: x["date"], reverse=True), key=lambda x: dorder.get(x["difficulty"], 1))
        rows = []
        for x in xs:
            sim = P.get(x["similar"]) if x.get("similar") else None
            sim_html = (f'<a href="https://leetcode.com/problems/{x["similar"]}/">{esc(x["similar_title"])}</a>'
                        if x.get("similar") and x.get("similar_title") else "")
            rep = f' <span class="rep">×{x["n"]}</span>' if x.get("n", 1) > 1 else ""
            rows.append(f'<tr><td class="c-box"><span class="cb"></span></td><td class="c-q">{esc(x["q"])}{rep}</td>'
                        f'<td class="c-diff"><span class="d {x["difficulty"]}">{ {"E": "Easy", "M": "Medium", "H": "Hard"}.get(x["difficulty"], "Medium")}</span></td>'
                        f'<td class="c-sim">{sim_html}</td><td class="c-lvl">{esc(x["level"])}</td>'
                        f'<td class="c-date"><a href="https://leetcode.com/discuss/post/{x["post"]}/">{x["date"]}</a></td></tr>')
        out.append(f'<div class="pat"><h3>{esc(n_)} <span class="cnt">{len(xs)}</span></h3>'
                   f'<table class="t"><thead><tr><th class="c-box"></th><th>Question (as reported)</th>'
                   f'<th class="c-diff">Level</th><th class="c-sim">Practise</th><th class="c-lvl">Lvl</th>'
                   f'<th class="c-date">Post</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    out.append("</section>")
    return "\n".join(out)


def part_d(algo):
    ps = sorted([p for p in algo if p["r30"]], key=lambda p: p["rating"])
    return f"""<section id="partD"><h1>Part D · Tagged in the last 30 days ({len(ps)})</h1>
<p class="lead">Problems LeetCode tagged for Google in the 30 days before the 20 Oct 2026 snapshot, easiest first. Use
them as timed mock interviews in your final weeks.</p>
{table(ps, ["box", "n", "id", "title", "diff", "rating", "pattern", "freq", "you"])}</section>"""


def part_e(algo):
    out = [f"""<section id="partE"><h1>Part E · The complete ladder ({len(algo):,} problems)</h1>
<p class="lead">Every Google-tagged coding problem, by rung. Inside each rung, problems are grouped by pattern (in
learning order) and sorted from easiest to hardest, so you can climb one rung at a time while still practising every
pattern.</p>"""]
    i = 1
    for rk, name, lo, hi in RUNGS:
        rp = [p for p in algo if p["rung"] == rk]
        rng = "rating " + rung_range(lo, hi)
        sv = f" · {solved_count(rp)} solved" if TRACKED else ""
        out.append(f'<h2 class="rung" id="E-{rk}">{rk} · {esc(name)} <span class="cnt">{len(rp)} problems · {rng}'
                   f'{sv}</span></h2>')
        for k, n_, *_ in PATTERNS:
            ps = sorted([p for p in rp if p["pattern"] == k], key=lambda p: p["rating"])
            if not ps:
                continue
            out.append(f'<div class="pat"><h3>{esc(n_)} <span class="cnt">{len(ps)}</span></h3>')
            out.append(table(ps, ["box", "n", "id", "title", "diff", "rating", "freq", "recent", "you"], i))
            out.append("</div>")
            i += len(ps)
    out.append("</section>")
    return "\n".join(out)


def appendix(other, n_disc_posts):
    ps = sorted(other, key=lambda p: (p["tags"][:1] or ["zz"], p["rating"]))
    return f"""<section id="appendix"><h1>Appendix · Non-coding-interview problems ({len(ps)})</h1>
<p class="lead">SQL, concurrency, shell, JavaScript and Pandas problems that also carry the Google tag. They are kept
out of the ladder; practise them only if your role needs them.</p>
{table(ps, ["box", "n", "id", "title", "diff", "freq", "you"])}
<h2 id="method">How this was built</h2>
<ul class="method">
<li><b>Google list.</b> LeetCode shows its company lists only to Premium members, so the list comes from the public
<a href="https://github.com/liquidslr/leetcode-company-wise-problems">liquidslr/leetcode-company-wise-problems</a>
snapshot of LeetCode's Google tag (20 Oct 2026, “All time”, 2,324 problems; LeetCode showed 2,304 on {LC_CHECKED}).
Recency flags use the same snapshot's 30-day, 3-month and 6-month lists.</li>
{PROGRESS_NOTE if TRACKED else PROBLEM_NOTE}
<li><b>Difficulty.</b> zerotrac's contest ratings (github.com/zerotrac/leetcode_problem_rating) where available.
Otherwise a per-level linear fit of rating on acceptance rate, trained on all rated problems (marked ~).</li>
<li><b>Patterns.</b> NeetCode roadmap labels for the ~450 problems it covers; otherwise a priority rule over LeetCode's
topic tags (the most specific technique wins, e.g. segment tree before binary search before array).</li>
<li><b>Interview questions.</b> {n_disc_posts:,} Google-tagged LeetCode Discuss posts that mention L4/L5 (or SWE III /
senior). Linked or named LeetCode problems were matched exactly; other questions were summarised and mapped to the
closest LeetCode problem. Reports are from candidates and may be paraphrased or incomplete.</li>
</ul></section>"""


CSS = """
@page { size: A4; margin: 13mm 11mm 15mm 11mm;
  @bottom-left { content: "The Google Problem Ladder"; font: 7pt -apple-system, 'Helvetica Neue', Arial; color: #888; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 7pt -apple-system, 'Helvetica Neue', Arial; color: #888; } }
@page :first { @bottom-left { content: none; } @bottom-right { content: none; } }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: -apple-system, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif; color: #1d1d1f; font-size: 9pt; line-height: 1.38; margin: 0; }
a { color: #0b57d0; text-decoration: none; }
h1 { font-size: 17pt; margin: 0 0 4mm; letter-spacing: -0.2px; break-before: page; break-after: avoid; }
h1.np { break-before: auto; }
h2 { font-size: 12.5pt; margin: 6mm 0 2mm; break-after: avoid; }
h2.stage { color: #0b57d0; border-bottom: 1.5px solid #0b57d0; padding-bottom: 1mm; }
h2.rung { break-before: page; background: #0b57d0; color: #fff; padding: 2mm 3mm; border-radius: 2mm; margin-top: 0; }
h2.rung .cnt { color: #dbe7ff; }
h3 { font-size: 10pt; margin: 4mm 0 1.2mm; break-after: avoid; }
.cnt { font-weight: 400; color: #777; font-size: 8pt; margin-left: 2mm; }
.lead { color: #444; margin: 0 0 3mm; }
.cue { margin: 0 0 1.5mm; color: #333; font-size: 8pt; background: #f4f7fd; border-left: 2px solid #0b57d0; padding: 1.2mm 2mm; }
.pat h3 { break-after: avoid; }
table { border-collapse: collapse; width: 100%; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
table.t { font-size: 7.6pt; margin-bottom: 1mm; }
table.t th { text-align: left; font-weight: 600; color: #666; border-bottom: 0.8px solid #999; padding: 1px 3px; font-size: 6.8pt; text-transform: uppercase; letter-spacing: .3px; }
table.t td { padding: 1.3px 3px; border-bottom: 0.5px solid #e6e6e6; vertical-align: middle; }
table.t tr.done td { background: #f3fbf5; }
.c-box { width: 4mm; } .c-n { width: 7mm; color: #999; text-align: right; } .c-id { width: 9mm; color: #666; text-align: right; }
.c-diff { width: 13mm; } .c-rating { width: 11mm; text-align: right; } .c-pat { width: 36mm; color: #444; white-space: nowrap; }
.c-freq { width: 21mm; white-space: nowrap; } .c-rec { width: 9mm; } .c-you { width: 6mm; text-align: center; }
.c-lvl { width: 11mm; color: #555; } .c-date { width: 16mm; white-space: nowrap; } .c-posts { width: 14mm; } .c-sim { width: 52mm; }
.c-q { font-size: 7.4pt; } .rep { color: #b3261e; font-weight: 700; font-size: 6.6pt; }
.num { text-align: right; }
.cb { display: inline-block; width: 2.6mm; height: 2.6mm; border: 0.8px solid #888; border-radius: 0.5mm; vertical-align: middle; }
.d { font-weight: 600; } .d.E { color: #00897b; } .d.M { color: #c77700; } .d.H { color: #d32f2f; }
.est { color: #888; }
.fb { display: inline-block; width: 12mm; height: 1.6mm; background: #eceff3; border-radius: 1mm; vertical-align: middle; overflow: hidden; }
.fb i { display: block; height: 100%; background: #1a73e8; }
.fv { color: #777; margin-left: 1mm; font-size: 6.8pt; }
.rc { font-size: 6.2pt; padding: 0 1mm; border-radius: 1mm; font-weight: 600; }
.r30 { background: #fde2e1; color: #b3261e; } .r90 { background: #ffefd5; color: #a65c00; } .r180 { background: #eef0f3; color: #555; }
.yes { color: #188038; font-weight: 700; } .try { color: #c77700; }
.bd { font-size: 5.9pt; padding: 0 0.9mm; border-radius: 0.8mm; font-weight: 600; vertical-align: 0.3px; }
.prem { background: #fff4d6; color: #8a5a00; } .free { background: #e6f4ea; color: #137333; } .b75 { background: #e8eaf6; color: #3949ab; } .nc { background: #eef3fe; color: #1a5fd0; }
.cover { height: 265mm; display: flex; flex-direction: column; justify-content: center; padding: 0 8mm; }
.kicker { color: #0b57d0; font-weight: 700; letter-spacing: 1.5px; text-transform: uppercase; font-size: 9pt; }
.title { font-size: 34pt; break-before: auto; margin: 3mm 0 4mm; letter-spacing: -0.8px; }
.sub { font-size: 12pt; color: #333; max-width: 165mm; }
.kpis { display: grid; grid-template-columns: 1fr 1fr; gap: 3mm; margin: 9mm 0; }
.kpi { border: 1px solid #dfe3ea; border-radius: 2.5mm; padding: 3.5mm 4mm; }
.kpi b { display: block; font-size: 20pt; color: #0b57d0; letter-spacing: -0.5px; }
.kpi span { color: #444; }
.meta { color: #777; font-size: 8pt; max-width: 170mm; }
.toc .tocT td { padding: 1.4mm 0; border-bottom: 0.5px dotted #ccc; }
.toc .lv2 td:first-child { padding-left: 6mm; color: #333; }
.toc .lv1 td { font-weight: 600; padding-top: 2.6mm; }
.toc .pg { text-align: right; width: 15mm; color: #555; }
.cols2 { display: grid; grid-template-columns: 1fr 1fr; gap: 7mm; }
ol.plan li, ul li { margin-bottom: 1.3mm; }
ol.plan, ul { padding-left: 5mm; margin: 0; }
table.mini { font-size: 8pt; } table.mini th, table.mini td { border-bottom: 0.5px solid #e3e3e3; padding: 1.2mm 1.5mm; text-align: left; }
table.legend td:first-child { white-space: nowrap; width: 30mm; }
.note { color: #555; font-size: 8pt; }
table.guide { font-size: 7.8pt; } table.guide th { text-align: left; border-bottom: 1px solid #999; padding: 1mm; color: #555; }
table.guide td { padding: 1.2mm 1mm; border-bottom: 0.5px solid #e3e3e3; vertical-align: top; }
table.guide tr.stg td { background: #0b57d0; color: #fff; font-weight: 600; padding: 1mm 2mm; }
.pk { color: #999; width: 6mm; } .sm { color: #188038; font-size: 6.8pt; }
table.heat { font-size: 7.8pt; } table.heat th { font-size: 7pt; color: #555; padding: 1mm; border-bottom: 1px solid #999; }
table.heat td { text-align: center; padding: 1.3mm 1mm; border: 0.5px solid #fff; } table.heat td.hn { text-align: left; white-space: nowrap; }
.sv { display: block; font-size: 6pt; color: #188038; font-weight: 700; line-height: 1; }
.drill { break-inside: avoid; }
.keycols { columns: 3; column-gap: 6mm; font-size: 8pt; } .keyset { break-inside: avoid; margin-bottom: 3mm; } .keyset ul { list-style: none; padding: 0; margin: 1mm 0 0; }
.method li { margin-bottom: 2mm; }
table.mix { font-size: 7.8pt; width: auto; } table.mix th { text-align: left; color: #555; font-size: 7pt; padding: 1mm 2mm; border-bottom: 1px solid #999; }
table.mix td { padding: 0.9mm 2mm; border-bottom: 0.5px solid #eee; } .bn { width: 58mm; } .bb { width: 45mm; }
.bar { display: inline-block; width: 42mm; height: 2.4mm; background: #eceff3; border-radius: 1mm; overflow: hidden; vertical-align: middle; }
.bar i { display: block; height: 100%; background: #1a73e8; } .bar.r i { background: #e8710a; }
"""


def build(page_map=None):
    global TRACKED
    P = all_problems()
    probs = [p for p in P.values() if p["google"]]
    TRACKED = any(p["status"] in ("SOLVED", "ATTEMPTED") for p in probs)
    algo = [p for p in probs if p["pattern"] != "P26"]
    other = [p for p in probs if p["pattern"] == "P26"]
    picks = core_track(algo)
    core_slugs = {p["slug"] for v in picks.values() for p in v}
    sets = drills(algo, core_slugs)
    disc_path = OUT / "discuss_questions.json"
    disc = json.load(open(disc_path)) if disc_path.exists() else None

    pm = page_map or {}
    entries = [
        (1, "How to climb this ladder", "howto"), (1, "The 25 patterns", "patterns"),
        (1, "Your map: pattern × rung", "map"), (1, "Part A · Core track", "partA"),
        (1, "Part B · Pattern-recognition drills", "partB"), (2, "Answer key", "partB-key"),
    ]
    if disc:
        entries += [(1, "Part C · Asked in Google L4/L5 interviews", "partC"),
                    (2, "What interviewers asked, by pattern", "partC-mix"), (2, "Most reported", "partC0"),
                    (2, "C1 · LeetCode problems reported in interviews", "partC1"),
                    (2, "C2 · Google-style questions not on LeetCode", "partC2")]
    entries += [(1, "Part D · Tagged in the last 30 days", "partD"), (1, "Part E · The complete ladder", "partE")]
    entries += [(2, f"{rk} · {name}", f"E-{rk}") for rk, name, *_ in RUNGS]
    entries += [(1, "Appendix · Non-coding-interview problems", "appendix"), (2, "How this was built", "method")]
    toc_entries = [(lv, t, aid, pm.get(aid)) for lv, t, aid in entries]

    body = "\n".join([
        cover(probs, algo, disc, sum(len(v) for v in picks.values())), toc(toc_entries), how_to(algo), pattern_guide(algo), heatmap(algo),
        part_a(picks), part_b(sets), part_c(disc, P), part_d(algo), part_e(algo),
        appendix(other, disc["n_posts"] if disc else 0),
    ])
    doc = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>The Google Problem Ladder</title><style>{CSS}</style></head><body>{body}</body></html>'
    (OUT / "ladder.html").write_text(doc)
    json.dump({"core": {k: [p["slug"] for p in v] for k, v in picks.items()},
               "drills": [[p["slug"] for p in s] for s in sets]}, open(OUT / "selections.json", "w"))
    return entries


def print_pdf(dst, src=None):
    src = src or OUT / "ladder.html"
    tmp = tempfile.mkdtemp(prefix="chrome-pdf-")
    try:
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        "--generate-pdf-document-outline", f"--user-data-dir={tmp}", "--virtual-time-budget=30000",
                        f"--print-to-pdf={dst}", Path(src).as_uri()],
                       check=True, capture_output=True, timeout=600)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def page_numbers(pdf, entries):
    txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    pages = txt.split("\f")
    norm = lambda s: re.sub(r"\s+", " ", s)
    start = next(i for i, pg in enumerate(pages) if "How to climb this ladder" in pg and "Contents" not in pg)
    pm = {}
    for lv, title, aid in entries:
        key = norm(title)
        for i in range(start, len(pages)):
            if key in norm(pages[i]):
                pm[aid] = i + 1
                break
    return pm, len(pages) - 1


if __name__ == "__main__":
    pdf = SHEETS / "Google_L4_L5_LeetCode_Ladder.pdf"
    entries = build()
    print_pdf(pdf)
    pm, n = page_numbers(pdf, entries)
    build(pm)
    print_pdf(pdf)
    pm2, n2 = page_numbers(pdf, entries)
    if pm2 != pm:
        build(pm2)
        print_pdf(pdf)
    print("pages:", n2, "toc:", pm2)

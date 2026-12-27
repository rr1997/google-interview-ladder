"""Build a 30-day Google L4/L5 practice sheet (PDF).

  python3 month_plan.py --source company   --start 2026-11-27   # from the Google company tag
  python3 month_plan.py --source interview --start 2026-11-27   # from Google L4/L5 interview posts
"""
import argparse
import collections
import datetime
import json
import re
from pathlib import Path

from model import PATTERNS, PNAME, all_problems
from render import CSS, OUT, PINFO, SHEETS, SHORT, badges, esc, plink, print_pdf, rating, you

ROOT = Path(__file__).parent
PER_DAY = 7
LC_MIN = {"Easy": 20, "Medium": 40, "Hard": 60}
OR_MIN = {"E": 30, "M": 45, "H": 60}
OR_SORT = {"E": 1350, "M": 1750, "H": 2150}
DIFF = {"E": "Easy", "M": "Medium", "H": "Hard"}
TRACKED = True  # render() turns this off when no problem has a solved/attempted status
ALL_PATS = [k for k, *_ in PATTERNS if k != "P26"]

# Company mode: (title, [(pattern, quota)]); "MIX" = high-value hard problems across patterns.
WEEKS_COMPANY = [
    ("Foundations", [("P01", 6), ("P02", 4), ("P03", 6), ("P04", 4), ("P05", 6), ("P06", 6), ("P07", 7), ("P08", 3)]),
    ("Core structures", [("P09", 11), ("P10", 7), ("P11", 8), ("P12", 5), ("P13", 6), ("P14", 5)]),
    ("Graphs and DP I", [("P15", 12), ("P16", 5), ("P17", 5), ("P18", 7), ("P19", 8), ("P20", 5)]),
    ("Design, advanced DP and hard mix", [("P20", 4), ("P21", 5), ("P22", 11), ("P23", 6), ("P24", 2), ("P25", 6),
                                          ("MIX", 8)]),
]
# Interview mode: week themes; slots per pattern follow how often interviewers asked it.
WEEKS_INTERVIEW = [
    ("Foundations", ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]),
    ("Core structures", ["P09", "P10", "P11", "P12", "P13", "P14"]),
    ("Graphs and DP", ["P15", "P16", "P17", "P18", "P19", "P20"]),
    ("Design, advanced DP and math", ["P21", "P22", "P23", "P24", "P25"]),
]
VARIANT = re.compile(r"^\s*(?:an?\s+)?(?:variation|variant|similar|problem similar|standard|classic|leetcode)\b", re.I)
VAGUE = re.compile(r"\b(?:problem|question)s?\s+(?:solved|needing|requiring|using|involving|that (?:needed|required|used))\b|"
                   r"^\s*(?:an?\s+)?(?:easy|medium|hard|medium-hard|tricky|simple|basic|typical|story-wrapped|"
                   r"story-based)\b|^\s*use an?\b", re.I)
VARIANT_OF = re.compile(r"variant|variation|version of|similar to|like leetcode", re.I)
STOPW = set("a an the of to in on and or for with from by is are be given return find each all any that this which "
            "into its it as at if not no can using use array list string number numbers integer integers where every "
            "has have most node nodes value values tree trees graph such so than then also follow followup up was".split())


def toks(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOPW and len(w) > 2}


# ---------------------------------------------------------------- items
def lc_item(p, slot=None, rep=None):
    rep = rep or {}
    return {"kind": "lc", "p": p, "slot": slot or p["pattern"], "pattern": p["pattern"], "sort": p["rating"],
            "mins": LC_MIN[p["difficulty"]], "ment": rep.get("mentions", 0), "last": rep.get("last"),
            "posts": rep.get("posts", []), "key": p["slug"]}


def orig_item(o, A):
    return {"kind": "orig", "o": o, "slot": o["pattern"], "pattern": o["pattern"], "sort": OR_SORT[o["difficulty"]],
            "mins": OR_MIN[o["difficulty"]], "sim": A.get(o["similar"]) if o.get("similar") else None,
            "key": f'orig:{o["post"]}:{o["q"][:40]}'}


def load_all():
    A = {s: p for s, p in all_problems().items() if p["pattern"] != "P26"}
    disc = json.load(open(OUT / "discuss_questions.json"))
    rep = {x["slug"]: x for x in disc["lc_reported"] if x["slug"] in A}
    return A, disc, rep


# ---------------------------------------------------------------- company mode
def company_score(p, ment):
    m = ment.get(p["slug"], 0)
    s = p["freq"] / 100 + min(m, 5) / 5 * 1.2
    s += 0.4 if p["r30"] else 0.25 if p["r90"] else 0.1 if p["r180"] else 0
    canon = p["blind75"] or p["nc150"]
    s += 0.5 if canon else 0
    if p["rating"] < 1250 and not canon:
        s -= 0.6
    if p["rating"] > 2550 and m < 2:
        s -= 0.6
    return s


def pick_pattern(cands, q, ment):
    """Pick q problems spread across intro (<1500), core (1500-1999) and stretch (>=2000) tiers."""
    tiers = {"intro": [], "core": [], "stretch": []}
    for p in sorted(cands, key=lambda p: -company_score(p, ment)):
        t = "intro" if p["rating"] < 1500 else "core" if p["rating"] < 2000 else "stretch"
        if t == "stretch" and not (p["freq"] >= 25 or ment.get(p["slug"], 0) >= 1 or p["blind75"] or p["nc150"]):
            continue
        tiers[t].append(p)
    n_intro = 0 if q < 2 else max(1, round(q * 0.2))
    n_stretch = 0 if q < 3 else max(1, round(q * 0.2))
    want = {"intro": n_intro, "stretch": n_stretch, "core": q - n_intro - n_stretch}
    out = []
    for t in ("core", "intro", "stretch"):
        out += tiers[t][:want[t]]
    rest = sorted((p for t in tiers.values() for p in t if p not in out), key=lambda p: -company_score(p, ment))
    out += rest[:q - len(out)]
    return sorted(out, key=lambda p: p["rating"])


def company_mocks(pool, ment, last, used, patterns, n, lo=1550, hi=2350):
    cands = [p for p in pool.values() if p["slug"] not in used and p["pattern"] in patterns
             and lo <= p["rating"] <= hi and ment.get(p["slug"], 0) >= 1]
    cands.sort(key=lambda p: (-ment.get(p["slug"], 0), -int(last.get(p["slug"], "0000-00-00").replace("-", ""))))
    if len(cands) < n:
        extra = [p for p in pool.values() if p["slug"] not in used and p["pattern"] in patterns and p["r30"]
                 and lo <= p["rating"] <= hi and p not in cands]
        cands += sorted(extra, key=lambda p: -company_score(p, ment))
    return cands[:n]


def company_original(disc, patterns, taken):
    xs = [x for x in disc["originals"] if x["pattern"] in patterns and x["difficulty"] in "MH"
          and x["similar"] and x["post"] not in taken]
    xs.sort(key=lambda x: (-x["n"], -int(x["date"].replace("-", ""))))
    return xs[0] if xs else None


def company_days(A, disc, rep):
    ment = {s: x["mentions"] for s, x in rep.items()}
    last = {s: x["last"] for s, x in rep.items()}
    pool = {s: p for s, p in A.items() if p["google"] or s in ment}
    totals = collections.Counter()
    for _, alloc in WEEKS_COMPANY:
        for k, q in alloc:
            totals[k] += q
    chosen, used = {}, set()
    for k, q in totals.items():
        if k == "MIX":
            continue
        chosen[k] = pick_pattern([p for p in pool.values() if p["pattern"] == k], q, ment)
        used |= {p["slug"] for p in chosen[k]}
    mix, per = [], collections.Counter()
    for p in sorted((p for p in pool.values() if p["slug"] not in used and 2050 <= p["rating"] <= 2600),
                    key=lambda p: -company_score(p, ment)):
        if per[p["pattern"]] < 2:
            mix.append(p)
            per[p["pattern"]] += 1
        if len(mix) == totals["MIX"]:
            break
    chosen["MIX"] = sorted(mix, key=lambda p: p["rating"])
    used |= {p["slug"] for p in mix}

    days, offset, taken = [], collections.Counter(), set()
    weeks = []
    for w, (title, alloc) in enumerate(WEEKS_COMPANY):
        seq = []
        for k, q in alloc:
            seq += [lc_item(p, k, rep.get(p["slug"])) for p in chosen[k][offset[k]:offset[k] + q]]
            offset[k] += q
        weeks.append((title, seq))
        week_pats = {it["pattern"] for it in seq}
        regular = [it for it in seq if it["slot"] != "MIX"]
        mixed = [it for it in seq if it["slot"] == "MIX"]
        per_mix = [1, 1, 1, 1, 2, 2] if len(mixed) == 8 else [0] * 6
        pos = 0
        for d in range(6):
            take = PER_DAY - per_mix[d]
            chunk = regular[pos:pos + take] + mixed[sum(per_mix[:d]):sum(per_mix[:d + 1])]
            pos += take
            days.append(("study", {"week": w + 1, "title": title, "items": chunk}))
        redo = sorted(seq, key=lambda it: -it["sort"])[:5]
        mocks = company_mocks(pool, ment, last, used, week_pats, 2)
        used |= {p["slug"] for p in mocks}
        o = company_original(disc, week_pats, taken)
        if o:
            taken.add(o["post"])
        days.append(("review", {"week": w + 1, "title": title, "redo": redo,
                                "mocks": [lc_item(p, None, rep.get(p["slug"])) for p in mocks],
                                "orig": orig_item(o, A) if o else None}))
    for loop in ("A", "B"):
        mocks = company_mocks(pool, ment, last, used, set(ALL_PATS), 3, 1600, 2400)
        used |= {p["slug"] for p in mocks}
        o = company_original(disc, set(ALL_PATS), taken)
        if o:
            taken.add(o["post"])
        days.append(("final", {"loop": loop, "mocks": [lc_item(p, None, rep.get(p["slug"])) for p in mocks],
                               "orig": orig_item(o, A) if o else None}))
    return days, weeks


# ---------------------------------------------------------------- interview mode
def year_bonus(date):
    return {"2026": 1.2, "2025": 1.0, "2024": 0.7, "2023": 0.3, "2022": 0.3}.get(date[:4], 0.0)


def balanced_days(seq, k):
    """Split seq (order kept) into k contiguous days, minimising the longest day, then the spread."""
    n = len(seq)
    pre = [0]
    for it in seq:
        pre.append(pre[-1] + it["mins"])
    INF = (float("inf"), float("inf"))
    best = [[INF] * (n + 1) for _ in range(k + 1)]
    cut = [[0] * (n + 1) for _ in range(k + 1)]
    best[0][0] = (0, 0)
    for j in range(1, k + 1):
        for i in range(j, n + 1):
            for t in range(j - 1, i):
                if best[j - 1][t] == INF:
                    continue
                seg = pre[i] - pre[t]
                cand = (max(best[j - 1][t][0], seg), best[j - 1][t][1] + seg * seg)
                if cand < best[j][i]:
                    best[j][i], cut[j][i] = cand, t
    out, i = [], n
    for j in range(k, 0, -1):
        t = cut[j][i]
        out.append(seq[t:i])
        i = t
    return out[::-1]


def interview_days(A, disc, rep, recency):
    def lc_pref(x):
        return x["last"] >= "2024" or (recency == "prefer_recent" and x["mentions"] >= 2) or recency == "all_years"

    def lc_allowed(x):
        return recency != "recent_only" or x["last"] >= "2024"

    def lc_score(x):
        rec = 0 if recency == "all_years" else year_bonus(x["last"])
        return min(x["mentions"], 5) + rec + A[x["slug"]]["freq"] / 100 * 0.3

    def or_pref(o):
        return o["date"] >= "2024" or (recency == "prefer_recent" and o["n"] >= 2) or recency == "all_years"

    def or_allowed(o):
        return recency != "recent_only" or o["date"] >= "2024"

    def or_score(o):
        rec = 0 if recency == "all_years" else year_bonus(o["date"])
        quality = (0.2 if len(o["q"]) >= 70 else 0) - (0.6 if VARIANT.match(o["q"]) else 0)
        return (o["n"] - 1) + rec + quality

    lcs = sorted((x for x in rep.values() if lc_allowed(x)), key=lambda x: (not lc_pref(x), -lc_score(x)))
    ors = sorted((o for o in disc["originals"] if o.get("similar") and len(o["q"]) >= 40 and or_allowed(o)
                  and not VAGUE.search(o["q"])),
                 key=lambda o: (not or_pref(o), -or_score(o)))
    lc_by, or_by = collections.defaultdict(list), collections.defaultdict(list)
    for x in lcs:
        lc_by[A[x["slug"]]["pattern"]].append(x)
    for o in ors:
        or_by[o["pattern"]].append(o)

    pa, pr = disc["pattern_counts"], disc["pattern_counts_recent"]
    ta, tr = sum(pa.values()), sum(pr.values())
    weight = {k: (pa.get(k, 0) / ta if recency == "all_years" else 0.5 * pa.get(k, 0) / ta + 0.5 * pr.get(k, 0) / tr)
              for k in ALL_PATS}

    used_lc, used_or = set(), set()

    def take_lc(k, n):
        out = [x for x in lc_by[k] if x["slug"] not in used_lc][:n]
        used_lc.update(x["slug"] for x in out)
        return [lc_item(A[x["slug"]], k, x) for x in out]

    used_sim, picked_tok = set(), []

    def fresh(o):
        if id(o) in used_or or o["similar"] in used_sim:
            return False
        if o["similar"] in used_lc and VARIANT_OF.search(o["q"]):
            return False
        t = toks(o["q"])
        for pat, u in picked_tok:
            sh = len(t & u)
            if sh / max(1, len(t | u)) >= 0.35 or (pat == o["pattern"] and sh >= 3 and sh / max(1, min(len(t), len(u))) >= 0.3):
                return False
        return True

    def take_or(k, n):
        out = []
        for o in or_by[k]:
            if len(out) == n:
                break
            if fresh(o):
                out.append(o)
                used_or.add(id(o))
                used_sim.add(o["similar"])
                picked_tok.append((o["pattern"], toks(o["q"])))
        return [orig_item(o, A) for o in out]

    total_slots = 6 * PER_DAY
    days, weeks = [], []
    for w, (title, keys) in enumerate(WEEKS_INTERVIEW):
        avail = {k: len(lc_by[k]) + len(or_by[k]) for k in keys}
        wsum = sum(weight[k] for k in keys)
        raw = {k: weight[k] / wsum * total_slots for k in keys}
        q = {k: min(avail[k], max(1 if weight[k] < 0.01 else 2, int(raw[k]))) for k in keys}
        while sum(q.values()) < total_slots:
            k = max((k for k in keys if q[k] < avail[k]), key=lambda k: raw[k] - q[k])
            q[k] += 1
        while sum(q.values()) > total_slots:
            k = max((k for k in keys if q[k] > 1), key=lambda k: q[k] - raw[k])
            q[k] -= 1
        seq = []
        for k in keys:
            n_lc = min(len(lc_by[k]), round(q[k] * 4 / 7))
            items = take_lc(k, n_lc)
            items += take_or(k, q[k] - len(items))
            if len(items) < q[k]:
                items += take_lc(k, q[k] - len(items))
            seq += sorted(items, key=lambda it: it["sort"])
        weeks.append((title, seq))
        for chunk in balanced_days(seq, 6):
            days.append(("study", {"week": w + 1, "title": title, "items": chunk}))
        redo = sorted(seq, key=lambda it: -it["sort"])[:5]
        mocks = []
        for k in sorted(keys, key=lambda k: -weight[k]):
            if len(mocks) < 2:
                mocks += take_lc(k, 1)
        o = next((take_or(k, 1) for k in sorted(keys, key=lambda k: -weight[k])
                  if any(fresh(x) for x in or_by[k])), [None])[0]
        days.append(("review", {"week": w + 1, "title": title, "redo": redo, "mocks": mocks, "orig": o}))
    for loop in ("A", "B"):
        left = sorted((x for x in lcs if x["slug"] not in used_lc), key=lambda x: (not lc_pref(x), -lc_score(x)))
        mocks, pats = [], set()
        for x in left:
            k = A[x["slug"]]["pattern"]
            if k not in pats and len(mocks) < 3:
                mocks += take_lc(k, 1)
                pats.add(k)
        left_or = [o for o in ors if fresh(o)]
        o = take_or(left_or[0]["pattern"], 1)[0] if left_or else None
        days.append(("final", {"loop": loop, "mocks": mocks, "orig": o}))
    return days, weeks


# ---------------------------------------------------------------- rendering
def fmt_minutes(m):
    return f"{m // 60}h {m % 60:02d}m"


def mon(date):
    return datetime.date.fromisoformat(date).strftime("%b %Y")


def why_company(p, ment):
    bits = []
    if ment:
        bits.append(f"{ment} interview post{'s' if ment > 1 else ''}")
    if p["freq"] >= 1:
        bits.append(f"freq {p['freq']:.0f}")
    if p["r30"]:
        bits.append("30d")
    elif p["r90"]:
        bits.append("3m")
    if not bits and p["blind75"]:
        bits.append("Blind 75")
    return esc(" · ".join(bits))


def pat_cell(k, mode):
    return "" if mode == "interview" else f'<td class="c-pat">{esc(SHORT.get(k, PNAME[k]))}</td>'


def you_cell(p):
    return f'<td class="c-you">{you(p) if p else ""}</td>' if TRACKED else ""


def item_row(it, i, mode, tag=""):
    if it["kind"] == "lc":
        p = it["p"]
        if mode == "company":
            src = why_company(p, it["ment"])
        else:
            posts = it["posts"]
            n = it["ment"]
            src = (f'<a href="https://leetcode.com/discuss/post/{posts[0]}/">{n} post{"s" if n > 1 else ""}</a> · '
                   f'last {mon(it["last"])}') if posts else ""
        typ = f'<span class="ty lc">LC {p["id"]}</span>'
        return (f'<tr{" class=done" if p["status"] == "SOLVED" else ""}><td class="c-box"><span class="cb"></span></td>'
                f'<td class="c-n">{i}</td><td class="c-type">{typ}</td><td class="c-title">{plink(p)} {badges(p)}{tag}</td>'
                f'<td class="c-diff"><span class="d {p["difficulty"][0]}">{p["difficulty"]}</span></td>'
                f'<td class="c-rating">{rating(p)}</td>{pat_cell(p["pattern"], mode)}'
                f'<td class="c-why">{src}</td><td class="c-min">{it["mins"]}m</td>{you_cell(p)}</tr>')
    o, sim = it["o"], it["sim"]
    rep = f' <span class="rep">asked {o["n"]}×</span>' if o["n"] > 1 else ""
    prac = (f'<br><span class="pr">practise: <a href="https://leetcode.com/problems/{sim["slug"]}/">{esc(sim["title"])}</a>'
            f'{" " + you(sim) if sim["status"] == "SOLVED" else ""}</span>') if sim else ""
    src = (f'<a href="https://leetcode.com/discuss/post/{o["post"]}/">post</a> · {mon(o["date"])} · {esc(o["level"])}')
    return (f'<tr class="gq"><td class="c-box"><span class="cb"></span></td><td class="c-n">{i}</td>'
            f'<td class="c-type"><span class="ty g">Google</span></td><td class="c-title">{esc(o["q"])}{rep}{tag}{prac}</td>'
            f'<td class="c-diff"><span class="d {o["difficulty"]}">{DIFF[o["difficulty"]]}</span></td>'
            f'<td class="c-rating"><span class="est">–</span></td>{pat_cell(o["pattern"], mode)}'
            f'<td class="c-why">{src}</td><td class="c-min">{it["mins"]}m</td>{you_cell(None)}</tr>')


def head(mode):
    src = "Why it is here" if mode == "company" else "Asked in"
    pat = "" if mode == "interview" else '<th class="c-pat">Pattern</th>'
    you_head = '<th class="c-you">You</th>' if TRACKED else ""
    return ('<thead><tr><th class="c-box"></th><th class="c-n"></th><th class="c-type">Type</th><th>Problem / question</th>'
            f'<th class="c-diff">Level</th><th class="c-rating">Rating</th>{pat}'
            f'<th class="c-why">{src}</th><th class="c-min">Time</th>{you_head}</tr></thead>')


def slot_label(k, short=False):
    if k == "MIX":
        return "Hard mix"
    return SHORT.get(k, PNAME[k]) if short else PNAME[k]


def render(days, weeks, mode, start, pdf):
    global TRACKED
    lc_all = [it for k, x in days if k == "study" for it in x["items"] if it["kind"] == "lc"] + \
             [it for k, x in days if k in ("review", "final") for it in x["mocks"]]
    TRACKED = any(it["p"]["status"] in ("SOLVED", "ATTEMPTED") for it in lc_all)
    H = head(mode)
    n_pats = len({it["pattern"] for k, x in days if k == "study" for it in x["items"]})
    or_all = [it for k, x in days if k == "study" for it in x["items"] if it["kind"] == "orig"] + \
             [x["orig"] for k, x in days if k in ("review", "final") and x["orig"]]
    prem = sum(1 for it in lc_all if it["p"]["paid"])
    solved = sum(1 for it in lc_all if it["p"]["status"] == "SOLVED")
    end = start + datetime.timedelta(days=len(days) - 1)
    interview = mode == "interview"

    wk_rows = []
    for w, (title, seq) in enumerate(weeks):
        d0 = start + datetime.timedelta(days=w * 7)
        pats = []
        for it in seq:
            if it["slot"] not in pats:
                pats.append(it["slot"])
        names = ", ".join(slot_label(k) for k in pats)
        if interview:
            n_lc = sum(it["kind"] == "lc" for it in seq)
            cnt = f"{n_lc} LC + {len(seq) - n_lc} Google"
        else:
            cnt = f"{len(seq)} + 2 mock"
        wk_rows.append(f'<tr><td><b>Week {w + 1}</b></td><td>{d0:%d %b} – {d0 + datetime.timedelta(days=6):%d %b}</td>'
                       f'<td><b>{esc(title)}</b><br><span class="sm2">{esc(names)}</span></td><td class="num">{cnt}</td></tr>')
    d29 = start + datetime.timedelta(days=28)
    wk_rows.append(f'<tr><td><b>Finish</b></td><td>{d29:%d %b} – {end:%d %b}</td><td><b>Two full mock loops</b><br>'
                   f'<span class="sm2">Mixed patterns, most-reported Google questions</span></td>'
                   f'<td class="num">{sum(len(x["mocks"]) + (1 if x["orig"] else 0) for k, x in days if k == "final")}</td></tr>')
    cal = []
    for i, (kind, x) in enumerate(days):
        dt = start + datetime.timedelta(days=i)
        if kind == "study":
            ks = []
            for it in x["items"]:
                lab = slot_label(it["slot"], short=True)
                if lab not in ks:
                    ks.append(lab)
            label, cls = " + ".join(ks), "st"
        elif kind == "review":
            label, cls = "Review + mock", "rv"
        else:
            label, cls = f"Mock loop {x['loop']}", "fm"
        cal.append(f'<div class="cal {cls}"><b>Day {i + 1}</b><span>{dt:%a %d %b}</span><i>{esc(label)}</i></div>')

    def n_items(k, x):
        return len(x["items"]) if k == "study" else len(x["mocks"]) + (1 if x["orig"] else 0)

    def log_rows(rng):
        return "".join(f'<tr><td>{i + 1}</td><td>{start + datetime.timedelta(days=i):%a %d %b}</td>'
                       f'<td>__ / {n_items(*days[i])}</td><td></td><td></td></tr>' for i in rng)

    lhead = '<thead><tr><th>Day</th><th>Date</th><th>Done</th><th>Hours</th><th>Redo (R)</th></tr></thead>'
    half = (len(days) + 1) // 2
    log_tables = (f'<table class="log">{lhead}<tbody>{log_rows(range(half))}</tbody></table>'
                  f'<table class="log">{lhead}<tbody>{log_rows(range(half, len(days)))}</tbody></table>')

    if interview:
        title = "Your 30-day Google interview sheet"
        sub = (f"{start:%a %d %b} to {end:%a %d %b %Y} · 6+ hours a day · every question comes from Google L4/L5 "
               f"interview posts on LeetCode Discuss, recent ones (2024–26) first.")
        kpis = [(len(lc_all), "LeetCode problems candidates were asked (LC)"),
                (len(or_all), "real Google questions that aren't on LeetCode (Google)"),
                ("24 + 6", "study days + review/mock days"),
                (solved, "LC problems you solved before (✓): redo them fast") if TRACKED else
                (n_pats, "patterns covered, in learning order")]
        day_rows = """
<tr><td><b>Block 1 · 2h 30m</b></td><td>The first 3–4 questions. Timebox: easy 20–30 min, medium 40–45 min, hard 60 min.</td></tr>
<tr><td><b>Block 2 · 2h 30m</b></td><td>The rest. Say your approach out loud before you code, as in the interview.</td></tr>
<tr><td><b>Block 3 · 1h</b></td><td>Review: re-read today's solutions, write one line per question in your pattern journal
(<i>signal → technique → pitfall</i>), and re-code one question from 3 days ago from a blank editor.</td></tr>
<tr><td><b>Google questions</b></td><td>No online judge: write the function signature, 3–4 tests including edge cases, solve it,
then run your tests in your own editor. If the question is unclear, read the linked post. Then solve the “practise” LeetCode
problem to check your pattern.</td></tr>
<tr><td><b>Stuck?</b></td><td>At the timebox, take a hint and give it 10 more minutes. Still stuck: read a solution, close it,
and code it from scratch. Write <b>R</b> in the box and redo it on the next review day.</td></tr>"""
        note = (f"LC = a LeetCode problem a candidate said they were asked. Google = a question from a candidate's post that "
                f"is not on LeetCode (paraphrased; “asked 3×” means three posts reported it). “Asked in” links the most recent "
                f"post. Rating = zerotrac contest rating (~ = estimated). {prem} LC problems need LeetCode Premium.")
        footer = "Your 30-day Google interview sheet"
    else:
        title = "Your 30-day Google sheet"
        sub = (f"{start:%a %d %b} to {end:%a %d %b %Y} · 6+ hours a day · built from the Google ladder and from what "
               f"candidates were asked in Google L4/L5 interviews.")
        kpis = [(len(lc_all), "LeetCode problems, about 7 a day"),
                (len(or_all), "Google whiteboard questions from interview posts"),
                ("24 + 6", "study days + review/mock days"),
                (sum(1 for k, x in days if k == "study" for it in x["items"] if it["p"]["status"] == "SOLVED"),
                 "you solved before (marked ✓): redo them fast") if TRACKED else
                (n_pats, "patterns covered, in learning order")]
        day_rows = """
<tr><td><b>Block 1 · 2h 30m</b></td><td>The first 3 problems. Timebox each: easy 20 min, medium 40 min, hard 60 min.</td></tr>
<tr><td><b>Block 2 · 2h 30m</b></td><td>The other 4 problems. Say your approach out loud before you code, as in an interview.</td></tr>
<tr><td><b>Block 3 · 1h</b></td><td>Review: re-read today's solutions, write one line per problem in your pattern journal
(<i>signal → technique → pitfall</i>), and re-code one problem from 3 days ago from a blank editor.</td></tr>
<tr><td><b>Stuck?</b></td><td>At the timebox, take a hint and give it 10 more minutes. Still stuck: read the editorial,
close it, and code it from scratch. Write <b>R</b> in the box and redo it on the next review day.</td></tr>"""
        note = ("Rating = zerotrac contest rating (~ = estimated). “Why it is here” shows the Google frequency score, how many "
                "Google L4/L5 interview posts mention the problem, and whether it was tagged in the last 30 days (30d) or "
                f"3 months (3m).\n{prem} problems need LeetCode Premium.")
        footer = "Your 30-day Google sheet"

    kpi_html = "".join(f'<div class="kpi"><b>{v}</b><span>{esc(t)}</span></div>' for v, t in kpis).replace(
        "(✓)", "(✓)").replace("(marked ✓)", "(marked ✓)")
    out = [f"""<section class="mcover">
<div class="kicker">Google · L4 / L5 · 30-day sheet</div>
<h1 class="title np">{esc(title)}</h1>
<p class="sub">{esc(sub)}</p>
<div class="kpis k4">{kpi_html}</div>
<h2>The four weeks</h2>
<table class="mini wk"><thead><tr><th>When</th><th>Dates</th><th>Focus</th><th>Problems</th></tr></thead><tbody>{"".join(wk_rows)}</tbody></table>
<h2>Your day (6 hours)</h2>
<table class="mini"><tbody>{day_rows}
</tbody></table>
<p class="note">{note}</p>
</section>
<section><h1>Calendar</h1><div class="calgrid">{"".join(cal)}</div>
<h2>Progress log</h2><div class="logs">{log_tables}</div></section>"""]

    seen = set()
    for i, (kind, x) in enumerate(days):
        dt = start + datetime.timedelta(days=i)
        if kind == "study":
            if i % 7 == 0:
                out.append(f'<h1 class="wk" id="week{x["week"]}">Week {x["week"]} · {esc(x["title"])}</h1>')
            items = x["items"]
            ks = []
            for it in items:
                if it["slot"] not in ks:
                    ks.append(it["slot"])
            cues = []
            for k in ks:
                if k == "MIX" and "MIX" not in seen:
                    seen.add("MIX")
                    cues.append('<p class="cue"><b>Hard mix.</b> High-value Google hards from different patterns. '
                                'Name the pattern before you code.</p>')
                elif k != "MIX" and k not in seen:
                    seen.add(k)
                    cues.append(f'<p class="cue"><b>New pattern · {esc(PNAME[k])}.</b> <b>Recognise when:</b> '
                                f'{esc(PINFO[k]["cue"])} <b>Idea:</b> {esc(PINFO[k]["idea"])}</p>')
            focus = " → ".join(slot_label(k) for k in ks)
            mins = sum(it["mins"] for it in items)
            rows, prev = [], None
            for j, it in enumerate(items):
                if interview and it["slot"] != prev:
                    rows.append(f'<tr class="psub"><td colspan="9">{esc(slot_label(it["slot"]))}</td></tr>')
                    prev = it["slot"]
                rows.append(item_row(it, j + 1, mode))
            rows = "".join(rows)
            out.append(f'<div class="day"><h2 class="dh">Day {i + 1} <span class="dt">{dt:%a %d %b}</span>'
                       f'<span class="foc">{esc(focus)}</span><span class="tm">~{fmt_minutes(mins)} solving</span></h2>'
                       f'{"".join(cues)}<table class="t">{H}<tbody>{rows}</tbody></table>'
                       f'<div class="journal">Pattern journal: ________________________________________________'
                       f'______________________________</div></div>')
            continue
        mocks = x["mocks"]
        if kind == "review":
            h = f'Day {i + 1} <span class="dt">{dt:%a %d %b}</span><span class="foc">Review + mock · week {x["week"]}</span>'
            redo = "".join(item_row(it, j + 1, mode, ' <span class="bd rd">redo</span>') for j, it in enumerate(x["redo"]))
            part1 = (f'<h3>1 · Redo from a blank editor (~2h)</h3><p class="lead">The 5 hardest questions of the week, '
                     f'plus any you marked R. No notes, no hints.</p><table class="t">{H}<tbody>{redo}</tbody></table>')
            n0 = 2
        else:
            h = f'Day {i + 1} <span class="dt">{dt:%a %d %b}</span><span class="foc">Full mock loop {x["loop"]}</span>'
            part1 = ('<p class="lead">Three 45-minute coding interviews back to back, then one whiteboard question. '
                     'Mixed patterns, so you have to recognise each one. Take a 10-minute break between rounds.</p>')
            n0 = 1
        mrows = "".join(item_row(it, j + 1, mode, ' <span class="bd mk">mock</span>') for j, it in enumerate(mocks))
        part2 = (f'<h3>{n0} · Timed mock interview (45 min each)</h3><p class="lead">New problems that candidates '
                 f'reported from Google L4/L5 loops. Talk aloud, write tests, state complexity.'
                 f'{" The pattern is hidden: name it before you code." if interview else ""}</p>'
                 f'<table class="t">{H}<tbody>{mrows}</tbody></table>')
        if interview and mocks:
            part2 += ('<p class="ans">Mock patterns, check after solving: ' + " · ".join(
                f'{j + 1} = {esc(PNAME[it["pattern"]])}' for j, it in enumerate(mocks)) + '</p>')
        part3 = ""
        it = x["orig"]
        if it:
            o, sim = it["o"], it["sim"]
            simh = f'<a href="https://leetcode.com/problems/{sim["slug"]}/">{esc(sim["title"])}</a>' if sim else ""
            part3 = (f'<h3>{n0 + 1} · Whiteboard question (from a real Google post, 45 min)</h3>'
                     f'<div class="orig"><span class="cb"></span> <b>{esc(o["q"])}</b><br>'
                     f'<span class="sm2">{esc(PNAME[o["pattern"]])} · {DIFF[o["difficulty"]]} · {esc(o["level"])} · '
                     f'reported {o["date"]} (<a href="https://leetcode.com/discuss/post/{o["post"]}/">post</a>)'
                     f'{" · reported " + str(o["n"]) + "×" if o["n"] > 1 else ""} · practise on: {simh}</span></div>'
                     f'<p class="lead">Solve it on paper or in a plain editor: clarify the input, give a brute force, '
                     f'improve it, then code and test by hand.</p>')
        if kind == "review":
            extra = ('<h3>4 · Plan next week (15 min)</h3><p class="lead">Re-read your pattern journal. Circle the '
                     'two patterns you felt slowest on and add one extra problem for each from Part A of the ladder.</p>')
        else:
            extra = ('<h3>Last step</h3><p class="lead">Re-read your whole pattern journal and redo your 5 weakest '
                     'problems from the month.</p>' if x["loop"] == "B" else "")
        out.append(f'<div class="day rvday"><h2 class="dh rv">{h}</h2>{part1}{part2}{part3}{extra}</div>')

    pat_rows = "".join(f'<tr><td>{esc(n_)}</td>{"".join("<td><span class=cb></span></td>" for _ in range(5))}</tr>'
                       for k, n_, s, *_ in PATTERNS if s != 6)
    out.append(f"""<section><h1>Pattern confidence check</h1><p class="lead">Fill this in on Day 7, 14, 21 and 30.
1 = I can't recognise it, 5 = I can recognise it and code it in under 20 minutes. Any pattern under 3 on Day 30: go back
to its section in the ladder (Part A, then Part E).</p>
<table class="conf"><thead><tr><th>Pattern</th><th>1</th><th>2</th><th>3</th><th>4</th><th>5</th></tr></thead>
<tbody>{pat_rows}</tbody></table></section>""")

    css = CSS + """
.mcover h2 { margin-top: 5mm; } .mcover .title { font-size: 28pt; }
.kpis.k4 { grid-template-columns: 1fr 1fr 1fr 1fr; margin: 6mm 0 2mm; } .kpis.k4 .kpi b { font-size: 17pt; }
.sm2 { color: #666; font-size: 7.4pt; font-weight: 400; }
table.wk td { vertical-align: top; }
h1.wk { break-before: page; background: #0b57d0; color: #fff; padding: 2.5mm 3mm; border-radius: 2mm; font-size: 15pt; }
.day { break-inside: avoid; margin-bottom: 5mm; }
.rvday { break-before: page; }
h2.dh { font-size: 11.5pt; margin: 3mm 0 1.5mm; display: flex; gap: 3mm; align-items: baseline; border-bottom: 1.5px solid #0b57d0; padding-bottom: 1mm; }
h2.dh.rv { border-color: #e8710a; }
.dt { color: #555; font-weight: 500; font-size: 9pt; } .foc { color: #0b57d0; font-size: 9pt; flex: 1; } .rv .foc { color: #b45309; }
.tm { color: #777; font-size: 8pt; font-weight: 400; }
.c-type { width: 12mm; white-space: nowrap; } .ty { font-size: 6.2pt; font-weight: 700; padding: 0 1mm; border-radius: 0.8mm; }
.ty.lc { background: #eef3fe; color: #1a5fd0; } .ty.g { background: #fff1e0; color: #a65c00; }
tr.gq td { background: #fffaf3; } .pr { font-size: 6.8pt; color: #666; }
tr.psub td { background: #eef3fe; color: #0b57d0; font-weight: 600; font-size: 7.2pt; padding: 0.7mm 2mm; border-bottom: 0; }
.ans { font-size: 7pt; color: #999; margin: 1mm 0 0; }
.c-why { width: 34mm; color: #666; font-size: 6.8pt; } .c-min { width: 9mm; color: #555; text-align: right; }
.journal { color: #aaa; font-size: 8pt; margin-top: 1.5mm; white-space: nowrap; overflow: hidden; }
.bd.rd { background: #fde2e1; color: #b3261e; } .bd.mk { background: #ffefd5; color: #a65c00; }
.orig { border: 1px solid #f1c27d; background: #fff8ee; border-radius: 2mm; padding: 2mm 3mm; font-size: 8.6pt; margin-bottom: 1.5mm; }
.calgrid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 1.6mm; }
.cal { border: 1px solid #dfe3ea; border-radius: 1.6mm; padding: 1.4mm; min-height: 15mm; font-size: 7pt; display: flex; flex-direction: column; }
.cal b { font-size: 8.5pt; } .cal span { color: #666; } .cal i { font-style: normal; color: #0b57d0; margin-top: 0.8mm; line-height: 1.25; }
.cal.rv { background: #fff4e5; border-color: #f1c27d; } .cal.rv i { color: #b45309; }
.cal.fm { background: #fde2e1; border-color: #f5a3a0; } .cal.fm i { color: #b3261e; }
table.log { font-size: 7.4pt; } table.log th, table.log td { border-bottom: 0.5px solid #ddd; padding: 1mm 1.5mm; text-align: left; }
.logs { display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; } table.log td:nth-child(4), table.log td:nth-child(5) { width: 18mm; }
table.conf { font-size: 8.4pt; width: 120mm; } table.conf th, table.conf td { border-bottom: 0.5px solid #ddd; padding: 1.3mm 2mm; text-align: center; }
table.conf td:first-child, table.conf th:first-child { text-align: left; }
"""
    css = css.replace('content: "The Google Problem Ladder"', f'content: "{footer}"')
    html = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>'
            f'<style>{css}</style></head><body>{"".join(out)}</body></html>')
    src = OUT / f"month_{mode}.html"
    src.write_text(html)
    print_pdf(pdf, src)
    keys = [it["key"] for it in lc_all + or_all]
    json.dump({"start": start.isoformat(), "mode": mode, "items": keys}, open(OUT / f"month_{mode}.json", "w"))
    return {"days": len(days), "lc": len(lc_all), "google_questions": len(or_all), "unique": len(set(keys)),
            "premium": prem, "lc_solved_before": solved, "end": end.isoformat(),
            "day_minutes": [sum(it["mins"] for it in x["items"]) for k, x in days if k == "study"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-11-27")
    ap.add_argument("--source", choices=["company", "interview"], default="interview")
    ap.add_argument("--recency", choices=["prefer_recent", "recent_only", "all_years"], default="prefer_recent")
    a = ap.parse_args()
    start = datetime.date.fromisoformat(a.start)
    A, disc, rep = load_all()
    if a.source == "company":
        days, weeks = company_days(A, disc, rep)
        pdf = SHEETS / "Google_30_Day_Sheet.pdf"
    else:
        days, weeks = interview_days(A, disc, rep, a.recency)
        pdf = SHEETS / "Google_30_Day_Interview_Sheet.pdf"
    print(render(days, weeks, a.source, start, pdf))


if __name__ == "__main__":
    main()

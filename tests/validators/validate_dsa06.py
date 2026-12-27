"""Validate problems/dsa06.py (Campus split): references vs brute force, cases and the wrong answers their texts quote,
hidden tests (order, keys, limits, constraints, expected values), check() diagnostics, entry points (Python _pick and the
C++ chooser hook), sample solutions through the real graders (harness.py via evaluator, and cpp_runner), the precision
margin of correct C++ solutions, end to end through evaluator.run_tests_for, and prompt rendering (dsa06 is added to
problems.IDS in memory only; problems/__init__.py is not touched).

    python3 validate_dsa06.py            everything
    python3 validate_dsa06.py cpp W      only the sample solutions whose names contain one of the words"""
import os
import json
import math
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

ROOM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room"))
sys.path.insert(0, ROOM)
SCRATCH = Path(__file__).resolve().parent / "dsa06_validate_tmp"
SCRATCH.mkdir(exist_ok=True)
tempfile.tempdir = str(SCRATCH)  # the runner's build directories and candidate files go here, not to the system temp dir
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
import problems  # noqa: E402

if "dsa06" not in problems.IDS:
    problems.IDS.append("dsa06")  # in memory only: the file is not touched
from problems import cases_for_prompt, get, statement_with_marker  # noqa: E402
from problems import dsa06 as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []
ONLY = sys.argv[1:]
INT_MAX = 2 ** 31 - 1
TOL = m.TOL
SPAN = 10 ** 9


def problem(what):
    PROBLEMS.append(what)
    print("    PROBLEM:", what)


def run_python(src):
    """evaluator.run_hidden_tests, but the harness process first adds dsa06 to problems.IDS (in memory), since the
    module is not registered yet."""
    path = SCRATCH / "candidate.py"
    path.write_text(src)
    boot = (f"import sys; sys.path.insert(0, {ROOM!r}); import problems; problems.IDS.append('dsa06'); "
            f"sys.argv = ['harness.py', 'dsa06', {str(path)!r}]; import harness; harness.main()")
    p = subprocess.run([sys.executable, "-I", "-c", boot], capture_output=True, text=True, timeout=600, cwd=ROOM)
    lines = [ln for ln in p.stdout.strip().splitlines() if ln.startswith("{")]
    if not lines:
        return {"error": "test runner crashed: " + (p.stderr.strip()[-400:] or "no output")}
    return json.loads(lines[-1])


def area(r):
    return (r[2] - r[0]) * (r[3] - r[1])


def left_area_float(rects, c):
    return sum((y2 - y1) * max(0.0, min(c, x2) - x1) for x1, y1, x2, y2 in rects)


# ------------------------------------------------------------------------------------------------ bug models
def one_at_a_time(rects):
    """Sort by x1, add whole areas until half is passed, then cut only that building."""
    total, acc = sum(map(area, rects)), 0
    for x1, y1, x2, y2 in sorted(rects):
        a = (x2 - x1) * (y2 - y1)
        if 2 * (acc + a) >= total:
            return x1 + Fraction(total - 2 * acc, 2 * (y2 - y1))
        acc += a


def int_half(rects):
    """The sweep with half = total / 2 in integer division."""
    xs, hs = m.strips(rects)
    total = sum(h * (b - a) for a, b, h in zip(xs, xs[1:], hs))
    half, acc = total // 2, 0
    for k, (a, b) in enumerate(pairwise(xs)):
        s = hs[k] * (b - a)
        if s and acc + s >= half:
            return a + Fraction(half - acc, hs[k])
        acc += s


def bisect_float(rects, lo, hi, steps=100, stop_equal=False):
    total = sum(map(area, rects))
    for _ in range(steps):
        mid = (lo + hi) / 2
        left = left_area_float(rects, mid)
        if stop_equal and 2 * left == total:
            return mid
        if 2 * left < total:
            lo = mid
        else:
            hi = mid
    return hi


def merge_bug_strips(rects):
    """union_strips with the classic merge slip: the merged end becomes the next interval's end, not the larger one."""
    xs = sorted({x for r in rects for x in (r[0], r[2])})
    hs = []
    for a, b in pairwise(xs):
        iv = sorted((r[1], r[3]) for r in rects if r[0] <= a and b <= r[2])
        total, j = 0, 0
        while j < len(iv):
            s, e = iv[j]
            q = j + 1
            while q < len(iv) and iv[q][0] <= e:
                e = iv[q][1]
                q += 1
            total += e - s
            j = q
        hs.append(total)
    return xs, hs


def random_pile(rng):
    n = rng.randint(1, 9)
    out = []
    for _ in range(n):
        x1, y1 = rng.randint(-8, 7), rng.randint(-8, 7)
        out.append([x1, y1, min(8, x1 + rng.randint(1, 9)), min(8, y1 + rng.randint(1, 9))])
    return out


# ------------------------------------------------------------------------------------------------ (a)
print("(a) references vs brute force")
t0 = time.time()
rng = random.Random(20250609)
gaps = 0
for it in range(4000):
    if it % 2 == 0:
        rects = m.random_base(rng, it)
    else:
        lo_, hi_ = rng.choice([(-6, 6), (-30, 30), (0, 12)])
        rects = m.disjoint_random(rng, rng.randint(1, 10), lo_, hi_, rng.randint(1, 12), rng.randint(1, 12))
    assert all(not m._overlaps(p, q) for i, p in enumerate(rects) for q in rects[:i])
    ex, bf = m.split_exact(rects), m.brute_exact(rects)
    assert ex == bf, (rects, ex, bf)
    assert m.reference(rects) == m.brute(rects) == float(ex[0])
    gaps += ex[0] < ex[1]
    # with no overlaps the follow-up's answer is the base answer; copies change nothing in the covered area
    assert m.split_exact(rects, True) == ex
    assert m.split_exact(rects + [list(r) for r in rects[: rng.randint(0, len(rects))]], True) == ex
    fu = m.random_overlap(rng, it) if it % 2 == 0 else random_pile(rng)
    ex2, bf2 = m.split_exact(fu, True), m.brute_exact(fu, True)
    assert ex2 == bf2, (fu, ex2, bf2)
    assert m.reference_overlap(fu) == m.brute_overlap(fu) == float(ex2[0])
for k in range(1, 25):  # nested strips [-i, 0, 2i, 1]: the covered area is [-k, 2k] x [0, 1], so c = k / 2
    nested = [[-i, 0, 2 * i, 1] for i in range(1, k + 1)]
    assert m.split_exact(nested, True) == m.brute_exact(nested, True) == (Fraction(k, 2), Fraction(k, 2))
for it in range(300):  # band_pieces: the pieces cover exactly their bands
    pieces, tiles = m.band_pieces(rng, rng.randint(1, 5), rng.randint(2, 6))
    assert len(pieces) == 2 * len(tiles)
    assert m.split_exact(pieces, True) == m.brute_exact(pieces, True) == m.split_exact(tiles)
    assert not any(m._overlaps(p, q) for i, p in enumerate(tiles) for q in tiles[:i])
print(f"    split_exact == brute force (smallest and largest c) on 4000 base inputs ({gaps} with a gap) and 4000 "
      f"follow-up inputs; no overlaps: union == base; copies: union unchanged; nested strips and band pieces checked "
      f"({time.time() - t0:.1f} s)")

# ------------------------------------------------------------------------------------------------ (b)
print("(b) cases, examples and the wrong answers the texts quote")
ids = [c["id"] for c in m.CASES]
assert ids == ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "F1", "F2", "F3", "F4"], ids
assert all(set(c) == {"id", "label", "doc", "expected", "catches"} for c in m.CASES)
docs = {}
for c in m.CASES:
    if c["id"] == "F1":
        assert c["doc"] == m.FOLLOWUP_DOC and c["expected"].startswith("3.5")
        continue
    ns = {}
    exec(c["doc"], {}, ns)
    rects = docs[c["id"]] = ns["rects"]
    fu = c["id"].startswith("F")
    out = m.reference_overlap(rects) if fu else m.reference(rects)
    shown = float(c["expected"].split()[0])
    assert abs(shown - out) <= 5e-7, (c["id"], c["expected"], out)  # item 4: the case's answer is the reference's
    assert c["expected"] == m._show(m.split_exact(rects, fu)[0])
    assert f"Correct: {c['expected'].split()[0]}" in c["catches"], c["id"]
    if len(rects) <= 10:
        assert m.split_exact(rects, fu) == m.brute_exact(rects, fu)
        if not fu:
            assert not any(m._overlaps(p, q) for i, p in enumerate(rects) for q in rects[:i])
expect = {"T1": "3.6", "T2": "2", "T3": "-7.25", "T4": "2.5", "T5": "45000", "T6": "999999998.5", "T7": "100000",
          "F2": "3.625", "F3": "1.6875", "F4": "2.083333 (= 25/12)"}
assert {c["id"]: c["expected"] for c in m.CASES if c["id"] != "F1"} == expect
D = docs
assert one_at_a_time(D["T1"]) == 3 and m.split_exact(D["T1"]) == (Fraction(18, 5),) * 2
assert m.split_exact(D["T2"]) == (2, 5) and bisect_float(D["T2"], 0.0, 6.0, stop_equal=True) == 3.0
assert abs(bisect_float(D["T2"], 0.0, 6.0) - 2) < 1e-9  # "<" converges to the smallest c
lo, hi = 0.0, 6.0  # a binary search that moves lo when both sides are equal (<=) ends at the largest c
total = sum(map(area, D["T2"]))
for _ in range(100):
    mid = (lo + hi) / 2
    lo, hi = (mid, hi) if 2 * left_area_float(D["T2"], mid) <= total else (lo, mid)
assert abs(hi - 5) < 1e-9
assert abs(bisect_float(D["T3"], 0.0, max(0, max(r[2] for r in D["T3"])))) < 1e-9  # lo = 0: ends at 0
assert math.ceil(m.split_exact(D["T4"])[0]) == 3 and int_half(D["T4"]) == Fraction(12, 5)
assert sum(map(area, D["T4"])) == 7
assert 60000 * 60000 > INT_MAX and area(D["T5"][1]) < INT_MAX
f32 = struct.unpack("f", struct.pack("f", 999999998.5))[0]
assert f32 % 64 == 0 and abs(f32 - 999999998.5) >= 1
assert struct.unpack("f", struct.pack("f", 999999935.0))[0] % 64 == 0
err40 = abs(bisect_float(D["T6"], -1e9, 1e9, steps=40) - 999999998.5)
err48 = 2e9 / 2 ** 48
assert 1e-5 < err40 < 3e-3 and err48 < 1e-5 < 2e9 / 2 ** 47, err40
lo, hi, loops = -1e9, 1e9, 0
total = sum(map(area, D["T6"]))
while hi - lo > 1e-7 and loops < 100000:
    mid = (lo + hi) / 2
    lo, hi = (mid, hi) if 2 * left_area_float(D["T6"], mid) < total else (lo, mid)
    loops += 1
assert loops == 100000 and hi - lo == math.ulp(hi) > 1e-7  # never ends: neighbouring doubles 1.2e-7 apart
t7 = D["T7"]
assert len(t7) == 200000 and m.split_exact(t7) == (100000, 100000)
steps = 100000 * len(t7)  # edges 1..100000 evaluated from scratch before it stops
assert 1.9e10 < steps < 2.1e10
assert m.split_exact(D["F2"]) == (Fraction(57, 16),) * 2 and float(Fraction(57, 16)) == 3.5625
assert m.split_exact(D["F3"])[0] == Fraction(33, 20)  # 1.65: the heights added up
assert m.split_bounds(*merge_bug_strips(D["F4"]))[0] == Fraction(13, 6) and m._show(Fraction(13, 6)).startswith(
    "2.166667")
assert m.split_exact(D["F4"])[0] == Fraction(29, 14) and m._show(Fraction(29, 14)).startswith("2.071429")
assert m.split_bounds(*merge_bug_strips(D["F3"]))[0] == m.split_exact(D["F3"], True)[0]  # F3 is not about nesting
assert m.reference(m.EXAMPLES[0]) == 2.25 and m.split_exact(m.EXAMPLES[1]) == (1, 4)
assert m.reference_overlap(m.FOLLOWUP_EXAMPLE) == 3.5 and m.reference(m.FOLLOWUP_EXAMPLE) == 3.3
assert "Output: 2.25" in m.STATEMENT and "Output: 1 " in m.STATEMENT and "Output: 3.5" in m.FOLLOWUP_DOC
assert "would give 3.3" in m.FOLLOWUP_DOC
xs_, hs_ = m.union_strips(m.FOLLOWUP_EXAMPLE)
assert sum(h * (b - a) for (a, b), h in zip(pairwise(xs_), hs_)) == 16
print("    case answers:", {k: v for k, v in expect.items()})
print("    quoted wrong answers verified: T1 one at a time 3; T2 > gives 5, stop-when-equal 3; T3 lo = 0 gives 0; "
      "T4 integer search 3, integer half 2.4; T6 float multiples of 64, 40 steps err %.1e, eps 1e-7 loops forever; "
      "T7 2 x 10^10 steps; F2 3.5625; F3 1.65; F4 merge slip 2.166667, twice 2.071429" % err40)

# ------------------------------------------------------------------------------------------------ (c)
print("(c) hidden tests")
t0 = time.time()
tests = m.hidden_tests()
build = time.time() - t0
labels = [t["label"] for t in tests]
assert len(set(labels)) == len(labels)
kinds = [("large " if "large" in t["label"] else "small ") + t["scope"] for t in tests]
order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
assert order == ["small base", "small followup", "large base", "large followup"], order
B = [t for t in tests if t["scope"] == "base"]
F = [t for t in tests if t["scope"] == "followup"]
LB = [t for t in B if t["label"].startswith("large")]
LF = [t for t in F if t["label"].startswith("follow-up large")]
SB = [t for t in B if t not in LB]
SF = [t for t in F if t not in LF]
for t in tests:
    lab = t["label"]
    keys = {"label", "scope", "rects", "expected", "last", "timeout", "cpp_timeout"} | (
        {"twice"} if t["scope"] == "followup" else set())
    assert set(t) == keys, lab
    assert t["timeout"] == 10 and t["cpp_timeout"] == (3 if "large" in lab else 2), lab
    if t["scope"] == "base":
        assert ("large" in lab) == lab.startswith("large"), lab
        assert lab.startswith("large") or ("random" in lab) == lab.startswith("random"), lab
    else:
        assert lab.startswith("follow-up") and ("large" in lab) == lab.startswith("follow-up large"), lab
        assert "large" in lab or ("random" in lab) == lab.startswith("follow-up: random"), lab
    rects = t["rects"]
    assert 1 <= len(rects) <= 200000, lab
    assert all(len(r) == 4 and all(type(v) is int for v in r) for r in rects), lab
    assert all(-SPAN <= r[0] < r[2] <= SPAN and -SPAN <= r[1] < r[3] <= SPAN for r in rects), lab
    assert sum(map(area, rects)) <= 10 ** 10, lab
    assert t["expected"] <= t["last"] and all(math.isfinite(t[k]) for k in ("expected", "last")), lab
assert sum(x.startswith("random") for x in labels) == 150
assert sum(x.startswith("follow-up: random") for x in labels) == 41
assert len(LB) == 5 and len(LF) == 3 and all(len(t["rects"]) == 200000 for t in LB)
EXACT = {}
for t in SB + SF:  # small tests: expected and last recomputed by the independent brute force
    fu = t["scope"] == "followup"
    lo, hi = m.brute_exact(t["rects"], fu) if len(t["rects"]) <= 40 else m.split_exact(t["rects"], fu)
    if len(t["rects"]) > 40:  # the 300-rectangle pile: the compressed-grid brute force is too slow; C1 and C3 check it
        assert fu and len(t["rects"]) == 300
    assert (float(lo), float(hi)) == (t["expected"], t["last"]), t["label"]
    EXACT[t["label"]] = (lo, hi)
    if not fu:
        assert not any(m._overlaps(p, q) for i, p in enumerate(t["rects"]) for q in t["rects"][:i]), t["label"]
    else:
        assert t["twice"] == float(m.brute_exact(t["rects"])[0] if len(t["rects"]) <= 40 else
                                   m.split_exact(t["rects"])[0]), t["label"]
for t in LB:
    EXACT[t["label"]] = m.split_exact(t["rects"])
    assert tuple(map(float, EXACT[t["label"]])) == (t["expected"], t["last"])
# structural checks of the large tests (their values are also matched by two C++ solutions in (e) and (h))
assert LB[0]["expected"] == LB[0]["last"] == 100000
mir = LB[3]["rects"]
assert sorted(mir) == sorted(m.mirror(mir, 0)) and LB[3]["expected"] == max(r[2] for r in mir if r[2] < 0) == -LB[3][
    "last"]
assert [-20000, -25000, 80000, 25000] in LB[4]["rects"] and -20000 < LB[4]["expected"] < 80000
assert LF[2]["expected"] == LF[2]["last"] == 40000 and sorted(LF[2]["rects"]) == sorted(
    [[-i, 0, 2 * i, 1] for i in range(1, 80001)])
for t in LF:
    assert abs(t["twice"] - t["expected"]) > 1, t["label"]  # counting overlaps twice moves the line
# C++ helper: covered area (a sweep with a segment tree) and the sum of areas, to prove that the large base tests have no
# overlaps and the large follow-up tests do
CHECKER = SCRATCH / "areas.cpp"
CHECKER.write_text("#include <bits/stdc++.h>\nusing namespace std;\n" + m.CPP_OVERLAP.split("double split_line_overlap")[0]
                   + r"""
int main() {
    string scope; size_t n, c; cin >> scope >> n >> c;
    vector<array<long long, 4>> r(n);
    for (auto& q : r) cin >> q[0] >> q[1] >> q[2] >> q[3];
    vector<long long> ys;
    for (auto& q : r) { ys.push_back(q[1]); ys.push_back(q[3]); }
    sort(ys.begin(), ys.end()); ys.erase(unique(ys.begin(), ys.end()), ys.end());
    auto at = [&](long long y) { return int(lower_bound(ys.begin(), ys.end(), y) - ys.begin()); };
    vector<array<long long, 4>> ev;
    long long sum = 0, covered = 0;
    for (auto& q : r) { ev.push_back({q[0], 1, q[1], q[3]}); ev.push_back({q[2], -1, q[1], q[3]}); sum += (q[2] - q[0]) * (q[3] - q[1]); }
    sort(ev.begin(), ev.end());
    Cover cov(ys);
    int m = ys.size() - 1;
    for (size_t i = 0; i + 1 < ev.size(); i++) {
        cov.add(1, 0, m, at(ev[i][2]), at(ev[i][3]), ev[i][1]);
        covered += (ev[i + 1][0] - ev[i][0]) * cov.len[1];
    }
    cout << covered << " " << sum << "\n";
}
""")
cpp_runner._shim()
subprocess.run([cpp_runner.CXX, "-std=c++17", "-O2", "-I", str(cpp_runner.SHIM), "-o", str(SCRATCH / "areas"),
                str(CHECKER)], check=True)


def covered_and_sum(t):
    p = subprocess.run([str(SCRATCH / "areas")], input=cpp_runner._serialize(t["scope"], ["grid"], [t["rects"]]),
                       capture_output=True, text=True, timeout=60)
    return tuple(map(int, p.stdout.split()))


for t in SB[:20] + SF[:20]:  # the checker agrees with Python on small inputs
    xs, hs = m.union_strips(t["rects"])
    assert covered_and_sum(t) == (sum(h * (b - a) for (a, b), h in zip(pairwise(xs), hs)), sum(map(area, t["rects"])))
for t in LB:
    cov, tot = covered_and_sum(t)
    assert cov == tot, t["label"]  # no overlaps
for t in LF:
    cov, tot = covered_and_sum(t)
    assert cov < tot, t["label"]
    print(f"    {t['label'][:70]}: covered {cov:.3e} of {tot:.3e} summed area")
assert all(m.check(t["expected"], t)[0] and m.check([repr(t["expected"])], t)[0] for t in tests)
print(f"    {len(B)} base + {len(F)} follow-up tests ({len(SB)} + {len(SF)} small, {len(LB)} + {len(LF)} large; 150 + 41 "
      f"random) built in {build:.2f} s; order, keys, limits and labels OK; small answers match the brute force; "
      f"large base tests have no overlaps; {sum(t['expected'] < t['last'] for t in B)} base tests have a gap")

T = {t["label"]: t for t in tests}
TL = {c["id"]: c["label"] for c in m.CASES}
EX1, EX2, FEX = "example 1 from the statement", "example 2 from the statement", "follow-up: example"
chk = m.check
assert chk(["1"], T[EX2])[0] and chk(1, T[EX2])[0] and chk(1.000009, T[EX2])[0] and chk(Fraction(1), T[EX2])[0]
assert chk(Decimal("1.0"), T[EX2])[0] and chk(["0.99999999999999989"], T[EX2])[0] and chk((1.0,), T[EX2])[0] is False
assert not chk(1.00002, T[EX2])[0]
ok, d = chk(4.0, T[EX2])
assert not ok and "every c from 1 to 4" in d and "smallest" in d, d
ok, d = chk(3.0, T[TL["T4"]])
assert not ok and "an integer" in d, d
ok, d = chk(["3"], T[TL["T1"]])
assert not ok and "leaves 7 on the left and 13 on the right" in d and "an integer" in d, d
ok, d = chk(3.5625, T[TL["F2"]])
assert not ok and "counts twice" in d, d
for bad in (None, True, "1", [1, 2], ["x"], ["nan"], ["inf"], float("nan"), [], {"c": 1}):
    ok, d = chk(bad, T[EX2])
    assert not ok and ("expected a number" in d or "expected 1" in d), (bad, d)
print("    check(): numbers, one-word C++ lists, Fraction and Decimal accepted within 1e-5; gap, integer, two-sides and "
      "counted-twice diagnostics; junk rejected")

# ------------------------------------------------------------------------------------------------ (d)
print("(d) entry points")


def ns_of(code):
    ns = {"__name__": "candidate"}  # functions and classes defined here get __module__ == "candidate"
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [
    ("def area_left(rects, x):\n    return 0\ndef total_area(rects):\n    return 1\n"
     "def split_line(rects):\n    return 2\ndef split_line_overlap(rects):\n    return 3\n",
     "split_line", "split_line_overlap"),
    ("class Solution:\n    def separateSquares(self, squares):\n        return 1\n"
     "    def separateSquaresII(self, squares):\n        return 2\n",
     "Solution.separateSquares", "Solution.separateSquaresII"),
    ("def solve(rects):\n    return 1\ndef solve2(rects):\n    return 2\n", "solve", "solve2"),
    ("def split_line_overlap(rects):\n    return 3\n", "split_line_overlap", "split_line_overlap"),
    ("def find_split(rects):\n    return 1\ndef merge_intervals(iv):\n    return iv\n"
     "def union_length(intervals):\n    return 0\n", "find_split", None),
    ("def total_area(rects):\n    return 5\ndef campus_split(rects):\n    return 1\n", "campus_split", None),
    ("def splitLine(rects):\n    return 1\ndef splitLineUnion(rects):\n    return 2\n", "splitLine", "splitLineUnion"),
    ("def go(rects):\n    return 1\n", "go", None),
    ("def split_line2(rects):\n    return 1\n", "split_line2", None),
    ("def split_line_brute(rects):\n    return 0\ndef split_line_fast(rects):\n    return 1\n",
     "split_line_fast", None),
    ("def helper(rects):\n    return 0\ndef equal_area_line(rects):\n    return 1\n"
     "def equal_area_line_overlap(rects):\n    return 2\n", "equal_area_line", "equal_area_line_overlap"),
]
for code, base, fu in PICKS:
    ns = ns_of(code)
    assert m._pick(ns, False)[1] == base, (code, m._pick(ns, False)[1])
    try:
        got = m._pick(ns, True)[1]
    except EntryNotFound:
        got = None
    assert got == fu, (code, got)
run = m.entry(ns_of(PICKS[0][0]))
assert run({"scope": "base", "rects": [[0, 0, 1, 1]]}) == 2 and run({"scope": "followup", "rects": [[0, 0, 1, 1]]}) == 3
try:
    m.entry(ns_of("def area_left(rects, x):\n    return 0\n"))
    raise AssertionError("no entry point expected")
except EntryNotFound:
    pass
CPP_LAYOUTS = [
    (r"""
long long totalArea(vector<vector<int>>& r) { return 0; }
double leftArea(vector<vector<int>>& r, double x) { return 0; }
double split_line(vector<vector<int>>& rects) { return 1; }
double split_line_overlap(vector<vector<int>>& rects) { return 2; }
""", ("split_line", None), ("split_line_overlap", None)),
    (r"""
class Solution {
public:
    double separateSquares(vector<vector<int>>& squares) { return 1; }
    double separateSquaresII(vector<vector<int>>& squares) { return 2; }
};""", ("separateSquares", "Solution"), ("separateSquaresII", "Solution")),
    (r"""
double solve(const vector<vector<long long>>& r) { return 1; }
double solve2(vector<vector<long long>> r) { return 2; }
""", ("solve", None), ("solve2", None)),
    ("double split_line(vector<vector<double>>& rects) { return 1; }\n", ("split_line", None), None),
    (r"""
long long unionLength(vector<vector<int>>& iv) { return 0; }
double splitLine(vector<vector<int>>& rects) { return 1; }
""", ("splitLine", None), None),
    (r"""
vector<double> events(vector<vector<int>>& r) { return {}; }
void sortRects(vector<vector<int>>& r) {}
bool valid(vector<vector<int>>& r) { return true; }
double findSplit(vector<vector<int>>& r) { return 1; }
""", ("findSplit", None), None),
    ("double split_line_overlap(vector<vector<int>>& rects) { return 2; }\n", ("split_line_overlap", None),
     ("split_line_overlap", None)),
    (r"""
struct Rect { int x1, y1, x2, y2; };
double area(vector<vector<int>>& r) { return 0; }
long double split_line(std::vector<std::vector<int> > const& rects) { return 1; }
double split_line_v2(vector<vector<int>>& rects) { return 2; }
""", ("split_line", None), ("split_line_v2", None)),
]
for src, want_b, want_f in CPP_LAYOUTS:
    funcs = cpp_runner.find_functions(src)
    cb = cpp_runner._choose(funcs, m.CPP["base"], [])
    cf = cpp_runner._choose(funcs, m.CPP["followup"], [cb] if cb else [])
    got_b = (cb["name"], cb["owner"]) if cb else None
    got_f = (cf["name"], cf["owner"]) if cf else None
    assert (got_b, got_f) == (want_b, want_f), (src, got_b, got_f)
assert cpp_runner._choose.__dict__.get("takes_chooser") is True
print(f"    Python _pick: {len(PICKS)} layouts right (helpers, LeetCode class, solve2, a lone follow-up function, "
      f"merge/union helpers, numbered base); C++ chooser: {len(CPP_LAYOUTS)} layouts right (class methods, long long "
      f"and double grids, helpers skipped, non-numeric returns skipped, _v2 follow-up)")

# ------------------------------------------------------------------------------------------------ (e)
print("(e) sample solutions through the real graders")
CPP_PER_STRIP = r"""
double split_line_overlap(vector<vector<int>>& rects) {
    vector<int> xs;
    for (auto& r : rects) { xs.push_back(r[0]); xs.push_back(r[2]); }
    sort(xs.begin(), xs.end());
    xs.erase(unique(xs.begin(), xs.end()), xs.end());
    int k = xs.size() - 1;
    vector<long long> cover(k);
    long long total = 0;
    for (int i = 0; i < k; i++) {
        vector<pair<int, int>> iv;                       // y-intervals over the strip [xs[i], xs[i + 1]]
        for (auto& r : rects)
            if (r[0] <= xs[i] && xs[i + 1] <= r[2]) iv.push_back({r[1], r[3]});
        sort(iv.begin(), iv.end());
        long long len = 0;
        for (size_t j = 0; j < iv.size();) {
            int s = iv[j].first, e = iv[j].second;
            size_t q = j + 1;
            while (q < iv.size() && iv[q].first <= e) { MERGE; q++; }
            len += e - s;
            j = q;
        }
        cover[i] = len;
        total += len * (xs[i + 1] - xs[i]);
    }
    long long area = 0;
    for (int i = 0; i < k; i++) {
        long long strip = cover[i] * (xs[i + 1] - xs[i]);
        if (strip > 0 && 2 * (area + strip) >= total) return xs[i] + (total - 2.0 * area) / (2.0 * cover[i]);
        area += strip;
    }
    return xs.back();
}
"""
CPP = {
    "cpp C1 binary search + segment tree (the SPEC's code)": m.CPP_BINARY + "\n" + m.CPP_OVERLAP,
    "cpp C2 sweep + per-strip merge (correct, follow-up O(n^2 log n))":
        m.CPP_SWEEP + CPP_PER_STRIP.replace("MERGE", "e = max(e, iv[q].second)"),
    "cpp C3 LeetCode class, long double, vector<vector<double>>, eps loop, map + segment tree": r"""
class Solution {
public:
    long double splitLine(vector<vector<double>>& rects) {
        long double lo = 1e18, hi = -1e18, total = 0;
        for (auto& r : rects) {
            lo = min(lo, (long double)r[0]);
            hi = max(hi, (long double)r[2]);
            total += (long double)(r[2] - r[0]) * (r[3] - r[1]);
        }
        while (hi - lo > 1e-6) {
            long double mid = (lo + hi) / 2, left = 0, right = 0;
            for (auto& r : rects) {
                long double h = r[3] - r[1];
                if (mid >= r[2]) left += (r[2] - r[0]) * h;
                else if (mid <= r[0]) right += (r[2] - r[0]) * h;
                else { left += (mid - r[0]) * h; right += (r[2] - mid) * h; }
            }
            if (left < right) lo = mid;
            else hi = mid;
        }
        return (lo + hi) / 2;
    }

    double splitLineOverlap(vector<vector<int>>& rects) {
        map<int, int> id;
        for (auto& r : rects) { id[r[1]]; id[r[3]]; }
        vector<long long> ys;
        for (auto& [y, k] : id) { k = ys.size(); ys.push_back(y); }
        int m = ys.size() - 1;
        vector<int> cnt(4 * m + 4, 0);
        vector<long long> len(4 * m + 4, 0);
        function<void(int, int, int, int, int, int)> upd = [&](int node, int l, int r, int a, int b, int v) {
            if (b <= l || r <= a) return;
            if (a <= l && r <= b) cnt[node] += v;
            else { int mid = (l + r) / 2; upd(2 * node, l, mid, a, b, v); upd(2 * node + 1, mid, r, a, b, v); }
            if (cnt[node] > 0) len[node] = ys[r] - ys[l];
            else if (r - l == 1) len[node] = 0;
            else len[node] = len[2 * node] + len[2 * node + 1];
        };
        vector<tuple<int, int, int, int>> ev;
        for (auto& r : rects) {
            ev.emplace_back(r[0], 1, id[r[1]], id[r[3]]);
            ev.emplace_back(r[2], -1, id[r[1]], id[r[3]]);
        }
        sort(ev.begin(), ev.end());
        vector<array<long long, 3>> strips;
        long long total = 0;
        for (size_t i = 0; i < ev.size(); i++) {
            auto [x, v, a, b] = ev[i];
            upd(1, 0, m, a, b, v);
            if (i + 1 < ev.size()) {
                long long w = get<0>(ev[i + 1]) - x;
                if (w > 0 && len[1] > 0) { strips.push_back({x, w, len[1]}); total += w * len[1]; }
            }
        }
        long long acc = 0;
        for (auto& s : strips) {
            if (2 * (acc + s[1] * s[2]) >= total) return s[0] + (total - 2.0 * acc) / (2.0 * s[2]);
            acc += s[1] * s[2];
        }
        return 0;
    }
};
""",
    "cpp W1 gap rule: > instead of >= (no follow-up)": m.CPP_SWEEP.replace(
        "if (strip > 0 && 2 * (area + strip) >= total)", "if (2 * (area + strip) > total)"),
    "cpp W2 search range from 0 (coordinates assumed >= 0); follow-up correct": m.CPP_BINARY.replace(
        "lo = 2e9, hi = -2e9;", "lo = 0, hi = 0;").replace("        lo = min(lo, (double)r[0]);\n", "")
        + "\n" + m.CPP_OVERLAP,
    "cpp W3 int areas and total (no follow-up)": r"""
double split_line(vector<vector<int>>& rects) {
    vector<pair<int, int>> edges;
    int total = 0;
    for (auto& r : rects) {
        int h = r[3] - r[1];
        total += (r[2] - r[0]) * h;
        edges.push_back({r[0], h});
        edges.push_back({r[2], -h});
    }
    sort(edges.begin(), edges.end());
    int area = 0, height = 0;
    for (size_t i = 0; i + 1 < edges.size(); i++) {
        height += edges[i].second;
        int strip = height * (edges[i + 1].first - edges[i].first);
        if (strip > 0 && 2 * (area + strip) >= total)
            return edges[i].first + (total - 2.0 * area) / (2.0 * height);
        area += strip;
    }
    return edges.back().first;
}
""",
    "cpp W4 O(n^2): every edge from scratch (no follow-up)": r"""
double split_line(vector<vector<int>>& rects) {
    vector<int> xs;
    long long total = 0;
    for (auto& r : rects) { xs.push_back(r[0]); xs.push_back(r[2]); total += 1LL * (r[2] - r[0]) * (r[3] - r[1]); }
    sort(xs.begin(), xs.end());
    xs.erase(unique(xs.begin(), xs.end()), xs.end());
    long long prev = 0;
    for (size_t k = 1; k < xs.size(); k++) {
        long long left = 0;                              // the area left of xs[k], from scratch
        for (auto& r : rects)
            left += 1LL * (r[3] - r[1]) * (min(xs[k], r[2]) - min(xs[k], r[0]));
        if (2 * left >= total)
            return xs[k - 1] + (total / 2.0 - prev) * (xs[k] - xs[k - 1]) / (left - prev);
        prev = left;
    }
    return xs.back();
}
""",
    "cpp W5 follow-up reuses the base solution (overlaps counted twice)": m.CPP_BINARY + r"""
double split_line_overlap(vector<vector<int>>& rects) {
    return split_line(rects);                            // the same sweep works for overlaps
}
""",
    "cpp W6 integer binary search (post 5587195), no follow-up": r"""
double split_line(vector<vector<int>>& rects) {
    long long total = 0;
    int lo = INT_MAX, hi = INT_MIN;
    for (auto& r : rects) {
        total += 1LL * (r[2] - r[0]) * (r[3] - r[1]);
        lo = min(lo, r[0]);
        hi = max(hi, r[2]);
    }
    while (lo < hi) {                                    // the smallest integer x whose left area is at least half
        int mid = lo + (hi - lo) / 2;
        long long left = 0;
        for (auto& r : rects) left += 1LL * (r[3] - r[1]) * max(0, min(mid, r[2]) - r[0]);
        if (2 * left >= total) hi = mid;
        else lo = mid + 1;
    }
    return lo;
}
""",
    "cpp W7 one building at a time (sort by x1, cut the current one), no follow-up": r"""
double split_line(vector<vector<int>>& rects) {
    sort(rects.begin(), rects.end());
    long long total = 0, acc = 0;
    for (auto& r : rects) total += 1LL * (r[2] - r[0]) * (r[3] - r[1]);
    for (auto& r : rects) {
        long long a = 1LL * (r[2] - r[0]) * (r[3] - r[1]);
        if (2 * (acc + a) >= total) return r[0] + (total - 2.0 * acc) / (2.0 * (r[3] - r[1]));
        acc += a;
    }
    return 0;
}
""",
    "cpp W8 follow-up merge keeps the next end (not the max)":
        m.CPP_SWEEP + CPP_PER_STRIP.replace("MERGE", "e = iv[q].second"),
}
PY = {
    "py P1 sweep + segment tree (correct)": '''
def split_line(rects):
    edges = []
    total = 0
    for x1, y1, x2, y2 in rects:
        h = y2 - y1
        total += h * (x2 - x1)
        edges.append((x1, h))
        edges.append((x2, -h))
    edges.sort()
    area = height = 0
    for (x, dh), (nx, _) in zip(edges, edges[1:]):
        height += dh
        strip = height * (nx - x)
        if strip > 0 and 2 * (area + strip) >= total:
            return x + (total - 2 * area) / (2 * height)
        area += strip
    return float(edges[-1][0])


def split_line_overlap(rects):
    ys = sorted({y for r in rects for y in (r[1], r[3])})
    at = {y: i for i, y in enumerate(ys)}
    m = len(ys) - 1
    cnt = [0] * (4 * m)
    covered = [0] * (4 * m)

    def add(node, l, r, a, b, v):
        if b <= l or r <= a:
            return
        if a <= l and r <= b:
            cnt[node] += v
        else:
            mid = (l + r) // 2
            add(2 * node, l, mid, a, b, v)
            add(2 * node + 1, mid, r, a, b, v)
        if cnt[node]:
            covered[node] = ys[r] - ys[l]
        elif r - l == 1:
            covered[node] = 0
        else:
            covered[node] = covered[2 * node] + covered[2 * node + 1]

    events = sorted([(r[0], 1, r[1], r[3]) for r in rects] + [(r[2], -1, r[1], r[3]) for r in rects])
    strips, total = [], 0
    for i, (x, v, y1, y2) in enumerate(events):
        add(1, 0, m, at[y1], at[y2], v)
        if i + 1 < len(events) and events[i + 1][0] > x and covered[1]:
            w = events[i + 1][0] - x
            strips.append((x, w, covered[1]))
            total += w * covered[1]
    area = 0
    for x, w, h in strips:
        if 2 * (area + w * h) >= total:
            return x + (total - 2 * area) / (2 * h)
        area += w * h
    return 0.0
''',
    "py P2 binary search, 100 steps (base only)": '''
class Solution:
    def splitLine(self, rects):
        total = sum((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in rects)
        lo, hi = min(r[0] for r in rects), max(r[2] for r in rects)
        for _ in range(100):
            mid = (lo + hi) / 2
            left = 0.0
            for x1, y1, x2, y2 in rects:
                if mid >= x2:
                    left += (x2 - x1) * (y2 - y1)
                elif mid > x1:
                    left += (mid - x1) * (y2 - y1)
            if 2 * left < total:
                lo = mid
            else:
                hi = mid
        return hi
''',
    "py P3 one building at a time (no follow-up)": '''
def split_line(rects):
    rects = sorted(rects)
    total = sum((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in rects)
    acc = 0
    for x1, y1, x2, y2 in rects:
        a = (x2 - x1) * (y2 - y1)
        if 2 * (acc + a) >= total:
            return x1 + (total - 2 * acc) / (2 * (y2 - y1))
        acc += a
''',
}


def labels_where(ts, pred):
    return {t["label"] for t in ts if pred(t)}


ALL_F = {t["label"] for t in F}
GAP = labels_where(B, lambda t: t["last"] - t["expected"] > TOL)
NEG = labels_where(B, lambda t: t["expected"] < -TOL)
NONINT = labels_where(B, lambda t: math.ceil(EXACT[t["label"]][0]) - EXACT[t["label"]][0] > TOL)
ONE = labels_where(B, lambda t: abs(one_at_a_time(t["rects"]) - EXACT[t["label"]][0]) > TOL)
TWICE = labels_where(F, lambda t: abs(t["twice"] - t["expected"]) > TOL)
MERGE = labels_where(SF, lambda t: abs(m.split_bounds(*merge_bug_strips(t["rects"]))[0] - EXACT[t["label"]][0]) > TOL)
RISK = labels_where(B, lambda t: 2 * sum(map(area, t["rects"])) > INT_MAX)  # 2 * (area + strip) can pass 2^31 - 1
LBL, LFL = [t["label"] for t in LB], [t["label"] for t in LF]
print(f"    models: gaps {len(GAP)}, negative answers {len(NEG)}, non-integer {len(NONINT)}, one-at-a-time wrong "
      f"{len(ONE)}, counted twice wrong {len(TWICE)}, merge slip wrong {len(MERGE)}, 2T > 2^31 - 1: {len(RISK)}")
assert {EX2, TL["T2"], "a gap after three buildings", LBL[3]} <= GAP and sum(x.startswith("random") for x in GAP) >= 20
assert {TL["T3"], "one building with negative corners", LBL[3]} <= NEG and sum(x.startswith("random") for x in NEG) >= 20
assert {EX1, TL["T4"], TL["T6"]} <= NONINT and sum(x.startswith("random") for x in NONINT) >= 50
assert {EX1, TL["T1"], LBL[2]} <= ONE and sum(x.startswith("random") for x in ONE) >= 20
assert {FEX, TL["F2"], TL["F3"], TL["F4"]} | set(LFL) <= TWICE and sum("random" in x for x in TWICE) >= 15
assert TL["F4"] in MERGE and sum("random" in x for x in MERGE) >= 3

EXPECT = {
    "cpp C1 binary search + segment tree (the SPEC's code)": {"all_pass": True, "max_large_ms": 2000},
    "cpp C2 sweep + per-strip merge (correct, follow-up O(n^2 log n))": {
        "only_base": set(), "only_fu": set(LFL), "detail": {x: "timed out" for x in LFL}},
    "cpp C3 LeetCode class, long double, vector<vector<double>>, eps loop, map + segment tree": {"all_pass": True},
    "cpp W1 gap rule: > instead of >= (no follow-up)": {
        "only_base": GAP, "only_fu": ALL_F, "fail": [EX2, TL["T2"], LBL[3]],
        "detail": {TL["T2"]: "every c from 2 to 5", FEX: "no follow-up function"}},
    "cpp W2 search range from 0 (coordinates assumed >= 0); follow-up correct": {
        "only_base": NEG, "only_fu": set(), "fail": [TL["T3"], LBL[3]], "detail": {TL["T3"]: "returned 0"}},
    "cpp W3 int areas and total (no follow-up)": {
        "within_base": RISK, "only_fu": ALL_F,
        "fail": [TL["T5"], "total area 10^10 (the limit) in one building",
                 "two buildings with areas 5 x 10^9 and 3 x 10^9"] + LBL[1:]},
    "cpp W4 O(n^2): every edge from scratch (no follow-up)": {
        "within_base": set(LBL), "only_fu": ALL_F, "fail": LBL[:3], "min_timeouts": 3,
        "detail": {LBL[0]: "timed out", LBL[1]: "timed out", LBL[2]: "timed out", LBL[3]: "not run"}},
    "cpp W5 follow-up reuses the base solution (overlaps counted twice)": {
        "only_base": set(), "only_fu": TWICE, "fail": [FEX, TL["F2"], TL["F3"], TL["F4"]] + LFL,
        "detail": {TL["F2"]: "counts twice"}},
    "cpp W6 integer binary search (post 5587195), no follow-up": {
        "only_base": NONINT, "only_fu": ALL_F, "fail": [EX1, TL["T4"], TL["T6"]],
        "detail": {TL["T4"]: "an integer"}},
    "cpp W7 one building at a time (sort by x1, cut the current one), no follow-up": {
        "only_base": ONE, "only_fu": ALL_F, "fail": [EX1, TL["T1"], LBL[2]],
        "detail": {TL["T1"]: "returned 3, expected 3.6"}},
    "cpp W8 follow-up merge keeps the next end (not the max)": {
        "only_base": set(), "only_fu": MERGE | set(LFL), "fail": [TL["F4"]] + LFL,
        "detail": {TL["F4"]: "returned 2.1666667"}},
    "py P1 sweep + segment tree (correct)": {"only_base": set(), "within_fu": set(LFL)},
    "py P2 binary search, 100 steps (base only)": {"within_base": set(LBL), "only_fu": ALL_F, "soft_large": True},
    "py P3 one building at a time (no follow-up)": {"only_base": ONE, "only_fu": ALL_F, "fail": [TL["T1"]]},
}


def verify(name, raw):
    exp_ = EXPECT[name]
    res = raw.get("results") or []
    if not res:
        return [f"no results ({raw.get('error')})"]
    fails = {r["label"] for r in res if not r["passed"]}
    fb = {r["label"] for r in res if not r["passed"] and r["scope"] == "base"}
    ff = fails - fb
    det = {r["label"]: r.get("detail", "") for r in res}
    out = []
    if len(res) != len(tests):
        out.append(f"{len(res)} results for {len(tests)} tests")
    if exp_.get("all_pass") and fails:
        out.append(f"{len(fails)} failures, e.g. {[(x, det[x][:70]) for x in sorted(fails)[:3]]}")
    for key, got in (("only_base", fb), ("only_fu", ff)):
        if key in exp_:
            extra, missing = got - exp_[key], exp_[key] - got
            if extra:
                out.append(f"{key}: unexpected failures {[(x, det[x][:60]) for x in sorted(extra)[:4]]}")
            if missing:
                out.append(f"{key}: should fail {sorted(missing)[:4]}")
    if "within_base" in exp_ and fb - exp_["within_base"]:
        out.append(f"unexpected base failures {[(x, det[x][:60]) for x in sorted(fb - exp_['within_base'])[:4]]}")
    if "within_fu" in exp_ and ff - exp_["within_fu"]:
        out.append(f"unexpected follow-up failures {[(x, det[x][:60]) for x in sorted(ff - exp_['within_fu'])[:4]]}")
    out += [f"should fail: {x}" for x in exp_.get("fail", []) if x not in fails]
    out += [f"{x}: detail {det.get(x)!r} lacks {w!r}" for x, w in exp_.get("detail", {}).items()
            if w not in det.get(x, "")]
    n_to = sum("timed out" in d for d in det.values())
    if n_to < exp_.get("min_timeouts", 0):
        out.append(f"{n_to} timeouts, expected at least {exp_['min_timeouts']}")
    if "max_large_ms" in exp_:
        slow = [(r["label"][:40], r["ms"]) for r in res if "large" in r["label"] and r["ms"] > exp_["max_large_ms"]]
        if slow and all(ms <= 2400 for _, ms in slow):  # under 80% of the 3 s limit: only a warning (machine load)
            print(f"      warning (busy machine?): large tests over {exp_['max_large_ms']} ms: {slow}")
            slow = []
        if slow:
            out.append(f"slow large tests {slow}")
    return out


def show(name, s, secs):
    print(f"  {name} ({secs:.0f} s): entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, "
          f"follow-up {s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:3]:
        print(f"      FAIL {r['label'][:60]}: {r.get('detail', '')[:100]}")
    for r in s.get("failed_random_examples", [])[:1]:
        print(f"      RANDOM FAIL {r['label']}: {r.get('detail', '')[:100]}")
    for r in s.get("large", []):
        print(f"      LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms'):5d} ms {r['label'][:58]}: "
              f"{r.get('detail', '')[:40]}")
    fl = [r for r in s.get("followup_results", []) if not r["passed"]]
    if fl:
        print(f"      follow-up fails: {len(fl)}, e.g. {fl[0]['label'][:50]}: {fl[0].get('detail', '')[:70]}")
    for r in s.get("followup_results", []):
        if "large" in r["label"]:
            print(f"      F-LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms'):5d} ms {r['label'][:56]}: "
                  f"{r.get('detail', '')[:40]}")


def report(name, raw, secs):
    show(name, evaluator.summarize(raw), secs)
    bad = verify(name, raw)
    if EXPECT[name].get("soft_large"):
        print("      (informational: Python large-test times above)")
    print("      =>", "as expected" if not bad else "PROBLEM: " + "; ".join(bad))
    if bad:
        PROBLEMS.append((name, bad))


for name, src in CPP.items():
    if ONLY and not any(o in name for o in ONLY):
        continue
    t0 = time.time()
    raw = cpp_runner.run("dsa06", src)
    if not raw.get("compiled"):
        print("  ", name, "DID NOT RUN:", raw.get("error"))
        PROBLEMS.append((name, ["did not run: " + str(raw.get("error"))]))
        continue
    report(name, raw, time.time() - t0)
for name, src in PY.items():
    if ONLY and not any(o in name for o in ONLY):
        continue
    t0 = time.time()
    report(name, run_python(src), time.time() - t0)

if not ONLY:
    # ------------------------------------------------------------------------------------------------ (f)
    print("(f) precision: every answer of three correct C++ solutions against the exact value")

    def run_values(code, ts):
        funcs = cpp_runner.find_functions(code)
        chosen = {}
        for scope in ("base", "followup"):
            f = cpp_runner._choose(funcs, m.CPP[scope], [])
            if f:
                chosen[scope] = (f, m.CPP[scope])
        with tempfile.TemporaryDirectory() as wd:
            binary, _, err = cpp_runner._compile(code, chosen, wd, m.CPP_PRELUDE)
            assert binary, err
            out = {}
            for t in ts:
                stdin = cpp_runner._serialize(t["scope"], ["grid"], m.cpp_args(t))
                p = subprocess.run([str(binary)], input=stdin, capture_output=True, text=True, timeout=30)
                out[t["label"]] = cpp_runner._parse("svec", p.stdout)[0]
        return out

    worst = {}
    for name in ("cpp C1 binary search + segment tree (the SPEC's code)",
                 "cpp C3 LeetCode class, long double, vector<vector<double>>, eps loop, map + segment tree",
                 "cpp C2 sweep + per-strip merge (correct, follow-up O(n^2 log n))"):
        ts = tests if "C2" not in name else [t for t in tests if t not in LF]
        vals = run_values(CPP[name], ts)
        errs = []
        for t in ts:
            exact = EXACT.get(t["label"], (Fraction(t["expected"]),))[0]
            errs.append((abs(float(Fraction(vals[t["label"]]) - exact)), t["label"]))
        worst[name] = max(errs)
        print(f"    {name[:60]}: max error {worst[name][0]:.2e} ({worst[name][1][:50]}); errors above 1e-7: "
              f"{sum(e > 1e-7 for e, _ in errs)} of {len(errs)}")
        if worst[name][0] > 2e-6:
            problem(f"{name}: an error of {worst[name][0]:.2e} leaves too little margin under 1e-5")

    # ------------------------------------------------------------------------------------------------ (g)
    print("(g) end to end through evaluator.run_tests_for")

    def doc_with(code):
        text = statement_with_marker(m)
        cut = text.index(evaluator.MARKER)
        blocks = "".join(f">>> Test case {c['id']} (from interviewer) >>>\n{c['doc']}\n<<< end of test case <<<\n"
                         for c in m.CASES if c["id"] in ("T2", "F1"))
        return text[:cut] + blocks + text[cut:] + code
    evaluator.run_hidden_tests = lambda pid, source: run_python(source)  # in this process only
    for lang, src in (("C++", CPP["cpp C1 binary search + segment tree (the SPEC's code)"]),
                      ("C++", m.CPP_REFERENCE), ("Python", PY["py P1 sweep + segment tree (correct)"])):
        info = evaluator.run_tests_for({"problem": "dsa06"}, doc_with(src))
        want_fu = len(F) if lang == "C++" else len(F) - len(LF)
        ok = (info["language"] == lang and info.get("executed") and info["base_passed"] == info["base_total"]
              and info["followup_passed"] >= want_fu and info["followup_total"] == len(F))
        print(f"    {lang}: language={info['language']} entry={info.get('entry')} base {info.get('base_passed')}/"
              f"{info.get('base_total')} follow-up {info.get('followup_passed')}/{info.get('followup_total')} =>",
              "as expected" if ok else "PROBLEM")
        if not ok:
            PROBLEMS.append((f"end to end {lang}", [str(info.get("reason") or info.get("error"))]))

    # ------------------------------------------------------------------------------------------------ (h)
    print("(h) prompt rendering (dsa06 in problems.IDS in memory only)")
    import server  # noqa: E402
    mod = get("dsa06")
    stmt = statement_with_marker(mod)
    cases = cases_for_prompt(mod)
    prompt = server.build_prompt({"problem": "dsa06", "level": "L4", "persona": server.PERSONAS[0]})
    assert stmt.rstrip().endswith(problems.MARKER) and m.STATEMENT in stmt
    assert all(f"- {c['id']} ({c['label']})" in cases for c in m.CASES) and "Expected output: 999999998.5" in cases
    assert "{{" not in prompt and m.SPEC in prompt and m.STATEMENT in prompt and "Campus split" in prompt
    assert m.CPP_BINARY in m.SPEC and m.CPP_SWEEP in m.SPEC and m.CPP_OVERLAP in m.SPEC
    for word in ("Strong Hire", "Hire =", "Leaning No Hire", "No Hire", "Hint ladder", "Worked dry run", "Follow-up F1",
                 "Clarifications", "Discussion follow-ups"):
        assert word in m.SPEC, word
    cat = [c for c in problems.catalog() if c["id"] == "dsa06"]
    assert cat and cat[0]["title"] == "Campus split" and cat[0]["kind"] == "coding" and cat[0]["levels"] == ["L4"]
    with open(f"{ROOM}/problems/__init__.py") as fh:
        assert '"dsa06"' in fh.read()  # registered in problems.IDS since the module went live
    print(f"    statement_with_marker ({len(stmt)} chars), cases_for_prompt ({len(cases.splitlines())} lines) and "
          f"server.build_prompt ({len(prompt)} chars) render; catalog() lists it; __init__.py registers it")

shutil.rmtree(SCRATCH, ignore_errors=True)
print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

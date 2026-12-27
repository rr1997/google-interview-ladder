"""Validate problems/transform.py: references vs brute force, cases, hidden tests, entry points, and sample solutions
(correct, accepted and buggy, Python and C++) through the real graders (harness.py via evaluator, and cpp_runner)."""
import os
import bisect
import math
import random
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import cases_for_prompt, get, statement_with_marker  # noqa: E402
from problems import transform as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []
INT_MIN, INT_MAX = -2 ** 31, 2 ** 31 - 1
LL_MAX = 2 ** 63 - 1


def f2(x, a, b, c):
    return a * x * x + b * x + c


def g3(x, a, b, c, d):
    return a * x ** 3 + b * x ** 2 + c * x + d


# (a) references vs independent brute force (apply the curve, then sort)
rng = random.Random(360360)
for it in range(20000):
    n = rng.randint(0, 12)
    kind = it % 4
    if kind == 0:
        nums = sorted(rng.randint(-10, 10) for _ in range(n))
        q = (rng.randint(-4, 4), rng.randint(-9, 9), rng.randint(-9, 9))
    elif kind == 1:  # few distinct readings: many ties
        nums = sorted(rng.randint(-3, 3) for _ in range(n))
        q = (rng.choice((-1, 0, 1)), rng.randint(-3, 3), rng.randint(-3, 3))
    elif kind == 2:  # the full ranges
        nums = sorted(rng.randint(-10 ** 5, 10 ** 5) for _ in range(n))
        q = tuple(rng.choice((rng.randint(-10 ** 4, 10 ** 4), 0, 10 ** 4, -10 ** 4)) for _ in range(3))
    else:  # a = 0: lines and constants
        nums = sorted(rng.randint(-20, 20) for _ in range(n))
        q = (0, rng.choice((0, rng.randint(-5, 5))), rng.randint(-5, 5))
    assert m.reference(nums, *q) == m.brute(nums, *q), (nums, q)
    if kind == 0:
        nums3 = sorted(rng.randint(-6, 6) for _ in range(n))
        q3 = (rng.randint(-3, 3), rng.randint(-5, 5), rng.randint(-9, 9), rng.randint(-5, 5))
    elif kind == 1:  # a(x - p)(x - r)(x - s) + d: turning points among the readings
        nums3 = sorted(rng.randint(-5, 5) for _ in range(n))
        a = rng.choice((-3, -2, -1, 1, 2, 3))
        p, r, s = (rng.randint(-4, 4) for _ in range(3))
        q3 = (a, -a * (p + r + s), a * (p * r + r * s + s * p), -a * p * r * s + rng.randint(-2, 2))
    elif kind == 2:  # the full ranges
        nums3 = sorted(rng.randint(-10 ** 5, 10 ** 5) for _ in range(n))
        q3 = tuple(rng.choice((rng.randint(-1000, 1000), 0, 1000, -1000)) for _ in range(4))
    else:  # a = 0: the base problem inside the follow-up
        nums3 = sorted(rng.randint(-20, 20) for _ in range(n))
        q3 = (0, rng.randint(-3, 3), rng.randint(-5, 5), rng.randint(-5, 5))
    vals = [g3(x, *q3) for x in nums3]
    assert len(m.runs(vals)) <= 3, (nums3, q3)  # the claim in SPEC: at most 3 monotone runs for a cubic
    assert m.reference_cubic(nums3, *q3) == m.brute_cubic(nums3, *q3), (nums3, q3)
assert f2(10 ** 5, 10 ** 4, 10 ** 4, 10 ** 4) == 100001000010000 < LL_MAX and f2(10 ** 5, 10 ** 4, 0, 0) > INT_MAX
assert g3(10 ** 5, 1000, 1000, 1000, 1000) == 1000010000100001000 < LL_MAX and 1000010000100001000 > 2 ** 53
assert 46340 ** 2 <= INT_MAX < 46341 ** 2
print("reference == brute force on 20000 inputs, base and follow-up (incl. full ranges, a = 0, many ties); "
      "cubic values always cut into <= 3 runs; range bounds checked")


# models of the bugs in the sample solutions below (each returns the buggy output)
def two_ptr(vals, back, tie_both=False, strict=False):
    """The base two pointers on precomputed values: back = larger end to the back, else smaller end to the front."""
    n = len(vals)
    out = [0] * n
    lo, hi = 0, n - 1
    k = n - 1 if back else 0
    while (lo < hi) if strict else (lo <= hi):
        x, y = vals[lo], vals[hi]
        if (x > y) if back else (x < y):
            out[k] = x
            lo += 1
        elif x != y or not tie_both:
            out[k] = y
            hi -= 1
        else:  # a tie: write one value, move both pointers
            out[k] = x
            lo += 1
            hi -= 1
        k += -1 if back else 1
    return out


def cdiv(p, q):  # C++ integer division: rounds toward zero
    r = abs(p) // abs(q)
    return r if (p >= 0) == (q > 0) else -r


def vertex_trunc(nums, a, b, c, div=cdiv):
    """Split at the turning point -b / (2a) computed in integers (div: C++ rounds toward zero; Python's // rounds
    down), then merge outward."""
    if a == 0:
        res = [b * x + c for x in nums]
        return res[::-1] if b < 0 else res
    m_ = bisect.bisect_left(nums, div(-b, 2 * a))
    res, i, j, n = [], m_ - 1, m_, len(nums)
    while i >= 0 or j < n:
        if j >= n:
            left = True
        elif i < 0:
            left = False
        else:
            fi, fj = f2(nums[i], a, b, c), f2(nums[j], a, b, c)
            left = fi <= fj if a > 0 else fi >= fj
        if left:
            res.append(f2(nums[i], a, b, c))
            i -= 1
        else:
            res.append(f2(nums[j], a, b, c))
            j += 1
    return res[::-1] if a < 0 else res


def up_down_up(vals):
    """Assumes the values rise, fall, rise (true for a > 0): reverse the middle piece and merge the three."""
    n, p = len(vals), 0
    while p + 1 < n and vals[p + 1] >= vals[p]:
        p += 1
    q = p
    while q + 1 < n and vals[q + 1] <= vals[q]:
        q += 1
    e1, e2 = min(n, p + 1), min(n, q + 1)
    return m.merge(m.merge(vals[:e1], vals[e1:e2][::-1]), vals[e2:])


def pow_double(x, a, b, c, d, fma=False):
    """C++ a * pow(x, 3) + b * pow(x, 2) + c * x + d in double, then truncated to long long (fma: the first sum
    contracted into one fused multiply-add, which clang may do on arm64)."""
    p3, p2 = math.pow(x, 3), math.pow(x, 2)
    s = math.fma(float(a), p3, float(b) * p2) if fma else float(a) * p3 + float(b) * p2
    return int(s + float(c * x) + float(d))


def int32_parts(x, a, b, c):  # every intermediate of a * x * x + b * x + c evaluated in int
    ax = a * x
    return (ax, ax * x, b * x, ax * x + b * x, ax * x + b * x + c)


# (b) case answers, docs, and the wrong answers quoted in their "catches" texts
exp = {c["id"]: c["expected"] for c in m.CASES}
assert [exp[k] for k in ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "F2", "F3", "F4")] == [
    "[-23, -5, 1, 7]", "[-9, -3, -3, 1, 3, 7]", "[-7, -7, -7, -7]", "[-34]", "[-5, -3, -3, -3, 13, 13]",
    "[-29, 3, 31, 31, 88, 136]", "[10000, 99997000030000, 99999000010000, 99999000010000, 100001000010000]",
    "[-16, -11, -9, 0, 9, 11, 16]", "[-47, -5, -5, 1, 1]",
    "[-1000009999899999000, -999980000000000000, 0, 1000, 999960000400000000, 999989999900001000]"], exp
docs = {}
for c in m.CASES:
    if c["id"] == "F1":
        assert c["doc"] == m.FOLLOWUP_DOC
        continue
    ns = {}
    exec(c["doc"], {}, ns)
    docs[c["id"]] = ns
    keys = ["nums", "a", "b", "c"] + (["d"] if c["id"].startswith("F") else [])
    assert list(ns) == keys, (c["id"], list(ns))
    args = [ns[k] for k in keys]
    assert args[0] == sorted(args[0]) and all(abs(x) <= 10 ** 5 for x in args[0])
    if "d" in ns:
        assert all(abs(v) <= 1000 for v in args[1:])
        assert c["expected"] == m._fmt(m.reference_cubic(*args)) == m._fmt(m.brute_cubic(*args)), c["id"]
    else:
        assert all(abs(v) <= 10 ** 4 for v in args[1:])
        assert c["expected"] == m._fmt(m.reference(*args)) == m._fmt(m.brute(*args)), c["id"]
    assert c["catches"].endswith(c["expected"]) or ("correct: " + c["expected"]) in c["catches"].lower(), c["id"]
assert m.reference(*m.EXAMPLE) == [3, 9, 15, 33] and "Output: [3, 9, 15, 33]" in m.STATEMENT
assert [f2(x, *m.EXAMPLE[1:]) for x in m.EXAMPLE[0]] == [9, 3, 15, 33]
assert "nums = [-4, -2, 2, 4], a = 1, b = 3, c = 5" in m.STATEMENT and "sorted in non-decreasing order" in m.STATEMENT
assert m.reference_cubic(*m.FOLLOWUP_EXAMPLE) == [-18, -2, 0, 2, 2, 18] and \
    "Output: [-18, -2, 0, 2, 2, 18]" in m.FOLLOWUP_DOC
assert [g3(x, *m.FOLLOWUP_EXAMPLE[1:]) for x in m.FOLLOWUP_EXAMPLE[0]] == [-18, 2, 0, -2, 2, 18]
assert "nums = [-3, -1, 0, 1, 2, 3], a = 1, b = 0, c = -3, d = 0" in m.FOLLOWUP_DOC


def vals_of(ns):
    if "d" in ns:
        return [g3(x, ns["a"], ns["b"], ns["c"], ns["d"]) for x in ns["nums"]]
    return [f2(x, ns["a"], ns["b"], ns["c"]) for x in ns["nums"]]


V = {k: vals_of(ns) for k, ns in docs.items()}
assert two_ptr(V["T1"], back=True) == [-23, -5, 7, 1]
assert V["T2"] == [7, 3, 1, -3, -3, -9]
assert two_ptr(V["T3"], back=True, tie_both=True) == [0, 0, -7, -7] and sorted(set(V["T3"])) == [-7]
assert two_ptr(V["T4"], back=False, strict=True) == [0] and two_ptr(V["T4"], back=True, strict=True) == [0]
assert two_ptr(V["T5"], back=True, tie_both=True) == [0, 0, -5, -3, -3, 13] and sorted(set(V["T5"])) == [-5, -3, 13]
assert V["T5"][0] == V["T5"][-1] == 13 and V["T5"][1] == V["T5"][-2] == -3  # the ties the text names
t6 = docs["T6"]
assert -t6["b"] / (2 * t6["a"]) == 6 > max(t6["nums"]) and V["T6"] == sorted(V["T6"], reverse=True)
t7 = docs["T7"]
assert V["T7"][0] == V["T7"][3] and t7["nums"][0] == -100000 and t7["nums"][3] == 99999
assert any(not INT_MIN <= v <= INT_MAX for x in t7["nums"] for v in int32_parts(x, t7["a"], t7["b"], t7["c"]))
fex = [g3(x, *m.FOLLOWUP_EXAMPLE[1:]) for x in m.FOLLOWUP_EXAMPLE[0]]
assert two_ptr(fex, back=True) != sorted(fex) and two_ptr(fex, back=False) != sorted(fex)  # the example breaks both
assert two_ptr(V["F2"], back=False) == [-9, -16, -11, 0, 9, 11, 16]
assert V["F2"].index(16) == 5 and V["F2"].index(-16) == 1 and up_down_up(V["F2"]) != sorted(V["F2"])
assert two_ptr(V["F3"], back=True) == [-47, -5, 1, 1, -5] and docs["F3"]["a"] == 0 and docs["F3"]["b"] < 0
f4 = docs["F4"]
for fused in (False, True):
    assert pow_double(100000, f4["a"], f4["b"], f4["c"], f4["d"], fused) == 999989999900001024
    assert pow_double(-100000, f4["a"], f4["b"], f4["c"], f4["d"], fused) == -1000009999899998976
assert g3(100000, f4["a"], f4["b"], f4["c"], f4["d"]) == 999989999900001000
print("case answers:", {k: v[:40] for k, v in exp.items() if k != "F1"})
print("  quoted wrong answers verified (T1 back fill, T2 input order, T3/T5 tie bug and set, T4 while lo < hi, "
      "F2 front fill, F3 back fill, F4 pow() with and without FMA)")
print("  cases_for_prompt renders", len(cases_for_prompt(get("transform")).splitlines()), "lines;",
      "statement_with_marker ends with the marker:", statement_with_marker(m).rstrip().endswith("(this doc does not "
                                                                                                 "run code):"))

# (c) hidden tests: order, limits, labels, ranges; large answers recomputed by brute force; check() diagnostics
t0 = time.time()
tests = m.hidden_tests()
build = time.time() - t0
labels = [t["label"] for t in tests]
assert len(set(labels)) == len(labels)
kinds = [("large " if "large" in t["label"] else "small ") + t["scope"] for t in tests]
order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
assert order == ["small base", "small followup", "large base", "large followup"], order
for t in tests:  # evaluator.summarize groups base results by the "random" and "large" prefixes
    lab = t["label"]
    assert t["timeout"] == 10 and t["cpp_timeout"] == (3 if "large" in lab else 2), lab
    assert not {"a", "b", "c", "d"} & set(t), lab  # problem data lives in nums and qa..qd only
    if t["scope"] == "base":
        assert ("large" in lab) == lab.startswith("large"), lab
        assert lab.startswith("large") or ("random" in lab) == lab.startswith("random"), lab
        assert set(t) == {"label", "scope", "nums", "qa", "qb", "qc", "expected", "timeout", "cpp_timeout"}
        assert all(abs(t[k]) <= 10 ** 4 for k in ("qa", "qb", "qc")), lab
    else:
        assert lab.startswith("follow-up") and ("large" in lab) == lab.startswith("follow-up large"), lab
        assert "large" in lab or ("random" in lab) == lab.startswith("follow-up: random"), lab
        assert all(abs(t[k]) <= 1000 for k in ("qa", "qb", "qc", "qd")), lab
    nums = t["nums"]
    assert len(nums) <= 2 * 10 ** 5 and nums == sorted(nums) and all(abs(x) <= 10 ** 5 for x in nums), lab
    assert all(abs(v) < LL_MAX for v in t["expected"]), lab
assert sum(x.startswith("random") for x in labels) == 150
assert sum(x.startswith("follow-up: random") for x in labels) == 40
assert all(m.check(t["expected"], t)[0] for t in tests)
B = [t for t in tests if t["scope"] == "base"]
F = [t for t in tests if t["scope"] == "followup"]
LB = [t for t in B if t["label"].startswith("large")]
LF = [t for t in F if t["label"].startswith("follow-up large")]
for t in LB:
    assert t["expected"] == m.brute(t["nums"], t["qa"], t["qb"], t["qc"]) and len(t["nums"]) == 200000, t["label"]
for t in LF:
    assert t["expected"] == m.brute_cubic(t["nums"], t["qa"], t["qb"], t["qc"], t["qd"]), t["label"]
    assert len(t["nums"]) == 200000, t["label"]
for t in B + F:  # small tests: reference == brute too
    if t not in LB and t not in LF:
        alt = m.brute(t["nums"], t["qa"], t["qb"], t["qc"]) if t["scope"] == "base" else \
            m.brute_cubic(t["nums"], t["qa"], t["qb"], t["qc"], t["qd"])
        assert alt == t["expected"], t["label"]


def falling_share(t):  # share of falling steps among the unequal neighbours (1.0: insertion sort does ~n^2/2 moves)
    v = [f2(x, t["qa"], t["qb"], t["qc"]) for x in t["nums"]] if t["scope"] == "base" else \
        [g3(x, t["qa"], t["qb"], t["qc"], t["qd"]) for x in t["nums"]]
    falls = sum(v[i] > v[i + 1] for i in range(len(v) - 1))
    rises = sum(v[i] < v[i + 1] for i in range(len(v) - 1))
    return falls / max(1, falls + rises)


big = lambda t: max((abs(v) for v in t["expected"]), default=0)  # noqa: E731
assert falling_share(LB[0]) == falling_share(LB[1]) == 1.0 and falling_share(LF[0]) > 0.99  # falling ones first
assert big(LB[1]) > INT_MAX and big(LB[2]) > 10 ** 14 * 0.99 and big(LB[3]) > 10 ** 14 * 0.99 and big(LB[0]) < INT_MAX
assert big(LF[0]) > 10 ** 18 * 0.99 and big(LF[2]) > 10 ** 18 * 0.99 and big(LF[1]) < 2 ** 53
print(f"{len(B)} base + {len(F)} follow-up tests (150 random base, 40 random follow-up, {len(LB)} + {len(LF)} large) "
      f"built in {build:.2f}s; large answers match the brute force")
print("  large tests:", [(t["label"][:58], f"falls {falling_share(t):.0%}", f"max |v| {big(t):.2e}") for t in LB + LF])
fake = {"expected": [1, 4, 9]}
assert m.check((1, 4, 9), fake)[0] and m.check([1.0, 4.0, 9.0], fake)[0] and m.check(iter([1, 4, 9]), fake)[0]
assert "decreasing order" in m.check([9, 4, 1], fake)[1] and "wrong order" in m.check([1, 9, 4], fake)[1]
assert "expected a list" in m.check(None, fake)[1] and "expected a list" in m.check([1, 4, 9.5], fake)[1]
assert "returned 2 values" in m.check([1, 4], fake)[1] and "returned 4+ values" in m.check([1, 4, 9, 9, 9], fake)[1]
big3 = {"expected": [10000, 99997000030000, 100001000010000]}
assert "cut to 32 bits" in m.check(sorted(m._wrap32(v) for v in big3["expected"]), big3)[1]
assert "wrong value at index 0" in m.check([0, 4, 9], fake)[1] and not m.check([True, 4, 9], fake)[0]
print("  check(): tuples, integral floats and iterators accepted; order, length, 32-bit and type diagnostics work")

# (d) entry-point detection (Python _pick and the C++ chooser)
def ns_of(code):
    ns = {"__name__": "candidate"}
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [
    ("def f(x, a, b, c):\n    return a * x * x + b * x + c\ndef g(x, a, b, c, d):\n    return 0\n"
     "def sort_transformed(nums, a, b, c):\n    return 1\n"
     "def sort_transformed_cubic(nums, a, b, c, d):\n    return 2\n",
     "sort_transformed", "sort_transformed_cubic"),
    ("def transform_readings(nums, a, b, c):\n    return 1\ndef calc(x, a, b, c):\n    return 0\n",
     "transform_readings", None),
    ("class Solution:\n    def f(self, x, a, b, c):\n        return 0\n"
     "    def sortTransformedArray(self, nums, a, b, c):\n        return 1\n"
     "    def sortTransformedCubic(self, nums, a, b, c, d):\n        return 2\n",
     "Solution.sortTransformedArray", "Solution.sortTransformedCubic"),
    ("def solve(nums, a, b, c):\n    return 1\ndef solve2(nums, a, b, c, d):\n    return 2\n", "solve", "solve2"),
    ("def sort_transformed(nums, a, b, c, d=None):\n    return 1\n", "sort_transformed", "sort_transformed"),
    ("def cubic(x, a, b, c, d):\n    return 0\ndef sort_transformed(nums, a, b, c):\n    return 1\n",
     "sort_transformed", None),
    ("def go(arr, a, b, c):\n    return 1\ndef value(x, a, b, c):\n    return 0\n", "go", None),
    ("class Calculation:\n    def __init__(self, a, b, c):\n        self.a, self.b, self.c = a, b, c\n"
     "    def calculate(self, arr):\n        return arr\n"
     "def sort_transformed(nums, a, b, c):\n    return Calculation(a, b, c).calculate(nums)\n",
     "sort_transformed", None),
    ("def sort_transformed(nums, a, b, c):\n    return 1\ndef sort_poly3(nums, a, b, c, d):\n    return 2\n",
     "sort_transformed", "sort_poly3"),
]
for code, base, fu in PICKS:
    ns = ns_of(code)
    assert m._pick(ns, False)[1] == base, (code, m._pick(ns, False)[1])
    try:
        got = m._pick(ns, True)[1]
    except EntryNotFound:
        got = None
    assert got == fu, (code, got)
assert m.entry(ns_of(PICKS[7][0]))({"scope": "base", "nums": [1, 2], "qa": 0, "qb": 0, "qc": 0}) == [1, 2]
CPP_LAYOUTS = [
    (r'''
long long f(long long x, int a, int b, int c) { return a * x * x + b * x + c; }
long long g(long long x, int a, int b, int c, int d) { return ((a * x + b) * x + c) * x + d; }
class Solution {
public:
    vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c) { return {}; }
    vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c, int d) { return {}; }
};''', (4, 5)),
    (r'''
vector<long long> sort_transformed_cubic(const vector<int>& nums, int a, int b, int c, int d) { return {}; }
void fill(vector<long long>& out, int lo, int hi) {}
vector<long long> sort_transformed(const vector<int>& nums, int a, int b, int c) { return {}; }
''', (4, 5)),
]
for src, arity in CPP_LAYOUTS:
    funcs = cpp_runner.find_functions(src)
    cb = cpp_runner._choose(funcs, m.CPP["base"], [])
    cf = cpp_runner._choose(funcs, m.CPP["followup"], [cb])
    assert (len(cb["types"]), len(cf["types"])) == arity and cb["types"][0].startswith("vector"), (cb, cf)
print("entry points: Python picks", len(PICKS), "layouts right (helpers f(x, a, b, c), LeetCode class, solve2, "
      "optional d, Calculation wrapper); the C++ chooser skips point helpers and handles overloads")

# (e) sample solutions through the real graders
PY = {
    "py two pointers + runs (correct)": '''
def sort_transformed(nums, a, b, c):
    def f(x):
        return a * x * x + b * x + c

    n = len(nums)
    res = [0] * n
    i, j = 0, n - 1
    k = n - 1 if a >= 0 else 0
    while i <= j:
        fi, fj = f(nums[i]), f(nums[j])
        if a >= 0:
            if fi >= fj:
                res[k] = fi
                i += 1
            else:
                res[k] = fj
                j -= 1
            k -= 1
        else:
            if fi <= fj:
                res[k] = fi
                i += 1
            else:
                res[k] = fj
                j -= 1
            k += 1
    return res


def sort_transformed_cubic(nums, a, b, c, d):
    vals = [a * x ** 3 + b * x ** 2 + c * x + d for x in nums]
    runs = []
    start, way = 0, 0
    for i in range(1, len(vals)):
        step = (vals[i] > vals[i - 1]) - (vals[i] < vals[i - 1])
        if step == 0:
            continue
        if way == 0:
            way = step
        elif step != way:
            run = vals[start:i]
            runs.append(run if way > 0 else run[::-1])
            start, way = i, 0
    if vals:
        run = vals[start:]
        runs.append(run if way >= 0 else run[::-1])

    def merge(p, q):
        out = []
        i = j = 0
        while i < len(p) and j < len(q):
            if p[i] <= q[j]:
                out.append(p[i])
                i += 1
            else:
                out.append(q[j])
                j += 1
        return out + p[i:] + q[j:]

    res = []
    for run in runs:
        res = merge(res, run)
    return res
''',
    "py LeetCode class: lowest point + merge; follow-up: derivative roots (correct)": '''
import bisect
import heapq
import math


class Solution:
    def sortTransformedArray(self, nums, a, b, c):
        sign = -1 if a < 0 else 1
        vals = [sign * (a * x * x + b * x + c) for x in nums]   # now they fall, then rise
        if not vals:
            return []
        low = vals.index(min(vals))
        left, right = vals[:low][::-1], vals[low:]
        out, i, j = [], 0, 0
        while i < len(left) or j < len(right):
            if j == len(right) or (i < len(left) and left[i] <= right[j]):
                out.append(left[i])
                i += 1
            else:
                out.append(right[j])
                j += 1
        return [-v for v in reversed(out)] if sign < 0 else out

    def sortTransformedCubic(self, nums, a, b, c, d):
        if a == 0:
            return self.sortTransformedArray(nums, b, c, d)
        g = lambda x: ((a * x + b) * x + c) * x + d
        disc = b * b - 3 * a * c              # g'(x) = 3a x^2 + 2b x + c
        if disc <= 0:                          # no turning point
            vals = [g(x) for x in nums]
            return vals if a > 0 else vals[::-1]
        r = math.sqrt(disc)
        x1, x2 = sorted(((-b - r) / (3 * a), (-b + r) / (3 * a)))
        i, j = bisect.bisect_right(nums, x1), bisect.bisect_left(nums, x2)
        parts = [[g(x) for x in nums[:i]], [g(x) for x in nums[i:j]], [g(x) for x in nums[j:]]]
        if a > 0:
            parts[1].reverse()
        else:
            parts[0].reverse()
            parts[2].reverse()
        return list(heapq.merge(*parts))
''',
    "py map and sort (accepted, O(n log n))": '''
def sort_transformed(nums, a, b, c):
    return sorted(a * x * x + b * x + c for x in nums)

def sort_transformed_cubic(nums, a, b, c, d):
    return sorted(a * x ** 3 + b * x ** 2 + c * x + d for x in nums)
''',
    "py BUG fills from the back for every a; follow-up: the base two pointers": '''
def sort_transformed(nums, a, b, c):
    n = len(nums)
    res = [0] * n
    i, j, k = 0, n - 1, n - 1
    while i <= j:
        fi = a * nums[i] ** 2 + b * nums[i] + c
        fj = a * nums[j] ** 2 + b * nums[j] + c
        if fi > fj:
            res[k] = fi
            i += 1
        else:
            res[k] = fj
            j -= 1
        k -= 1
    return res

def sort_transformed_cubic(nums, a, b, c, d):
    vals = [a * x ** 3 + b * x ** 2 + c * x + d for x in nums]
    n = len(vals)
    res = [0] * n
    i, j = 0, n - 1
    k = n - 1 if a >= 0 else 0
    while i <= j:
        if a >= 0:
            if vals[i] > vals[j]:
                res[k] = vals[i]
                i += 1
            else:
                res[k] = vals[j]
                j -= 1
            k -= 1
        else:
            if vals[i] < vals[j]:
                res[k] = vals[i]
                i += 1
            else:
                res[k] = vals[j]
                j -= 1
            k += 1
    return res
''',
    "py BUG turning point -b / (2a), divides by a = 0; follow-up divides by 3a": '''
import bisect
import heapq
import math

def sort_transformed(nums, a, b, c):
    v = -b / (2 * a)                    # the turning point
    m = bisect.bisect_left(nums, v)
    f = lambda x: a * x * x + b * x + c
    left = [f(x) for x in reversed(nums[:m])]
    right = [f(x) for x in nums[m:]]
    if a > 0:
        return list(heapq.merge(left, right))
    return list(heapq.merge(left[::-1], right[::-1]))

def sort_transformed_cubic(nums, a, b, c, d):
    g = lambda x: a * x ** 3 + b * x ** 2 + c * x + d
    disc = b * b - 3 * a * c
    if disc <= 0:
        vals = [g(x) for x in nums]
        return vals if not vals or vals[0] <= vals[-1] else vals[::-1]
    r = math.sqrt(disc)
    x1, x2 = sorted(((-b - r) / (3 * a), (-b + r) / (3 * a)))
    i, j = bisect.bisect_right(nums, x1), bisect.bisect_left(nums, x2)
    p, q, s = [g(x) for x in nums[:i]], [g(x) for x in nums[i:j]], [g(x) for x in nums[j:]]
    if a > 0:
        q.reverse()
    else:
        p.reverse()
        s.reverse()
    return list(heapq.merge(p, q, s))
''',
    "py BUG O(n^2) insertion by hand, no follow-up": '''
def sort_transformed(nums, a, b, c):
    res = []
    for x in nums:
        v = a * x * x + b * x + c
        res.append(v)
        i = len(res) - 1
        while i > 0 and res[i - 1] > v:
            res[i] = res[i - 1]
            i -= 1
        res[i] = v
    return res
''',
    "py BUG while i < j (misses the last reading); follow-up sorts (accepted)": '''
def sort_transformed(nums, a, b, c):
    n = len(nums)
    res = [0] * n
    i, j = 0, n - 1
    k = n - 1 if a >= 0 else 0
    while i < j:
        fi = a * nums[i] * nums[i] + b * nums[i] + c
        fj = a * nums[j] * nums[j] + b * nums[j] + c
        if a >= 0:
            if fi > fj:
                res[k] = fi
                i += 1
            else:
                res[k] = fj
                j -= 1
            k -= 1
        else:
            if fi < fj:
                res[k] = fi
                i += 1
            else:
                res[k] = fj
                j -= 1
            k += 1
    return res

def sort_transformed_cubic(nums, a, b, c, d):
    return sorted(a * x ** 3 + b * x ** 2 + c * x + d for x in nums)
''',
    "py bisect.insort, O(n^2) moves done by memmove (informational)": '''
import bisect

def sort_transformed(nums, a, b, c):
    res = []
    for x in nums:
        bisect.insort(res, a * x * x + b * x + c)
    return res
''',
}

CPP = {
    "cpp two pointers + runs (correct)": r'''
vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c) {
    int n = nums.size();
    auto f = [&](long long x) { return a * x * x + b * x + c; };
    vector<long long> res(n);
    int i = 0, j = n - 1;
    int k = a >= 0 ? n - 1 : 0;
    while (i <= j) {
        long long fi = f(nums[i]), fj = f(nums[j]);
        if (a >= 0) {
            if (fi >= fj) { res[k--] = fi; i++; }
            else { res[k--] = fj; j--; }
        } else {
            if (fi <= fj) { res[k++] = fi; i++; }
            else { res[k++] = fj; j--; }
        }
    }
    return res;
}

vector<long long> sortTransformedCubic(vector<int>& nums, int a, int b, int c, int d) {
    int n = nums.size();
    vector<long long> v(n);
    for (int i = 0; i < n; i++) { long long x = nums[i]; v[i] = ((a * x + b) * x + c) * x + d; }
    vector<vector<long long>> runs;
    int start = 0, dir = 0;
    for (int i = 1; i < n; i++) {
        int s = (v[i] > v[i - 1]) - (v[i] < v[i - 1]);
        if (s == 0) continue;
        if (dir == 0) dir = s;
        else if (s != dir) {
            vector<long long> r(v.begin() + start, v.begin() + i);
            if (dir < 0) reverse(r.begin(), r.end());
            runs.push_back(r);
            start = i;
            dir = 0;
        }
    }
    if (n > 0) {
        vector<long long> r(v.begin() + start, v.end());
        if (dir < 0) reverse(r.begin(), r.end());
        runs.push_back(r);
    }
    vector<long long> res;
    for (auto& r : runs) {
        vector<long long> merged;
        merge(res.begin(), res.end(), r.begin(), r.end(), back_inserter(merged));
        res.swap(merged);
    }
    return res;
}
''',
    "cpp LeetCode class: lowest point + merge; follow-up overload (correct)": r'''
class Solution {
    static vector<long long> mergeTwo(const vector<long long>& p, const vector<long long>& q) {
        vector<long long> out;
        out.reserve(p.size() + q.size());
        size_t i = 0, j = 0;
        while (i < p.size() && j < q.size()) out.push_back(p[i] <= q[j] ? p[i++] : q[j++]);
        while (i < p.size()) out.push_back(p[i++]);
        while (j < q.size()) out.push_back(q[j++]);
        return out;
    }
public:
    vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c) {
        int n = nums.size();
        long long sign = a < 0 ? -1 : 1;
        vector<long long> v(n);
        for (int i = 0; i < n; i++) {
            long long x = nums[i];
            v[i] = sign * (a * x * x + b * x + c);
        }
        int m = min_element(v.begin(), v.end()) - v.begin();
        vector<long long> left(v.rend() - m, v.rend()), right(v.begin() + m, v.end());
        vector<long long> res = mergeTwo(left, right);
        if (sign < 0) {
            reverse(res.begin(), res.end());
            for (auto& y : res) y = -y;
        }
        return res;
    }
    vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c, int d) {
        int n = nums.size();
        vector<long long> v(n);
        for (int i = 0; i < n; i++) {
            long long x = nums[i];
            v[i] = a * x * x * x + b * x * x + c * x + d;
        }
        vector<long long> res;
        int i = 0;
        while (i < n) {
            int j = i, dir = 0;
            while (j + 1 < n) {
                int s = (v[j + 1] > v[j]) - (v[j + 1] < v[j]);
                if (s != 0 && dir != 0 && s != dir) break;
                if (s != 0) dir = s;
                j++;
            }
            vector<long long> piece(v.begin() + i, v.begin() + j + 1);
            if (dir < 0) reverse(piece.begin(), piece.end());
            res = mergeTwo(res, piece);
            i = j + 1;
        }
        return res;
    }
};
''',
    "cpp void, in place on vector<long long>& (accepted; follow-up sorts)": r'''
void sortTransformed(vector<long long>& nums, int a, int b, int c) {
    int n = nums.size();
    vector<long long> res(n);
    int i = 0, j = n - 1, k = a >= 0 ? n - 1 : 0;
    while (i <= j) {
        long long fi = a * nums[i] * nums[i] + b * nums[i] + c;
        long long fj = a * nums[j] * nums[j] + b * nums[j] + c;
        if (a >= 0) {
            if (fi > fj) { res[k--] = fi; i++; } else { res[k--] = fj; j--; }
        } else {
            if (fi < fj) { res[k++] = fi; i++; } else { res[k++] = fj; j--; }
        }
    }
    nums = res;
}
void sortTransformedCubic(vector<long long>& nums, int a, int b, int c, int d) {
    for (auto& x : nums) x = ((a * x + b) * x + c) * x + d;
    sort(nums.begin(), nums.end());
}
''',
    "cpp BUG int arithmetic and vector<int>; follow-up: pow() in double": r'''
vector<int> sortTransformedArray(vector<int>& nums, int a, int b, int c) {
    int n = nums.size();
    vector<int> res(n);
    int i = 0, j = n - 1;
    int k = a >= 0 ? n - 1 : 0;
    while (i <= j) {
        int fi = a * nums[i] * nums[i] + b * nums[i] + c;
        int fj = a * nums[j] * nums[j] + b * nums[j] + c;
        if (a >= 0) {
            if (fi > fj) { res[k--] = fi; i++; } else { res[k--] = fj; j--; }
        } else {
            if (fi < fj) { res[k++] = fi; i++; } else { res[k++] = fj; j--; }
        }
    }
    return res;
}
vector<long long> sortTransformedCubic(vector<int>& nums, int a, int b, int c, int d) {
    int n = nums.size();
    vector<long long> v(n);
    for (int i = 0; i < n; i++) v[i] = a * pow(nums[i], 3) + b * pow(nums[i], 2) + c * nums[i] + d;
    vector<vector<long long>> runs;
    int start = 0, dir = 0;
    for (int i = 1; i < n; i++) {
        int s = (v[i] > v[i - 1]) - (v[i] < v[i - 1]);
        if (s == 0) continue;
        if (dir == 0) dir = s;
        else if (s != dir) {
            vector<long long> r(v.begin() + start, v.begin() + i);
            if (dir < 0) reverse(r.begin(), r.end());
            runs.push_back(r);
            start = i;
            dir = 0;
        }
    }
    if (n > 0) {
        vector<long long> r(v.begin() + start, v.end());
        if (dir < 0) reverse(r.begin(), r.end());
        runs.push_back(r);
    }
    vector<long long> res;
    for (auto& r : runs) {
        vector<long long> merged;
        merge(res.begin(), res.end(), r.begin(), r.end(), back_inserter(merged));
        res.swap(merged);
    }
    return res;
}
''',
    "cpp BUG turning point -b / (2a) in int (rounds toward zero); follow-up assumes up, down, up": r'''
vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c) {
    int n = nums.size();
    auto f = [&](long long x) { return a * x * x + b * x + c; };
    if (a == 0) {
        vector<long long> res;
        for (int x : nums) res.push_back(f(x));
        if (b < 0) reverse(res.begin(), res.end());
        return res;
    }
    int v = -b / (2 * a);
    int m = lower_bound(nums.begin(), nums.end(), v) - nums.begin();
    vector<long long> res;
    int i = m - 1, j = m;
    while (i >= 0 || j < n) {
        bool takeLeft;
        if (j >= n) takeLeft = true;
        else if (i < 0) takeLeft = false;
        else takeLeft = a > 0 ? f(nums[i]) <= f(nums[j]) : f(nums[i]) >= f(nums[j]);
        if (takeLeft) res.push_back(f(nums[i--]));
        else res.push_back(f(nums[j++]));
    }
    if (a < 0) reverse(res.begin(), res.end());
    return res;
}
vector<long long> sortTransformedCubic(vector<int>& nums, int a, int b, int c, int d) {
    int n = nums.size();
    vector<long long> v(n);
    for (int i = 0; i < n; i++) { long long x = nums[i]; v[i] = ((a * x + b) * x + c) * x + d; }
    int p = 0;
    while (p + 1 < n && v[p + 1] >= v[p]) p++;
    int q = p;
    while (q + 1 < n && v[q + 1] <= v[q]) q++;
    int e1 = min(n, p + 1), e2 = min(n, q + 1);
    vector<long long> A(v.begin(), v.begin() + e1), B(v.begin() + e1, v.begin() + e2), C(v.begin() + e2, v.end());
    reverse(B.begin(), B.end());
    vector<long long> AB, res;
    merge(A.begin(), A.end(), B.begin(), B.end(), back_inserter(AB));
    merge(AB.begin(), AB.end(), C.begin(), C.end(), back_inserter(res));
    return res;
}
''',
    "cpp BUG on a tie writes one value and moves both pointers; no follow-up": r'''
vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c) {
    int n = nums.size();
    vector<long long> res(n);
    int i = 0, j = n - 1, k = a >= 0 ? n - 1 : 0;
    while (i <= j) {
        long long fi = 1LL * a * nums[i] * nums[i] + 1LL * b * nums[i] + c;
        long long fj = 1LL * a * nums[j] * nums[j] + 1LL * b * nums[j] + c;
        if (a >= 0) {
            if (fi > fj) { res[k--] = fi; i++; }
            else if (fi < fj) { res[k--] = fj; j--; }
            else { res[k--] = fi; i++; j--; }
        } else {
            if (fi < fj) { res[k++] = fi; i++; }
            else if (fi > fj) { res[k++] = fj; j--; }
            else { res[k++] = fi; i++; j--; }
        }
    }
    return res;
}
''',
    "cpp BUG O(n^2) insertion sort; follow-up vector::insert": r'''
vector<long long> sortTransformedArray(vector<int>& nums, int a, int b, int c) {
    vector<long long> res;
    for (int x : nums) {
        long long v = 1LL * a * x * x + 1LL * b * x + c;
        res.push_back(v);
        int i = res.size() - 1;
        while (i > 0 && res[i - 1] > v) { res[i] = res[i - 1]; i--; }
        res[i] = v;
    }
    return res;
}
vector<long long> sortTransformedCubic(vector<int>& nums, int a, int b, int c, int d) {
    vector<long long> res;
    for (int x0 : nums) {
        long long x = x0;
        long long v = ((a * x + b) * x + c) * x + d;
        res.insert(upper_bound(res.begin(), res.end(), v), v);
    }
    return res;
}
''',
}

def vals_t(t):
    if t["scope"] == "base":
        return [f2(x, t["qa"], t["qb"], t["qc"]) for x in t["nums"]]
    return [g3(x, t["qa"], t["qb"], t["qc"], t["qd"]) for x in t["nums"]]


def model_fails(ts, model):
    out = set()
    for t in ts:
        try:
            ok = model(t) == t["expected"]
        except ZeroDivisionError:
            ok = False
        if not ok:
            out.add(t["label"])
    return out


L, FL = [t["label"] for t in LB], [t["label"] for t in LF]
TL = {c["id"]: c["label"] for c in m.CASES}
EX, FEX = "example from the statement", "follow-up: example"
V075, V075N, V025 = ("turning point at 0.75, between two readings", "a < 0, turning point at 0.75",
                     "turning point at -0.25, between two readings")
XX = "x * x overflows a 32-bit int (x = -46341 and 46341)"
EXT = "the extremes: x = -100000 and 100000, a = b = c = -10000"
FU = {t["label"] for t in F}
NEG_B, NEG_F = {t["label"] for t in B if t["qa"] < 0}, {t["label"] for t in F if t["qa"] < 0}
BACK = model_fails(B, lambda t: two_ptr(vals_t(t), back=True))
TWOPTR_FU = model_fails(F, lambda t: two_ptr(vals_t(t), back=t["qa"] >= 0))
A0 = {t["label"] for t in B if t["qa"] == 0}
A0B = {t["label"] for t in F if t["qa"] == 0 and t["qb"] != 0}
STRICT = model_fails(B, lambda t: two_ptr(vals_t(t), back=t["qa"] >= 0, strict=True))
INT32 = {t["label"] for t in B if any(not INT_MIN <= v <= INT_MAX for v in vals_t(t))}
for t in B:  # no prediction relies on wrap-around: tests whose values fit in int have no overflowing intermediate
    if t["label"] not in INT32:
        assert all(INT_MIN <= v <= INT_MAX for x in t["nums"] for v in int32_parts(x, t["qa"], t["qb"], t["qc"]))
DBL = [model_fails(F, lambda t, fu=fu: sorted(pow_double(x, t["qa"], t["qb"], t["qc"], t["qd"], fu)
                                               for x in t["nums"])) for fu in (False, True)]
DBL_MUST, DBL_MAY = DBL[0] & DBL[1], DBL[0] | DBL[1]
TRUNC = model_fails(B, lambda t: vertex_trunc(t["nums"], t["qa"], t["qb"], t["qc"]))
UDU = model_fails(F, lambda t: up_down_up(vals_t(t)))
TIE = model_fails(B, lambda t: two_ptr(vals_t(t), back=t["qa"] >= 0, tie_both=True))
# the models hit what each trap is meant to catch, and nothing they should not
assert {TL["T1"], L[3]} <= BACK <= NEG_B and {FEX, TL["F2"], TL["F3"]} <= TWOPTR_FU
assert {TL["T2"], TL["T3"], L[0]} <= A0 and TL["F3"] in A0B and {TL["T4"], EX} <= STRICT
assert {TL["T7"], XX, EXT, L[1], L[2], L[3]} <= INT32 and not {L[0], L[4]} & INT32
assert {TL["F4"], FL[0], FL[2]} <= DBL_MUST and DBL_MAY <= {TL["F4"], FL[0], FL[2]}
assert {V075, V075N} <= TRUNC and V025 not in TRUNC and not A0 & TRUNC
FLOOR = model_fails(B, lambda t: vertex_trunc(t["nums"], t["qa"], t["qb"], t["qc"], div=lambda p, q: p // q))
assert {V075, V075N, V025} <= FLOOR  # SPEC: Python's // misplaces readings too (x = -1 around the turning point -0.25)
assert TL["F2"] in UDU <= NEG_F and {TL["T3"], TL["T5"], TL["T7"]} <= TIE
print("bug models: back fill", len(BACK), "| two pointers on the cubic", len(TWOPTR_FU), "| a = 0", len(A0), "+",
      len(A0B), "| while i < j", len(STRICT), "| int32", len(INT32), "| pow()", len(DBL_MUST), "-", len(DBL_MAY),
      "| int vertex", len(TRUNC), "| up-down-up", len(UDU), "| tie", len(TIE))

EXPECT = {
    "py two pointers + runs (correct)": {"all_pass": True},
    "py LeetCode class: lowest point + merge; follow-up: derivative roots (correct)": {"all_pass": True},
    "py map and sort (accepted, O(n log n))": {"all_pass": True},
    "py BUG fills from the back for every a; follow-up: the base two pointers": {
        "only_base": BACK, "only_fu": TWOPTR_FU, "fail": [TL["T1"], FEX, TL["F2"], TL["F3"]],
        "pass": [EX, TL["T2"], TL["T5"], TL["F4"]]},
    "py BUG turning point -b / (2a), divides by a = 0; follow-up divides by 3a": {
        "only_base": A0, "only_fu": A0B, "fail": [TL["T2"], TL["T3"], TL["F3"]],
        "detail": {TL["T2"]: "ZeroDivisionError", TL["T3"]: "ZeroDivisionError", TL["F3"]: "ZeroDivisionError"}},
    "py BUG O(n^2) insertion by hand, no follow-up": {
        "only_base": set(L), "only_fu": FU, "detail": {L[0]: "timed out", L[1]: "timed out", L[2]: "timed out",
                                                         L[3]: "not run", L[4]: "not run", FL[0]: "not run"}},
    "py BUG while i < j (misses the last reading); follow-up sorts (accepted)": {
        "only_base": STRICT, "only_fu": set(), "fail": [TL["T4"], EX]},
    "py bisect.insort, O(n^2) moves done by memmove (informational)": {"soft": True},
    "cpp two pointers + runs (correct)": {"all_pass": True},
    "cpp LeetCode class: lowest point + merge; follow-up overload (correct)": {"all_pass": True},
    "cpp void, in place on vector<long long>& (accepted; follow-up sorts)": {"all_pass": True},
    "cpp BUG int arithmetic and vector<int>; follow-up: pow() in double": {
        "only_base": INT32, "only_fu": (DBL_MUST, DBL_MAY), "fail": [TL["T7"], XX, L[1], TL["F4"], FL[0]],
        "pass": [L[0], L[4], FL[1]], "detail": {TL["T7"]: "cut to 32 bits", XX: "cut to 32 bits"}},
    "cpp BUG turning point -b / (2a) in int (rounds toward zero); follow-up assumes up, down, up": {
        "only_base": TRUNC, "only_fu": UDU, "fail": [V075, V075N, TL["F2"]], "pass": [V025, TL["T2"], FEX]},
    "cpp BUG on a tie writes one value and moves both pointers; no follow-up": {
        "only_base": TIE, "only_fu": FU, "fail": [TL["T3"], TL["T5"], TL["T7"]],
        "detail": {FEX: "no follow-up function"}},
    "cpp BUG O(n^2) insertion sort; follow-up vector::insert": {
        "within_base": set(L), "fail": [L[0], L[1]], "within_fu": set(FL), "min_timeouts": 2},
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
        out.append(f"{len(fails)} failures, e.g. {[(x, det[x][:60]) for x in sorted(fails)[:3]]}")
    for key, got in (("only_base", fb), ("only_fu", ff)):
        if key in exp_:
            lo, hi = exp_[key] if isinstance(exp_[key], tuple) else (exp_[key], exp_[key])
            extra, missing = got - hi, lo - got
            if extra:
                out.append(f"{key}: unexpected failures {[(x, det[x][:50]) for x in sorted(extra)[:4]]}")
            if missing:
                out.append(f"{key}: should fail {sorted(missing)[:4]}")
    if "within_base" in exp_ and fb - exp_["within_base"]:
        out.append(f"unexpected base failures {sorted(fb - exp_['within_base'])[:4]}")
    if "within_fu" in exp_ and ff - exp_["within_fu"]:
        out.append(f"unexpected follow-up failures {sorted(ff - exp_['within_fu'])[:4]}")
    out += [f"should fail: {x}" for x in exp_.get("fail", []) if x not in fails]
    out += [f"should pass: {x} ({det.get(x)})" for x in exp_.get("pass", []) if x in fails]
    out += [f"{x}: detail {det.get(x)!r} lacks {w!r}" for x, w in exp_.get("detail", {}).items()
            if w not in det.get(x, "")]
    n_to = sum("timed out" in d for d in det.values())
    if n_to < exp_.get("min_timeouts", 0):
        out.append(f"{n_to} timeouts, expected at least {exp_['min_timeouts']}")
    return out


def show(name, s):
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:5]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:110]}")
    for r in s.get("failed_random_examples", [])[:1]:
        print(f"    RANDOM FAIL {r['label']}: {r.get('detail', '')[:100]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:62]}: "
              f"{r.get('detail', '')[:48]}")
    for r in [r for r in s.get("followup_results", []) if not r["passed"] and "large" not in r["label"]][:3]:
        print(f"    FOLLOW-UP FAIL {r['label']}: {r.get('detail', '')[:100]}")
    for r in s.get("followup_results", []):
        if "large" in r["label"]:
            print(f"    F-LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:62]}: "
                  f"{r.get('detail', '')[:48]}")


RESULTS = {}


def report(name, raw):
    RESULTS[name] = raw
    show(name, evaluator.summarize(raw))
    bad = verify(name, raw)
    if EXPECT[name].get("soft"):
        timed = [(r["label"][:44], r["ms"]) for r in raw.get("results", []) if "large" in r["label"]]
        print("    => informational: large tests (label, ms, passed):",
              [(lab, ms, not any(r["label"].startswith(lab) and not r["passed"] for r in raw["results"]))
               for lab, ms in timed])
        return
    print("    =>", "as expected" if not bad else "PROBLEM: " + "; ".join(bad))
    if bad:
        PROBLEMS.append((name, bad))


only = sys.argv[1:]  # optional name filters, e.g. "cpp BUG O(n^2)"
for name, src in PY.items():
    if not only or any(o in name for o in only):
        report(name, evaluator.run_hidden_tests("transform", src))
for name, src in CPP.items():
    if only and not any(o in name for o in only):
        continue
    raw = cpp_runner.run("transform", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append((name, ["did not compile"]))
        continue
    report(name, raw)

# end to end, as after a real interview: a doc with the statement, two pasted cases and the code, through
# evaluator.run_tests_for (code extraction, language detection, runner, summary)
if not only:
    def doc_with(code):
        text = statement_with_marker(m)
        cut = text.index(evaluator.MARKER)
        blocks = "".join(f">>> Test case {c['id']} (from interviewer) >>>\n{c['doc']}\n<<< end of test case <<<\n"
                         for c in m.CASES if c["id"] in ("T5", "F1"))
        return text[:cut] + blocks + text[cut:] + code
    for lang, src in (("Python", PY["py two pointers + runs (correct)"]),
                      ("C++", CPP["cpp two pointers + runs (correct)"])):
        info = evaluator.run_tests_for({"problem": "transform"}, doc_with(src))
        ok = (info["language"] == lang and info.get("executed") and info["base_passed"] == info["base_total"]
              and info["followup_passed"] == info["followup_total"] == len(F))
        print(f"end to end ({lang}): language={info['language']} entry={info.get('entry')} base "
              f"{info.get('base_passed')}/{info.get('base_total')} follow-up {info.get('followup_passed')}/"
              f"{info.get('followup_total')} =>", "as expected" if ok else "PROBLEM")
        if not ok:
            PROBLEMS.append((f"end to end {lang}", [str(info.get("reason") or info.get("error"))]))

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} solution(s) off: {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

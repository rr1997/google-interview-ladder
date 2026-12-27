"""Validate problems/signals.py: references vs brute force, the count-window analysis, cases, hidden tests, entry
points, and sample solutions through the real graders."""
import os
import heapq
import random
import sys
import time
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, deque

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import signals as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []
INT_MIN, INT_MAX = m.INT_MIN, m.INT_MAX


def wrap32(x):
    return (x + 2 ** 31) % 2 ** 32 - 2 ** 31


# ---------------------------------------------------------------------------------------------------------------
# Models: other correct algorithms (for independent recounts) and every wrong idea the cases and tests should catch.
# ---------------------------------------------------------------------------------------------------------------
def window_greedy(A, B, lo_off, hi_off):
    """Readings of A in order, each takes the earliest free copy in [i - lo_off, i + hi_off]."""
    free, ans, nxt = {}, 0, 0
    for i, a in enumerate(A):
        while nxt < len(B) and nxt <= i + hi_off:
            free.setdefault(B[nxt], deque()).append(nxt)
            nxt += 1
        q = free.get(a)
        while q and q[0] < i - lo_off:
            q.popleft()
        if q and q[0] <= i + hi_off:
            q.popleft()
            ans += 1
    return ans


def two_pointers(A, B, D, wrap=False):
    """Per strength, a pointer into its sorted positions in B. wrap: C++ int i + D (wraps past 2^31 - 1)."""
    pos = defaultdict(list)
    for j, b in enumerate(B):
        pos[b].append(j)
    ptr, ans = defaultdict(int), 0
    for i, a in enumerate(A):
        p = pos.get(a)
        if not p:
            continue
        k, lo, hi = ptr[a], i - D, (wrap32(i + D) if wrap else i + D)
        while k < len(p) and p[k] < lo:
            k += 1
        if k < len(p) and p[k] <= hi:
            ans, k = ans + 1, k + 1
        ptr[a] = k
    return ans


def count_window(A, B, D, rule="post"):
    """The post's frequency window. rule: "post" (subtract every copy that leaves), "clamp" (subtract only while the
    count is positive), "clamp_first" (clamp, and remove before adding), "literal" (remove B[i - D] when moving to
    A[i], as the write-up says), "used" (the fixed version: a leaving copy that was used only decrements used[v])."""
    n = len(A)
    free, used = Counter(), Counter()
    for j in range(min(D, n - 1) + 1):
        free[B[j]] += 1
    ans = 0
    for i in range(n):
        ops = []
        if i > 0 and i + D < n:
            ops.append((1, B[i + D]))
        out = i - D if rule == "literal" else i - D - 1
        if out >= 0 and (i > 0 or rule != "literal"):
            ops.append((-1, B[out]))
        if rule == "clamp_first":
            ops.reverse()
        for sign, v in ops:
            if sign > 0:
                free[v] += 1
            elif rule == "used" and used[v] > 0:
                used[v] -= 1
            elif rule not in ("clamp", "clamp_first") or free[v] > 0:
                free[v] -= 1
        if free[A[i]] > 0:
            free[A[i]] -= 1
            used[A[i]] += 1
            ans += 1
    return ans


def reuse(A, B, D):
    """Counts A[i] whenever its strength appears in its window; B readings are never used up."""
    pos = defaultdict(list)
    for j, b in enumerate(B):
        pos[b].append(j)
    ans = 0
    for i, a in enumerate(A):
        p = pos.get(a, [])
        k = bisect_left(p, i - D)
        ans += k < len(p) and p[k] <= i + D
    return ans


def scan_pick(A, B, T, pick):
    """Small inputs only: readings in index order, each takes the earliest/latest/closest free copy in its window."""
    used, ans = [False] * len(B), 0
    for i in range(len(A)):
        c = [j for j in range(max(0, i - T[i]), min(len(B), i + T[i] + 1)) if not used[j] and B[j] == A[i]]
        if c:
            j = {"earliest": min(c), "latest": max(c), "closest": min(c, key=lambda j: (abs(i - j), j))}[pick]
            used[j], ans = True, ans + 1
    return ans


def sort_pick(A, B, T, key):
    """Small inputs only: readings sorted by key, each takes the earliest free copy in its window."""
    used, ans = [False] * len(B), 0
    for i in sorted(range(len(A)), key=key):
        c = [j for j in range(max(0, i - T[i]), min(len(B), i + T[i] + 1)) if not used[j] and B[j] == A[i]]
        if c:
            used[min(c)], ans = True, ans + 1
    return ans


def _find(par, k):
    while par[k] != k:
        par[k] = par[par[k]]
        k = par[k]
    return k


def by_end(A, B, T):
    """Follow-up recount: readings sorted by window end, each takes the earliest free copy ("next free" union-find)."""
    pos = defaultdict(list)
    for j, b in enumerate(B):
        pos[b].append(j)
    par = {v: list(range(len(p) + 1)) for v, p in pos.items()}
    ans = 0
    for i in sorted(range(len(A)), key=lambda i: i + T[i]):
        p = pos.get(A[i])
        if p:
            k = _find(par[A[i]], bisect_left(p, i - T[i]))
            if k < len(p) and p[k] <= i + T[i]:
                par[A[i]][k] = k + 1
                ans += 1
    return ans


def a_order(A, B, T, latest=False):
    """Readings in index order, each takes the earliest (or latest) free copy in its own window. Fast version."""
    pos = defaultdict(list)
    for j, b in enumerate(B):
        pos[b].append(j)
    par = {v: list(range(len(p) + 1)) for v, p in pos.items()}
    ans = 0
    for i, a in enumerate(A):
        p = pos.get(a)
        if not p:
            continue
        if latest:  # shifted: s = k + 1 is position p[k]; 0 means none
            s = _find(par[a], bisect_right(p, i + T[i]))
            if s > 0 and p[s - 1] >= i - T[i]:
                par[a][s] = s - 1
                ans += 1
        else:
            k = _find(par[a], bisect_left(p, i - T[i]))
            if k < len(p) and p[k] <= i + T[i]:
                par[a][k] = k + 1
                ans += 1
    return ans


def b_sweep(A, B, T, largest=False):
    """Sweep B; B[j] goes to the waiting reading with the smallest (or largest) index. Fast version."""
    n = len(A)
    opens = [[] for _ in range(n)]
    for i in range(n):
        opens[max(0, i - T[i])].append(i)
    heaps, ans = {}, 0
    for j in range(n):
        for i in opens[j]:
            heapq.heappush(heaps.setdefault(A[i], []), -i if largest else i)
        h = heaps.get(B[j])
        while h:
            i = -heapq.heappop(h) if largest else heapq.heappop(h)
            if i + T[i] >= j:
                ans += 1
                break
    return ans


def edf(A, B, T, shift=0, wrap=False):
    """Earliest window end first. shift=-1: windows that end at j count as closed; wrap: C++ int i + T[i]."""
    n = len(A)
    opens = [[] for _ in range(n)]
    for i in range(n):
        opens[max(0, i - T[i])].append(i)
    heaps, ans = {}, 0
    for j in range(n):
        for i in opens[j]:
            end = i + T[i] + shift
            heapq.heappush(heaps.setdefault(A[i], []), wrap32(end) if wrap else end)
        h = heaps.get(B[j])
        while h and h[0] < j:
            heapq.heappop(h)
        if h:
            heapq.heappop(h)
            ans += 1
    return ans


def first_wrong_step(A, B, D):
    """Run the greedy and the post's count side by side. While they agree, the count of A[i]'s strength must equal
    free - left (free copies in A[i]'s window, minus used copies that already left the window), so the count misses A[i]
    exactly when free >= 1 and left >= free. Returns the first step where they disagree, or None."""
    n = len(A)
    used_pos, cnt = set(), Counter()
    for j in range(min(D, n - 1) + 1):
        cnt[B[j]] += 1
    for i in range(n):
        if i > 0 and i + D < n:
            cnt[B[i + D]] += 1
        if i - D - 1 >= 0:
            cnt[B[i - D - 1]] -= 1
        v = A[i]
        free = [j for j in range(max(0, i - D), min(n, i + D + 1)) if B[j] == v and j not in used_pos]
        left = sum(B[j] == v and j < i - D for j in used_pos)
        assert cnt[v] == len(free) - left, (A, B, D, i)
        if bool(free) != (cnt[v] > 0):
            assert free and left >= len(free), (A, B, D, i)
            return i
        assert not (free and left >= len(free)), (A, B, D, i)
        if free:
            used_pos.add(free[0])
            cnt[v] -= 1
    return None


# (a) references vs independent brute force (maximum matching), plus the other correct algorithms
rng = random.Random(219)
diverged = diverged_wrong = 0
for it in range(20000):
    n = rng.randint(0, 9)
    k = rng.choice([1, 2, 3, 4])
    A = [rng.randrange(k) for _ in range(n)]
    B = m.scramble(rng, A, rng.choice([1, 2]), 0.3, list(range(k))) if it % 2 else [rng.randrange(k) for _ in range(n)]
    D = rng.choice([0, 1, 2, rng.randint(0, n + 1), INT_MAX])
    T = [rng.choice([0, 0, 1, 2, 3, n, INT_MAX]) for _ in range(n)]
    best = m.brute(A, B, D)
    assert m.reference(A, B, D) == best == two_pointers(A, B, D) == count_window(A, B, D, "used"), (A, B, D)
    assert m.reference_tolerance(A, B, T) == m.brute_tolerance(A, B, T) == by_end(A, B, T), (A, B, T)
    assert m.reference_tolerance(A, B, [D] * n) == best, (A, B, D)
    post = count_window(A, B, D)
    assert post <= best, (A, B, D)
    if len(set(A)) == n or len(set(B)) == n or D >= n - 1:
        assert post == best, (A, B, D)
    if D < INT_MAX:
        step = first_wrong_step(A, B, D)
        diverged += step is not None
        diverged_wrong += step is not None and post < best
        assert (step is None) <= (post == best), (A, B, D)
    rf = m.tolerance_case(rng, n, planted=it % 2 == 1)
    assert m.reference_tolerance(*rf) == m.brute_tolerance(*rf), rf
print("reference == brute force (maximum matching) == two pointers == fixed count window on 20000 inputs; "
      "follow-up reference == brute force == sort by window end; equal tolerances give the base answer")
print(f"post's count window: never overcounts; right when A or B has no repeats or D >= n - 1; its first miss is "
      f"exactly when free >= 1 and left >= free ({diverged} inputs diverged, {diverged_wrong} of them end lower)")

# (b) case answers, and the wrong answers quoted in their "catches" texts
exp = {c["id"]: c["expected"] for c in m.CASES}
assert [exp[k] for k in ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "F2", "F3", "F4")] == \
    ["5", "1", "2", "2", "4", "3", "200000", "2", "3", "2"], exp
docs = {}
for c in m.CASES:
    if c["id"] == "F1":
        assert c["doc"] == m.FOLLOWUP_DOC
        continue
    ns = {}
    exec(c["doc"], {}, ns)
    docs[c["id"]] = ns
    A, B = ns["A"], ns["B"]
    assert len(A) == len(B)
    if "T" in ns:
        assert int(c["expected"]) == m.reference_tolerance(A, B, ns["T"]) == m.brute_tolerance(A, B, ns["T"])
    elif len(A) <= 20:
        assert int(c["expected"]) == m.reference(A, B, ns["D"]) == m.brute(A, B, ns["D"])
    else:
        assert int(c["expected"]) == m.reference(A, B, ns["D"]) == two_pointers(A, B, ns["D"])
ex1, ex2 = m.EXAMPLES
assert m.reference(*ex1) == m.brute(*ex1) == 4 and m.reference(*ex2) == 1 and reuse(*ex2) == 2
assert ex1[0][6] == ex1[1][4] == 6, "the post's example misses A[6] = B[4], 2 seconds apart"
assert "Output: 4" in m.STATEMENT and "Output: 1" in m.STATEMENT and "Output: 2" in m.FOLLOWUP_DOC
assert m.reference_tolerance(*m.FOLLOWUP_EXAMPLE) == m.brute_tolerance(*m.FOLLOWUP_EXAMPLE) == 2
assert count_window([5, 5], [5, 5], 0) == 1 and m.reference([5, 5], [5, 5], 0) == 2


def g(cid):
    return docs[cid]["A"], docs[cid]["B"], docs[cid].get("D", docs[cid].get("T"))


A, B, D = g("T1")
assert [count_window(A, B, D, r) for r in ("post", "clamp", "clamp_first")] == [2, 2, 2] and A == B
A, B, D = g("T2")
assert reuse(A, B, D) == 3
A, B, D = g("T3")
W = [D] * len(A)
assert scan_pick(A, B, W, "latest") == scan_pick(A, B, W, "closest") == count_window(A, B, D) == 1
assert window_greedy(A, B, D + 1, D + 1) == 3
A, B, D = g("T4")
assert window_greedy(A, B, D - 1, D - 1) == 0 and window_greedy(A, B, D + 1, D + 1) == 3
assert window_greedy(A, B, D, D - 1) == window_greedy(A, B, D - 1, D) == count_window(A, B, D, "literal") == 1
A, B, D = g("T5")
assert {INT_MIN, INT_MAX} <= set(A) and min(A) < 0
A, B, D = g("T6")
assert D == INT_MAX and two_pointers(A, B, D, wrap=True) == 1
A, B, D = g("T7")
assert len(A) == 200000 and count_window(A, B, D) == 150000
steps = sum(min(i, D) for i in range(len(A)))
assert 1.4e10 < steps < 1.6e10, steps
A, B, T = g("F2")
assert a_order(A, B, T) == scan_pick(A, B, T, "closest") == sort_pick(A, B, T, lambda i: (i - T[i], i)) == \
    b_sweep(A, B, T) == 1
A, B, T = g("F3")
assert a_order(A, B, T, latest=True) == sort_pick(A, B, T, lambda i: (T[i], i)) == b_sweep(A, B, T, True) == 2
A, B, T = g("F4")
assert edf(A, B, T, wrap=True) == 1 and A[0] == B[0] and T[0] == 0
print("case answers:", {k: v for k, v in exp.items() if k != "F1"}, "- quoted wrong answers verified; example 1 is 4")

# (c) hidden tests: order, limits, labels, constraints, brute force on small ones, recount of large ones, coverage
t0 = time.time()
tests = m.hidden_tests()
build = time.time() - t0
labels = [t["label"] for t in tests]
assert len(set(labels)) == len(labels)
kinds = [("large " if "large" in t["label"] else "small ") + t["scope"] for t in tests]
order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
assert order == ["small base", "small followup", "large base", "large followup"], order
for t in tests:
    lab, big = t["label"], "large" in t["label"]
    assert t["timeout"] == 10 and t["cpp_timeout"] == (3 if big else 2), lab
    assert set(t) == {"label", "scope", "A", "B", "expected", "timeout", "cpp_timeout",
                      "dist" if t["scope"] == "base" else "tol"}, lab
    if t["scope"] == "base":
        assert big == lab.startswith("large") and (big or ("random" in lab) == lab.startswith("random")), lab
    else:
        assert lab.startswith("follow-up") and big == lab.startswith("follow-up large"), lab
    n = len(t["A"])
    assert len(t["B"]) == n <= 200000 and all(INT_MIN <= x <= INT_MAX for x in t["A"] + t["B"]), lab
    if t["scope"] == "base":
        assert 0 <= t["dist"] <= INT_MAX, lab
    else:
        assert len(t["tol"]) == n and all(0 <= x <= INT_MAX for x in t["tol"]), lab
    assert m.check(t["expected"], t)[0] and not m.check(t["expected"] + 1, t)[0] and not m.check(None, t)[0]
    if not big:
        bf = m.brute(t["A"], t["B"], t["dist"]) if t["scope"] == "base" else m.brute_tolerance(t["A"], t["B"], t["tol"])
        assert bf == t["expected"], lab
assert sum(x.startswith("random") for x in labels) == 150
assert sum(x.startswith("follow-up: random") for x in labels) == 40
LB = [t for t in tests if t["scope"] == "base" and t["label"].startswith("large")]
LF = [t for t in tests if t["scope"] == "followup" and t["label"].startswith("follow-up large")]
for t in LB:
    assert two_pointers(t["A"], t["B"], t["dist"]) == count_window(t["A"], t["B"], t["dist"], "used") == t["expected"]
for t in LF:
    assert by_end(t["A"], t["B"], t["tol"]) == t["expected"], t["label"]
t7 = docs["T7"]
assert LB[0]["A"] == t7["A"] and LB[0]["B"] == t7["B"] and LB[0]["dist"] == t7["D"]
assert LB[1]["A"] == LB[1]["B"] and LB[1]["expected"] == 200000 and count_window(LB[1]["A"], LB[1]["B"], 1) < 100000
assert {INT_MIN, INT_MAX} <= set(LB[2]["A"]) and min(LB[2]["A"]) < -10 ** 9 < 10 ** 9 < max(LB[2]["A"])
cb3 = Counter(LB[3]["B"])
assert LB[3]["dist"] == INT_MAX and LB[3]["expected"] == sum(min(c, cb3[v]) for v, c in Counter(LB[3]["A"]).items())
d5 = LB[4]["dist"]
assert all(LB[4]["A"][i] == LB[4]["B"][i + d5] for i in range(200000 - d5))
assert LF[0]["tol"][:4] == [100000, 0, 100000, 0] and set(LF[2]["tol"]) == {INT_MAX}
nb, nf = sum(t["scope"] == "base" for t in tests), sum(t["scope"] == "followup" for t in tests)
print(f"{nb} base + {nf} follow-up tests ({sum(x.startswith('random') for x in labels)} random base, "
      f"{sum(x.startswith('follow-up: random') for x in labels)} random follow-up, {len(LB)} + {len(LF)} large) "
      f"built in {build:.2f}s; small ones match brute force, large ones match a second algorithm")
print("large expected:", [(t["label"][:46], t["expected"]) for t in LB + LF])

BASE_MODELS = {  # name: (function(A, B, D), fast enough for the large tests)
    "post's count window": (lambda A, B, D: count_window(A, B, D), True),
    "count window, clamped": (lambda A, B, D: count_window(A, B, D, "clamp"), True),
    "count window, clamped, remove first": (lambda A, B, D: count_window(A, B, D, "clamp_first"), True),
    "count window, remove B[i - D]": (lambda A, B, D: count_window(A, B, D, "literal"), True),
    "reuse (B not used up)": (reuse, True),
    "latest copy": (lambda A, B, D: scan_pick(A, B, [D] * len(A), "latest"), False),
    "closest copy": (lambda A, B, D: scan_pick(A, B, [D] * len(A), "closest"), False),
    "|i - j| < D": (lambda A, B, D: window_greedy(A, B, D - 1, D - 1), True),
    "|i - j| <= D + 1": (lambda A, B, D: window_greedy(A, B, D + 1, D + 1), True),
    "right edge dropped": (lambda A, B, D: window_greedy(A, B, D, D - 1), True),
    "left edge dropped": (lambda A, B, D: window_greedy(A, B, D - 1, D), True),
    "C++ int i + D": (lambda A, B, D: two_pointers(A, B, D, wrap=True), True),
}
FU_MODELS = {
    "base greedy (A in order, earliest)": (a_order, True),
    "A in order, latest copy": (lambda A, B, T: a_order(A, B, T, latest=True), True),
    "A in order, closest copy": (lambda A, B, T: scan_pick(A, B, T, "closest"), False),
    "narrowest tolerance first": (lambda A, B, T: sort_pick(A, B, T, lambda i: (T[i], i)), False),
    "by window start": (lambda A, B, T: sort_pick(A, B, T, lambda i: (i - T[i], i)), False),
    "B[j] to the smallest index": (b_sweep, True),
    "B[j] to the largest index": (lambda A, B, T: b_sweep(A, B, T, True), True),
    "C++ int i + T[i]": (lambda A, B, T: edf(A, B, T, wrap=True), True),
    "windows ending at j closed": (lambda A, B, T: edf(A, B, T, shift=-1), True),
}
print("coverage (failing hidden tests: named / random / large):")
for scope, models, key in (("base", BASE_MODELS, "dist"), ("followup", FU_MODELS, "tol")):
    for name, (fn, fast) in models.items():
        cnt = Counter()
        for t in tests:
            if t["scope"] != scope or ("large" in t["label"] and not fast):
                continue
            if fn(t["A"], t["B"], t[key]) != t["expected"]:
                cnt["large" if "large" in t["label"] else "random" if "random" in t["label"] else "named"] += 1
        print(f"    {scope:8} {name:38} {cnt['named']:3} / {cnt['random']:3} / {cnt['large']}")
        overflow = name.startswith("C++")
        if cnt["named"] < 1 or (cnt["random"] < 3 and not overflow):
            PROBLEMS.append((f"coverage of {name}", dict(cnt)))
post_random = sum(count_window(t["A"], t["B"], t["dist"]) != t["expected"] for t in tests
                  if t["label"].startswith("random"))
assert 0.35 <= post_random / 150 <= 0.65, post_random  # the SPEC says "about half of the random hidden tests"


# (d) entry-point detection (Python _pick and the C++ chooser)
def ns_of(code):
    ns = {"__name__": "candidate"}
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [
    ("def in_window(i, j, d):\n    return abs(i - j) <= d\ndef count_valid_signals(A, B, D):\n    return 1\n"
     "def count_valid_signals_tolerance(A, B, T):\n    return 2\n",
     "count_valid_signals", "count_valid_signals_tolerance"),
    ("class Solution:\n    def countValidSignals(self, A, B, D):\n        return 1\n"
     "    def countValidSignalsTolerance(self, A, B, T):\n        return 2\n",
     "Solution.countValidSignals", "Solution.countValidSignalsTolerance"),
    ("def solve(A, B, D):\n    return 1\ndef solve_tolerance(A, B, T):\n    return 2\n", "solve", "solve_tolerance"),
    ("def count_valid_signals(A, B, D):\n    return 1\ndef count_valid_signals2(A, B, T):\n    return 2\n",
     "count_valid_signals", "count_valid_signals2"),
    ("def max_valid(A, B, D):\n    return 1\ndef max_valid_drift(A, B, T):\n    return 2\n",
     "max_valid", "max_valid_drift"),
    ("def in_window(i, j, d):\n    return abs(i - j) <= d\ndef count_valid_signals(A, B, D):\n    return 1\n",
     "count_valid_signals", None),
]
for code, base, fu in PICKS:
    ns = ns_of(code)
    assert m._pick(ns, False)[1] == base, (code, m._pick(ns, False)[1])
    try:
        got = m._pick(ns, True)[1]
    except EntryNotFound:
        got = None
    assert got == fu, (code, got)
cfuncs = cpp_runner.find_functions(r'''
bool inWindow(int i, int j, int d) { return abs(i - j) <= d; }
vector<int> positions(vector<int>& B, int v) { return {}; }
class Solution {
public:
    int countValidSignalsTolerance(vector<int>& A, vector<int>& B, vector<long long>& T) { return 2; }
    int countValidSignals(vector<int>& A, vector<int>& B, int D) { return 1; }
};''')
cb = cpp_runner._choose(cfuncs, m.CPP["base"], [])
cf = cpp_runner._choose(cfuncs, m.CPP["followup"], [cb])
assert (cb["name"], cf["name"]) == ("countValidSignals", "countValidSignalsTolerance"), (cb, cf)
print("entry points: Python picks", len(PICKS), "layouts right (helpers, LeetCode class, foo2, keywords, no "
      "follow-up); C++ chooser skips helpers")

# (e) sample solutions through the real graders
PY = {
    "py fixed count window (used counter) + heap by window end (correct)": '''
import heapq
from collections import Counter

def count_valid_signals(A, B, D):
    n = len(A)
    free, used = Counter(), Counter()
    for j in range(min(D, n - 1) + 1):
        free[B[j]] += 1
    ans = 0
    for i in range(n):
        if i > 0 and i + D < n:
            free[B[i + D]] += 1
        if i - D - 1 >= 0:
            v = B[i - D - 1]
            if used[v] > 0:
                used[v] -= 1
            else:
                free[v] -= 1
        if free[A[i]] > 0:
            free[A[i]] -= 1
            used[A[i]] += 1
            ans += 1
    return ans

def count_valid_signals_tolerance(A, B, T):
    n = len(A)
    starts = [[] for _ in range(n)]
    for i in range(n):
        starts[max(0, i - T[i])].append(i)
    waiting = {}
    ans = 0
    for j in range(n):
        for i in starts[j]:
            heapq.heappush(waiting.setdefault(A[i], []), i + T[i])
        h = waiting.get(B[j])
        while h and h[0] < j:
            heapq.heappop(h)
        if h:
            heapq.heappop(h)
            ans += 1
    return ans
''',
    "py LeetCode class: two pointers + sort by window end (correct)": '''
from bisect import bisect_left
from collections import defaultdict

class Solution:
    def countValidSignals(self, A, B, D):
        pos = defaultdict(list)
        for j, b in enumerate(B):
            pos[b].append(j)
        ptr = defaultdict(int)
        ans = 0
        for i, a in enumerate(A):
            p = pos.get(a)
            if not p:
                continue
            k = ptr[a]
            while k < len(p) and p[k] < i - D:
                k += 1
            if k < len(p) and p[k] <= i + D:
                ans += 1
                k += 1
            ptr[a] = k
        return ans

    def countValidSignalsTolerance(self, A, B, T):
        pos = defaultdict(list)
        for j, b in enumerate(B):
            pos[b].append(j)
        nxt = {v: list(range(len(p) + 1)) for v, p in pos.items()}

        def find(par, k):
            root = k
            while par[root] != root:
                root = par[root]
            while par[k] != root:
                par[k], k = root, par[k]
            return root

        ans = 0
        for i in sorted(range(len(A)), key=lambda i: i + T[i]):
            p = pos.get(A[i])
            if not p:
                continue
            par = nxt[A[i]]
            k = find(par, bisect_left(p, i - T[i]))
            if k < len(p) and p[k] <= i + T[i]:
                par[k] = k + 1
                ans += 1
        return ans
''',
    "py BUG the post's count window (double removal); follow-up: base greedy in A order": '''
from bisect import bisect_left
from collections import Counter

def count_valid_signals(A, B, D):
    n = len(A)
    freq = Counter(B[:D + 1])
    ans = 0
    for i in range(n):
        if i > 0 and i + D < n:
            freq[B[i + D]] += 1
        if i - D - 1 >= 0:
            freq[B[i - D - 1]] -= 1
        if freq[A[i]] > 0:
            ans += 1
            freq[A[i]] -= 1
    return ans

def count_valid_signals_tolerance(A, B, T):
    pos = {}
    for j, b in enumerate(B):
        pos.setdefault(b, []).append(j)
    nxt = {v: list(range(len(p) + 1)) for v, p in pos.items()}

    def find(par, k):
        while par[k] != k:
            par[k] = par[par[k]]
            k = par[k]
        return k

    ans = 0
    for i, a in enumerate(A):
        p = pos.get(a)
        if not p:
            continue
        k = find(nxt[a], bisect_left(p, i - T[i]))
        if k < len(p) and p[k] <= i + T[i]:
            nxt[a][k] = k + 1
            ans += 1
    return ans
''',
    "py BUG reuse (B readings never used up); follow-up: latest copy": '''
from bisect import bisect_left, bisect_right

def valid_signals(A, B, D):
    pos = {}
    for j, b in enumerate(B):
        pos.setdefault(b, []).append(j)
    ans = 0
    for i, a in enumerate(A):
        p = pos.get(a, [])
        k = bisect_left(p, i - D)
        if k < len(p) and p[k] <= i + D:
            ans += 1
    return ans

def valid_signals_drift(A, B, T):
    pos = {}
    for j, b in enumerate(B):
        pos.setdefault(b, []).append(j)
    prev = {v: list(range(len(p) + 1)) for v, p in pos.items()}

    def find(par, s):
        while par[s] != s:
            par[s] = par[par[s]]
            s = par[s]
        return s

    ans = 0
    for i, a in enumerate(A):
        p = pos.get(a)
        if not p:
            continue
        s = find(prev[a], bisect_right(p, i + T[i]))
        if s > 0 and p[s - 1] >= i - T[i]:
            prev[a][s] = s - 1
            ans += 1
    return ans
''',
    "py BUG O(n * D) scan (right answers, too slow)": '''
def count_valid_signals(A, B, D):
    n = len(A)
    used = [False] * n
    ans = 0
    for i in range(n):
        for j in range(max(0, i - D), min(n, i + D + 1)):
            if not used[j] and B[j] == A[i]:
                used[j] = True
                ans += 1
                break
    return ans

def count_valid_signals_2(A, B, T):
    n = len(A)
    used = [False] * n
    ans = 0
    for i in sorted(range(n), key=lambda i: i + T[i]):
        for j in range(max(0, i - T[i]), min(n, i + T[i] + 1)):
            if not used[j] and B[j] == A[i]:
                used[j] = True
                ans += 1
                break
    return ans
''',
    "py BUG |i - j| < D (both edges); follow-up: B[j] to the largest waiting index": '''
import heapq
from collections import deque

def count_valid_signals(A, B, D):
    free = {}
    nxt = ans = 0
    for i, a in enumerate(A):
        while nxt < len(B) and nxt < i + D:
            free.setdefault(B[nxt], deque()).append(nxt)
            nxt += 1
        q = free.get(a)
        while q and q[0] <= i - D:
            q.popleft()
        if q:
            q.popleft()
            ans += 1
    return ans

def count_valid_signals_with_tolerance(A, B, T):
    n = len(A)
    starts = [[] for _ in range(n)]
    for i in range(n):
        starts[max(0, i - T[i])].append(i)
    waiting = {}
    ans = 0
    for j in range(n):
        for i in starts[j]:
            heapq.heappush(waiting.setdefault(A[i], []), -i)
        h = waiting.get(B[j], [])
        while h:
            i = -heapq.heappop(h)
            if i + T[i] >= j:
                ans += 1
                break
    return ans
''',
}

CPP = {
    "cpp queue per strength + heap by window end (correct)": r'''
int count_valid_signals(vector<int>& A, vector<int>& B, int D) {
    int n = A.size();
    unordered_map<int, deque<int>> window;
    long long nxt = 0;
    int ans = 0;
    for (int i = 0; i < n; i++) {
        while (nxt < n && nxt <= (long long)i + D) { window[B[nxt]].push_back((int)nxt); nxt++; }
        auto it = window.find(A[i]);
        if (it == window.end()) continue;
        deque<int>& q = it->second;
        while (!q.empty() && q.front() < (long long)i - D) q.pop_front();
        if (!q.empty()) { q.pop_front(); ans++; }
    }
    return ans;
}

int count_valid_signals_tolerance(vector<int>& A, vector<int>& B, vector<int>& T) {
    int n = A.size();
    vector<vector<int>> starts(n);
    for (int i = 0; i < n; i++) starts[max(0LL, (long long)i - T[i])].push_back(i);
    unordered_map<int, priority_queue<long long, vector<long long>, greater<long long>>> ends;
    int ans = 0;
    for (int j = 0; j < n; j++) {
        for (int i : starts[j]) ends[A[i]].push((long long)i + T[i]);
        auto it = ends.find(B[j]);
        if (it == ends.end()) continue;
        auto& pq = it->second;
        while (!pq.empty() && pq.top() < j) pq.pop();
        if (!pq.empty()) { pq.pop(); ans++; }
    }
    return ans;
}
''',
    "cpp LeetCode class: fixed count window + sorted sets by window end (correct)": r'''
class Solution {
public:
    int countValidSignals(vector<int>& A, vector<int>& B, int D) {
        int n = A.size();
        unordered_map<int, int> freeCnt, usedCnt;
        long long first = min((long long)D, (long long)n - 1);
        for (long long j = 0; j <= first; j++) freeCnt[B[j]]++;
        int ans = 0;
        for (int i = 0; i < n; i++) {
            if (i > 0 && (long long)i + D < n) freeCnt[B[i + D]]++;
            long long out = (long long)i - D - 1;
            if (out >= 0) {
                int v = B[out];
                if (usedCnt[v] > 0) usedCnt[v]--;
                else freeCnt[v]--;
            }
            auto it = freeCnt.find(A[i]);
            if (it != freeCnt.end() && it->second > 0) { it->second--; usedCnt[A[i]]++; ans++; }
        }
        return ans;
    }
    int countValidSignalsTolerance(vector<int>& A, vector<int>& B, vector<long long>& T) {
        int n = A.size();
        unordered_map<int, set<int>> freePos;
        for (int j = 0; j < n; j++) freePos[B[j]].insert(j);
        vector<int> order(n);
        iota(order.begin(), order.end(), 0);
        sort(order.begin(), order.end(), [&](int x, int y) { return x + T[x] < y + T[y]; });
        int ans = 0;
        for (int i : order) {
            auto it = freePos.find(A[i]);
            if (it == freePos.end()) continue;
            auto p = it->second.lower_bound((int)max(0LL, i - T[i]));
            if (p != it->second.end() && *p <= i + T[i]) { it->second.erase(p); ans++; }
        }
        return ans;
    }
};
''',
    "cpp BUG count window clamped at 0; follow-up: B[j] to the smallest waiting index": r'''
int countValidSignals(vector<int>& A, vector<int>& B, int D) {
    int n = A.size();
    unordered_map<int, int> freq;
    long long first = min((long long)D, (long long)n - 1);
    for (long long j = 0; j <= first; j++) freq[B[j]]++;
    int ans = 0;
    for (int i = 0; i < n; i++) {
        if (i > 0 && (long long)i + D < n) freq[B[i + D]]++;
        long long out = (long long)i - D - 1;
        if (out >= 0 && freq[B[out]] > 0) freq[B[out]]--;
        if (freq[A[i]] > 0) { ans++; freq[A[i]]--; }
    }
    return ans;
}
int countValidSignalsTolerance(vector<int>& A, vector<int>& B, vector<int>& T) {
    int n = A.size();
    vector<vector<int>> opens(n);
    for (int i = 0; i < n; i++) opens[max(0LL, (long long)i - T[i])].push_back(i);
    unordered_map<int, priority_queue<int, vector<int>, greater<int>>> waiting;
    int ans = 0;
    for (int j = 0; j < n; j++) {
        for (int i : opens[j]) waiting[A[i]].push(i);
        auto it = waiting.find(B[j]);
        if (it == waiting.end()) continue;
        auto& pq = it->second;
        while (!pq.empty()) {
            int i = pq.top(); pq.pop();
            if ((long long)i + T[i] >= j) { ans++; break; }
        }
    }
    return ans;
}
''',
    "cpp BUG O(n * D) scan (right answers, too slow)": r'''
int countValidSignals(vector<int>& A, vector<int>& B, int D) {
    int n = A.size();
    vector<char> used(n, 0);
    int ans = 0;
    for (int i = 0; i < n; i++) {
        long long lo = max(0LL, (long long)i - D), hi = min((long long)n - 1, (long long)i + D);
        for (long long j = lo; j <= hi; j++)
            if (!used[j] && B[j] == A[i]) { used[j] = 1; ans++; break; }
    }
    return ans;
}
int countValidSignalsTolerance(vector<int>& A, vector<int>& B, vector<int>& T) {
    int n = A.size();
    vector<int> order(n);
    iota(order.begin(), order.end(), 0);
    sort(order.begin(), order.end(), [&](int x, int y) { return (long long)x + T[x] < (long long)y + T[y]; });
    vector<char> used(n, 0);
    int ans = 0;
    for (int i : order) {
        long long lo = max(0LL, (long long)i - T[i]), hi = min((long long)n - 1, (long long)i + T[i]);
        for (long long j = lo; j <= hi; j++)
            if (!used[j] && B[j] == A[i]) { used[j] = 1; ans++; break; }
    }
    return ans;
}
''',
    "cpp BUG int overflow: i + D and i + T[i]": r'''
int countValidSignals(vector<int>& A, vector<int>& B, int D) {
    int n = A.size();
    unordered_map<int, vector<int>> pos;
    for (int j = 0; j < n; j++) pos[B[j]].push_back(j);
    unordered_map<int, int> ptr;
    int ans = 0;
    for (int i = 0; i < n; i++) {
        auto it = pos.find(A[i]);
        if (it == pos.end()) continue;
        vector<int>& p = it->second;
        int& k = ptr[A[i]];
        int lo = max(0, i - D), hi = min(n - 1, i + D);
        while (k < (int)p.size() && p[k] < lo) k++;
        if (k < (int)p.size() && p[k] <= hi) { ans++; k++; }
    }
    return ans;
}
int countValidSignalsTolerance(vector<int>& A, vector<int>& B, vector<int>& T) {
    int n = A.size();
    vector<vector<int>> opens(n);
    for (int i = 0; i < n; i++) opens[max(0, i - T[i])].push_back(i);
    unordered_map<int, priority_queue<int, vector<int>, greater<int>>> ends;
    int ans = 0;
    for (int j = 0; j < n; j++) {
        for (int i : opens[j]) ends[A[i]].push(i + T[i]);
        auto it = ends.find(B[j]);
        if (it == ends.end()) continue;
        auto& pq = it->second;
        while (!pq.empty() && pq.top() < j) pq.pop();
        if (!pq.empty()) { pq.pop(); ans++; }
    }
    return ans;
}
''',
    "cpp BUG left edge dropped (removes B[i - D]); follow-up: windows ending at j closed": r'''
class Solution {
public:
    int countValidSignals(vector<int>& A, vector<int>& B, int D) {
        int n = A.size();
        unordered_map<int, deque<int>> win;
        long long nxt = 0;
        int ans = 0;
        for (int i = 0; i < n; i++) {
            while (nxt < n && nxt <= (long long)i + D) { win[B[nxt]].push_back((int)nxt); nxt++; }
            auto it = win.find(A[i]);
            if (it == win.end()) continue;
            auto& q = it->second;
            while (!q.empty() && q.front() <= (long long)i - D) q.pop_front();
            if (!q.empty()) { q.pop_front(); ans++; }
        }
        return ans;
    }
    int countValidSignalsTolerance(vector<int>& A, vector<int>& B, vector<int>& T) {
        int n = A.size();
        vector<vector<int>> opens(n);
        for (int i = 0; i < n; i++) opens[max(0LL, (long long)i - T[i])].push_back(i);
        unordered_map<int, priority_queue<long long, vector<long long>, greater<long long>>> ends;
        int ans = 0;
        for (int j = 0; j < n; j++) {
            for (int i : opens[j]) ends[A[i]].push((long long)i + T[i]);
            auto it = ends.find(B[j]);
            if (it == ends.end()) continue;
            auto& pq = it->second;
            while (!pq.empty() && pq.top() <= j) pq.pop();
            if (!pq.empty()) { pq.pop(); ans++; }
        }
        return ans;
    }
};
''',
}


def predicted(base_model=None, fu_model=None):
    out = set()
    for t in tests:
        if t["scope"] == "base" and base_model and base_model(t["A"], t["B"], t["dist"]) != t["expected"]:
            out.add(t["label"])
        if t["scope"] == "followup" and fu_model and fu_model(t["A"], t["B"], t["tol"]) != t["expected"]:
            out.add(t["label"])
    return out


L = [t["label"] for t in LB]
FL = [t["label"] for t in LF]
TL = {c["id"]: c["label"] for c in m.CASES}
SLOW = {L[0], L[3], L[4]} | set(FL)  # O(n * D): three timeouts (D = 100,000, 2^31 - 1, 50,000), then nothing runs
SLOW_DETAIL = {L[0]: "timed out", L[3]: "timed out", L[4]: "timed out", L[1]: "", L[2]: "",
               **{x: "not run" for x in FL}}
EXPECT = {
    "py fixed count window (used counter) + heap by window end (correct)": {"exact": set()},
    "py LeetCode class: two pointers + sort by window end (correct)": {"exact": set()},
    "py BUG the post's count window (double removal); follow-up: base greedy in A order": {
        "exact": predicted(lambda A, B, D: count_window(A, B, D), a_order),
        "fail": [TL["T1"], TL["T3"], L[0], L[1], TL["F2"]], "pass": [TL["T2"], TL["T4"], TL["F3"]]},
    "py BUG reuse (B readings never used up); follow-up: latest copy": {
        "exact": predicted(reuse, lambda A, B, T: a_order(A, B, T, latest=True)),
        "fail": ["example 2 from the statement", TL["T2"], TL["F3"]], "pass": [TL["T1"], TL["F2"]]},
    "py BUG O(n * D) scan (right answers, too slow)": {"exact": SLOW, "detail": SLOW_DETAIL},
    "py BUG |i - j| < D (both edges); follow-up: B[j] to the largest waiting index": {
        "exact": predicted(lambda A, B, D: window_greedy(A, B, D - 1, D - 1), lambda A, B, T: b_sweep(A, B, T, True)),
        "fail": [TL["T4"], "example 1 from the statement", TL["F3"]], "pass": [TL["F2"]]},
    "cpp queue per strength + heap by window end (correct)": {"exact": set()},
    "cpp LeetCode class: fixed count window + sorted sets by window end (correct)": {"exact": set()},
    "cpp BUG count window clamped at 0; follow-up: B[j] to the smallest waiting index": {
        "exact": predicted(lambda A, B, D: count_window(A, B, D, "clamp"), b_sweep),
        "fail": [TL["T1"], TL["T3"], L[0], L[1], TL["F2"]], "pass": [TL["F3"]]},
    "cpp BUG O(n * D) scan (right answers, too slow)": {"exact": SLOW, "detail": SLOW_DETAIL},
    "cpp BUG int overflow: i + D and i + T[i]": {
        "exact": predicted(lambda A, B, D: two_pointers(A, B, D, wrap=True), lambda A, B, T: edf(A, B, T, wrap=True)),
        "fail": [TL["T6"], L[3], TL["F4"], FL[2]], "pass": ["D = 2^31 - 1, one reading"]},
    "cpp BUG left edge dropped (removes B[i - D]); follow-up: windows ending at j closed": {
        "exact": predicted(lambda A, B, D: window_greedy(A, B, D - 1, D), lambda A, B, T: edf(A, B, T, shift=-1)),
        "fail": [TL["T4"], "one reading, valid", TL["F4"]], "pass": [L[4], "D = 0: only the same second"]},
}


def verify(name, raw):
    want = EXPECT[name]
    res = raw.get("results") or []
    if not res:
        return [f"no results ({raw.get('error')})"]
    fails = {r["label"] for r in res if not r["passed"]}
    det = {r["label"]: r.get("detail", "") for r in res}
    out = []
    extra, missing = fails - want["exact"], want["exact"] - fails
    if extra:
        out.append(f"unexpected failures {sorted(extra)[:4]} ({det[sorted(extra)[0]]})")
    if missing:
        out.append(f"should fail {sorted(missing)[:4]}")
    out += [f"should fail: {x}" for x in want.get("fail", []) if x not in fails]
    out += [f"should pass: {x} ({det.get(x)})" for x in want.get("pass", []) if x in fails]
    out += [f"{x}: detail {det.get(x)!r} lacks {w!r}" for x, w in want.get("detail", {}).items()
            if w not in det.get(x, "")]
    if want["exact"] and not want.get("detail"):
        wrong = [x for x in fails if not det[x].startswith("returned ")]
        if wrong:
            out.append(f"failures that are not wrong answers: {wrong[:3]} ({det[wrong[0]]})")
    return out


def show(name, s):
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:5]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:100]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms'):5} ms {r['label'][:58]}: "
              f"{r.get('detail', '')[:40]}")
    fol = s.get("followup_results", [])
    bad = [r for r in fol if not r["passed"] and "large" not in r["label"]]
    if bad:
        print(f"    FOLLOW-UP FAILS {len(bad)}, e.g. " + "; ".join(f"{r['label']}: {r.get('detail', '')[:50]}"
                                                            for r in bad[:3]))
    for r in fol:
        if "large" in r["label"]:
            print(f"    F-LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms'):5} ms {r['label'][:58]}: "
                  f"{r.get('detail', '')[:40]}")


def report(name, raw):
    show(name, evaluator.summarize(raw))
    bad = verify(name, raw)
    print("    =>", "as expected" if not bad else "PROBLEM: " + "; ".join(bad))
    if bad:
        PROBLEMS.append((name, bad))


for name, src in PY.items():
    report(name, evaluator.run_hidden_tests("signals", src))
for name, src in CPP.items():
    raw = cpp_runner.run("signals", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append((name, ["did not compile"]))
        continue
    report(name, raw)

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

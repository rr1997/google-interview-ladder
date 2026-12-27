"""Validate problems/pairs.py: references vs brute force, cases, and sample solutions through the real graders."""
import os
import random
import sys
import time
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import pairs as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []

# (a) references vs independent brute force (the statement's formula over every ordered pair)
EDGES = (m.INT_MIN, m.INT_MIN + 1, m.INT_MIN + 2, m.INT_MAX - 2, m.INT_MAX - 1, m.INT_MAX, -1, 0, 1)
rng = random.Random(2364)
for it in range(20000):
    n = rng.randint(0, 12)
    kind = it % 4
    if kind == 0:
        r = [rng.randint(-4, 6) for _ in range(n)]
    elif kind == 1:
        r = [t + rng.randint(-2, 2) for t in range(n)]
    elif kind == 2:
        r = [rng.choice(EDGES) for _ in range(n)]
    else:
        r = [rng.randint(-10 ** 9, 10 ** 9) if rng.random() < 0.3 else m.INT_MIN + t + rng.randint(0, 1)
             for t in range(n)]
    gap = rng.choice([0, 1, 2, rng.randint(0, n + 1), m.INT_MAX])
    assert m.reference(r) == m.brute(r), r
    assert m.reference_within(r, gap) == m.brute_within(r, gap), (r, gap)
    assert m.reference_within(r, 0) == len(r) and m.reference_within(r, max(n, 1)) == m.reference(r), r
print("reference == brute force on 20000 inputs, base and follow-up (incl. 32-bit edges, max_gap 0 and 2^31 - 1)")

# (b) case answers, and the wrong answers quoted in their "catches" texts
exp = {c["id"]: c["expected"] for c in m.CASES}
assert [exp[k] for k in ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "F2", "F3", "F4")] == \
    ["3", "0", "10", "8", "2", "10000000000", "200000000", "7", "3", "9"], exp
docs = {}
for c in m.CASES:
    if c["id"] in ("F1", "T6", "T7"):
        continue
    ns = {}
    exec(c["doc"], {}, ns)
    docs[c["id"]] = ns
    if "max_gap" in ns:
        assert int(c["expected"]) == m.reference_within(ns["readings"], ns["max_gap"]) == \
            m.brute_within(ns["readings"], ns["max_gap"]), c["id"]
    else:
        assert int(c["expected"]) == m.reference(ns["readings"]) == m.brute(ns["readings"]), c["id"]
T6, T7 = m.rising(100000), m.sawtooth(200000, 1000)
assert m.reference(T6) == int(exp["T6"]) and m.reference(T7) == int(exp["T7"])
assert min(x - t for t, x in enumerate(T7)) == -199000
assert [m.reference(x) for x in m.EXAMPLES] == [13, 9] and m.reference_within(*m.FOLLOWUP_EXAMPLE) == 9
assert m.reference_within(m.FOLLOWUP_EXAMPLE[0], 3) == 13
assert next(c for c in m.CASES if c["id"] == "F1")["doc"] == m.FOLLOWUP_DOC


def groups(r):
    return Counter(x - t for t, x in enumerate(r)).values()


def wrap32(x):
    return (x + 2 ** 31) % 2 ** 32 - 2 ** 31


def list_slots(r):  # Python list of max(readings) + 1 slots indexed by the key (negative indexes wrap)
    cnt = [0] * (max(r) + 1)
    for t, x in enumerate(r):
        cnt[x - t] += 1
    return sum(c * c for c in cnt)


def short_window(r, gap):  # removes second j - max_gap instead of j - max_gap - 1
    return -len(r) if gap == 0 else m.reference_within(r, gap - 1)


t1, t3, t4, t5 = (docs[k]["readings"] for k in ("T1", "T3", "T4", "T5"))
assert sum(a == b for a in t1 for b in t1) == 9 and m.reference(t1) - len(t1) == 0
g3 = list(groups(t3))
assert [sum(c * (c - 1) // 2 for c in g3), sum(c * (c - 1) for c in g3), sum(c * (c + 1) // 2 for c in g3)] == [3, 6, 7]
assert list_slots(t4) == 16 and sorted(x - t for t, x in enumerate(t4)) == [-2, -2, 0, 0]
assert sum(c * c for c in Counter(wrap32(x - t) for t, x in enumerate(t5)).values()) == 4
f2, f3 = docs["F2"], docs["F3"]
assert short_window(f2["readings"], 2) == 5 and m.reference_within(f2["readings"], 3) == 9 == m.reference(f2["readings"])
assert m.reference(f3["readings"]) == 9 and short_window(f3["readings"], 0) == -3
assert (1 << 31) - 1 == docs["F4"]["max_gap"]
print("case answers:", {k: v for k, v in exp.items() if k != "F1"}, "- quoted wrong answers verified")

# hidden tests: order, limits, unique labels, and the large answers recomputed by a different algorithm
t0 = time.time()
tests = m.hidden_tests()
build = time.time() - t0
labels = [t["label"] for t in tests]
assert len(set(labels)) == len(labels)
kinds = [("large " if "large" in t["label"] else "small ") + t["scope"] for t in tests]
order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
assert order == ["small base", "small followup", "large base", "large followup"], order
assert all(t["timeout"] == 10 and t["cpp_timeout"] == 2 for t in tests)
for t in tests:  # evaluator.summarize groups base results by the "random" and "large" prefixes
    lab = t["label"]
    if t["scope"] == "base":
        assert ("large" in lab) == lab.startswith("large"), lab
        assert lab.startswith("large") or ("random" in lab) == lab.startswith("random"), lab
    else:
        assert lab.startswith("follow-up") and ("large" in lab) == lab.startswith("follow-up large"), lab
assert sum(x.startswith("random") for x in labels) == 150 and sum(x.startswith("follow-up: random") for x in labels) == 40
assert all(m.check(t["expected"], t)[0] for t in tests)
assert all(len(t["readings"]) <= 200000 and all(m.INT_MIN <= x <= m.INT_MAX for x in t["readings"]) for t in tests)


def by_sorting(r):
    keys = sorted(x - t for t, x in enumerate(r))
    total = i = 0
    while i < len(keys):
        j = i
        while j < len(keys) and keys[j] == keys[i]:
            j += 1
        total += (j - i) ** 2
        i = j
    return total


def by_positions(r, gap):
    pos = defaultdict(list)
    for t, x in enumerate(r):
        pos[x - t].append(t)
    return sum(bisect_right(p, t + gap) - bisect_left(p, t - gap) for p in pos.values() for t in p)


LB = [t for t in tests if t["scope"] == "base" and t["label"].startswith("large")]
LF = [t for t in tests if t["scope"] == "followup" and t["label"].startswith("follow-up large")]
for t in LB + LF:
    alt = by_positions(t["readings"], t["max_gap"]) if t["scope"] == "followup" else by_sorting(t["readings"])
    assert alt == t["expected"], t["label"]
assert LB[0]["readings"] == T6 and LB[1]["readings"] == T7
assert LB[0]["expected"] == 10 ** 10 and LB[4]["expected"] == 4 * 10 ** 10 and LF[0]["expected"] > 2 ** 31
nb, nf = sum(t["scope"] == "base" for t in tests), sum(t["scope"] == "followup" for t in tests)
print(f"{nb} base + {nf} follow-up tests ({sum(x.startswith('random') for x in labels)} random base, "
      f"{sum(x.startswith('follow-up: random') for x in labels)} random follow-up, {len(LB)} + {len(LF)} large) "
      f"built in {build:.2f}s; large answers match a sort / binary-search recount")
print("large expected:", [(t["label"][:44], t["expected"]) for t in LB + LF])


# entry-point detection (Python _pick and the C++ chooser)
def ns_of(code):
    ns = {"__name__": "candidate"}
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [
    ("def key(t, r):\n    return r - t\ndef count_matching_pairs(readings):\n    return 1\n"
     "def count_matching_pairs_within(readings, max_gap):\n    return 2\n",
     "count_matching_pairs", "count_matching_pairs_within"),
    ("class Solution:\n    def countPairs(self, nums):\n        return 1\n"
     "    def countPairs2(self, nums, d):\n        return 2\n", "Solution.countPairs", "Solution.countPairs2"),
    ("def solve(readings):\n    return 1\ndef pairs_with_gap(readings, gap):\n    return 2\n", "solve", "pairs_with_gap"),
    ("def helper(x):\n    return x\ndef count_matching_pairs(readings):\n    return 1\n", "count_matching_pairs", None),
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
long long helper(vector<int>& v, int x) { return x; }
class Solution {
public:
    long long countMatchingPairsWithin(vector<int>& readings, int maxGap) { return 2; }
    vector<long long> keys(vector<int>& readings) { return {}; }
    long long countMatchingPairs(vector<int>& readings) { return 1; }
};''')
cb = cpp_runner._choose(cfuncs, m.CPP["base"], [])
cf = cpp_runner._choose(cfuncs, m.CPP["followup"], [cb])
assert (cb["name"], cf["name"]) == ("countMatchingPairs", "countMatchingPairsWithin"), (cb, cf)
print("entry points: Python picks", len(PICKS), "layouts right (helpers, LeetCode class, foo2, no follow-up); C++ "
      "chooser skips helpers")

# (c) and (d) sample solutions through the real graders
PY = {
    "py hash map + sliding window (correct)": '''
from collections import Counter

def count_matching_pairs(readings):
    cnt = Counter(r - t for t, r in enumerate(readings))
    return sum(c * c for c in cnt.values())

def count_matching_pairs_within(readings, max_gap):
    cnt = {}
    close = 0
    for j, r in enumerate(readings):
        if j - max_gap - 1 >= 0:
            i = j - max_gap - 1
            cnt[readings[i] - i] -= 1
        close += cnt.get(r - j, 0)
        cnt[r - j] = cnt.get(r - j, 0) + 1
    return 2 * close + len(readings)
''',
    "py LeetCode class: sorted keys, per-key bisect (correct)": '''
from bisect import bisect_left, bisect_right
from collections import defaultdict

class Solution:
    def countMatchingPairs(self, readings):
        keys = sorted(r - t for t, r in enumerate(readings))
        ans, i = 0, 0
        while i < len(keys):
            j = i
            while j < len(keys) and keys[j] == keys[i]:
                j += 1
            ans += (j - i) ** 2
            i = j
        return ans

    def countMatchingPairsWithin(self, readings, maxGap):
        pos = defaultdict(list)
        for t, r in enumerate(readings):
            pos[r - t].append(t)
        ans = 0
        for p in pos.values():
            for t in p:
                ans += bisect_right(p, t + maxGap) - bisect_left(p, t - maxGap)
        return ans
''',
    "py BUG c*(c-1)//2; follow-up window one second short": '''
from collections import Counter

def count_matching_pairs(readings):
    cnt = Counter(r - t for t, r in enumerate(readings))
    return sum(c * (c - 1) // 2 for c in cnt.values())

def count_matching_pairs_within(readings, max_gap):
    cnt = {}
    close = 0
    for j, r in enumerate(readings):
        if j - max_gap >= 0:
            i = j - max_gap
            cnt[readings[i] - i] = cnt.get(readings[i] - i, 0) - 1
        close += cnt.get(r - j, 0)
        cnt[r - j] = cnt.get(r - j, 0) + 1
    return 2 * close + len(readings)
''',
    "py BUG O(n^2) brute force, no follow-up": '''
def count_matching_pairs(readings):
    n = len(readings)
    count = 0
    for i in range(n):
        for j in range(n):
            if readings[i] - readings[j] == i - j:
                count += 1
    return count
''',
    "py BUG array indexed by key + n; follow-up scans max_gap seconds back": '''
def count_matching_pairs(readings):
    n = len(readings)
    cnt = [0] * (2 * n + 1)          # assumes -n <= readings[t] - t <= n
    for t, r in enumerate(readings):
        cnt[r - t + n] += 1
    return sum(c * c for c in cnt)

def count_matching_pairs_within(readings, max_gap):
    n = len(readings)
    total = n
    for j in range(n):
        for i in range(max(0, j - max_gap), j):
            if readings[i] - i == readings[j] - j:
                total += 2
    return total
''',
}

CPP = {
    "cpp hash map + sliding window (correct)": r'''
long long count_matching_pairs(vector<int>& readings) {
    unordered_map<long long, long long> cnt;
    for (int t = 0; t < (int)readings.size(); t++) cnt[(long long)readings[t] - t]++;
    long long ans = 0;
    for (auto& [k, c] : cnt) ans += c * c;
    return ans;
}
long long count_matching_pairs_within(vector<int>& readings, int max_gap) {
    int n = readings.size();
    unordered_map<long long, long long> cnt;
    long long close = 0;
    for (int j = 0; j < n; j++) {
        long long out = (long long)j - max_gap - 1;
        if (out >= 0) cnt[(long long)readings[out] - out]--;
        long long k = (long long)readings[j] - j;
        auto it = cnt.find(k);
        if (it != cnt.end()) close += it->second;
        cnt[k]++;
    }
    return 2 * close + n;
}
''',
    "cpp LeetCode class: sorted keys; follow-up overload, centred window (correct)": r'''
class Solution {
public:
    long long countMatchingPairs(vector<int>& readings) {
        int n = readings.size();
        vector<long long> keys(n);
        for (int t = 0; t < n; t++) keys[t] = (long long)readings[t] - t;
        sort(keys.begin(), keys.end());
        long long ans = 0;
        for (int i = 0; i < n;) {
            int j = i;
            while (j < n && keys[j] == keys[i]) j++;
            long long c = j - i;
            ans += c * c;
            i = j;
        }
        return ans;
    }
    long long countMatchingPairs(vector<int>& readings, int maxGap) {
        int n = readings.size();
        unordered_map<long long, long long> cnt;
        long long ans = 0;
        int r = 0;
        for (int j = 0; j < n; j++) {
            while (r < n && (long long)r <= (long long)j + maxGap) { cnt[(long long)readings[r] - r]++; r++; }
            long long l = (long long)j - maxGap - 1;
            if (l >= 0) cnt[(long long)readings[l] - l]--;
            ans += cnt[(long long)readings[j] - j];
        }
        return ans;
    }
};
''',
    "cpp BUG int count (keys are long long)": r'''
class Solution {
public:
    int countMatchingPairs(vector<int>& readings) {
        unordered_map<long long, int> cnt;
        for (int t = 0; t < (int)readings.size(); t++) cnt[(long long)readings[t] - t]++;
        int ans = 0;
        for (auto& [k, c] : cnt) ans += c * c;
        return ans;
    }
    int countMatchingPairsWithin(vector<int>& readings, int maxGap) {
        int n = readings.size();
        unordered_map<long long, int> cnt;
        int close = 0;
        for (int j = 0; j < n; j++) {
            long long out = (long long)j - maxGap - 1;
            if (out >= 0) cnt[(long long)readings[out] - out]--;
            long long k = (long long)readings[j] - j;
            close += cnt[k];
            cnt[k]++;
        }
        return 2 * close + n;
    }
};
''',
    "cpp BUG int keys (readings[t] - t in int)": r'''
long long count_matching_pairs(vector<int>& readings) {
    unordered_map<int, long long> cnt;
    for (int t = 0; t < (int)readings.size(); t++) cnt[readings[t] - t]++;
    long long ans = 0;
    for (auto& [k, c] : cnt) ans += c * c;
    return ans;
}
long long count_matching_pairs_within(vector<int>& readings, int max_gap) {
    int n = readings.size();
    unordered_map<int, long long> cnt;
    long long close = 0;
    for (int j = 0; j < n; j++) {
        if (j - max_gap - 1 >= 0) { int i = j - max_gap - 1; cnt[readings[i] - i]--; }
        close += cnt[readings[j] - j];
        cnt[readings[j] - j]++;
    }
    return 2 * close + n;
}
''',
    "cpp BUG O(n^2) loops over all ordered pairs": r'''
class Solution {
public:
    long long countMatchingPairs(vector<int>& readings) {
        int n = readings.size();
        long long count = 0;
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++)
                if ((long long)readings[i] - readings[j] == i - j) count++;
        return count;
    }
    long long countMatchingPairsWithin(vector<int>& readings, int maxGap) {
        int n = readings.size();
        long long count = n;
        for (int j = 0; j < n; j++) {
            long long lo = max(0LL, (long long)j - maxGap);
            for (long long i = lo; i < j; i++)
                if ((long long)readings[i] - i == (long long)readings[j] - j) count += 2;
        }
        return count;
    }
};
''',
    "cpp BUG O(n^2) over i < j only (half the work), no follow-up": r'''
long long countPairs(vector<int>& nums) {
    int n = nums.size();
    long long same = 0;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++)
            if ((long long)nums[j] - j == (long long)nums[i] - i) same++;
    return 2 * same + n;
}
''',
    "cpp hash map; follow-up checks the max_gap seconds before each j (informational)": r'''
long long count_matching_pairs(vector<int>& readings) {
    unordered_map<long long, long long> cnt;
    for (int t = 0; t < (int)readings.size(); t++) cnt[(long long)readings[t] - t]++;
    long long ans = 0;
    for (auto& [k, c] : cnt) ans += c * c;
    return ans;
}
long long count_matching_pairs_within(vector<int>& readings, int max_gap) {
    int n = readings.size();
    vector<long long> key(n);
    for (int t = 0; t < n; t++) key[t] = (long long)readings[t] - t;
    long long close = 0;
    for (int j = 0; j < n; j++) {
        long long lo = max(0LL, (long long)j - max_gap);
        for (long long i = lo; i < j; i++) close += key[i] == key[j];
    }
    return 2 * close + n;
}
''',
    "cpp BUG array indexed by key + n; follow-up j + maxGap overflows": r'''
long long countMatchingPairs(vector<int>& a) {
    int n = a.size();
    vector<long long> cnt(2 * n + 1, 0);      // assumes -n <= a[t] - t <= n
    for (int t = 0; t < n; t++) cnt[a[t] - t + n]++;
    long long ans = 0;
    for (long long c : cnt) ans += c * c;
    return ans;
}
long long countMatchingPairsWithin(vector<int>& a, int maxGap) {
    int n = a.size();
    unordered_map<long long, long long> cnt;     // window [j - maxGap, j + maxGap]
    for (int r = 0; r < n && r <= maxGap; r++) cnt[(long long)a[r] - r]++;
    long long ans = 0;
    for (int j = 0; j < n; j++) {
        ans += cnt[(long long)a[j] - j];
        if (j - maxGap >= 0) cnt[(long long)a[j - maxGap] - (j - maxGap)]--;
        if (j + maxGap + 1 < n) cnt[(long long)a[j + maxGap + 1] - (j + maxGap + 1)]++;
    }
    return ans;
}
''',
}

L = [t["label"] for t in LB]
FL = [t["label"] for t in LF]
TL = {c["id"]: c["label"] for c in m.CASES}
EX1, EX2, WRAP3 = "example 1 from the statement", "example 2 from the statement", "a 32-bit wrap three seconds apart"
NONEMPTY = {t["label"] for t in tests if t["scope"] == "base" and t["readings"]}
FU = {t["label"] for t in tests if t["scope"] == "followup"}
SHORT = {t["label"] for t in tests if t["scope"] == "followup"
         and short_window(t["readings"], t["max_gap"]) != t["expected"]}
NO_FU = {"only_fu": FU}
EXPECT = {
    "py hash map + sliding window (correct)": {"all_pass": True},
    "py LeetCode class: sorted keys, per-key bisect (correct)": {"all_pass": True},
    "py BUG c*(c-1)//2; follow-up window one second short": {
        "only_base": NONEMPTY, "only_fu": SHORT, "fail": [EX1, EX2, TL["T1"], TL["T3"], "follow-up: example",
                                                         TL["F2"], TL["F3"]], "pass": [TL["T2"], TL["F4"]]},
    "py BUG O(n^2) brute force, no follow-up": {
        "only_base": set(L), **NO_FU, "detail": {L[0]: "timed out", L[1]: "timed out", L[2]: "timed out",
                                                  L[3]: "not run", L[4]: "not run"}},
    "py BUG array indexed by key + n; follow-up scans max_gap seconds back": {
        "fail": [TL["T1"], TL["T3"], TL["T5"], L[2], L[3], L[4]], "pass": [EX1, EX2, TL["T2"], TL["T4"], L[0], L[1]],
        "only_fu": set(FL), "detail": {L[2]: "IndexError", L[4]: "IndexError", TL["T5"]: "IndexError",
                                        FL[0]: "timed out", FL[1]: "timed out", FL[2]: "timed out"}},
    "cpp hash map + sliding window (correct)": {"all_pass": True},
    "cpp LeetCode class: sorted keys; follow-up overload, centred window (correct)": {"all_pass": True},
    "cpp BUG int count (keys are long long)": {"only_base": {L[0], L[4]}, "only_fu": {FL[0], FL[2]}},
    "cpp BUG int keys (readings[t] - t in int)": {"only_base": {TL["T5"], WRAP3, L[3]},
                                                  "only_fu": {"follow-up: the 32-bit edges"}},
    "cpp BUG O(n^2) loops over all ordered pairs": {"within_base": set(L), "fail": [L[1], L[2]], "timeouts": 3,
                                                    "only_fu": set(FL)},
    "cpp BUG O(n^2) over i < j only (half the work), no follow-up": {"within_base": set(L), "fail": L[1:],
                                                                      "timeouts": 3, **NO_FU},
    "cpp hash map; follow-up checks the max_gap seconds before each j (informational)": {
        "soft": True, "only_base": set(), "within_fu": set(FL)},
    "cpp BUG array indexed by key + n; follow-up j + maxGap overflows": {
        "fail": [TL["T5"], L[2], L[3], L[4]], "pass": [EX1, EX2, TL["T2"], TL["T4"], L[0], L[1]],
        "only_fu": {TL["F4"], FL[2]}, "detail": {L[2]: "crashed", L[4]: "crashed", TL["F4"]: "crashed",
                                                 FL[2]: "crashed"}},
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
    if exp_.get("all_pass") and fails:
        out.append(f"{len(fails)} failures, e.g. {sorted(fails)[:3]}")
    for key, got in (("only_base", fb), ("only_fu", ff)):
        if key in exp_:
            extra, missing = got - exp_[key], exp_[key] - got
            if extra:
                out.append(f"{key}: unexpected failures {sorted(extra)[:4]}")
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
    if "timeouts" in exp_:
        n_to = sum("timed out" in d for d in det.values())
        if n_to != exp_["timeouts"]:
            out.append(f"{n_to} timeouts, expected {exp_['timeouts']}")
    return out


def show(name, s):
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:6]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:100]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:60]}: {r.get('detail', '')[:50]}")
    for r in [r for r in s.get("followup_results", []) if not r["passed"] and "large" not in r["label"]][:4]:
        print(f"    FOLLOW-UP FAIL {r['label']}: {r.get('detail', '')[:90]}")
    for r in s.get("followup_results", []):
        if "large" in r["label"]:
            print(f"    F-LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:60]}: "
                  f"{r.get('detail', '')[:50]}")


def report(name, raw):
    show(name, evaluator.summarize(raw))
    bad = verify(name, raw)
    if EXPECT[name].get("soft"):
        caught = [r["label"][:40] for r in raw.get("results", []) if "large" in r["label"] and not r["passed"]]
        print("    => informational:", "; ".join(bad) or f"large tests failed: {caught or 'none'}")
        return
    print("    =>", "as expected" if not bad else "PROBLEM: " + "; ".join(bad))
    if bad:
        PROBLEMS.append((name, bad))


for name, src in PY.items():
    report(name, evaluator.run_hidden_tests("pairs", src))
for name, src in CPP.items():
    raw = cpp_runner.run("pairs", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append((name, ["did not compile"]))
        continue
    report(name, raw)

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} solution(s) off: {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

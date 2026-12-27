"""Matching readings. Day 1 (Foundations), item 7 of the 30-day interview sheet: a Google phone screen from December
2025 (leetcode.com/discuss/post/7406634, Google Europe L3 loop considered for L4): "You are given an array arr. Count
the number of ordered pairs (i, j) such that a[i] - a[j] = i - j where 0 <= i, j < n. (i, j) and (j, i) are counted as
different. (i, i) is also a valid pair. Input: [2, 4, 6, 5, 9, 9, 11] Output: 13. Input: [1, 2, 3] Output: 9." The
sheet pairs it with LeetCode 2364 "Count Number of Bad Pairs". The post lists no follow-ups; the sensor story, the
max_gap follow-up, the traps and the rest are this room's version."""
import random
from collections import Counter

from .common import EntryNotFound, _accepts, _candidates, _norm, is_int, short

ID = "pairs"
TITLE = "Matching readings"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = ("30-day interview sheet, Day 1 item 7: Google phone screen, Dec 2025 (leetcode.com/discuss/post/7406634); "
          "practice: LeetCode 2364")

STATEMENT = """Problem: Matching readings

A sensor records one reading per second: readings[t] is the reading at second t.
Two seconds i and j match when, from the earlier to the later one, the reading went up
by exactly the number of seconds that passed: readings[i] - readings[j] = i - j.
Count the ordered pairs (i, j) of seconds that match. (i, j) and (j, i) are counted
as different pairs, and (i, i) is also a valid pair.

Example 1: readings = [2, 4, 6, 5, 9, 9, 11]
Output: 13   (e.g. seconds 0 and 3 match: the reading went from 2 to 5 in 3 seconds)

Example 2: readings = [1, 2, 3]
Output: 9    (every second matches all 3 seconds, itself included)

Implement: count_matching_pairs(readings) -> int"""

EXAMPLES = [[2, 4, 6, 5, 9, 9, 11], [1, 2, 3]]

FOLLOWUP_DOC = """FOLLOW-UP: readings far apart in time are unrelated. Given max_gap, count only the
matching ordered pairs (i, j) that are at most max_gap seconds apart: |i - j| <= max_gap.
(i, j) and (j, i) are still different pairs, and (i, i) still counts.

Example: readings = [2, 4, 6, 5, 9, 9, 11], max_gap = 2
Output: 9   (the 7 pairs (i, i), plus (4, 6) and (6, 4); seconds 0 and 3 match but are 3 apart)

Write it as a new function: count_matching_pairs_within(readings, max_gap) -> int"""

FOLLOWUP_EXAMPLE = ([2, 4, 6, 5, 9, 9, 11], 2)
INT_MIN, INT_MAX = -2 ** 31, 2 ** 31 - 1
FOLLOW_KEYS = ("within", "window", "gap", "close", "limit", "follow")
MAIN_KEYS = ("pair", "match", "count")
BASE_NAMES = {"countmatchingpairs", "countpairs", "matchingpairs", "countgoodpairs", "countmatches", "solve"}
FOLLOWUP_NAMES = {"countmatchingpairswithin", "countpairswithin", "matchingpairswithin", "countmatchingpairswindow",
                  "countclosepairs", "countmatchingpairsgap"}


def reference(readings):
    return sum(c * c for c in Counter(r - t for t, r in enumerate(readings)).values())


def reference_within(readings, max_gap):
    window, close = Counter(), 0
    for j, r in enumerate(readings):
        out = j - max_gap - 1
        if out >= 0:
            window[readings[out] - out] -= 1
        close += window[r - j]  # earlier seconds at most max_gap back with the same key
        window[r - j] += 1
    return 2 * close + len(readings)


def brute(readings):
    """Independent check: every ordered pair, with the formula from the statement."""
    n = len(readings)
    return sum(readings[i] - readings[j] == i - j for i in range(n) for j in range(n))


def brute_within(readings, max_gap):
    n = len(readings)
    return sum(readings[i] - readings[j] == i - j and abs(i - j) <= max_gap for i in range(n) for j in range(n))


def rising(n, start=0):
    """readings[t] = start + t: every second matches every other one."""
    return list(range(start, start + n))


def sawtooth(n, period):
    """readings[t] = t mod period: the seconds of each period form one group."""
    return [t % period for t in range(n)]


def _fmt(xs):
    return "[" + ", ".join(map(str, xs)) + "]"


def _case(cid, label, readings, catches, max_gap=None):
    if max_gap is None:
        return {"id": cid, "label": label, "expected": str(reference(readings)), "catches": catches,
                "doc": f"readings = {_fmt(readings)}"}
    return {"id": cid, "label": label, "expected": str(reference_within(readings, max_gap)), "catches": catches,
            "doc": f"readings = {_fmt(readings)}\nmax_gap = {max_gap}"}


CASES = [
    _case("T1", "a flat line", [5, 5, 5],
          "matching equal readings instead of applying the rule (gives 9), or leaving out the pairs (i, i) (gives 0); "
          "correct: 3 (each second only matches itself)"),
    _case("T2", "no readings", [],
          "reading readings[0], or taking max() or min() of the empty list to size an array, crashes; correct: 0"),
    _case("T3", "ordered pairs and (i, i)", [3, 4, 9, 6],
          "the wrong count for a group of c matching seconds (here seconds 0, 1 and 3, c = 3): c * (c - 1) / 2 "
          "(unordered, no (i, i)) gives 3, c * (c - 1) (no (i, i)) gives 6, c * (c - 1) / 2 + c (unordered) gives 7; "
          "correct: 10 (3 x 3 = 9, plus 1 for second 2)"),
    _case("T4", "readings that fall behind the clock", [0, 1, 0, 1],
          "an array indexed by readings[t] - t: the keys are 0, 0, -2, -2, negative although no reading is, so sizing "
          "or offsetting the array by the readings is not enough; in Python the negative index silently lands in "
          "another slot (16 with a list of max(readings) + 1 slots), in C++ it writes outside the array. Correct: 8"),
    _case("T5", "the 32-bit edges", [INT_MAX, INT_MIN],
          "C++ overflow: with int keys, INT_MIN - 1 wraps to INT_MAX, the key of second 0, so the two seconds look "
          "like a match (gives 4); a brute force that computes readings[i] - readings[j] in int wraps the same way. "
          "Use long long. Correct: 2"),
    {"id": "T6", "label": "100,000 readings rising one per second", "expected": "10000000000",
     "catches": "C++ overflow: every second matches every other, so the answer is 100,000^2 = 10^10, more than "
                "2^31 - 1; an int answer, or an int c squared before it is added to a long long, wraps. An O(n^2) "
                "brute force also needs 10^10 checks. Correct: 10000000000",
     "doc": "readings = 0, 1, 2, ..., 99999 (100,000 readings: the reading at second t is t)"},
    {"id": "T7", "label": "200,000 readings, a sawtooth", "expected": "200000000",
     "catches": "an O(n^2) brute force: 4 x 10^10 ordered pairs, far too slow (a hash map is O(n)); also an array "
                "indexed by readings[t] - t, which goes down to -199,000. Correct: 200000000",
     "doc": "readings = 0, 1, 2, ..., 999, 0, 1, 2, ..., 999, ... (200,000 readings: the reading at second t is "
            "t mod 1000)"},
    {"id": "F1", "label": "the follow-up statement", "expected": "9 for the example",
     "catches": "use this to give the follow-up: it pastes the max_gap version into the doc", "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: the edge of the window", [1, 5, 3, 12, 8],
          "a window one second too short (|i - j| < max_gap, or removing second j - max_gap instead of "
          "j - max_gap - 1) misses seconds 0 and 2, exactly 2 apart (gives 5); a window one second too long, or "
          "ignoring max_gap, also counts seconds 1 and 4, which are 3 apart (gives 9); correct: 7", max_gap=2),
    _case("F3", "follow-up: max_gap = 0", [4, 5, 6],
          "only the pairs (i, i) are left: ignoring max_gap gives 9, leaving out (i, i) gives 0, and removing second "
          "j - max_gap (that is, j itself) before adding it drives the counts negative (gives -3); correct: 3",
          max_gap=0),
    _case("F4", "follow-up: no real limit", [1, 2, 3],
          "max_gap far beyond the end of the list means no limit. C++: j + max_gap overflows int and wraps negative, "
          "so a check like j + max_gap + 1 < n passes and reads outside the array; also a buffer of max_gap + 1 "
          "entries, or a loop over every distance up to max_gap. Correct: 9 (the base answer)", max_gap=INT_MAX),
]

SPEC = """Clarifications (reveal only when asked):
- readings has 0 to 2 x 10^5 entries (one per second, a bit over two days). For an empty list, return 0.
- Each reading is a 32-bit signed integer: any value from -2^31 to 2^31 - 1, negatives included (the sensor reports
  a signed offset from its calibration point). Readings can repeat; the list is in time order (index = second).
- Pairs are ordered: (i, j) and (j, i) both count when i != j, and every (i, i) counts, so the answer is at least n.
- The answer can reach n^2 = 4 x 10^10, more than 2^31 - 1: return a 64-bit integer (long long in C++).
- Extra memory is fine, and so is modifying the input.
Key insight: readings[i] - readings[j] = i - j is the same as readings[i] - i = readings[j] - j. Give each second t
the key readings[t] - t: two seconds match exactly when their keys are equal. A group of c seconds with the same key
forms c * c ordered pairs (c choices for i times c for j, (i, i) included): the answer is the sum of c^2 over groups.
Reference approaches:
- Brute force over all n^2 ordered pairs: O(n^2) time, O(1) space. Fine as a first answer; then ask "can you do
  better?" (4 x 10^10 pair checks for 2 x 10^5 readings).
- Hash map from key to count, then add count^2 per key: O(n) expected time, O(n) space. One-pass form: when second
  j's key was seen c times before, add 2c + 1 ((i, j) and (j, i) for each earlier i, plus (j, j)).
- Sort the keys and add c^2 for each run of equal keys: O(n log n) time, O(n) space. Acceptable; then ask for the
  linear version, and whether a hash map is O(1) in the worst case (no: expected).
Traps to grill (paste the cases with --case):
- T1 a flat line: matching equal readings instead of applying the rule, or leaving out (i, i).
- T3 ordered pairs: c * c, not c * (c - 1) / 2 (unordered, no (i, i)), c * (c - 1) (no (i, i)) or
  c * (c - 1) / 2 + c (unordered). T2 the empty list.
- T4 negative keys: readings[t] - t is negative even when no reading is, so an array indexed by the key breaks
  (offsetting by the smallest reading is not enough; with 32-bit readings an array over all keys is impossible anyway).
- T5 (C++): readings[t] - t overflows int near INT_MIN (INT_MIN - 1 wraps to INT_MAX: a false match). Compute the
  key as (long long)readings[t] - t; the same wrap breaks a brute force that computes readings[i] - readings[j] in int.
- T6 (C++): 100,000 seconds in one group give 10^10 pairs: an int answer, or int c with c * c, overflows.
- T7 complexity: the O(n^2) brute force is 4 x 10^10 pair checks for 200,000 readings. The hidden tests time out
  ordinary brute forces, but a tightly vectorized C++ loop can still pass them: judge the complexity from the code.
- Ask for time and space, why c^2, and what sorting changes (O(n log n) worst case, no hashing).
Hint ladder: 1. "In [1, 2, 3] every pair matches. What do the three seconds have in common?" 2. "Move everything
about i to one side of the equation and everything about j to the other." 3. "Each second has one number,
readings[t] - t, and two seconds match exactly when those numbers are equal. How many ordered pairs does a group of c
such seconds give?"
Plan: base clarified, explained, coded and dry-run by about minute 15 (it was a phone-screen question: the hash map
solution should come quickly). Grill it (T1 or T3 on the counting, T4, T5 and T6 if C++, T7 on complexity). Then give
the follow-up with --case F1, let him code it, and grill it with F2 to F4. Use the remaining time for the discussion
follow-ups.
Follow-up F1 (coded; this room's addition): count only the matching ordered pairs with |i - j| <= max_gap; (i, i)
still counts. Clarify when asked: max_gap is 0 to 2^31 - 1 and can be far larger than n (then there is no limit).
Solution: a sliding window of key counts. For j = 0, 1, ...: remove second j - max_gap - 1 from the window if it
exists, add the window's count of key[j] to close (the pairs i < j at most max_gap apart), then add key[j] to the
window. Answer = 2 * close + n. O(n) expected time, O(min(n, max_gap)) space. Also good: per key, the sorted list of
its seconds with two pointers or binary search, O(n) or O(n log n). Checking the max_gap seconds before every j is
O(n * min(n, max_gap)): a fine first step, too slow for 2 x 10^5 readings with max_gap = 10^5 (Python times out, but
a vectorized C++ scan passes the hidden tests in about 1.5 s: judge it from the code). Traps: F2 the boundary
is inclusive (exactly max_gap apart counts, max_gap + 1 does not); F3 max_gap = 0 (only (i, i); removing second
j - max_gap, which is j itself, before adding it drives the counts negative); F4 max_gap far beyond n (C++:
j + max_gap overflows int; a buffer of max_gap + 1 entries; a loop over every distance up to max_gap); forgetting to
double close or to add n; the answer still needs 64 bits. Hints: 1. "Which earlier seconds can still pair with second
j?" 2. "Can you keep the key counts of exactly those seconds, and update them in O(1) as j moves?"
Discussion follow-ups:
(a) Unordered pairs i < j: the sum of c * (c - 1) / 2 over the groups, that is (answer - n) / 2.
(b) LeetCode 2364 "Count Number of Bad Pairs" (the sheet's practice problem): the pairs i < j with
    j - i != nums[j] - nums[i] are n(n - 1) / 2 minus the good pairs; in one pass, add j minus the number of earlier
    indices with the same key.
(c) readings[i] - readings[j] = k * (i - j) for a given k: key readings[t] - k * t, which needs 64 bits (|k * t|
    reaches about 4 x 10^14); k = 0 means equal readings; k can be negative. For a rational rate p / q the key is
    q * readings[t] - p * t.
(d) A stream: show the count after every new reading. Keep the map; a reading whose key was seen c times adds
    2c + 1, O(1) expected per reading. Memory grows with the distinct keys, or stays O(max_gap) in the window version.
(e) Billions of readings sharded across machines by time range: each machine must use GLOBAL seconds (its shard's
    start plus the local index; local indices are the classic bug), count its keys, then shuffle the partial counts
    by key (hash partitioning, MapReduce) so that one reducer owns each key, adds up its counts and outputs c^2; the
    answer is the sum. A huge group is a single counter, so skew is harmless. In the window version each machine also
    needs the last max_gap readings of the previous shard.
(f) The distinct keys do not fit in memory: sort the keys externally and count the runs, or hash-partition the keys
    into files on disk and process one file at a time.
Calibration (L4): Strong Hire = asks about ordered pairs, (i, i), the value range and n without prompting; finds the
readings[t] - t key by himself within a few minutes, codes the O(n) hash map with 64-bit keys and count, explains
c^2 and the complexity; codes F1 in O(n) with the inclusive boundary, max_gap = 0 and a huge max_gap right; strong
answers on sharding (global indices, shuffle by key) or the k version. Hire = the key after at most one hint, a
correct solution and analysis, fixes T3/T5/T6-type bugs when shown, F1 working with little help (per-key lists with
binary search are fine). Leaning Hire = starts at O(n^2) and needs two hints for the key, ordering or overflow bugs
fixed only when shown, F1 partly done or O(n * max_gap). Leaning No Hire = needs the key handed over, ordering or
overflow bugs he does not fix, unclear complexity, no F1 progress. No Hire or below = nothing beyond the O(n^2) brute
force, or no working solution."""


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 2 if followup else 1)]
    names = [_norm(label) for label, _ in cands]
    is_f = [any(k in n for k in FOLLOW_KEYS) for n in names]
    if followup:
        exact = [c for c, n in zip(cands, names) if n in FOLLOWUP_NAMES]
        keyed = [c for c, f in zip(cands, is_f) if f]
        hit = exact[-1] if exact else keyed[-1] if keyed else None
        if hit is None:  # e.g. count_pairs2(readings, d): another pair-counting function besides the base one
            base_label = _pick(ns, False)[1]
            others = [c for c, n in zip(cands, names) if any(k in n for k in MAIN_KEYS) and c[0] != base_label]
            hit = others[-1] if others else None
    else:
        exact = [c for c, n in zip(cands, names) if n in BASE_NAMES]
        keyed = [c for c, n, f in zip(cands, names, is_f) if not f and any(k in n for k in MAIN_KEYS)]
        rest = [c for c, f in zip(cands, is_f) if not f]
        hit = exact[0] if exact else keyed[0] if keyed else rest[-1] if rest else None
    if hit is None:
        raise EntryNotFound("no " + ("follow-up function (count_matching_pairs_within) taking (readings, max_gap)"
                                     if followup else "function taking (readings)") + " found")
    return hit[1], hit[0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        if t["scope"] == "followup":
            return _pick(ns, True)[0](list(t["readings"]), t["max_gap"])
        return fn(list(t["readings"]))
    run.label = label
    return run


CPP = {"base": {"params": ["vec"], "returns": "int", "exclude": FOLLOW_KEYS,
                "names": ["count_matching_pairs", "countMatchingPairs", "count_pairs", "countPairs", "countGoodPairs",
                          "matchingPairs", "solve"]},
       "followup": {"params": ["vec", "int"], "returns": "int", "require": FOLLOW_KEYS,
                    "names": ["count_matching_pairs_within", "countMatchingPairsWithin", "count_pairs_within",
                              "countPairsWithin", "countClosePairs"]}}


def cpp_args(t):
    return [t["readings"], t["max_gap"]] if t["scope"] == "followup" else [t["readings"]]


def check(got, t):
    exp = t["expected"]
    if is_int(got):
        res = got
    elif isinstance(got, float) and got.is_integer():
        res = int(got)
    else:
        return False, f"returned {short(got)}; expected the integer {exp}"
    if res == exp:
        return True, f"{res}"
    return False, f"returned {res}, expected {exp}"


def hidden_tests():
    tests = []

    # "max_gap" is the problem's input; "timeout" and "cpp_timeout" are the runners' time limits in seconds. The large
    # tests keep the 2 s C++ limit: a vectorized O(n^2) loop over 200,000 readings takes 2.5 to 6 s on this Mac.
    def add(label, readings):
        tests.append({"label": label, "scope": "base", "readings": readings, "expected": reference(readings),
                      "timeout": 10, "cpp_timeout": 2})

    def add2(label, readings, max_gap):
        tests.append({"label": label, "scope": "followup", "readings": readings, "max_gap": max_gap,
                      "expected": reference_within(readings, max_gap), "timeout": 10, "cpp_timeout": 2})

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], ns

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example 1 from the statement", EXAMPLES[0])
    add("example 2 from the statement", EXAMPLES[1])
    for cid in ("T1", "T2", "T3", "T4", "T5"):
        label, ns = case(cid)
        add(label, ns["readings"])
    add("one reading", [7])
    add("two seconds that match", [10, 11])
    add("two seconds that do not match", [11, 10])
    add("falling one per second", [5, 4, 3, 2])
    add("a 32-bit wrap three seconds apart", [INT_MAX, 0, 0, INT_MIN + 2])
    add("rising one per second from INT_MIN", [INT_MIN, INT_MIN + 1, INT_MIN + 2])
    rng = random.Random(7406634)
    for i in range(150):
        n = rng.randint(0, 14)
        readings = [t + rng.randint(-2, 2) for t in range(n)] if i % 2 else [rng.randint(-4, 6) for _ in range(n)]
        add(f"random n={n} #{i + 1}", readings)

    add2("follow-up: example", *FOLLOWUP_EXAMPLE)
    add2("follow-up: example with max_gap 3", FOLLOWUP_EXAMPLE[0], 3)
    for cid in ("F2", "F3", "F4"):
        label, ns = case(cid)
        add2(label, ns["readings"], ns["max_gap"])
    add2("follow-up: no readings", [], 4)
    add2("follow-up: one reading, max_gap 0", [7], 0)
    add2("follow-up: rising one per second, max_gap 1", [1, 2, 3, 4], 1)
    add2("follow-up: the 32-bit edges", [INT_MAX, INT_MIN], 5)
    for i in range(40):
        n = rng.randint(0, 12)
        readings = [t + rng.randint(-2, 2) for t in range(n)] if i % 2 else [rng.randint(-3, 5) for _ in range(n)]
        gap = rng.randint(0, n + 1)
        add2(f"follow-up: random n={n} max_gap={gap} #{i + 1}", readings, gap)

    n = 100000
    add("large: 100,000 readings rising one per second (one group, 10^10 pairs)", rising(n))
    add("large: 200,000 readings, a sawtooth t mod 1000 (keys down to -199,000)", sawtooth(2 * n, 1000))
    add("large: 200,000 random readings near -10^9 (negative keys)",
        [t - 10 ** 9 + rng.randint(0, 999) for t in range(2 * n)])
    add("large: 200,000 readings alternating INT_MAX and INT_MIN", [INT_MAX, INT_MIN] * n)
    add("large: 200,000 readings rising one per second from INT_MIN (one group, 4 x 10^10 pairs)",
        rising(2 * n, INT_MIN))

    add2("follow-up large: 200,000 readings in one group, max_gap 100,000", rising(2 * n, 7), n)
    add2("follow-up large: 200,000 random readings, max_gap 10,000", [t + rng.randint(0, 299) for t in range(2 * n)],
         10000)
    add2("follow-up large: 200,000 readings in one group, max_gap 2^31 - 1", rising(2 * n, -123456789), INT_MAX)
    return tests

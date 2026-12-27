"""Valid signals. Day 2, item 2 of the 30-day interview sheet: a Google L4 onsite question from June 2024
(leetcode.com/discuss/post/5362987, candidate selected; the question was reported twice): "Given two arrays A and B,
each of size n, where A[i], B[j] represent the strength of a signal received from 2 antennas placed at two different
places. A signal is considered to be valid if it is present in both the arrays A & B at a distance <= D. Find the
number of valid signals. Example: A = [1,3,4,3,4,5,6], B = [4,1,8,7,6,3,2], D = 2. Answer: the valid signals are
A[0] (= B[1]), A[2] (= B[0]), A[3] (= B[5]). Hence the answer is 3." The candidate's frequency-count sliding window was
accepted, but it undercounts when strengths repeat, and the example's answer is really 4 (A[6] = B[4] was missed): see
SPEC. The sheet pairs it with LeetCode 219 "Contains Duplicate II". The one-use rule for B (implied by the candidate's
solution), the tolerance follow-up, the traps and the rest are this room's version."""
import heapq
import random
from collections import deque

from .common import EntryNotFound, _accepts, _candidates, _norm, is_int, short

ID = "signals"
TITLE = "Valid signals"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = ("30-day interview sheet, Day 2 item 2: Google L4 onsite, June 2024 (leetcode.com/discuss/post/5362987, "
          "selected; reported twice); practice: LeetCode 219")

STATEMENT = """Problem: Valid signals

Two antennas at different places measure the strength of a signal once per second for n
seconds: A[i] is antenna A's reading at second i, and B[j] is antenna B's reading at second j.
A reading A[i] is valid if antenna B measured the same strength at most D seconds away:
B[j] == A[i] with |i - j| <= D. Each reading of B can make at most one reading of A valid.
Return the largest possible number of valid readings in A.

Example 1: A = [1, 3, 4, 3, 4, 5, 6], B = [4, 1, 8, 7, 6, 3, 2], D = 2
Output: 4   (A[0] = B[1], A[2] = B[0], A[3] = B[5], A[6] = B[4])

Example 2: A = [5, 5], B = [5, 2], D = 1
Output: 1   (B[0] is close enough to both readings of A, but it can validate only one)

Implement: count_valid_signals(A, B, D) -> int"""

EXAMPLES = [([1, 3, 4, 3, 4, 5, 6], [4, 1, 8, 7, 6, 3, 2], 2), ([5, 5], [5, 2], 1)]

FOLLOWUP_DOC = """FOLLOW-UP: antenna A's clock drifts, so each of its readings now has its own tolerance:
A[i] can be validated by a B[j] with B[j] == A[i] and |i - j| <= T[i]. Each reading of B can
still validate at most one reading of A. Return the largest possible number of valid readings.

Example: A = [1, 3, 4, 3, 4, 5, 6], B = [4, 1, 8, 7, 6, 3, 2], T = [1, 0, 2, 0, 4, 0, 1]
Output: 2   (A[0] = B[1] and A[2] = B[0]; A[4] could also use B[0], but only one of them can)

Write it as a new function: count_valid_signals_tolerance(A, B, T) -> int"""

FOLLOWUP_EXAMPLE = ([1, 3, 4, 3, 4, 5, 6], [4, 1, 8, 7, 6, 3, 2], [1, 0, 2, 0, 4, 0, 1])
INT_MIN, INT_MAX = -2 ** 31, 2 ** 31 - 1
FOLLOW_KEYS = ("tol", "drift", "vari", "clock", "individual", "custom", "follow")
MAIN_KEYS = ("signal", "valid", "count", "match")
BASE_NAMES = {"countvalidsignals", "validsignals", "countsignals", "countvalid", "numvalidsignals",
              "numberofvalidsignals", "solve"}
FOLLOWUP_NAMES = {"countvalidsignalstolerance", "countvalidsignalswithtolerance", "validsignalstolerance",
                  "countsignalstolerance", "countvalidsignalstol"}


def reference(A, B, D):
    """Readings of A in order; each takes the earliest free B[j] of its strength in [i - D, i + D]."""
    free, valid, nxt = {}, 0, 0
    for i, a in enumerate(A):
        while nxt < len(B) and nxt <= i + D:
            free.setdefault(B[nxt], deque()).append(nxt)
            nxt += 1
        q = free.get(a)
        while q and q[0] < i - D:
            q.popleft()
        if q:
            q.popleft()
            valid += 1
    return valid


def reference_tolerance(A, B, T):
    """Sweep the seconds of B; B[j] validates the waiting reading of its strength whose window ends first."""
    n = len(A)
    opens = [[] for _ in range(n)]
    for i in range(n):
        opens[max(0, i - T[i])].append(i)
    ends, valid = {}, 0
    for j in range(n):
        for i in opens[j]:
            heapq.heappush(ends.setdefault(A[i], []), i + T[i])
        h = ends.get(B[j])
        while h and h[0] < j:
            heapq.heappop(h)
        if h:
            heapq.heappop(h)
            valid += 1
    return valid


def _max_matching(A, B, T):
    """Maximum bipartite matching by augmenting paths over every allowed pair (i, j)."""
    adj = [[j for j in range(len(B)) if B[j] == A[i] and abs(i - j) <= T[i]] for i in range(len(A))]
    owner = [-1] * len(B)

    def augment(i, seen):
        for j in adj[i]:
            if j not in seen:
                seen.add(j)
                if owner[j] < 0 or augment(owner[j], seen):
                    owner[j] = i
                    return True
        return False
    return sum(augment(i, set()) for i in range(len(A)))


def brute(A, B, D):
    """Independent check for small inputs: a maximum matching, no greedy."""
    return _max_matching(A, B, [D] * len(A))


def brute_tolerance(A, B, T):
    return _max_matching(A, B, T)


def scramble(rng, readings, reach, change, pool):
    """Antenna B's view: the readings moved by up to about `reach` seconds, a share `change` replaced from pool."""
    order = sorted(range(len(readings)), key=lambda t: t + rng.uniform(-reach, reach))
    return [rng.choice(pool) if rng.random() < change else readings[t] for t in order]


def tolerance_case(rng, n, planted):
    """A random small follow-up input. planted: add conflicts on strengths used nowhere else, shaped like F2 (a wide
    window whose earliest copy is the only one a later narrow window can use) and F3 (a wide window, then narrow
    ones); plain random inputs rarely contain them."""
    k = rng.choice([1, 2, 2, 3])
    A = [rng.randrange(k) for _ in range(n)]
    B = [rng.randrange(k) for _ in range(n)]
    T = [rng.choice([0, 0, 0, 0, 1, 2, 4, n]) for _ in range(n)]
    s, v = 0, 10
    while planted:
        size = rng.choice((3, 4))
        s += rng.randint(0, 2)
        if s + size > n:
            break
        if size == 3:
            A[s] = A[s + 1] = v
            T[s], T[s + 1] = 2, 0
            B[s + 1] = B[s + 2] = v
        else:
            A[s] = A[s + 2] = A[s + 3] = v
            T[s], T[s + 2], T[s + 3] = 2, 1, 1
            B[s + 1] = B[s + 2] = B[s + 3] = v
        s, v = s + size, v + 1
    return A, B, T


def _fmt(xs):
    return "[" + ", ".join(map(str, xs)) + "]"


def _case(cid, label, A, B, catches, D=None, T=None):
    if T is None:
        exp, last = reference(A, B, D), f"D = {D}"
    else:
        exp, last = reference_tolerance(A, B, T), f"T = {_fmt(T)}"
    return {"id": cid, "label": label, "expected": str(exp), "catches": catches,
            "doc": f"A = {_fmt(A)}\nB = {_fmt(B)}\n{last}"}


CASES = [
    _case("T1", "both antennas agree", [3, 1, 3, 1, 3], [3, 1, 3, 1, 3],
          "the count window from the post: it knows how many copies of each strength are free, not which ones. "
          "A[0] uses B[0]; when B[0] leaves the window it is subtracted a second time, so the count of 3 is 0 while "
          "B[2] is still free (gives 2; clamping the count at 0 also gives 2). Every A[i] can use B[i]: correct 5",
          D=1),
    _case("T2", "one B reading, three A readings", [6, 6, 6], [0, 6, 0],
          "not using up the B reading: counting every A[i] whose strength appears in its window gives 3, but B[1] "
          "can validate only one of them. Correct: 1", D=1),
    _case("T3", "which copy to use", [0, 5, 5], [5, 5, 0],
          "A[1] must take B[0], the copy that leaves the window first, and leave B[1] for A[2]. Taking the latest "
          "copy or the closest one (both B[1]) gives 1, and so does the post's count window (B[0] is subtracted "
          "again when it leaves); a window one second too wide also pairs A[0] with B[2] (gives 3). Correct: 2",
          D=1),
    _case("T4", "exactly D apart", [1, 8, 7, 2, 3, 9], [7, 4, 9, 8, 5, 6],
          "the window edges: A[2] = B[0] (2 back) and A[1] = B[3] (2 ahead) are exactly D apart and count; A[5] = "
          "B[2] is 3 apart and does not. |i - j| < D gives 0, a window one wider gives 3, and dropping one edge "
          "gives 1 (for example removing B[i - D] instead of B[i - D - 1] when moving to A[i], as the post's "
          "write-up says). Correct: 2", D=2),
    _case("T5", "negative and 32-bit strengths", [-5, INT_MAX, INT_MIN, 0], [INT_MAX, -5, 0, INT_MIN],
          "an array indexed by strength: negative strengths (Python silently wraps to the end of the list, C++ "
          "writes outside the array) and up to 2^32 different values (sizing it max + 1 overflows int at 2^31 - 1). "
          "Use a hash map. Correct: 4", D=1),
    _case("T6", "D = 2^31 - 1", [2, 9, 4], [4, 2, 9],
          "C++: i + D overflows int (undefined behaviour). With this compiler, hi = min(n - 1, i + D) wraps "
          "negative and no reading after the first finds a copy (gives 1), while a plain i + D < n check can be "
          "optimized into code that happens to work, so read the code either way. Also a window buffer of 2D + 1 "
          "slots, a loop over every second from i - D to i + D, or filling the first window with B[0..D] without "
          "stopping at the end. Any D >= n - 1 means no limit. Correct: 3", D=INT_MAX),
    {"id": "T7", "label": "200,000 equal readings", "expected": "200000",
     "catches": "scanning B[i - D .. i + D] for each reading, even with an early break: the copies before B[i] are "
                "all used, so every scan first walks past up to 100,000 of them, about 1.5 x 10^10 steps (O(n * D)); "
                "also rescanning a strength's whole list of positions from the start (O(n^2)). The post's count "
                "window gives 150000. Correct: 200000 (each A[i] uses B[i])",
     "doc": "A = [-50] * 200000\nB = [-50] * 200000\nD = 100000"},
    {"id": "F1", "label": "the follow-up statement", "expected": "2 for the example",
     "catches": "use this to give the follow-up: it pastes the per-reading tolerance version into the doc",
     "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: a wide window first", [5, 5, 0], [9, 5, 5],
          "the base greedy (readings of A in order, each takes the earliest free copy in its own window): A[0] "
          "takes B[1], the only copy A[1] can use (gives 1). Taking the closest copy, handling the readings by the "
          "start of their window, or giving each B[j] to the waiting reading with the smallest index also give 1. "
          "Correct: 2 (A[0] takes B[2])", T=[2, 0, 0]),
    _case("F3", "follow-up: one wide window, then narrow ones", [5, 0, 5, 5], [0, 5, 5, 5],
          "taking the latest copy (A[0] takes B[2], A[2] takes B[3], nothing is left for A[3]), handling the "
          "narrowest tolerance first, or giving each B[j] to the waiting reading with the largest index: all give "
          "2. Correct: 3 (A[0], A[2] and A[3] take B[1], B[2] and B[3])", T=[2, 0, 1, 1]),
    _case("F4", "follow-up: tolerances 0 and 2^31 - 1", [3, 7, 3], [3, 3, 7],
          "C++: i + T[i] overflows int for A[1]; stored in a heap or an array it wraps negative, so A[1]'s window "
          "looks already closed (gives 1). Also a loop over every second of a reading's window. T[i] = 0 still "
          "allows the same second (A[0] = B[0]). Correct: 2", T=[0, INT_MAX, 0]),
]

SPEC = """Clarifications (reveal only when asked):
- A and B have the same length n, from 0 to 2 x 10^5 (one reading per second from each antenna). For empty arrays,
  return 0.
- Strengths are 32-bit signed integers: any value from -2^31 to 2^31 - 1 (strengths in dBm are usually negative).
  Strengths repeat, in A and in B.
- D is from 0 to 2^31 - 1. D = 0 means the same second only; any D >= n - 1 means no distance limit.
- |i - j| <= D is inclusive: readings exactly D seconds apart count.
- Each B[j] validates at most one A[i], and each A[i] counts once. "Largest possible number" means the best way to
  pair them up (a maximum matching), not the number of A[i] that have an equal B[j] nearby.
- Return only the count. Extra memory is fine, and so is modifying the input.
Note: the original post gave 3 for example 1, but it missed A[6] = B[4] (2 seconds apart); 4 is right. If he quotes
3, ask him to recheck A[6].
Key insight: only equal strengths can pair up, so each strength is its own small problem. Walk A from left to right
and give A[i] the EARLIEST free B[j] of its strength in [i - D, i + D]. This greedy is optimal (exchange argument):
if a best pairing gives A[i] a later copy j' (or nothing) and gives the earliest free copy j to a later reading A[k]
(or to nobody), let A[i] take j and A[k] take j' (or nothing). A[k] can use j' because j' > j >= k - D and
j' <= i + D < k + D, so the pairing stays valid and is no smaller. The copy that leaves the window first is the one
the later readings need least.
Reference approaches (O(n) expected time and O(n) space unless noted):
- Per strength, a queue of free B positions: when reaching A[i], append B[i + D] (if it exists) to its strength's
  queue; pop positions below i - D from the front of A[i]'s queue; if a position is left, use it (pop it).
- Two pointers per strength: list each strength's positions in B (they come out sorted) and keep one pointer per
  strength. For A[i], move the pointer past positions below i - D; if the next position is at most i + D, use it and
  move the pointer on. No window bookkeeping at all.
- The post's count window, FIXED: free[v] = free copies of v in the window, used[v] = used copies of v still in the
  window. When B[j] = v leaves: if used[v] > 0 then used[v] -= 1 (the leaving copy is a used one, because the greedy
  always uses the oldest copies), else free[v] -= 1. A[i] is valid when free[A[i]] > 0: free -= 1, used += 1.
- Sorting (strength, second) pairs of both arrays and running the greedy per strength: O(n log n), fine.
- Scanning B[i - D .. i + D] for the first unused equal copy (with a used[] array) is the same greedy but
  O(n * min(n, D)), up to 4 x 10^10 steps: fine as a first answer, then push for O(n).
The count window from the post is WRONG when strengths repeat (key trap). It stores how many copies are free, not
which ones, so a used copy that leaves the window is subtracted a second time: count[v] = (copies of v in the window)
- (all matches of v so far), while the free copies are (copies of v in the window) - (used copies still in the
window). It never overcounts, and it first goes wrong exactly when A[i]'s strength has at least one free copy in
A[i]'s window but at least as many used copies that have already left the window. Smallest case: A = [5, 5],
B = [5, 5], D = 0 gives 1 instead of 2. It is right when A or B has no repeated strength (B in the post's example has
none, so the example could not expose it) or when D >= n - 1. Clamping the count at 0 does not fix it: when a used
copy leaves while a later copy is free, it subtracts the free one (T1, T3). The post also removes B[i - d] instead of
B[i - d - 1] when moving to A[i], which drops the reading exactly D back (T4). It fails about half of the random
hidden tests.
Traps to grill (paste the cases with --case):
- T1 both antennas agree: A = B, so the answer must be n. Exposes the count window (double removal).
- T2 reuse: one B reading cannot validate three A readings. T3 which copy: the latest or the closest copy is wrong,
  the earliest is right (ask him why).
- T4 the window edges: exactly D apart counts, D + 1 does not.
- T5 strengths are negative and 32-bit: no array indexed by strength; a hash map (or sorting).
- T6 (C++): D = 2^31 - 1 makes i + D overflow. It is undefined behaviour: min(n - 1, i + D) wraps negative here and
  the hidden tests catch it, but a plain i + D < n check can be optimized into code that happens to work, so read his
  code. Also window buffers of 2D + 1 and loops over the whole window.
- T7 complexity: O(n * D) scanning is about 1.5 x 10^10 steps on 200,000 equal readings, even with an early break.
- Empty arrays: return 0 (C++: n - 1 with a size_t n wraps around).
- Ask for time and space, and for the argument why the earliest copy is the right one.
Hint ladder: 1. "Only equal strengths can pair up. For one strength, which B readings can A[i] use, and does the
choice matter for the readings after it?" 2. "If A[i] has two free copies in its window, which one can the later
readings still reach?" 3. "Take the earliest: it leaves the window first. Keep each strength's free positions in a
queue, or walk a pointer through each strength's positions." For the count window: "Your count says one 3 is free.
Which B reading is it, and is it still in the window?"
Plan: base clarified, explained, coded and dry-run by about minute 20. Grill it (T1 if he counts, T2 or T3 on which
copy to use, T4, T5 and T6 if C++, T7 on complexity). Then give the follow-up with --case F1, let him code it, and
grill it with F2 to F4. Use the remaining time for the discussion follow-ups.
Follow-up F1 (coded; this room's addition): each A[i] has its own tolerance T[i] (0 to 2^31 - 1, T has length n):
A[i] may use B[j] with B[j] == A[i] and |i - j| <= T[i]. The windows now have different lengths, so a later reading's
window can end before an earlier one's, and the base greedy breaks (F2). Solution (earliest deadline first: Glover's
rule for matching points to intervals, the same idea as LeetCode 1353 "Maximum Number of Events That Can Be
Attended"): sweep the seconds j = 0 .. n - 1. When j reaches max(0, i - T[i]), push i + T[i] (the end of A[i]'s
window) into a min-heap for strength A[i]. At B[j], pop the windows of strength B[j] that ended before j; if one is
left, B[j] validates the reading whose window ends first (pop it). O(n log n) time, O(n) space. Equivalent: sort the
readings by window end and give each the earliest free copy of its strength at or after its window start (a sorted
set per strength with lower_bound and erase in C++, or "next free" union-find over each strength's positions). Why it
works: the reading whose window closes first has the fewest options left; any other reading that could take B[j] can
also take the later copy that one would have taken (exchange argument). Traps: F2 (the base greedy, the closest copy,
sorting by window start, or giving B[j] to the waiting reading with the smallest index: all give 1, correct 2); F3
(the latest copy, the narrowest tolerance first, or B[j] to the waiting reading with the largest index: all give 2,
correct 3); F4 (C++: i + T[i] overflows int; T[i] = 0 still allows the same second). Hints: 1. "Run your base
solution on F2." 2. "Look at it from B's side: when B[j] arrives, several readings of A may be waiting for it. Which
one should get it?" 3. "The one whose window closes first. Keep the open windows of each strength in a min-heap by
their end."
Discussion follow-ups:
(a) Streaming: one reading per second from each antenna. A[i] is final once B[i + D] has arrived, so report with a
    delay of D seconds and keep only the free B positions of the last 2D + 1 seconds per strength (the queues):
    O(min(n, D)) memory.
(b) D very large (D >= n - 1): there is no distance limit, so the answer is the size of the multiset intersection,
    the sum over strengths of min(count in A, count in B). For huge arrays: sort both and merge, or count with hash
    maps.
(c) Arrays too big for one machine: matches only connect equal strengths, so shuffle by strength (hash
    partitioning): each worker gets every (second, antenna) record of its strengths, sorts them by second and runs
    the per-strength greedy; the answer is the sum. Sharding by time range instead needs the D readings beyond each
    boundary and the previous shard's used copies, so the shards must run in order or exchange that state.
(d) Why the earliest free copy is optimal (the exchange argument above), and why the latest or the closest is not
    (T3). Why the greedy still works when B[j] must come after A[i] (window [i, i + D]: the windows still start and
    end in order), but not when the windows have different lengths (the follow-up).
(e) The O(n * D) scan: correct, but 4 x 10^10 steps for n = 2 x 10^5 and D = 10^5; with all strengths equal, even
    the early break walks past up to D used copies per reading (T7).
(f) Variants: each B reading may validate up to k readings (a capacity of k per copy, same greedy); return the pairs
    or the valid indices (record the position you pop); the smallest D that gives at least K valid signals (binary
    search on D: a pairing that works for D also works for D + 1; O(n log n)). LeetCode 219 "Contains Duplicate II"
    (the sheet's practice problem) is the "does any pair exist" version for one array: a sliding-window set of the
    last k values.
Calibration (L4): Strong Hire = asks about reuse, repeated and negative strengths, D = 0 and a huge D without
prompting; an O(n) solution with per-strength queues or pointers (or the count window with the used-copy rule) and a
clear argument for the earliest copy; no overflow in C++; codes F1 with the heap or the sort-by-end approach after at
most one hint and explains why the base greedy fails there. Hire = O(n) after one nudge (for example T1 exposes his
count window and he fixes it himself), correct analysis, fixes T3/T4/T6-type bugs when shown, F1 working with hints.
Leaning Hire = only the O(n * D) scan, or the count-window bug fixed only after several hints; shaky reasoning about
which copy to use; F1 partly done. Leaning No Hire = reuse or count-window bugs he cannot fix, unclear complexity, no
F1 progress. No Hire or below = no working solution."""


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 3)]
    names = [_norm(label) for label, _ in cands]
    is_f = [any(k in n for k in FOLLOW_KEYS) for n in names]
    if followup:
        exact = [c for c, n in zip(cands, names) if n in FOLLOWUP_NAMES]
        keyed = [c for c, f in zip(cands, is_f) if f]
        hit = exact[-1] if exact else keyed[-1] if keyed else None
        if hit is None:  # e.g. count_valid_signals2: another signal-counting function besides the base one
            base_label = _pick(ns, False)[1]
            others = [c for c, n in zip(cands, names) if any(k in n for k in MAIN_KEYS) and c[0] != base_label]
            hit = others[-1] if others else None
    else:
        exact = [c for c, n in zip(cands, names) if n in BASE_NAMES]
        keyed = [c for c, n, f in zip(cands, names, is_f) if not f and any(k in n for k in MAIN_KEYS)]
        rest = [c for c, f in zip(cands, is_f) if not f]
        hit = exact[0] if exact else keyed[0] if keyed else rest[-1] if rest else None
    if hit is None:
        raise EntryNotFound("no " + ("follow-up function (count_valid_signals_tolerance) taking (A, B, T)"
                                     if followup else "function taking (A, B, D)") + " found")
    return hit[1], hit[0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        if t["scope"] == "followup":
            return _pick(ns, True)[0](list(t["A"]), list(t["B"]), list(t["tol"]))
        return fn(list(t["A"]), list(t["B"]), t["dist"])
    run.label = label
    return run


CPP = {"base": {"params": ["vec", "vec", "int"], "returns": "int", "exclude": FOLLOW_KEYS,
                "names": ["count_valid_signals", "countValidSignals", "valid_signals", "validSignals",
                          "count_signals", "countSignals", "countValid", "solve"]},
       "followup": {"params": ["vec", "vec", "vec"], "returns": "int", "require": FOLLOW_KEYS,
                    "names": ["count_valid_signals_tolerance", "countValidSignalsTolerance",
                              "count_valid_signals_with_tolerance", "countValidSignalsWithTolerance",
                              "valid_signals_tolerance", "validSignalsTolerance"]}}


def cpp_args(t):
    return [t["A"], t["B"], t["tol"]] if t["scope"] == "followup" else [t["A"], t["B"], t["dist"]]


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

    # "dist" is the problem's D and "tol" the follow-up's T; "timeout" and "cpp_timeout" are the runners' time limits
    # in seconds.
    def add(label, A, B, D, cpp_timeout=2):
        tests.append({"label": label, "scope": "base", "A": A, "B": B, "dist": D, "expected": reference(A, B, D),
                      "timeout": 10, "cpp_timeout": cpp_timeout})

    def add2(label, A, B, T, cpp_timeout=2):
        tests.append({"label": label, "scope": "followup", "A": A, "B": B, "tol": T,
                      "expected": reference_tolerance(A, B, T), "timeout": 10, "cpp_timeout": cpp_timeout})

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], ns

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example 1 from the statement", *EXAMPLES[0])
    add("example 2 from the statement", *EXAMPLES[1])
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        label, ns = case(cid)
        add(label, ns["A"], ns["B"], ns["D"])
    add("no readings", [], [], 0)
    add("no readings, D = 5", [], [], 5)
    add("one reading, valid", [7], [7], 0)
    add("one reading, not valid", [7], [8], 3)
    add("D = 0: only the same second", [1, 2, 3], [2, 3, 1], 0)
    add("the same strengths in another order, D = 1", [1, 2, 3], [2, 3, 1], 1)
    add("D = 0, both antennas agree", [4, 4, 4], [4, 4, 4], 0)
    add("a strength that only appears too far away", [9, 0, 0, 0], [0, 0, 0, 9], 2)
    add("D = 2^31 - 1, one reading", [5], [5], INT_MAX)
    add("D equal to n", [1, 2, 3, 4], [4, 3, 2, 1], 4)
    rng = random.Random(5362987)
    for i in range(150):
        n = rng.randint(0, 12)
        lo = rng.choice([-60, -1, 0, 3])
        pool = list(range(lo, lo + rng.choice([1, 2, 2, 3, 3, 4])))
        A = [rng.choice(pool) for _ in range(n)]
        B = scramble(rng, A, rng.choice([1, 2, 3]), 0.25, pool) if i % 2 else [rng.choice(pool) for _ in range(n)]
        D = rng.choice([0, 1, 1, 2, 2, 3, rng.randint(0, n + 1)])
        add(f"random n={n} D={D} #{i + 1}", A, B, D)

    add2("follow-up: example", *FOLLOWUP_EXAMPLE)
    for cid in ("F2", "F3", "F4"):
        label, ns = case(cid)
        add2(label, ns["A"], ns["B"], ns["T"])
    add2("follow-up: no readings", [], [], [])
    add2("follow-up: one reading, tolerance 0", [7], [7], [0])
    add2("follow-up: every tolerance 0", [1, 2, 1], [1, 1, 2], [0, 0, 0])
    add2("follow-up: the same tolerance everywhere (the base problem)", [3, 1, 3, 1, 3], [3, 1, 3, 1, 3], [1] * 5)
    add2("follow-up: example 1 with T[i] = 2 everywhere", EXAMPLES[0][0], EXAMPLES[0][1], [2] * 7)
    add2("follow-up: negative and 32-bit strengths", [-5, INT_MAX, INT_MIN, 0], [INT_MAX, -5, 0, INT_MIN], [1] * 4)
    for i in range(40):
        n = rng.randint(0, 10)
        add2(f"follow-up: random n={n} #{i + 1}", *tolerance_case(rng, n, planted=i % 2 == 1))

    n = 200000
    label, ns = case("T7")
    add("large: 200,000 equal readings, D = 100,000 (each A[i] uses B[i])", ns["A"], ns["B"], ns["D"], cpp_timeout=3)
    cycle = ([-40, -55, -70] * n)[:n]
    add("large: both antennas agree, 200,000 readings cycling through 3 strengths, D = 1", cycle, list(cycle), 1,
        cpp_timeout=3)
    pool = rng.sample(range(INT_MIN + 1, INT_MAX), 1998) + [INT_MIN, INT_MAX]
    spread = rng.choices(pool, k=n)
    add("large: 200,000 strengths from the whole 32-bit range, D = 100", spread,
        scramble(rng, spread, 60, 0.1, pool), 100, cpp_timeout=3)
    pool = [rng.randint(-10 ** 9, 10 ** 9) for _ in range(1000)]
    add("large: D = 2^31 - 1 (no limit), 200,000 readings from 1,000 strengths", rng.choices(pool, k=n),
        rng.choices(pool, k=n), INT_MAX, cpp_timeout=3)
    delayed = [rng.randint(-10 ** 9, 10 ** 9) for _ in range(n)]
    add("large: B is A delayed by exactly D = 50,000 seconds", delayed,
        [rng.randint(-10 ** 9, 10 ** 9) for _ in range(50000)] + delayed[:n - 50000], 50000, cpp_timeout=3)

    add2("follow-up large: 200,000 equal readings, tolerances alternating 100,000 and 0", [-50] * n, [-50] * n,
         [100000, 0] * (n // 2), cpp_timeout=3)
    pool = list(range(-100, 200))
    mixed = rng.choices(pool, k=n)
    add2("follow-up large: 200,000 readings from 300 strengths, tolerances up to 3,000", mixed,
         scramble(rng, mixed, 1000, 0.1, pool), [rng.randint(0, 3000) for _ in range(n)], cpp_timeout=3)
    pool = [rng.randint(-10 ** 9, 10 ** 9) for _ in range(1000)]
    add2("follow-up large: every tolerance 2^31 - 1, 200,000 readings from 1,000 strengths", rng.choices(pool, k=n),
         rng.choices(pool, k=n), [INT_MAX] * n, cpp_timeout=3)
    return tests

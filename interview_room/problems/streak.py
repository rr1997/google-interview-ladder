"""Longest streak. Day 1 (Foundations), item 5 of the 30-day interview sheet: LeetCode 128 "Longest Consecutive
Sequence", reported in three Google L4 loops: an onsite in Bangalore, 2024 (leetcode.com/discuss/post/5804713, round
rated Hire) whose follow-ups were "the elements must follow the input order" (coded here) and "increasing, adjacent
elements differ by at most k" (discussed here); an onsite in 2025 (post 7175286); and an L4 Application Engineer round
in 2024 (post 5147609). The story, traps and other follow-ups are this room's version."""
import random

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "streak"
TITLE = "Longest streak"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = ("30-day interview sheet, Day 1 item 5: LeetCode 128, Google L4 onsites 2024 and 2025 (leetcode.com/discuss "
          "posts 5804713, 7175286, 5147609); the in-order follow-up is from post 5804713")

STATEMENT = """Problem: Longest streak

A fitness app records the days on which a user reached their step goal. Each entry is a day
number, counted from the app's launch day (day 0). The list is in no particular order.
Return the length of the user's longest streak: the largest number of consecutive days
d, d+1, d+2, ... that all appear in the list.

Example: days = [100, 4, 200, 1, 3, 2]
Output: 4   (days 1, 2, 3, 4)

Implement: longest_streak(days) -> int"""

EXAMPLE = [100, 4, 200, 1, 3, 2]

FOLLOWUP_DOC = """FOLLOW-UP: the list is now in the order the app received the entries.
Find the longest streak whose entries arrived in order: the longest subsequence of the list
(keep the order; skipping entries is allowed) whose values are d, d+1, d+2, ...
Return its length.

Example: days = [5, 1, 2, 6, 3, 4]
Output: 4   (1, 2, 3, 4 arrive in this order; 5 arrives before all of them)

Write it as a new function: longest_ordered_streak(days) -> int"""

FOLLOWUP_EXAMPLE = [5, 1, 2, 6, 3, 4]
INT_MIN, INT_MAX = -2 ** 31, 2 ** 31 - 1
FOLLOW_KEYS = ("order", "subseq", "follow")
MAIN_KEYS = ("longest", "streak", "consecutive")
BASE_NAMES = {"longeststreak", "longestconsecutive", "longestconsecutivesequence", "solve"}
FOLLOWUP_NAMES = {"longestorderedstreak", "longestinorderstreak", "longeststreakinorder", "longestorderedsequence"}


def reference(days):
    s = set(days)
    best = 0
    for x in s:
        if x - 1 not in s:
            y = x
            while y + 1 in s:
                y += 1
            best = max(best, y - x + 1)
    return best


def reference_ordered(days):
    run = {}
    for x in days:
        run[x] = run.get(x - 1, 0) + 1  # run[x - 1] never decreases, so a later x is never worse
    return max(run.values(), default=0)


def brute(days):
    """Independent check: sort the distinct days and scan."""
    u = sorted(set(days))
    best = cur = 0
    for i, x in enumerate(u):
        cur = cur + 1 if i and x == u[i - 1] + 1 else 1
        best = max(best, cur)
    return best


def brute_ordered(days):
    """Independent check: O(n^2) DP over positions."""
    n, best = len(days), [1] * len(days)
    for i in range(n):
        for j in range(i):
            if days[j] == days[i] - 1:
                best[i] = max(best[i], best[j] + 1)
    return max(best, default=0)


def _fmt(xs):
    return "[" + ", ".join(map(str, xs)) + "]"


def _case(cid, label, days, catches, ordered=False):
    exp = reference_ordered(days) if ordered else reference(days)
    return {"id": cid, "label": label, "expected": str(exp), "catches": catches, "doc": f"days = {_fmt(days)}"}


CASES = [
    _case("T1", "the same day twice", [1, 2, 2, 3],
          "a sort-based scan that restarts the streak when two neighbours are equal (gives 2), or counts the "
          "repeated day twice (gives 4); correct: 3"),
    _case("T2", "no entries", [], "reading days[0] after sorting, or returning 1 for an empty list; correct: 0"),
    _case("T3", "the 32-bit edges", [INT_MAX, INT_MIN],
          "C++ overflow: INT_MAX + 1 wraps to INT_MIN (and INT_MIN - 1 to INT_MAX), joining the two days into a "
          "streak of 2. A long long counter does not help if it is converted back to int for an unordered_set<int> "
          "lookup. Correct: 1"),
    _case("T4", "days before launch", [-2, 0, -1, 1],
          "counting in an array indexed by the day number, or assuming days are not negative; correct: 4"),
    {"id": "T5", "label": "a million days, shuffled", "expected": "1000000",
     "catches": "starting a count from every day without checking that d - 1 is missing: 1 + 2 + ... + 10^6 is "
                "about 5 x 10^11 steps",
     "doc": "days = 1, 2, 3, ..., 1000000 in random order (a million different days)"},
    {"id": "T6", "label": "day 1 reported 500,000 times", "expected": "500001",
     "catches": "looping over the list instead of the set: every copy of day 1 is a streak start and walks 500,000 "
                "days, about 2.5 x 10^11 steps",
     "doc": "days = 500,000 copies of day 1, followed by days 2, 3, ..., 500001"},
    _case("T7", "one entry", [7], "a scan from index 1 that only updates the best inside the loop returns 0; correct: 1"),
    {"id": "F1", "label": "the follow-up statement", "expected": "4 for the example",
     "catches": "use this to give the follow-up: it pastes the in-order version into the doc", "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: steps of exactly one", [1, 3, 5, 2],
          "solving the base problem again (1, 2, 3 gives 3) or a longest increasing subsequence (1, 3, 5 gives 3); "
          "correct: 2 (1 then 2)", ordered=True),
    _case("F3", "follow-up: a day that comes back", [2, 1, 2],
          "skipping a day already seen: the second 2 extends the 1 that arrived after the first 2; correct: 2",
          ordered=True),
    _case("F4", "follow-up: the 32-bit edges", [INT_MAX, INT_MIN],
          "C++ overflow: INT_MIN - 1 wraps to INT_MAX and extends it; correct: 1", ordered=True),
    {"id": "F5", "label": "follow-up: a million entries", "expected": "1000000",
     "catches": "an O(n^2) DP that compares every entry with every earlier one: about 5 x 10^11 steps",
     "doc": "days = 1, 2, 3, ..., 1000000 (already in order)"},
]

SPEC = """Clarifications (reveal only when asked):
- days has 0 to 10^6 entries (every device sync adds entries). For an empty list, return 0.
- Day numbers are 32-bit signed integers: they can be negative (beta testers used the app before launch), and any
  value from -2^31 to 2^31 - 1 is possible.
- The same day can appear many times (the phone, the watch and every re-sync report it). It counts once.
- Return only the length. It is fine to use extra memory or to sort the list in place.
Key insight: put the days in a hash set and start counting only at days d where d - 1 is not in the set, so each
streak is walked once and the total work is O(n).
Reference approaches:
- Sort, then scan (skipping equal neighbours): O(n log n) time, O(1) or O(n) extra space. Fine as a first answer;
  then ask "can you do it in linear time?"
- Hash set plus "start only where d - 1 is missing": O(n) expected time, O(n) space. Each day is visited at most
  twice (once in the outer loop, once inside one streak). Loop over the SET, not the list (see T6).
- Union-find over the days (union d with d + 1 when both exist), or a hash map from streak endpoints to lengths:
  also O(n) expected; good to mention, and it leads into the streaming follow-up.
Traps to grill (paste the cases with --case):
- T1 duplicates, T2 empty list, T7 a single day: classic sort-and-scan bugs.
- T3 (C++): d + 1 overflows at INT_MAX and d - 1 at INT_MIN; the fix is a guard (d != INT_MAX) or 64-bit keys.
- T4 negative days: array indexing or a "days >= 0" assumption.
- T5: no "d - 1 missing" check means O(n^2), about 5 x 10^11 steps for 10^6 days.
- T6: with the check, but looping over the list, every copy of a streak start re-walks the streak.
- Ask him to prove the O(n) bound: why is the inner while loop not O(n) per day?
- Hash sets are O(1) expected, not worst case: a strong candidate mentions it.
Hint ladder: 1. "What does sorting cost, and can you check membership faster than that?" 2. "If you count a streak
from every day, how much work is repeated? Which days are worth starting from?" 3. "A streak can only start at a
day d whose previous day d - 1 is not in the list."
Plan: base clarified, explained, coded and dry-run by about minute 18. Grill it (T1 or T2 or T7 depending on his code,
T3 if C++, T5 and T6 on complexity). Then give the follow-up with --case F1, let him code it, and grill it with F2 to
F5. Use the remaining time for the discussion follow-ups.
Follow-up F1 (coded; the real Google follow-up): walk the list in order and keep run[d] = the longest in-order streak
ending at value d seen so far: run[d] = run[d - 1] + 1 (0 if d - 1 has not appeared yet). Answer = the largest value.
O(n) expected time, O(n) space. Overwriting run[d] is safe because run[d - 1] never decreases. Traps: re-solving the
base or computing a plain longest increasing subsequence (F2); skipping repeated days (F3); C++ d - 1 overflow at
INT_MIN (F4); an O(n^2) DP over all earlier positions (F5) is correct but too slow for 10^6: push for O(n).
Discussion follow-ups:
(a) Real Google follow-up 2: longest strictly increasing subsequence (in order) where adjacent elements differ by at
    most k (LeetCode 2407, Hard). best[v] = 1 + max(best[v - k .. v - 1]); keep best in a segment tree over values
    (coordinate-compressed) for range-maximum queries: O(n log V). O(n^2) DP first is fine; at L4, the segment tree
    idea with a nudge is a strong signal.
(b) Days arrive one at a time and the app must show the longest streak after each new day: keep a hash map from
    streak endpoints to lengths (on a new day d: left = length ending at d - 1, right = length starting at d + 1; the
    new streak spans d - left .. d + right; update both endpoints) or union-find with sizes: O(1) expected or
    O(alpha(n)) per day. Ignore days already seen. If days can also be deleted: an ordered map of intervals, O(log n).
(c) Billions of entries spread over many machines: partition by VALUE RANGE (not by hash: hashing scatters
    neighbouring days), have each machine report its best internal streak and the streaks touching its range's low
    and high ends, then merge neighbouring ranges in order. Or an external sort followed by one scan.
(d) Memory is tight: a bitset over all 2^32 possible days is 512 MB; then scan for the longest run of set bits.
Calibration (L4): Strong Hire = asks about duplicates, negatives and the empty list without prompting, reaches the
hash-set solution with the start check on his own or after the "can you do it in linear time" nudge, proves the O(n)
bound, handles overflow in C++, codes F1 cleanly in O(n) and answers (b) or (c) well. Hire = the O(n) solution after
at most one hint, correct analysis, fixes the T1/T3/T6-type bugs when shown, F1 working with little help. Leaning Hire
= only the sorting solution, or O(n) with several hints; shaky O(n) argument; F1 partly done. Leaning No Hire = an
O(n^2) solution he cannot improve, bugs on duplicates or the empty list that he does not fix, unclear complexity.
No Hire or below = no working base solution."""


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 1)]
    names = [_norm(label) for label, _ in cands]
    is_f = [any(k in n for k in FOLLOW_KEYS) for n in names]
    if followup:
        exact = [c for c, n in zip(cands, names) if n in FOLLOWUP_NAMES]
        keyed = [c for c, f in zip(cands, is_f) if f]
        hit = exact[-1] if exact else keyed[-1] if keyed else None
        if hit is None:  # e.g. longest_streak2: another main-looking function besides the base one
            base_label = _pick(ns, False)[1]
            others = [c for c, n in zip(cands, names) if any(k in n for k in MAIN_KEYS) and c[0] != base_label]
            hit = others[-1] if others else None
    else:
        exact = [c for c, n in zip(cands, names) if n in BASE_NAMES]
        keyed = [c for c, n, f in zip(cands, names, is_f) if not f and any(k in n for k in MAIN_KEYS)]
        rest = [c for c, f in zip(cands, is_f) if not f]
        hit = exact[0] if exact else keyed[0] if keyed else rest[-1] if rest else None
    if hit is None:
        raise EntryNotFound("no " + ("follow-up function (longest_ordered_streak)" if followup
                                     else "function taking (days)") + " found")
    return hit[1], hit[0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        f = _pick(ns, True)[0] if t["scope"] == "followup" else fn
        return f(list(t["days"]))
    run.label = label
    return run


CPP = {"base": {"params": ["vec"], "returns": "int", "exclude": FOLLOW_KEYS,
                "names": ["longest_streak", "longestStreak", "longestConsecutive", "longest_consecutive", "solve"]},
       "followup": {"params": ["vec"], "returns": "int", "require": FOLLOW_KEYS,
                    "names": ["longest_ordered_streak", "longestOrderedStreak", "longest_in_order_streak"]}}


def cpp_args(t):
    return [t["days"]]


def check(got, t):
    try:
        res = int(got)
    except (TypeError, ValueError):
        return False, f"returned {short(got)}; expected an integer"
    if isinstance(got, float) and got != res:
        return False, f"returned {got}; expected an integer"
    if res == t["expected"]:
        return True, f"{res}"
    return False, f"returned {res}, expected {t['expected']}"


def hidden_tests():
    tests = []

    def add(label, days, timeout=10, cpp_timeout=2):
        tests.append({"label": label, "scope": "base", "days": days, "expected": reference(days),
                      "timeout": timeout, "cpp_timeout": cpp_timeout})

    def add2(label, days, timeout=10, cpp_timeout=2):
        tests.append({"label": label, "scope": "followup", "days": days, "expected": reference_ordered(days),
                      "timeout": timeout, "cpp_timeout": cpp_timeout})

    def from_case(cid):
        ns = {}
        exec(next(c for c in CASES if c["id"] == cid)["doc"], {}, ns)
        return ns["days"]

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example from the statement", EXAMPLE)
    for cid in ("T1", "T2", "T3", "T4", "T7"):
        add(next(c for c in CASES if c["id"] == cid)["label"], from_case(cid))
    add("two streaks, the longer one later", [10, 5, 12, 3, 11, 4, 2])
    add("the same day three times", [5, 5, 5])
    add("negative days only", [-5, -3, -4, -10])
    add("INT_MIN and the day after it", [INT_MIN + 1, INT_MIN])
    add("INT_MAX and the day before it", [INT_MAX, INT_MAX - 1])
    rng = random.Random(128)
    for i in range(150):
        n = rng.randint(0, 14)
        add(f"random n={n} #{i + 1}", [rng.randint(-4, 6) for _ in range(n)])

    add2("follow-up: example", FOLLOWUP_EXAMPLE)
    for cid in ("F2", "F3", "F4"):
        add2(next(c for c in CASES if c["id"] == cid)["label"], from_case(cid))
    add2("follow-up: no entries", [])
    add2("follow-up: one entry", [9])
    add2("follow-up: decreasing", [5, 4, 3, 2, 1])
    add2("follow-up: already in order", [1, 2, 3, 4, 5, 6])
    add2("follow-up: repeated days", [1, 1, 2, 2, 3])
    for i in range(40):
        n = rng.randint(0, 12)
        add2(f"follow-up: random n={n} #{i + 1}", [rng.randint(-2, 5) for _ in range(n)])

    shuffled = list(range(1, 10 ** 6 + 1))
    rng.shuffle(shuffled)
    add("large: days 1 to 1,000,000, shuffled", shuffled, cpp_timeout=3)
    add("large: day 1 repeated 500,000 times, then days 2 to 500,001", [1] * 500000 + list(range(2, 500002)),
        cpp_timeout=3)
    planted = rng.sample(range(-10 ** 9, 10 ** 9), 999000) + list(range(123456, 124456))
    rng.shuffle(planted)
    add("large: 1,000,000 random days with a planted streak of 1,000", planted, cpp_timeout=3)
    add("large: one day repeated 1,000,000 times", [42] * 10 ** 6, cpp_timeout=3)
    edges = list(range(INT_MAX - 1999, INT_MAX + 1)) + list(range(INT_MIN, INT_MIN + 2000))
    rng.shuffle(edges)
    add("large: the top 2,000 and the bottom 2,000 32-bit days", edges, cpp_timeout=3)

    add2("follow-up large: days 1 to 1,000,000 in order", list(range(1, 10 ** 6 + 1)), cpp_timeout=3)
    add2("follow-up large: 1,000,000 random days between 1 and 1,000",
         [rng.randint(1, 1000) for _ in range(10 ** 6)], cpp_timeout=3)
    return tests

"""Clean the top of the list. Day 1 (Foundations), item 4 of the 30-day interview sheet: Google L3/L4 question
"Prefix Duplicates Removal: delete elements from listB so that its first k elements share no value with listA", from a
March 2026 compilation of recent Google questions (leetcode.com/discuss/post/7701662). The original is one line; the
exact rules, traps and follow-ups here are this room's version."""
import itertools
import random

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "prefix"
TITLE = "Clean the top of the list"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = "30-day interview sheet, Day 1 item 4: Google L3/L4 compilation, Mar 2026 (leetcode.com/discuss/post/7701662)"

STATEMENT = """Problem: Clean the top of the list

You are given two lists of integers, listA and listB, and an integer k.
Delete as few elements as possible from listB so that none of the first k elements
of the resulting listB appears anywhere in listA. The other elements keep their order.

Return the resulting listB.

Example: listA = [3, 5], listB = [5, 1, 3, 2, 4], k = 2
Output: [1, 2, 4]

Implement: clean_prefix(listA, listB, k) -> list"""

EXAMPLE = ([3, 5], [5, 1, 3, 2, 4], 2)

FOLLOWUP_DOC = """FOLLOW-UP: now the first k elements must also all be different from each other
(and still none of them may appear in listA). Delete as few elements as possible.
If several answers delete the same number of elements, return any of them.

Example: listA = [3], listB = [2, 3, 2, 4, 5, 2], k = 3
Output: [2, 4, 5, 2]

Write it as a new function: clean_prefix_distinct(listA, listB, k) -> list"""

DISTINCT = ("distinct", "unique", "dedup", "nodup", "different")


def reference(A, B, k):
    bad, out, kept = set(A), [], 0
    for i, x in enumerate(B):
        if kept >= k:
            out.extend(B[i:])
            break
        if x not in bad:
            out.append(x)
            kept += 1
    return out


def reference_distinct(A, B, k):
    bad, seen, out, kept = set(A), set(), [], 0
    for i, x in enumerate(B):
        if kept >= k:
            out.extend(B[i:])
            break
        if x not in bad and x not in seen:
            seen.add(x)
            out.append(x)
            kept += 1
    return out


def valid(A, result, k, distinct):
    head = result[:k]
    bad = set(A)
    return not any(x in bad for x in head) and (not distinct or len(set(head)) == len(head))


def is_subsequence(small, big):
    it = iter(big)
    return all(any(x == y for y in it) for x in small)


def brute(A, B, k, distinct):
    """(fewest deletions, set of all results with that many deletions), by trying every subset of listB."""
    n = len(B)
    for dels in range(n + 1):
        found = set()
        for drop in itertools.combinations(range(n), dels):
            d = set(drop)
            res = [B[i] for i in range(n) if i not in d]
            if valid(A, res, k, distinct):
                found.add(tuple(res))
        if found:
            return dels, found
    return n, {()}


def _fmt(A, B, k):
    return f"listA = {A}\nlistB = {B}\nk = {k}"


def _case(cid, label, A, B, k, catches, distinct=False):
    exp = (reference_distinct if distinct else reference)(A, B, k)
    return {"id": cid, "label": label, "expected": str(exp), "catches": catches, "doc": _fmt(A, B, k)}


CASES = [
    _case("C1", "a listA value after the first k", [1], [1, 2, 3, 1], 2,
          "deleting every listA value (a filter) is not 'as few as possible': the last 1 is not in the first 2, so it "
          "stays (correct: [2, 3, 1]; the filter gives [2, 3])"),
    _case("C2", "k = 0", [4], [4, 5], 0, "k = 0 means nothing has to be deleted (correct: [4, 5])"),
    _case("C3", "k bigger than listB", [2], [1, 2, 3, 2], 10,
          "running past the end of listB, or keeping listA values because 'the first k' does not exist "
          "(correct: [1, 3])"),
    _case("C4", "listA values next to each other", [7], [7, 7, 8, 7, 9], 2,
          "erasing inside an index loop (C++ vector::erase, Python del or remove while iterating): the element that "
          "shifts into the current index is skipped, so a 7 survives at the front (correct: [8, 9])"),
    _case("C5", "empty listA", [], [3, 3], 1, "crashing on an empty listA; nothing to delete (correct: [3, 3])"),
    _case("C6", "empty listB", [1], [], 2, "indexing into an empty listB (correct: [])"),
    _case("C7", "duplicates, negatives, INT_MIN", [5, 5, -1], [-1, 5, 0, -2147483648, 5], 2,
          "duplicates in listA, negative values and INT_MIN; the final 5 stays (correct: [0, -2147483648, 5])"),
    _case("C8", "every element of listB is in listA", [1, 2], [2, 1, 1, 2], 1,
          "assuming at least k good elements exist (correct: [])"),
    {"id": "C9", "label": "100,000 each", "expected": "[100001] (only the last element is kept)",
     "catches": "O(|A| x |B|) membership checks ('x in listA' on a list, std::find) = 10^10 steps; vector::erase or "
                "list.remove inside the loop = O(|B|^2)",
     "doc": "listA = [1, 2, 3, ..., 100000]\nlistB = [1, 2, 3, ..., 99999, 100001]\nk = 1"},
    {"id": "F1", "label": "the follow-up statement", "expected": "[2, 4, 5, 2] for the example",
     "catches": "use this to give the follow-up: it pastes the distinct-prefix problem into the doc", "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: a tie", [], [2, 3, 2, 4], 3,
          "more than one answer deletes one element: [2, 3, 4] and [3, 2, 4] are both right; checks he can explain "
          "why keeping the first copy is always safe", distinct=True),
    _case("F3", "follow-up: duplicates after the first k stay", [9], [1, 9, 1, 2, 1, 1], 2,
          "removing every duplicate instead of only those that would land in the first k (correct: [1, 2, 1, 1])",
          distinct=True),
]
next(c for c in CASES if c["id"] == "F2")["expected"] = "[2, 3, 4] or [3, 2, 4]"

SPEC = """Clarifications (reveal only when asked):
- listA and listB each have up to 10^5 elements; values are any 32-bit integers (negatives too). Either list can be
  empty. Duplicates can appear in both lists.
- k is between 0 and 10^5 and can be larger than listB. If fewer than k elements are left, then every element left
  must be absent from listA.
- "Appears in listA" means the value occurs anywhere in listA, any number of times.
- He can build a new list, or change listB in place and return it. The kept elements must keep their order.
Key insight: only elements that end up in the first k positions matter. Scan listB from the left: delete values that
are in listA, keep the others, and as soon as k elements are kept, keep everything after unchanged. Deleting anything
after that point is unnecessary, so the answer would no longer delete "as few as possible".
Reference: put listA in a hash set; one pass over listB counting kept elements. O(|A| + |B|) time, O(|A|) extra
space besides the output (or O(1) extra if listB is compacted in place with a write index).
Traps to grill (paste the cases with paste_test_case):
- C1: filtering out every listA value is not minimal. Ask "is that really as few deletions as possible?"
- C4: erasing while looping by index skips the element that moves into the current index.
- C2 / C3 / C6 / C8: k = 0, k > len(listB), empty listB, nothing left.
- C7: duplicates in listA, negatives, INT_MIN.
- C9 performance: 'x in listA' on a list (Python) or std::find (C++) per element is O(|A| * |B|) = 10^10; erase or
  remove inside the loop is O(|B|^2). Ask for the complexity and push for O(|A| + |B|) with a hash set; sort + binary
  search (O((|A| + |B|) log |A|)) is acceptable if he explains it.
- Ask about memory: a copy of listB versus in-place compaction.
Hint ladder: 1. "Which elements of listB really need to be checked?" 2. "Once you have k good elements, what happens to
the rest?" 3. "How can you check 'is x in listA' quickly?"
Plan: the base problem should be clarified, explained, coded and dry-run by about minute 15-18. Grill it (C1, C4, C9,
edge cases). Then give the follow-up with paste_test_case("F1"), let him solve and code it, and grill it with F2/F3.
Use the remaining time for the discussion follow-ups below.
Follow-up F1 (distinct first k): same scan, but also delete a value that was already kept (second hash set). Stop
checking once k are kept. Keeping the first copy is always safe (exchange argument: any answer that keeps a later copy
can keep the earlier one instead with the same number of deletions). Ties exist (F2), so any minimal answer is fine.
Trap: removing duplicates that are after the first k (F3).
Discussion follow-ups:
(a) listA has 10^9 values on disk and listB has 10^5: build the hash set from listB's values instead, stream listA once
    and mark which listB values occur in it. Memory O(|B|).
(b) listB is a stream of unknown length: output kept elements right away; after k are kept, pass everything through.
(c) Many queries with different k on the same lists: precompute the positions of the good elements; deletions for k =
    position of the k-th good element - (k - 1); the list can be produced in O(|B|) per query, or shared.
Calibration (L4): Strong Hire = asks about duplicates, k > len and minimality unprompted, one O(|A| + |B|) pass, no erase
bug, explains why a plain filter is wrong, finishes F1 with a correct reason for keeping the first copy, good tests.
Hire = correct base with a hash set after at most one nudge, finds and fixes C1/C4 when grilled, reasonable F1.
Leaning Hire = correct but O(|A| * |B|) or needed hints for C1; F1 partly done. Leaning No Hire = filter or erase bug not
fixed, unclear complexity. No Hire or below = no working base solution."""


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 3)]
    is_f = [any(k in _norm(label) for k in DISTINCT) for label, _ in cands]
    pool = [c for c, d in zip(cands, is_f) if d == followup]
    if pool:
        return pool[-1][1], pool[-1][0]
    if followup and len(cands) >= 2:  # e.g. clean_prefix2: the last function with the same signature
        return cands[-1][1], cands[-1][0]
    if not followup and cands:
        return cands[-1][1], cands[-1][0]
    raise EntryNotFound("no " + ("follow-up function (clean_prefix_distinct)" if followup
                                 else "function taking (listA, listB, k)") + " found")


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        f = _pick(ns, True)[0] if t["scope"] == "followup" else fn
        b = list(t["B"])
        got = f(list(t["A"]), b, t["k"])
        return b if got is None else got
    run.label = label
    return run


CPP = {"base": {"params": ["vec", "vec", "int"], "returns": "vec", "void_param": 1, "exclude": DISTINCT,
                "names": ["clean_prefix", "cleanPrefix", "solve", "deleteElements", "removePrefix"]},
       "followup": {"params": ["vec", "vec", "int"], "returns": "vec", "void_param": 1, "require": DISTINCT,
                    "names": ["clean_prefix_distinct", "cleanPrefixDistinct"]}}


def cpp_args(t):
    return [t["A"], t["B"], t["k"]]


def check(got, t):
    try:
        res = [int(x) for x in got]
    except (TypeError, ValueError):
        return False, f"returned {short(got)}; expected a list"
    if t["scope"] == "base":
        if res == t["expected"]:
            return True, f"{len(res)} elements"
        return False, f"returned {short(res, 100)}, expected {short(t['expected'], 100)}"
    A, B, k = t["A"], t["B"], t["k"]
    if not is_subsequence(res, B):
        return False, f"returned {short(res, 100)}: not listB with some elements deleted (order must be kept)"
    if not valid(A, res, k, True):
        return False, f"returned {short(res, 100)}: the first {k} still contain a listA value or a repeat"
    if len(B) - len(res) != t["min_del"]:
        return False, f"deleted {len(B) - len(res)} elements; {t['min_del']} is enough (e.g. {short(t['expected'], 80)})"
    return True, f"{len(res)} elements, {t['min_del']} deleted"


def hidden_tests():
    tests = []

    def add(label, A, B, k, timeout=10, cpp_timeout=2):
        tests.append({"label": label, "scope": "base", "A": A, "B": B, "k": k, "expected": reference(A, B, k),
                      "timeout": timeout, "cpp_timeout": cpp_timeout})

    def add2(label, A, B, k, timeout=10, cpp_timeout=2):
        exp = reference_distinct(A, B, k)
        tests.append({"label": label, "scope": "followup", "A": A, "B": B, "k": k, "expected": exp,
                      "min_del": len(B) - len(exp), "timeout": timeout, "cpp_timeout": cpp_timeout})

    add("example from the statement", *EXAMPLE)
    for c in CASES:
        if c["id"].startswith("C") and c["id"] != "C9":
            ns = {}
            exec(c["doc"], {}, ns)
            add(c["label"], ns["listA"], ns["listB"], ns["k"])
    add("k equals the number of good elements", [0], [0, 1, 0, 2, 0], 2)
    add("k = 1, first element already good", [8], [1, 8, 8], 1)
    add("all good, nothing to delete", [10, 11], [1, 2, 3], 3)
    add("INT_MAX in both lists", [2147483647], [2147483647, 2147483647, 1, 2147483647], 1)
    rng = random.Random(7701662)
    for i in range(150):
        n = rng.randint(0, 9)
        A = [rng.randint(-3, 5) for _ in range(rng.randint(0, 5))]
        add(f"random |B|={n} #{i + 1}", A, [rng.randint(-3, 5) for _ in range(n)], rng.randint(0, n + 2))
    big = list(range(1, 100001))
    add("large: 100,000 each, all but the last in listA, k = 1", big, list(range(1, 100000)) + [100001], 1,
        cpp_timeout=3)
    add("large: listB all in listA, k = 100,000", big, big[::-1], 100000, cpp_timeout=3)
    B = [rng.randint(1, 200000) for _ in range(100000)]
    add("large: half of the values in listA, k = 50,000", big, B, 50000, cpp_timeout=3)

    add2("follow-up: example", [3], [2, 3, 2, 4, 5, 2], 3)
    add2("follow-up: a tie", [], [2, 3, 2, 4], 3)
    add2("follow-up: duplicates after the first k stay", [9], [1, 9, 1, 2, 1, 1], 2)
    add2("follow-up: all the same value", [], [4, 4, 4, 4], 3)
    add2("follow-up: k = 0", [1], [1, 1], 0)
    for i in range(40):
        n = rng.randint(0, 9)
        A = [rng.randint(-2, 4) for _ in range(rng.randint(0, 4))]
        add2(f"follow-up: random |B|={n} #{i + 1}", A, [rng.randint(-2, 4) for _ in range(n)], rng.randint(0, n + 2))
    add2("follow-up large: 100,000 values from 1..1,000, k = 1,000", [0],
         [rng.randint(1, 1000) for _ in range(100000)], 1000, cpp_timeout=3)
    return tests

"""Range updates. Real Google L5 question (March 2026; leetcode.com/discuss/post/7624444)."""
import random

from .common import find_function, is_int, short

ID = "paint"
TITLE = "Range updates"
LEVELS = ["L5"]
TOPIC = "Union-find / interval map / lazy segment tree"
SOURCE = "Google L5 interview, March 2026 (leetcode.com/discuss/post/7624444)"

STATEMENT = """Problem: Range updates

You are given an array arr of n integers and a list of queries. Each query (l, r, k) sets every
element from index l to index r to the value k. Apply the queries in order and return the final array.

Example:
    arr = [1, 2, 3, 4, 5]
    queries = [(1, 3, 9), (2, 4, 0), (0, 1, 7)]
    Output: [7, 7, 0, 0, 0]

Implement: apply_updates(arr, queries) -> list
C++: vector<int> apply_updates(vector<int>& arr, vector<vector<int>>& queries)"""

EXAMPLE = ([1, 2, 3, 4, 5], [(1, 3, 9), (2, 4, 0), (0, 1, 7)])


def reference(arr, queries):
    """Process queries backwards; each index is written once, by the last query covering it. O((n + q) a(n))."""
    n = len(arr)
    res = list(arr)
    nxt = list(range(n + 1))

    def find(i):
        root = i
        while nxt[root] != root:
            root = nxt[root]
        while nxt[i] != root:
            nxt[i], i = root, nxt[i]
        return root

    for l, r, k in reversed(queries):
        i = find(l)
        while i <= r:
            res[i] = k
            nxt[i] = i + 1
            i = find(i + 1)
    return res


def brute(arr, queries):
    res = list(arr)
    for l, r, k in queries:
        for i in range(l, r + 1):
            res[i] = k
    return res


def forward_skip_bug(arr, queries):
    """A tempting wrong answer: union-find 'skip painted cells' applied in forward order (first writer wins)."""
    return reference(arr, list(reversed(queries)))


def _case(cid, label, arr, queries, catches):
    return {"id": cid, "label": label, "expected": str(reference(arr, queries)), "catches": catches,
            "doc": f"arr = {arr}\nqueries = {queries}"}


CASES = [
    _case("P1", "no queries", [4, 5, 6], [], "returns the original array unchanged"),
    _case("P2", "each update inside the previous one", [0, 0, 0, 0, 0], [(0, 4, 1), (1, 3, 2), (2, 2, 3)],
          "basic overwrite order"),
    _case("P3", "each update covers the previous one", [0, 0, 0, 0, 0], [(2, 2, 3), (1, 3, 2), (0, 4, 1)],
          "'skip already-painted cells' done in forward order keeps the FIRST write (gives [1, 2, 3, 2, 1])"),
    _case("P4", "one element", [9], [(0, 0, 5)], "n = 1"),
    _case("P5", "the whole array", [1, 2, 3], [(0, 2, 0)], "r is inclusive (exclusive r leaves the last element)"),
    _case("P6", "same range twice", [1, 1, 1], [(0, 1, 5), (0, 1, 6)], "the last write wins"),
]
CASES.append({"id": "P7", "label": "n = q = 10^5, each update covers most of the array", "expected": "(complexity discussion)",
              "catches": "the naive loop is ~10^10 writes",
              "doc": "n = 100,000 and 100,000 queries, each with l < 10,000 and r > 90,000"})

SPEC = """Clarifications (reveal only when asked):
- Indexes are 0-based and r is inclusive; 0 <= l <= r < n (the example shows this).
- n and q up to 10^5; values are 32-bit integers (k can be negative).
- Return a new list or modify arr in place and return it; either is fine (C++: return the vector, or a void function
  that changes arr through vector<int>&).
Naive: apply every update cell by cell, O(n * q) = 10^10 for the given limits; that is the expected first idea to improve.
The hidden tests time it out in Python and as a plain C++ index loop, but C++ std::fill (vectorized) does the long-range
test's 9 x 10^9 writes in about a second, under the 2 s limit, so it can pass them: judge the complexity from the code.
Reference (expected at L5): process queries from last to first. The last query that covers an index decides its value, so
each index needs to be written only once: keep a union-find "next unwritten index" pointer (nxt[i] = i + 1 after writing,
find() with path compression) and jump over written cells. O((n + q) * alpha(n)) time, O(n) space.
Other good solutions: an ordered map of intervals (split at l and r + 1, erase inside, insert [l, r] -> k), amortized
O((n + q) log n); a segment tree with lazy assignment, O(q log n + n); a sweep over positions with a max-heap of query
indexes (lazy deletion), O((n + q) log q).
Bugs to catch: forward-order union-find skipping (first writer wins, P3); exclusive r (P5); find() without path compression
(degrades to O(n * q)); recursion in find() on 10^5 elements (Python recursion limit); off-by-one at r = n - 1 (nxt array
needs size n + 1).
Hint ladder: 1. "Which query decides the final value of a given index?" 2. "If you process the queries backwards, how many
times does each index need to be written?" 3. "How could you jump over indexes that are already written?"
Follow-ups:
- (a) L5: "Point queries get(i) arrive in between updates, online." Interval map (split/assign) or lazy segment tree;
  O(log n) per operation; compare the two.
- (b) L5: "Also support range-sum queries over [l, r]." Lazy segment tree with assignment tags; explain tag composition.
- (c) L4/L5: "Updates add k instead of assigning." Difference array, O(n + q).
- (d) L5: "n is 10^12 and mostly untouched." Interval map / coordinate compression, memory O(q).
Calibration at L5: Hire = moves past the naive solution quickly, finds one of the near-linear approaches with at most a small
nudge, clean code, proves correctness of the backwards trick, tests P3/P5, handles a follow-up. Strong Hire = derives the
backwards union-find or interval map independently, compares alternatives, codes (a). At L4 the naive solution plus a correct
segment-tree discussion is roughly Leaning Hire. Leaning No Hire at L5 = stuck at O(n*q) or needs hints 2 and 3."""


def entry(ns):
    fn, label = find_function(ns, ["apply_updates", "applyUpdates", "range_update", "rangeUpdates", "update", "solve"],
                              2, ("update", "apply", "paint", "assign"))

    def run(t):
        arr = list(t["arr"])
        got = fn(arr, [tuple(q) for q in t["queries"]])
        return arr if got is None else got
    run.label = label
    return run


# C++: the candidate's function taking (vector<int>, vector<vector<int>>), a free function or a class method. It may
# return the final vector, or be void and change arr in place (the driver then prints arr, parameter 0). Each query
# travels as a row {l, r, k}.
CPP = {"base": {"params": ["vec", "grid"], "returns": "vec", "void_param": 0,
                "exclude": ("brute", "naive", "slow", "check", "test", "print", "show", "dump", "debug"),
                "names": ["apply_updates", "apply_update", "range_update", "range_updates", "update", "updates",
                          "solve", "apply_queries", "process_queries", "range_assign", "assign_ranges", "paint",
                          "final_array", "apply_range_updates"]}}


def cpp_args(t):
    return [t["arr"], [list(q) for q in t["queries"]]]


def check(got, t):
    """Python results are whatever his function returned (arr itself when it returned None); C++ results arrive as a
    list of ints (the returned vector, or arr after a void function)."""
    exp = t["expected"]
    try:
        got = list(got)
    except TypeError:
        return False, f"returned {short(got)}; expected a list"
    if len(got) != len(exp):
        return False, f"returned {len(got)} elements, expected {len(exp)}"
    if not all(is_int(v) for v in got):
        return False, "returned non-integer values"
    if got == exp:
        return True, f"{len(exp)} values match"
    i = next(i for i, (a, b) in enumerate(zip(got, exp)) if a != b)
    unchanged = (" (the array came back unchanged: no update was applied; a function that returns nothing must change "
                 "arr itself, in C++ through vector<int>& arr)") if got == list(t["arr"]) else ""
    return False, f"index {i}: got {got[i]}, expected {exp[i]}{unchanged}"


def hidden_tests():
    tests = []

    def add(label, arr, queries, timeout=10):
        tests.append({"label": label, "scope": "base", "arr": arr, "queries": queries,
                      "expected": reference(arr, queries), "timeout": timeout})

    add("example from the statement", *EXAMPLE)
    add("no queries", [4, 5, 6], [])
    add("each update inside the previous one", [0] * 5, [(0, 4, 1), (1, 3, 2), (2, 2, 3)])
    add("each update covers the previous one", [0] * 5, [(2, 2, 3), (1, 3, 2), (0, 4, 1)])
    add("one element", [9], [(0, 0, 5)])
    add("the whole array (r inclusive)", [1, 2, 3], [(0, 2, 0)])
    add("same range twice", [1, 1, 1], [(0, 1, 5), (0, 1, 6)])
    add("last index only", [1, 2, 3, 4], [(3, 3, -7)])
    add("negative and large values", [0, 0, 0], [(0, 2, -2 ** 31), (1, 1, 2 ** 31 - 1)])
    rng = random.Random(7624444)
    for i in range(150):
        n = rng.randint(1, 12)
        arr = [rng.randint(-5, 5) for _ in range(n)]
        qs = []
        for _ in range(rng.randint(0, 10)):
            l = rng.randrange(n)
            qs.append((l, rng.randint(l, n - 1), rng.randint(-9, 9)))
        add(f"random n={n} #{i + 1}", arr, qs)
    n = 100000
    arr = [rng.randint(-10 ** 9, 10 ** 9) for _ in range(n)]
    long_q = [(rng.randrange(0, n // 10), rng.randrange(9 * n // 10, n), rng.randint(-10 ** 9, 10 ** 9)) for _ in range(n)]
    add("large: n = q = 10^5, long ranges", arr, long_q, timeout=10)
    short_q = []
    for _ in range(n):
        l = rng.randrange(n)
        short_q.append((l, min(n - 1, l + rng.randint(0, 10)), rng.randint(0, 9)))
    add("large: n = q = 10^5, short ranges", arr, short_q, timeout=10)
    return tests

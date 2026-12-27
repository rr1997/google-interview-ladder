"""Most watched videos. Day 1 (Foundations), item 5 of the 30-day interview sheet: LeetCode 347 "Top K Frequent
Elements", asked in Google L4 onsites (leetcode.com/discuss/post/5776588, 2024). The coded follow-up is LeetCode 692
"Top K Frequent Words" (most frequent first, ties alphabetical), reported in Google L4 phone and onsite rounds in 2025
(posts 6526906, 6743081) together with the stream, k = 0 and distributed follow-ups used here."""
import random
from collections import Counter

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "topk"
TITLE = "Most watched videos"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = ("30-day interview sheet, Day 1 item 5: LeetCode 347 (Google L4 onsite 2024) with the LeetCode 692 follow-up "
          "(Google L4 phone and onsite 2025)")

STATEMENT = """Problem: Most watched videos

You are given the list of video IDs that users watched today, one entry per view
(the same ID appears once for every view), and an integer k.
Return the k video IDs with the most views.

Example: views = [7, 3, 7, 9, 3, 7], k = 2
Output: [7, 3]   (7 has 3 views, 3 has 2 views, 9 has 1 view)

Implement: top_k_videos(views, k) -> list"""

EXAMPLE = ([7, 3, 7, 9, 3, 7], 2)

FOLLOWUP_DOC = """FOLLOW-UP: the log now holds search queries (lowercase words) instead of video IDs.
Return the k most frequent queries, sorted from most to least frequent;
queries with the same count are sorted alphabetically.

Example: queries = ["maps", "mail", "maps", "drive", "mail", "chrome"], k = 3
Output: ["mail", "maps", "chrome"]

Write it as a new function: top_k_queries(queries, k) -> list"""

WORDISH = ("word", "quer", "str", "search", "text", "term")


def reference(views, k):
    """One valid answer (ties at the boundary may be broken any way)."""
    cnt = Counter(views)
    return [v for v, _ in sorted(cnt.items(), key=lambda p: (-p[1], p[0]))[:k]]


def reference_words(queries, k):
    cnt = Counter(queries)
    return sorted(cnt, key=lambda w: (-cnt[w], w))[:k]


def valid_top_k(views, k, res):
    """True when res is a correct answer: k distinct IDs and nobody left out has more views than someone picked."""
    cnt = Counter(views)
    if len(res) != k or len(set(res)) != len(res) or any(x not in cnt for x in res):
        return False
    chosen = set(res)
    inside = min((cnt[x] for x in res), default=float("inf"))
    outside = max((c for x, c in cnt.items() if x not in chosen), default=0)
    return inside >= outside


def _fmt_list(xs):
    return "[" + ", ".join(map(str, xs)) + "]"


def _case(cid, label, views, k, catches, expected=None):
    return {"id": cid, "label": label, "expected": expected or str(reference(views, k)), "catches": catches,
            "doc": f"views = {_fmt_list(views)}\nk = {k}"}


def _wcase(cid, label, queries, k, catches):
    return {"id": cid, "label": label, "expected": str(reference_words(queries, k)), "catches": catches,
            "doc": "queries = [" + ", ".join(f'"{q}"' for q in queries) + f"]\nk = {k}"}


CASES = [
    _case("T1", "a tie at the boundary", [4, 4, 7, 7, 9], 1,
          "never asked what to do with ties: 4 and 7 both have 2 views, so [4] and [7] are both correct",
          expected="[4] or [7]"),
    _case("T2", "k = 0", [5, 5, 6], 0, "a min-heap that reads top() while empty, or returning one element anyway (correct: [])"),
    _case("T3", "huge and negative IDs", [-2147483648, -2147483648, 2147483647, 5], 1,
          "counting with an array indexed by the ID (negative index, or 4 billion entries); correct: [-2147483648]"),
    _case("T4", "one ID only", [3, 3, 3, 3], 1,
          "bucket array of size n instead of n + 1: the count can equal n (correct: [3])"),
    _case("T5", "every ID once, k = all", [1, 2, 3, 4, 5], 5, "returning fewer than k when all counts tie (correct: all five)"),
    {"id": "T6", "label": "a million different IDs, k = 1,000,000", "expected": "all 1,000,000 IDs",
     "catches": "picking the maximum k times by scanning every count: 10^6 x 10^6 = 10^12 steps; a max-heap of all "
                "IDs built by d pushes is O(d log d), fine but no better than sorting",
     "doc": "views = 1,000,000 different IDs, each watched once\nk = 1000000"},
    {"id": "F1", "label": "the follow-up statement", "expected": '["mail", "maps", "chrome"] for the example',
     "catches": "use this to give the follow-up: it pastes the search-query version into the doc", "doc": FOLLOWUP_DOC},
    _wcase("F2", "follow-up: ties need the alphabetical order", ["drive", "chrome", "drive", "chrome", "maps"], 2,
           "a size-k min-heap whose tie order is reversed keeps or prints the wrong word, or the output is never "
           "reversed after popping the min-heap (correct: [chrome, drive])"),
    _wcase("F3", "follow-up: one word is a prefix of another", ["ab", "a", "ab", "a", "abc"], 2,
           "comparing only first letters or by length (correct: [a, ab])"),
    _wcase("F4", "follow-up: k = 0", ["maps"], 0, "a k = 0 crash on the heap (correct: [])"),
]

SPEC = """Clarifications (reveal only when asked):
- views has 1 to 10^6 entries; an ID is any 32-bit integer (negatives and very large values are possible).
- k is between 0 and the number of different IDs. If k is 0, return an empty list.
- The output can be in any order. If several IDs tie at the boundary, any of them is correct.
- It is fine to use extra memory; the input can be read but should not need to be modified.
Key insight: count views per ID with a hash map, then select the k largest counts without sorting everything.
Reference approaches:
- Hash map of counts, then a min-heap of size k over (count, id): push each, pop when the size exceeds k.
  O(n + d log k) time, O(d + k) space (d = number of different IDs).
- Bucket sort: buckets[c] = IDs with exactly c views, c from 1 to n (so n + 1 buckets); walk from the top count down
  until k IDs are collected. O(n) time and space.
- Sorting all (id, count) pairs: O(d log d). Correct, but ask "Can you do better when k is small?"
- Quickselect on the counts: O(d) average, O(d^2) worst case; good to mention at L4, strong at L5.
Traps to grill (paste the cases with paste_test_case):
- T1 ties: did he ask? Any answer is fine, but he should notice and say so.
- T2 k = 0, T5 k = all IDs.
- T3: counting in an array indexed by the ID breaks with negative or huge IDs; a hash map is needed.
- T4: buckets sized n instead of n + 1 go out of bounds when one ID has all the views.
- T6 performance: selecting the maximum k times by scanning all counts is O(k * d) = 10^12 here.
- C++: priority_queue is a max-heap by default; a size-k MIN-heap needs greater<> or negated counts. Pushing all d
  pairs into a max-heap and popping k is O(d + k log d) with heapify, fine, but O(d log d) with d pushes.
- Ask for the complexity in terms of n, d and k, and the memory.
Hint ladder: 1. "What do you need to know about each ID first?" 2. "Once you have the counts, do you need them all in
sorted order?" 3. "How would you keep only the best k seen so far?" (or: "What is the largest possible count?")
Plan: base problem clarified, explained, coded and dry-run by about minute 15 to 18. Grill it (T1, T2, T3/T4 depending
on his approach, T6, complexity). Then give the follow-up with paste_test_case("F1"), let him code it, and grill it with
F2 to F4. Use the remaining time for the discussion follow-ups.
Follow-up F1 (coded; LeetCode 692): order by count descending, ties alphabetically ascending. Approaches: sort all
(word, count) pairs by (-count, word) and take k, O(d log d); or a size-k min-heap whose comparator pops the WORSE entry
first: lower count, or for equal counts the alphabetically LARGER word; then pop everything and reverse.
O(n + d log k). Bucket sort also works: sort each bucket alphabetically. Traps: reversed tie order in the heap (F2),
forgetting to reverse after popping a min-heap, string comparison (F3), k = 0 (F4).
Discussion follow-ups (from the real Google rounds):
(a) The queries arrive as a stream and you must answer "top k right now" at any time: keep the count map plus an
    ordered set of (count, word) updated on every increment (remove the old pair, insert the new one), O(log d) per
    event and O(k) per query; or a size-k structure with care for evictions. Ask what changes if k is fixed.
(b) YouTube search logs are too big for one machine: shard by hash(query) so every query's count lives on one machine,
    compute a local top k on each shard, then merge the shards' candidates (each shard owns distinct queries, so the
    merged top k is exact). Pitfall: splitting the logs by time or by file and merging local top-k lists is WRONG, because
    a query can be medium-frequent everywhere and top k nowhere; the counts must be combined per query first (MapReduce:
    map emits (query, 1), shuffle by key, reduce sums).
(c) Limited memory, approximate answers are fine: heavy hitters with a Count-Min Sketch plus a size-k heap, or the
    Misra-Gries / Space-Saving algorithm with O(k) counters; discuss the error guarantees.
(d) Only the last hour counts (sliding window): keep events in a queue, decrement counts as they expire.
Calibration (L4): Strong Hire = asks about ties and k = 0 unprompted, hash map plus size-k heap or bucket sort with
correct O(n log k) or O(n) analysis, clean F1 with a correct tie comparator, solid answers to (a) and (b) including the
sharding pitfall. Hire = correct base with good complexity after at most one nudge, fixes F2-type tie bugs when shown,
reasonable streaming answer. Leaning Hire = sorts everything without improving it, or needs hints on the heap
comparator; F1 partly done. Leaning No Hire = bugs (T3, T4) not fixed, unclear complexity. No Hire or below = no
working base solution."""


BASE_NAMES = {"topkvideos", "topkfrequent", "topkfrequentelements", "topk", "mostwatched", "solve"}
FOLLOWUP_NAMES = {"topkqueries", "topkfrequentwords", "topkwords", "topkfrequentqueries", "topkquery"}


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 2)]
    exact = [c for c in cands if _norm(c[0]) in (FOLLOWUP_NAMES if followup else BASE_NAMES)]
    is_f = [any(k in _norm(label) for k in WORDISH) for label, _ in cands]
    pool = [c for c, d in zip(cands, is_f) if d == followup]
    if followup:
        # Otherwise e.g. top_k2: the last function with the same signature.
        hit = exact[-1] if exact else pool[-1] if pool else cands[-1] if len(cands) >= 2 else None
    else:
        # The first plausible one: a top_k2 written for the follow-up comes after it.
        tops = [c for c in pool if "top" in _norm(c[0])]
        hit = exact[0] if exact else tops[0] if tops else pool[0] if pool else None
    if hit is None:
        raise EntryNotFound("no " + ("follow-up function (top_k_queries)" if followup
                                     else "function taking (views, k)") + " found")
    return hit[1], hit[0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        if t["scope"] == "followup":
            return _pick(ns, True)[0](list(t["queries"]), t["k"])
        return fn(list(t["views"]), t["k"])
    run.label = label
    return run


CPP = {"base": {"params": ["vec", "int"], "returns": "vec",
                "names": ["top_k_videos", "topKVideos", "topKFrequent", "top_k_frequent", "topK", "top_k", "solve"]},
       "followup": {"params": ["svec", "int"], "returns": "svec",
                    "names": ["top_k_queries", "topKQueries", "topKFrequentWords", "topKWords", "top_k_words"]}}


def cpp_args(t):
    return [t["queries"], t["k"]] if t["scope"] == "followup" else [t["views"], t["k"]]


def check(got, t):
    if t["scope"] == "followup":
        try:
            res = [str(x) for x in got]
        except TypeError:
            return False, f"returned {short(got)}; expected a list of queries"
        if res == t["expected"]:
            return True, f"{len(res)} queries"
        return False, f"returned {short(res, 100)}, expected {short(t['expected'], 100)}"
    try:
        res = [int(x) for x in got]
    except (TypeError, ValueError):
        return False, f"returned {short(got)}; expected a list of IDs"
    if valid_top_k(t["views"], t["k"], res):
        return True, f"{len(res)} IDs"
    return False, f"returned {short(sorted(res), 100)}; a correct answer is {short(sorted(t['expected']), 100)}"


def hidden_tests():
    tests = []

    def add(label, views, k, timeout=10, cpp_timeout=2):
        tests.append({"label": label, "scope": "base", "views": views, "k": k, "expected": reference(views, k),
                      "timeout": timeout, "cpp_timeout": cpp_timeout})

    def add2(label, queries, k, timeout=10, cpp_timeout=2):
        tests.append({"label": label, "scope": "followup", "queries": queries, "k": k,
                      "expected": reference_words(queries, k), "timeout": timeout, "cpp_timeout": cpp_timeout})

    add("example from the statement", *EXAMPLE)
    for c in CASES:
        if c["id"] in ("T1", "T2", "T3", "T4", "T5"):
            ns = {}
            exec(c["doc"], {}, ns)
            add(c["label"], ns["views"], ns["k"])
    add("single view", [42], 1)
    add("k = 0 with one view", [42], 0)
    add("every count different", [1, 2, 2, 3, 3, 3, 4, 4, 4, 4], 2)
    add("ties everywhere", [5, 6, 7, 5, 6, 7, 8], 2)
    rng = random.Random(347)
    for i in range(150):
        n = rng.randint(1, 14)
        views = [rng.randint(-3, 6) for _ in range(n)]
        add(f"random n={n} #{i + 1}", views, rng.randint(0, len(set(views))))
    add("large: 1,000,000 different IDs, k = 1,000,000", rng.sample(range(-10 ** 9, 10 ** 9), 10 ** 6), 10 ** 6,
        cpp_timeout=3)
    add("large: 100,000 views of 1,000 IDs, k = 10", [rng.randint(1, 1000) for _ in range(100000)], 10, cpp_timeout=3)
    add("large: one ID watched 100,000 times", [7] * 100000, 1, cpp_timeout=3)

    words = ["maps", "mail", "drive", "chrome", "photos", "play", "news", "pay", "meet", "docs"]
    add2("follow-up: example", ["maps", "mail", "maps", "drive", "mail", "chrome"], 3)
    for c in CASES:
        if c["id"] in ("F2", "F3", "F4"):
            ns = {}
            exec(c["doc"], {}, ns)
            add2("follow-up: " + c["label"].replace("follow-up: ", ""), ns["queries"], ns["k"])
    add2("follow-up: all counts equal", ["c", "b", "a", "d"], 3)
    for i in range(40):
        n = rng.randint(1, 12)
        qs = [rng.choice(words[:rng.randint(2, 10)]) for _ in range(n)]
        add2(f"follow-up: random n={n} #{i + 1}", qs, rng.randint(0, len(set(qs))))
    vocab = ["".join(rng.choice("abcdefghij") for _ in range(rng.randint(1, 8))) for _ in range(5000)]
    add2("follow-up large: 100,000 queries over 5,000 words, k = 100",
         [rng.choice(vocab) for _ in range(100000)], 100, cpp_timeout=3)
    return tests

"""Merge Google company-tag data with LeetCode metadata, classify patterns, estimate difficulty."""
import csv
import json
import re
import sys
import statistics as st
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT / "out"

# Ordered ladder of patterns: (key, name, stage, recognize-when cues, core idea)
PATTERNS = [
    ("P01", "Arrays & Hashing", 1,
     "Counting, duplicates, 'find a pair/group by key', need O(1) lookups.",
     "Trade space for time with a hash map/set; sort when order helps."),
    ("P02", "Two Pointers", 1,
     "Sorted input, pairs/triplets to a target, palindromes, in-place partitioning.",
     "Move pointers from both ends (or fast/slow) based on a comparison."),
    ("P03", "Sliding Window", 1,
     "Longest/shortest/count of a contiguous subarray or substring under a constraint.",
     "Grow the right edge, shrink the left while invalid; keep window state in a map."),
    ("P04", "Prefix Sum", 1,
     "Subarray sum equals K, many range-sum queries, running balance of counts.",
     "Store prefix sums (often in a hash map) so any range is a difference of two prefixes."),
    ("P05", "Strings, Matrix & Simulation", 1,
     "Parsing/formatting text, step-by-step rules, walking a grid without graph search.",
     "Careful implementation: small helpers, explicit edge cases, dry-run on examples."),
    ("P06", "Stack & Monotonic Stack", 1,
     "Matching brackets, nested structures, 'next greater/smaller', histogram areas.",
     "Keep the stack monotonic; pop while the current item breaks the order."),
    ("P07", "Binary Search", 1,
     "Sorted data, O(log n) required, or 'minimum X such that it is feasible'.",
     "Search over indices or over the answer space with a monotonic feasibility check."),
    ("P08", "Linked List", 1,
     "Pointer surgery: reverse, merge, reorder, detect a cycle, find the middle.",
     "Dummy head + fast/slow pointers + in-place reversal."),
    ("P09", "Trees (DFS/BFS/BST)", 2,
     "Binary tree or BST: paths, depths, LCA, views, serialize/deserialize.",
     "Recursion that returns info upward; BFS level by level; BST in-order is sorted."),
    ("P10", "Heap / Priority Queue", 2,
     "'k largest/closest', merge k sorted things, running median, schedule by priority.",
     "Keep a heap of size k; two heaps for medians; lazy deletion when needed."),
    ("P11", "Intervals & Sweep Line", 2,
     "Intervals, meetings, bookings, overlaps, events happening over time.",
     "Sort by start (or end) and merge; sweep +1/-1 events in time order."),
    ("P12", "Greedy", 2,
     "'Minimum number of X', a local choice that never hurts, sort-then-commit.",
     "Sort by the right key and commit; justify with an exchange argument."),
    ("P13", "Backtracking", 2,
     "'Return all combinations/permutations/subsets', constraint puzzles, n <= ~20.",
     "Choose, explore, un-choose; prune as early as possible."),
    ("P14", "Tries", 2,
     "Prefix lookups, word dictionaries, autocomplete, bitwise-XOR maximisation.",
     "Tree of characters (or bits) with end-of-word flags and counts at nodes."),
    ("P15", "Graphs: BFS/DFS & Grids", 3,
     "Islands, connected components, flood fill, fewest steps in an unweighted graph.",
     "Adjacency list + visited set; BFS for shortest steps, multi-source BFS for spreads."),
    ("P16", "Union-Find", 3,
     "Dynamic connectivity, merging groups, redundant edges, 'are A and B connected?'.",
     "Disjoint set union with path compression and union by rank/size."),
    ("P17", "Topological Sort", 3,
     "Prerequisites, build/task ordering, detecting cycles in a directed graph.",
     "Kahn's algorithm (in-degree queue) or DFS post-order."),
    ("P18", "Shortest Paths & Advanced Graphs", 3,
     "Weighted edges, minimum cost/time, 'within k stops', MST, bridges, SCC.",
     "Dijkstra with a heap, Bellman-Ford, 0-1 BFS, Kruskal/Prim, Tarjan."),
    ("P19", "DP I: 1-D", 4,
     "'Number of ways' or best value over a sequence with a choice at each step.",
     "Define dp[i]; derive it from earlier states; memoize first, then tabulate."),
    ("P20", "DP II: 2-D, Strings & Knapsack", 4,
     "Two sequences (edit distance, LCS), grid paths, capacity/subset-sum choices.",
     "dp[i][j] over prefixes, or over (item, capacity); roll arrays to save memory."),
    ("P21", "DP III: Advanced", 4,
     "n <= 20 (bitmask), interval merging, digit counting, DP on trees/graphs.",
     "Choose the state carefully; speed up transitions with deques, BITs, or binary search."),
    ("P22", "Design & OOP", 5,
     "'Implement class X supporting ...' with complexity targets (LRU, iterators, stores).",
     "Combine hash maps with lists, heaps or trees so every operation hits its target."),
    ("P23", "Math, Geometry & Game Theory", 5,
     "Modulo arithmetic, gcd/primes, counting arrangements, coordinates, two-player games.",
     "Find the formula or invariant; watch overflow and floating-point precision."),
    ("P24", "Bit Manipulation", 5,
     "XOR tricks, subsets as bitmasks, powers of two, counting set bits.",
     "Use &, |, ^ and shifts; treat each bit independently."),
    ("P25", "Advanced DS & String Algorithms", 5,
     "Range query + update, 'count smaller after self', ordered sets, substring search.",
     "Segment tree / Fenwick tree / ordered map; KMP, Z-function, rolling hash."),
    ("P26", "SQL, Concurrency, Shell, JS & Pandas", 6,
     "Not part of the coding-interview ladder.",
     "Practise separately if your role needs it."),
]
PNAME = {k: n for k, n, *_ in PATTERNS}

NEETCODE_MAP = {
    "Arrays & Hashing": "P01", "Two Pointers": "P02", "Sliding Window": "P03", "Stack": "P06",
    "Binary Search": "P07", "Linked List": "P08", "Trees": "P09", "Tries": "P14",
    "Heap / Priority Queue": "P10", "Backtracking": "P13", "Graphs": "P15", "Advanced Graphs": "P18",
    "1-D Dynamic Programming": "P19", "2-D Dynamic Programming": "P20", "Greedy": "P12",
    "Intervals": "P11", "Math & Geometry": "P23", "Bit Manipulation": "P24",
}

RUNGS = [
    ("R1", "Warm-up", 0, 1300),
    ("R2", "Foundations", 1300, 1500),
    ("R3", "Core", 1500, 1700),
    ("R4", "Interview-ready (L4 bar)", 1700, 1900),
    ("R5", "Strong (L4+ / L5 bar)", 1900, 2100),
    ("R6", "Hard (L5)", 2100, 2300),
    ("R7", "Stretch", 2300, 10_000),
]

INTERVAL_TITLE = re.compile(r"interval|meeting|calendar|booking|overlap|schedul|range module", re.I)
ADV_DS = ("segment-tree", "binary-indexed-tree", "suffix-array", "string-matching", "rolling-hash",
          "hash-function", "knuth-morris-pratt-algorithm", "z-algorithm", "treap",
          "manacher-algorithm", "boyer-moore-string-search-algorithm", "suffix-automaton", "suffix-tree",
          "aho-corasick-algorithm", "sqrt-decomposition", "range-minimum-maximum-query", "cartesian-tree",
          "splay-tree", "k-d-tree", "lyndon-factorization")
ADV_GRAPH = ("shortest-path", "dijkstra", "minimum-spanning-tree", "eulerian-circuit", "eulerian-path",
             "semi-eulerian-graph", "eulerian-graph", "strongly-connected-component", "biconnected-component",
             "kosarajus-algorithm", "tarjans-scc-algorithm", "bellman-ford-algorithm", "floyd-warshall-algorithm",
             "prims-algorithm", "kruskals-algorithm", "boruvkas-algorithm", "0-1-bfs", "flow-network",
             "minimum-cost-flow", "maximum-flow", "maximum-matching", "edmonds-karp-algorithm", "dinics-algorithm",
             "hungarian-algorithm", "matching-graph", "bridge-graph", "articulation-point",
             "k-shortest-path", "successive-shortest-path-algorithm", "minimum-cut", "push-relabel-algorithm",
             "mpm-algorithm", "planar-graph")
DP_TAGS = ("dynamic-programming", "memoization", "knapsack-problem", "0-1-knapsack", "complete-knapsack",
           "mixed-knapsack", "longest-increasing-subsequence", "longest-common-subsequence",
           "digit-dp", "bitmask-dp", "interval-dp", "unbounded-knapsack")
TOPK_TITLE = re.compile(r"\btop k\b|\bk (?:most|closest|largest|smallest|frequent)|\bkth\b", re.I)
MATH_TAGS = ("math", "geometry", "number-theory", "combinatorics", "probability-and-statistics", "game-theory",
             "brainteaser", "minimax-algorithm", "greatest-common-divisor", "euclidean-algorithm", "zero-sum-game",
             "randomized", "reservoir-sampling", "rejection-sampling", "prime-factorization",
             "fermats-little-theorem", "primality-test", "sieve-theory", "pigeonhole-principle",
             "least-common-multiple", "linear-algebra", "prime-number-sieve", "bezouts-lemma",
             "extended-euclidean-algorithm", "nim-game", "sprague-grundy-theorem", "impartial-game",
             "eulers-totient-function", "eulers-theorem", "inclusion-exclusion-principle", "polygons",
             "convex-hull", "minimum-enclosing-circle", "triangulation", "newtons-method")
DP2_TITLE = re.compile(r"distance|common|interleav|match|wildcard|regular expression|distinct subseq|"
                       r"two strings|unique paths|minimum path|maximal square|dungeon|cherry|knapsack|"
                       r"partition|coin change|target sum|ones and zeroes", re.I)


def _has(tags, *names):
    return any(n in tags for n in names)


def classify(tags, title, difficulty, rating, pid):
    t = set(tags)
    if not t:
        if 2600 <= pid <= 2900:
            return "P26"
        if re.search(r"tree", title, re.I):
            return "P09"
        return "P01"
    if _has(t, "database", "concurrency", "shell"):
        return "P26"
    is_dp = _has(t, *DP_TAGS)
    if (INTERVAL_TITLE.search(title) or _has(t, "sweep-line", "line-sweep")) and not is_dp:
        return "P11"
    if _has(t, *ADV_DS):
        return "P25"
    if _has(t, *ADV_GRAPH):
        return "P18"
    if _has(t, "topological-sort"):
        return "P17"
    if _has(t, "bipartite-graph", "graph-coloring") or \
            (is_dp and _has(t, "breadth-first-search") and _has(t, "matrix")):
        return "P15"
    if _has(t, "union-find"):
        if _has(t, "matrix") and _has(t, "depth-first-search", "breadth-first-search"):
            return "P15"
        return "P16"
    if is_dp and _has(t, "tree", "binary-tree", "dp-on-trees") and rating < 1800:
        return "P09"
    if is_dp:
        if _has(t, "bitmask", "dp-on-trees", "digit-dp", "interval-dp", "bitmask-dp", "tree", "binary-tree",
                "graph", "monotonic-queue", "divide-and-conquer", "meet-in-the-middle") or rating >= 2300:
            return "P21"
        if _has(t, "matrix", "knapsack-problem", "0-1-knapsack", "complete-knapsack", "mixed-knapsack",
                "longest-common-subsequence", "unbounded-knapsack") or DP2_TITLE.search(title):
            return "P20"
        return "P19"
    if _has(t, "heap-priority-queue") and TOPK_TITLE.search(title):
        return "P10"
    if _has(t, "trie"):
        return "P14"
    if _has(t, "monotonic-stack", "monotonic-queue"):
        return "P06"
    if _has(t, "sliding-window"):
        return "P03"
    if _has(t, "backtracking", "algorithm-x", "dancing-links"):
        return "P13"
    if _has(t, "line-sweep", "sweep-line") or (INTERVAL_TITLE.search(title) and _has(t, "sorting", "greedy", "heap-priority-queue", "ordered-set", "prefix-sum", "array")):
        return "P11"
    if _has(t, "heap-priority-queue"):
        return "P10"
    if _has(t, "tree", "binary-tree", "binary-search-tree", "lowest-common-ancestor"):
        return "P09"
    if _has(t, "graph", "breadth-first-search", "depth-first-search", "directed-acyclic-graph",
            "bipartite-graph", "bidirectional-search", "graph-theory", "graph-coloring"):
        return "P15"
    if _has(t, "binary-search", "ternary-search"):
        return "P07"
    if _has(t, "design", "data-stream", "iterator"):
        return "P22"
    if _has(t, "linked-list", "doubly-linked-list"):
        return "P08"
    if _has(t, "two-pointers"):
        return "P02"
    if _has(t, "prefix-sum"):
        return "P04"
    if _has(t, "greedy"):
        return "P12"
    if _has(t, "stack", "bracket-sequences"):
        return "P06"
    if _has(t, "bit-manipulation", "bitmask"):
        return "P24"
    if _has(t, *MATH_TAGS):
        return "P23"
    if _has(t, "string", "simulation", "matrix", "interactive"):
        return "P05"
    return "P01"


def rung_of(rating):
    for key, _, lo, hi in RUNGS:
        if lo <= rating < hi:
            return key
    return RUNGS[-1][0]


def slug_of(url):
    return url.rstrip("/").split("/problems/")[-1].split("/")[0]


def load():
    if not (DATA / "gh_All.csv").exists():
        sys.exit("dsa_ladder/data/gh_All.csv is missing: run python3 scripts/fetch_data.py csv first")
    meta = json.load(open(DATA / "lc_problems_meta.json"))
    cols = meta["cols"]
    lc = {r[1]: dict(zip(cols, r)) for r in meta["rows"]}
    zr = {z["TitleSlug"]: z["Rating"] for z in json.load(open(DATA / "zerotrac_ratings.json"))}
    nc = {x["link"].strip("/"): x for x in json.load(open(DATA / "neetcode_site.json")) if x.get("pattern") in NEETCODE_MAP}

    # Linear fit rating ~ acRate per difficulty over every problem that has a contest rating.
    fit = {}
    for d in ("EASY", "MEDIUM", "HARD"):
        xs = [(lc[s]["acRate"], zr[s]) for s in lc if s in zr and lc[s]["difficulty"] == d]
        mx = st.mean(x for x, _ in xs)
        my = st.mean(y for _, y in xs)
        b = sum((x - mx) * (y - my) for x, y in xs) / sum((x - mx) ** 2 for x, _ in xs)
        fit[d] = (my - b * mx, b)

    def recency(name):
        return {slug_of(r["Link"]) for r in csv.DictReader(open(DATA / f"gh_{name}.csv"))}

    r30, r90, r180 = recency("Thirty_Days"), recency("Three_Months"), recency("Six_Months")

    probs = []
    for row in csv.DictReader(open(DATA / "gh_All.csv")):
        s = slug_of(row["Link"])
        m = lc[s]
        tags = [t for t in m["tags"].split("|") if t]
        if s in zr:
            rating, est = zr[s], False
        else:
            a, b = fit[m["difficulty"]]
            rating, est = a + b * m["acRate"], True
        pid = int(m["id"])
        pat = classify(tags, m["title"], m["difficulty"], rating, pid)
        ncx = nc.get(s)
        if ncx:
            npat = NEETCODE_MAP[ncx["pattern"]]
            keep_rule = (npat in ("P15", "P18") and pat in ("P15", "P16", "P17", "P18")) or \
                        (npat == "P20" and pat == "P21") or pat == "P26" or \
                        (npat == "P01" and pat in ("P02", "P04", "P05", "P06", "P22"))
            if npat == "P08" and "design" in tags:
                pat = "P22"
            elif npat == "P15" and pat == "P16" and "matrix" in tags:
                pat = "P15"
            elif not keep_rule:
                pat = npat
        probs.append({
            "id": pid, "slug": s, "title": m["title"], "difficulty": m["difficulty"].title(),
            "acRate": m["acRate"], "paid": bool(m["paidOnly"]), "status": m["status"],
            "tags": tags, "freq": float(row["Frequency"] or 0), "rating": round(rating), "est": est,
            "pattern": pat, "rung": rung_of(rating),
            "r30": s in r30, "r90": s in r90, "r180": s in r180,
            "nc150": bool(ncx and ncx.get("neetcode150")), "blind75": bool(ncx and ncx.get("blind75")),
            "freeLink": (ncx or {}).get("freeLink"),
        })
    return probs, lc, zr, fit


def all_problems():
    """slug -> problem dict for every LeetCode problem; Google-tagged ones carry Google fields."""
    probs, lc, zr, fit = load()
    out = {p["slug"]: p for p in probs}
    for s, m in lc.items():
        if s in out:
            continue
        tags = [t for t in m["tags"].split("|") if t]
        if s in zr:
            rating, est = zr[s], False
        else:
            a, b = fit[m["difficulty"]]
            rating, est = a + b * m["acRate"], True
        pid = int(m["id"])
        out[s] = {"id": pid, "slug": s, "title": m["title"], "difficulty": m["difficulty"].title(),
                  "acRate": m["acRate"], "paid": bool(m["paidOnly"]), "status": m["status"], "tags": tags,
                  "freq": 0.0, "rating": round(rating), "est": est,
                  "pattern": classify(tags, m["title"], m["difficulty"], rating, pid), "rung": rung_of(rating),
                  "r30": False, "r90": False, "r180": False, "nc150": False, "blind75": False, "freeLink": None,
                  "google": False}
    for p in probs:
        p["google"] = True
    return out


if __name__ == "__main__":
    import collections
    OUT.mkdir(exist_ok=True)
    probs, lc, zr, fit = load()
    json.dump(probs, open(OUT / "google_problems.json", "w"), indent=0)
    print(len(probs), "problems")
    print(collections.Counter(p["rung"] for p in probs))
    c = collections.Counter(p["pattern"] for p in probs)
    for k, n, *_ in PATTERNS:
        print(k, n, c[k])

"""Certain ranks. Real Google L4 question, reported twice (June 2025 compilation; India L4, Aug 2025;
leetcode.com/discuss/post/7126128)."""
import itertools
import random
from collections import deque

from .common import find_function, short

ID = "ranks"
TITLE = "Certain ranks"
LEVELS = ["L4", "L5"]
TOPIC = "Graphs: reachability"
SOURCE = "Google L4 DSA round, India, Aug 2025 (leetcode.com/discuss/post/7126128); also June 2025"

STATEMENT = """Problem: Certain ranks

There are n chess players numbered 1 to n. Each player has a distinct rank from 1 (best) to n (worst),
and the better-ranked player always wins. We don't know the ranks, but we know the results of
some games: (a, b) means player a beat player b.

Return every player whose rank can be determined for sure, together with that rank.

Example: n = 5, results = [(4, 3), (4, 2), (3, 2), (1, 2), (2, 5)]
Output: [(2, 4), (5, 5)]
(Players 1, 3 and 4 are better than player 2 and player 5 is worse, so player 2 must be rank 4.)

Implement: certain_ranks(n, results) -> list of (player, rank), sorted by player
C++: vector<pair<int, int>> certain_ranks(int n, vector<pair<int, int>>& results)"""

EXAMPLE = (5, [(4, 3), (4, 2), (3, 2), (1, 2), (2, 5)])


def reference(n, results):
    out_adj = [[] for _ in range(n + 1)]
    in_adj = [[] for _ in range(n + 1)]
    for a, b in set(results):
        out_adj[a].append(b)
        in_adj[b].append(a)

    def reach(src, adj):
        seen = bytearray(n + 1)
        seen[src] = 1
        q, cnt = deque([src]), 0
        while q:
            for v in adj[q.popleft()]:
                if not seen[v]:
                    seen[v] = 1
                    cnt += 1
                    q.append(v)
        return cnt

    res = []
    for p in range(1, n + 1):
        better = reach(p, in_adj)
        worse = reach(p, out_adj)
        if better + worse == n - 1:
            res.append((p, better + 1))
    return res


def brute(n, results):
    possible = {p: set() for p in range(1, n + 1)}
    for order in itertools.permutations(range(1, n + 1)):
        rank = {p: i + 1 for i, p in enumerate(order)}
        if all(rank[a] < rank[b] for a, b in results):
            for p in order:
                possible[p].add(rank[p])
    return [(p, next(iter(r))) for p, r in possible.items() if len(r) == 1]


def _case(cid, label, n, results, catches):
    return {"id": cid, "label": label, "expected": str(reference(n, results)), "catches": catches,
            "doc": f"n = {n}\nresults = {results}"}


CASES = [
    _case("R1", "one player, no games", 1, [], "forgetting that a lone player is trivially rank 1"),
    _case("R2", "no games at all", 3, [], "returning every player or crashing on empty results"),
    _case("R3", "a chain", 4, [(1, 2), (2, 3), (3, 4)], "counting only direct wins/losses instead of transitive ones"),
    _case("R4", "the same result twice", 2, [(2, 1), (2, 1)], "counting games instead of distinct players"),
    _case("R5", "a diamond", 4, [(1, 2), (1, 3), (2, 4), (3, 4)],
          "counting paths instead of players: player 4 is reachable from 1 in two ways"),
    _case("R6", "a player who never played", 3, [(1, 2)], "players missing from results; nobody is determined"),
    _case("R7", "two separate groups", 6, [(1, 2), (2, 3), (4, 5), (5, 6)], "assuming the graph is connected"),
]
CASES.append({"id": "R8", "label": "1000 players, 10,000 results", "expected": "(performance discussion)",
              "catches": "O(n^3) or recomputing reachability repeatedly; recursion depth on a long chain",
              "doc": "n = 1000, results = 10,000 games consistent with some ranking"})

SPEC = """Clarifications (reveal only when asked):
- Results are consistent (they never contradict each other) unless follow-up (a). The same pair can appear more than once.
- Some players may not appear in any result. No one plays themselves.
- n up to 1000, up to 10^4 results. Players are numbered 1..n.
- Output: list of (player, rank) sorted by player (a dict {player: rank} is also fine). Empty list if none.
- C++: results as vector<pair<int, int>> or vector<vector<int>>; he may return vector<pair<int, int>>,
  vector<vector<int>> or map<int, int> (the hidden tests take any of them, free function or Solution method).
Key insight: a player's rank is fixed exactly when every other player is known to be better or worse:
(#players that can reach p in the win graph) + (#players p can reach) == n - 1. Then rank = (#better) + 1.
Reference: for each player BFS/DFS on the win graph (worse players) and on the reversed graph (better players).
O(n * (n + m)) time, O(n + m) space. Counting must be of DISTINCT players (visited set per search).
Weak approaches to catch: counting direct wins only (R3); counting edges/games (R4); counting paths (R5, double counting);
recursive DFS on a 1000-long chain is fine in most languages but Python's default limit is 1000 (borderline);
recomputing reachability inside nested loops (O(n^3) or worse); missing the n = 1 case (R1).
Hint ladder: 1. "When would you be sure about a player's rank?" 2. "How many players must be known to be better or worse?"
3. "How do you find everyone a player is known to beat, directly or not?"
Follow-ups:
- (a) L4: "The results might contradict each other. Detect that." Cycle detection / topological sort.
- (b) L4/L5: "For every player, return the range of ranks still possible." [better + 1, n - worse].
- (c) L5: "n = 10^5 and m = 2 * 10^5." BFS from every node is ~10^10; discuss bitset transitive closure in topological order
  (O(n*m/64) time, n^2/8 bytes memory, chunking), and why exact counting of reachable sets is hard in general.
- (d) L5: "Results arrive one at a time; after each, report players who just became certain." Incremental reachability.
Calibration: Hire at L4 = states the better + worse == n - 1 insight, correct BFS per player with distinct counting, tests
R1/R4/R5, correct complexity. Strong Hire = fast, clean, proves why the condition is necessary and sufficient, handles (a) and
(b). Leaning No Hire = counts only direct results or double counts and can't fix it after the diamond case."""


def entry(ns):
    fn, label = find_function(ns, ["certain_ranks", "certainRanks", "determined_ranks", "find_ranks", "ranks", "solve"],
                              2, ("rank", "certain", "determin"))

    def run(t):
        return fn(t["n"], [tuple(r) for r in t["results"]])
    run.label = label
    return run


# C++: results arrive as vector<pair<int, int>> or vector<vector<int>> (each game a row {a, b}), whichever his parameter
# is; cpp_runner prints any list of pairs, rows, arrays or a map<int, int> he returns as [[player, rank], ...].
CPP = {"base": {"params": ["int", ("pairs", "grid")], "returns": "pairs",
                "require": ("rank", "certain", "determin"),
                "exclude": ("bfs", "dfs", "reach", "visit", "walk", "explore", "count", "build", "graph", "closure",
                            "better", "worse", "print", "show", "dump", "debug", "display", "helper"),
                "names": ["certain_ranks", "certainRanks", "determined_ranks", "determinedRanks", "find_ranks",
                          "findRanks", "find_certain_ranks", "findCertainRanks", "get_certain_ranks", "getCertainRanks",
                          "ranks", "solve"]}}


def cpp_args(t):
    return [t["n"], [[a, b] for a, b in t["results"]]]


def normalize(got):
    if isinstance(got, dict):
        items = list(got.items())
    else:
        try:
            items = [tuple(x) for x in got]
        except TypeError:
            return None
    try:
        return sorted((int(p), int(r)) for p, r in items)
    except (TypeError, ValueError):
        return None


def check(got, t):
    exp = sorted(t["expected"])
    norm = normalize(got)
    if norm is None:
        return False, f"returned {short(got)}; expected a list of (player, rank)"
    if norm == exp:
        return True, f"{len(exp)} players match"
    return False, f"returned {short(norm, 120)}, expected {short(exp, 120)}"


def _random_case(rng, n, m):
    order = list(range(1, n + 1))
    rng.shuffle(order)
    pos = {p: i for i, p in enumerate(order)}
    res = []
    for _ in range(m):
        a, b = rng.sample(range(1, n + 1), 2)
        res.append((a, b) if pos[a] < pos[b] else (b, a))
    return res


def hidden_tests():
    tests = []

    def add(label, n, results, timeout=10):
        tests.append({"label": label, "scope": "base", "n": n, "results": results,
                      "expected": reference(n, results), "timeout": timeout})

    add("example from the statement", *EXAMPLE)
    add("one player, no games", 1, [])
    add("no games at all", 3, [])
    add("a chain", 4, [(1, 2), (2, 3), (3, 4)])
    add("the same result twice", 2, [(2, 1), (2, 1)])
    add("a diamond", 4, [(1, 2), (1, 3), (2, 4), (3, 4)])
    add("a player who never played", 3, [(1, 2)])
    add("two separate groups", 6, [(1, 2), (2, 3), (4, 5), (5, 6)])
    add("two players", 2, [(2, 1)])
    add("reverse chain with shortcuts", 5, [(5, 4), (4, 3), (3, 2), (2, 1), (5, 1), (4, 2)])
    rng = random.Random(7126128)
    for i in range(150):
        n = rng.randint(1, 7)
        add(f"random n={n} #{i + 1}", n, _random_case(rng, n, rng.randint(0, 12)) if n > 1 else [])
    add("large: chain of 1000 players (deep recursion)", 1000, [(i, i + 1) for i in range(1, 1000)], timeout=20)
    add("large: 1000 players, 10,000 results", 1000, _random_case(rng, 1000, 10000), timeout=20)
    return tests

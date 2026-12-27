"""Escape the zombies. Real Google L5 coding round (Bengaluru, Dec 2025; leetcode.com/discuss/post/7415895)."""
import random
from collections import deque

from .common import short

ID = "zombies"
TITLE = "Escape the zombies"
LEVELS = ["L5"]
TOPIC = "Graphs: multi-source BFS + bottleneck (max-min) path"
SOURCE = "Google L5 coding round, Bengaluru, Dec 2025 (leetcode.com/discuss/post/7415895)"

STATEMENT = """Problem: Escape the zombies

You are trapped in a grid. Each cell is one of:
    'S' start    'G' gate (exit)    'Z' zombie    'W' wall    '0' open
You can move up, down, left or right, but not through walls.

Find a path from S to G that stays as far away from the zombies as possible.
Among those paths, return a shortest one, as the list of (row, col) cells from S to G.
Return an empty list if G can't be reached.

Example:
    S 0 0 Z 0 0
    0 W 0 W 0 0
    0 W 0 W W 0
    0 W 0 0 0 0
    0 0 0 W W G

Output:
    [(0,0), (1,0), (2,0), (3,0), (4,0), (4,1), (4,2), (3,2), (3,3), (3,4), (3,5), (4,5)]

Implement: escape(grid) -> list of (row, col)
C++: vector<pair<int, int>> escape(vector<vector<char>>& grid)"""

INF = 10 ** 9


def parse(rows):
    return [list(r.replace(" ", "")) for r in rows]


EXAMPLE = parse(["S00Z00", "0W0W00", "0W0WW0", "0W0000", "000WWG"])


def zombie_distance(grid):
    """Walking distance (4-directional, not through walls) from the nearest zombie to every cell, flattened."""
    R, C = len(grid), len(grid[0])
    N = R * C
    open_ = bytearray(N)
    dist = [INF] * N
    q = deque()
    for r in range(R):
        for c in range(C):
            ch = grid[r][c]
            k = r * C + c
            if ch != "W":
                open_[k] = 1
            if ch == "Z":
                dist[k] = 0
                q.append(k)
    while q:
        k = q.popleft()
        c = k % C
        nd = dist[k] + 1
        for j in (k - C, k + C, k - 1 if c else -1, k + 1 if c + 1 < C else -1):
            if 0 <= j < N and open_[j] and dist[j] == INF:
                dist[j] = nd
                q.append(j)
    return dist, open_


def _find(grid, ch):
    for r, row in enumerate(grid):
        for c, v in enumerate(row):
            if v == ch:
                return r, c
    raise ValueError(ch)


def _bfs(open_, dist, th, s, g, R, C, want_path):
    N = R * C
    if dist[s] < th or dist[g] < th:
        return None
    par = [-2] * N
    par[s] = -1
    q = deque([s])
    while q:
        k = q.popleft()
        if k == g:
            if not want_path:
                return True
            path = []
            while k != -1:
                path.append(divmod(k, C))
                k = par[k]
            return path[::-1]
        c = k % C
        for j in (k - C, k + C, k - 1 if c else -1, k + 1 if c + 1 < C else -1):
            if 0 <= j < N and open_[j] and par[j] == -2 and dist[j] >= th:
                par[j] = k
                q.append(j)
    return None


def solve(grid):
    """Return (safety, path). safety = best possible minimum zombie distance (INF if no zombie can reach the path)."""
    R, C = len(grid), len(grid[0])
    dist, open_ = zombie_distance(grid)
    s = _find(grid, "S")
    g = _find(grid, "G")
    s, g = s[0] * C + s[1], g[0] * C + g[1]
    if not _bfs(open_, dist, 0, s, g, R, C, False):
        return None, []
    vals = sorted({dist[k] for k in range(R * C) if open_[k] and dist[k] <= min(dist[s], dist[g])})
    lo, hi = 0, len(vals) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _bfs(open_, dist, vals[mid], s, g, R, C, False):
            lo = mid
        else:
            hi = mid - 1
    best = vals[lo]
    return best, _bfs(open_, dist, best, s, g, R, C, True)


def reference(grid):
    return solve(grid)[1]


def _show(grid):
    return "\n".join(" ".join(row) for row in grid)


def _case(cid, label, rows, catches, expected=None):
    grid = parse(rows)
    if expected is None:
        safety, path = solve(grid)
        if not path:
            expected = "[] (gate unreachable)"
        else:
            sv = "no zombie can reach the path" if safety >= INF else str(safety)
            expected = f"{len(path) - 1} moves with safety {sv}, e.g. {path}"
    return {"id": cid, "label": label, "expected": expected, "catches": catches, "doc": "grid =\n" + _show(grid)}


CASES = [
    _case("Z1", "no zombies", ["S00", "0W0", "00G"], "max over an empty set / infinite distances; should be a plain shortest path"),
    _case("Z2", "gate walled off", ["S0WG", "00W0"], "must return [] instead of crashing or looping"),
    _case("Z3", "a wall between you and the zombie", ["00G0", "0000", "ZWS0"],
          "Manhattan distance says the zombie is 2 away from S; walking distance is 4, so the longer route is safer"),
    _case("Z4", "the only way passes through a zombie", ["SZG"], "zombie cells are passable (safety 0); don't return []"),
    _case("Z5", "start next to a zombie", ["ZS0", "000", "00G"], "safety can't exceed 1; still a shortest path"),
    _case("Z6", "safety first, then length", ["0SW", "00Z", "00G"],
          "Dijkstra on (safety, length) labels returns 5 moves; the right answer is 3 moves (both safety 1)"),
    _case("Z7", "start next to the gate", ["SG"], "path of two cells"),
]
CASES.append({"id": "Z8", "label": "500 x 500 grid", "expected": "(performance discussion)",
              "catches": "re-running BFS for every possible safety value (O(V^2)); recursion",
              "doc": "grid = 500 x 500, 20% walls, 30 zombies"})

SPEC = """Clarifications (reveal only when asked):
- Exactly one S and one G, at different cells. Grid up to 500 x 500.
- Distance to the zombies = fewest moves for the nearest zombie to WALK to a cell (4 directions, not through walls; zombies
  can walk through S, G, open and zombie cells). Cells no zombie can reach are infinitely far.
- Zombies don't move. You may step on a zombie's cell if there is no other way (its distance is 0).
- A path's safety = the smallest zombie distance among all its cells, including S and G. First maximize safety, then
  minimize the number of moves. If several paths tie, return any one.
- Return the cells as a list of (row, col) from S to G; [] if G is unreachable even ignoring zombies.
- C++: the grid as vector<vector<char>> or vector<string>; he may return vector<pair<int, int>> or
  vector<vector<int>> (the hidden tests take either, free function or Solution method).
Reference: (1) multi-source BFS from all zombies -> dist per cell. (2) Find the best safety t*: binary search over the
distinct distance values (or over 0..max) with a BFS that only uses cells with dist >= t; alternatively a max-bottleneck
Dijkstra/union-find adding cells in decreasing dist order until S and G connect. (3) BFS shortest path from S to G using only
cells with dist >= t*, with parent pointers to rebuild the path. O(V log V) with binary search (V = cells), O(V) memory.
Traps to probe: Manhattan distance instead of walking distance (Z3); treating zombie cells as walls (Z4 returns []);
infinite/empty handling when there are no zombies (Z1); a single Dijkstra with (safety, length) labels is WRONG because the
best prefix to a cell is not always part of the best full path (Z6: gives 5 moves, answer 3); returning the safety but not
the path; forgetting that S and G themselves count toward safety; per-threshold BFS for every value from max to 0 (O(V^2)).
Hint ladder: 1. "What would you precompute about the zombies?" 2. "If I fix a safety level t, which cells can you use?"
3. "Is 'can I reach G with safety >= t' monotone in t?"
Follow-ups:
- (a) L5: "Zombies move one step per minute in every direction. Can you reach G before any zombie reaches the cells you
  walk through?" BFS for arrival times vs zombie arrival times; tie rules.
- (b) L5: "Many gates; reach any of them." Multi-target BFS.
- (c) L5: "The grid is 10^5 x 10^5 and mostly open." Memory: bitsets, process by tiles, A* with a heuristic.
- (d) L4/L5: "Return only the best safety value." Same steps without the path.
Calibration at L5: Hire = gets multi-source BFS + monotone binary search (or bottleneck method) without hints, explains why
the naive Dijkstra fails when probed with Z6, clean path reconstruction, tests Z1-Z4. Strong Hire = proactively clarifies
distance semantics, proves monotonicity, complexity crisp, discusses (a). At L4 the same solution with one hint is Hire.
Leaning No Hire = Manhattan distance without asking and no fix, or no working path reconstruction."""


def entry(ns):
    from .common import find_function
    fn, label = find_function(ns, ["escape", "escape_zombies", "safest_path", "safestPath", "find_path", "solve"], 1,
                              ("escape", "path", "zombie", "safe"))

    def run(t):
        return fn([row[:] for row in t["grid"]])
    run.label = label
    return run


# C++: the grid arrives as vector<vector<char>> or vector<string> (one string per row), whichever his parameter is;
# cpp_runner prints the path he returns (vector<pair<int, int>>, vector<vector<int>>, vector<array<int, 2>>) as
# [[row, col], ...].
CPP = {"base": {"params": [("cgrid", "svec")], "returns": "pairs",
                "require": ("escape", "path", "safe", "route"),
                "exclude": ("dist", "bfs", "reach", "can", "check", "feasib", "possible", "ok", "valid", "build",
                            "multi", "flood", "start", "locate", "print", "show", "dump", "debug", "display", "helper"),
                "names": ["escape", "escape_zombies", "escapeZombies", "safest_path", "safestPath", "find_path",
                          "findPath", "safest_shortest_path", "safestShortestPath", "shortest_safest_path",
                          "shortestSafestPath", "solve"]}}


def cpp_args(t):
    return [["".join(row) for row in t["grid"]]]


def check(got, t):
    grid = t["grid"]
    R, C = len(grid), len(grid[0])
    if t["expected_safety"] is None:
        if got is None or (hasattr(got, "__len__") and len(got) == 0):
            return True, "correctly returned an empty path"
        return False, f"returned {short(got)}; G is unreachable so [] was expected"
    try:
        path = [tuple(int(v) for v in cell) for cell in got]
    except (TypeError, ValueError):
        return False, f"returned {short(got)}; expected a list of (row, col)"
    if not path:
        return False, "returned an empty path, but G is reachable"
    if any(len(p) != 2 for p in path):
        return False, "cells must be (row, col) pairs"
    s, g = _find(grid, "S"), _find(grid, "G")
    if path[0] != s or path[-1] != g:
        return False, f"path must start at S {s} and end at G {g}; got {path[0]} ... {path[-1]}"
    for (a, b), (c, d) in zip(path, path[1:]):
        if abs(a - c) + abs(b - d) != 1:
            return False, f"illegal move {(a, b)} -> {(c, d)}"
    for r, c in path:
        if not (0 <= r < R and 0 <= c < C) or grid[r][c] == "W":
            return False, f"path goes through a wall or off the grid at {(r, c)}"
    dist = t["dist"]
    safety = min(dist[r * C + c] for r, c in path)
    exp_s, exp_len = t["expected_safety"], t["expected_moves"]
    shown = lambda v: "unreachable by zombies" if v >= INF else v
    if safety != exp_s:
        return False, f"path safety {shown(safety)}, but the best possible is {shown(exp_s)}"
    if len(path) - 1 != exp_len:
        return False, f"safe enough, but {len(path) - 1} moves; a shortest safest path has {exp_len}"
    return True, f"safety {shown(safety)}, {exp_len} moves"


def _random_grid(rng, R, C, wall_p, zombies):
    g = [["W" if rng.random() < wall_p else "0" for _ in range(C)] for _ in range(R)]
    cells = [(r, c) for r in range(R) for c in range(C)]
    picks = rng.sample(cells, 2 + zombies)
    (sr, sc), (gr, gc) = picks[0], picks[1]
    g[sr][sc], g[gr][gc] = "S", "G"
    for r, c in picks[2:]:
        g[r][c] = "Z"
    return g


def hidden_tests():
    tests = []

    def add(label, grid, timeout=10):
        safety, path = solve(grid)
        dist, _ = zombie_distance(grid)
        tests.append({"label": label, "scope": "base", "grid": grid, "dist": dist,
                      "expected_safety": safety, "expected_moves": len(path) - 1 if path else None,
                      "expected": path, "timeout": timeout})

    add("example from the statement", EXAMPLE)
    for c in CASES[:-1]:
        add(c["label"], parse(c["doc"].split("=", 1)[1].strip().splitlines()))
    add("zombie sealed in by walls", parse(["S000G", "WWWWW", "0WZW0", "0WWW0"]))
    add("gate next to a zombie", parse(["S000", "000Z", "000G"]))
    add("several zombies, narrow corridor", parse(["S0Z00", "0W0W0", "000W0", "Z0W0G"]))
    rng = random.Random(7415895)
    for i in range(160):
        R, C = rng.randint(1, 8), rng.randint(2, 8)
        if R * C < 3:
            continue
        add(f"random {R}x{C} #{i + 1}", _random_grid(rng, R, C, rng.uniform(0, 0.35), rng.randint(0, min(3, R * C - 2))))
    add("large: 500 x 500, 20% walls, 30 zombies", _random_grid(rng, 500, 500, 0.2, 30), timeout=20)
    return tests

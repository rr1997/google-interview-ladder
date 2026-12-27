"""Validate problems/zombies.py: reference vs an independent brute force (every simple path on small grids), cases,
the C++ adapter (entry choice, both grid types) and sample solutions in Python and C++ through the graders. A solution
named BUG must fail some tests (and the ones listed for it in MUST_FAIL); every other one must pass them all. Scratch
files go to tests/validators/_scratch_zombies.

    cd interview_room && python3 ../tests/validators/validate_zombies.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch_zombies")
os.makedirs(SCRATCH, exist_ok=True)
os.environ["TMPDIR"] = SCRATCH  # the runners' temp dirs and the compiler's temp files stay out of /tmp
tempfile.tempdir = SCRATCH
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import zombies as m  # noqa: E402

PROBLEMS = []


# ---------------------------------------------------------------- independent brute force
def brute(grid):
    """(best safety, fewest moves) over every simple path from S to G, or None; distances by one BFS per zombie."""
    R, C = len(grid), len(grid[0])
    cells = [(r, c) for r in range(R) for c in range(C)]
    nbrs = {(r, c): [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                     if 0 <= r + dr < R and 0 <= c + dc < C and grid[r + dr][c + dc] != "W"] for r, c in cells}
    dist = {p: m.INF for p in cells}
    for z in (p for p in cells if grid[p[0]][p[1]] == "Z"):
        seen = {z: 0}
        q = deque([z])
        while q:
            u = q.popleft()
            for v in nbrs[u]:
                if v not in seen:
                    seen[v] = seen[u] + 1
                    q.append(v)
        for p, d in seen.items():
            dist[p] = min(dist[p], d)
    s = next(p for p in cells if grid[p[0]][p[1]] == "S")
    g = next(p for p in cells if grid[p[0]][p[1]] == "G")
    best = None
    stack = [(s, dist[s], 0, {s})]
    while stack:
        u, safety, moves, on = stack.pop()
        if u == g:
            if best is None or (safety, -moves) > (best[0], -best[1]):
                best = (safety, moves)
            continue
        for v in nbrs[u]:
            if v not in on:
                stack.append((v, min(safety, dist[v]), moves + 1, on | {v}))
    return best


rng = random.Random(7415895)
checked = 0
for _ in range(600):
    R, C = rng.randint(1, 4), rng.randint(2, 4)
    if R * C < 3:
        continue
    grid = m._random_grid(rng, R, C, rng.uniform(0, 0.35), rng.randint(0, min(3, R * C - 2)))
    safety, path = m.solve(grid)
    assert brute(grid) == (None if not path else (safety, len(path) - 1)), grid
    checked += 1
print(f"reference == brute force (every simple path) on {checked} random grids up to 4 x 4")

# ---------------------------------------------------------------- cases, statement, hidden tests
assert m.reference(m.EXAMPLE) == [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (4, 1), (4, 2), (3, 2), (3, 3), (3, 4),
                                  (3, 5), (4, 5)]
want = {"Z1": "4 moves with safety no zombie", "Z2": "[] (gate unreachable)", "Z3": "4 moves with safety 4",
        "Z4": "2 moves with safety 0", "Z5": "3 moves with safety 1", "Z6": "3 moves with safety 1",
        "Z7": "1 moves with safety no zombie"}
for c in m.CASES:
    if c["id"] in want:
        assert c["expected"].startswith(want[c["id"]]), (c["id"], c["expected"])
lines = m.STATEMENT.splitlines()
i = next(k for k, s in enumerate(lines) if s.startswith("Implement:"))
assert lines[i + 1] == "C++: vector<pair<int, int>> escape(vector<vector<char>>& grid)", lines[i + 1]

t0 = time.time()
tests = m.hidden_tests()
print(f"{len(tests)} hidden tests built in {time.time() - t0:.1f}s")
assert len(tests) == 170 and all(t["scope"] == "base" for t in tests)
assert [t["label"] for t in tests] == [t["label"] for t in m.hidden_tests()]
small = [t for t in tests if len(t["grid"]) * len(t["grid"][0]) <= 16]
for t in small:
    b = brute(t["grid"])
    assert b == (None if t["expected_safety"] is None else (t["expected_safety"], t["expected_moves"])), t["label"]
print(f"expected == brute force on the {len(small)} hidden tests with at most 16 cells")
assert all(m.check(t["expected"], t)[0] for t in tests)
# What the C++ runner hands to check(): lists of [row, col], not tuples.
assert all(m.check([list(p) for p in t["expected"]], t)[0] for t in tests)
t = next(t for t in tests if t["label"] == "safety first, then length")  # Z6: 3 moves, safety 1
for bad in ([[0, 1], [0, 0], [1, 0], [2, 0], [2, 1], [2, 2]],  # safe enough but 5 moves
            [[0, 1], [1, 1], [1, 2], [2, 2]],  # 3 moves through the zombie (safety 0)
            [[0, 1], [1, 1], [2, 2]],  # a diagonal jump
            [[0, 1, 0], [1, 1, 0], [2, 1, 0], [2, 2, 0]], [[0], [1]], []):
    assert not m.check(bad, t)[0], bad
t = next(t for t in tests if t["label"] == "gate walled off")
assert m.check([], t)[0] and not m.check([[0, 0], [0, 1]], t)[0]
assert m.cpp_args(tests[0]) == [["S00Z00", "0W0W00", "0W0WW0", "0W0000", "000WWG"]]

# ---------------------------------------------------------------- C++ adapter: entry choice and grid types
print("C++ entry choice:")
PICKS = [
    ("vector<pair<int, int>> escape(vector<vector<char>>& grid) { return {}; }", "escape", ["cgrid"]),
    ("class Solution {\npublic:\n    vector<vector<int>> zombieDistances(vector<string>& grid) { return {}; }\n"
     "    vector<vector<int>> safestPath(vector<string>& grid) { return {}; }\n};", "Solution().safestPath", ["svec"]),
    ("pair<int, int> findStart(vector<vector<char>>& g) { return {}; }\n"
     "vector<array<int, 2>> run(vector<vector<char>> g) { return {}; }", "run", ["cgrid"]),
    ("vector<pair<int, int>> getPath(const std::vector<std::string>& g) { return {}; }\n"
     "vector<vector<int>> multiSourceBfs(vector<string>& g) { return {}; }", "getPath", ["svec"]),
    ("std::vector<std::vector<int>> escape(std::vector<std::vector<std::string>> grid) { return {}; }", "escape",
     ["cgrid"]),
]
for code, name, kinds in PICKS:
    f = cpp_runner._choose(cpp_runner.find_functions(code), m.CPP["base"], [])
    got = (cpp_runner._call(f), cpp_runner._resolved(m.CPP["base"], f)["params"]) if f else None
    print(f"    {name}: {'ok' if got == (name, kinds) else 'WRONG ' + repr(got)}")
    if got != (name, kinds):
        PROBLEMS.append(f"entry choice: expected {name} {kinds}, got {got}")
assert cpp_runner._choose(cpp_runner.find_functions("vector<int> escape(vector<int>& g) { return {}; }"),
                          m.CPP["base"], []) is None

# ---------------------------------------------------------------- sample solutions through the graders
PY = {
    "py multi-source BFS + binary search on the safety (correct)": '''
from collections import deque

def escape(grid):
    R, C = len(grid), len(grid[0])
    INF = float("inf")
    dist = [[INF] * C for _ in range(R)]
    q = deque()
    for r in range(R):
        for c in range(C):
            if grid[r][c] == "Z":
                dist[r][c] = 0
                q.append((r, c))
            elif grid[r][c] == "S":
                s = (r, c)
            elif grid[r][c] == "G":
                g = (r, c)
    steps = ((1, 0), (-1, 0), (0, 1), (0, -1))
    while q:
        r, c = q.popleft()
        for dr, dc in steps:
            nr, nc = r + dr, c + dc
            if 0 <= nr < R and 0 <= nc < C and grid[nr][nc] != "W" and dist[nr][nc] == INF:
                dist[nr][nc] = dist[r][c] + 1
                q.append((nr, nc))

    def path_with(t):
        if dist[s[0]][s[1]] < t or dist[g[0]][g[1]] < t:
            return []
        prev = {s: None}
        q = deque([s])
        while q:
            cur = q.popleft()
            if cur == g:
                out = []
                while cur is not None:
                    out.append(cur)
                    cur = prev[cur]
                return out[::-1]
            r, c = cur
            for dr, dc in steps:
                nxt = (r + dr, c + dc)
                if (0 <= nxt[0] < R and 0 <= nxt[1] < C and grid[nxt[0]][nxt[1]] != "W" and nxt not in prev
                        and dist[nxt[0]][nxt[1]] >= t):
                    prev[nxt] = cur
                    q.append(nxt)
        return []

    if not path_with(0):
        return []
    values = sorted({d for row in dist for d in row})
    lo, hi = 0, len(values) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if path_with(values[mid]):
            lo = mid
        else:
            hi = mid - 1
    return path_with(values[lo])
''',
    "py BUG plain shortest path (ignores the zombies)": '''
from collections import deque

def escape(grid):
    R, C = len(grid), len(grid[0])
    s = next((r, c) for r in range(R) for c in range(C) if grid[r][c] == "S")
    prev = {s: None}
    q = deque([s])
    while q:
        r, c = q.popleft()
        if grid[r][c] == "G":
            out, cur = [], (r, c)
            while cur is not None:
                out.append(cur)
                cur = prev[cur]
            return out[::-1]
        for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= nr < R and 0 <= nc < C and grid[nr][nc] != "W" and (nr, nc) not in prev:
                prev[(nr, nc)] = (r, c)
                q.append((nr, nc))
    return []
''',
}

CPP = {
    "cpp multi-source BFS + binary search, vector<vector<char>> (the statement's signature)": r'''
vector<pair<int, int>> escape(vector<vector<char>>& grid) {
    int R = grid.size(), C = grid[0].size();
    const int INF = INT_MAX;
    vector<vector<int>> dist(R, vector<int>(C, INF));
    queue<pair<int, int>> q;
    int sr = 0, sc = 0, gr = 0, gc = 0;
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++) {
            if (grid[r][c] == 'Z') {
                dist[r][c] = 0;
                q.push({r, c});
            }
            if (grid[r][c] == 'S') sr = r, sc = c;
            if (grid[r][c] == 'G') gr = r, gc = c;
        }
    int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
    while (!q.empty()) {
        auto [r, c] = q.front();
        q.pop();
        for (int k = 0; k < 4; k++) {
            int nr = r + dr[k], nc = c + dc[k];
            if (nr < 0 || nc < 0 || nr >= R || nc >= C || grid[nr][nc] == 'W' || dist[nr][nc] != INF) continue;
            dist[nr][nc] = dist[r][c] + 1;
            q.push({nr, nc});
        }
    }
    auto bfs = [&](int t) {  // a shortest path from S to G through cells with dist >= t, or {}
        vector<pair<int, int>> path;
        if (dist[sr][sc] < t || dist[gr][gc] < t) return path;
        vector<vector<pair<int, int>>> par(R, vector<pair<int, int>>(C, {-2, -2}));
        queue<pair<int, int>> bq;
        bq.push({sr, sc});
        par[sr][sc] = {-1, -1};
        while (!bq.empty()) {
            auto [r, c] = bq.front();
            bq.pop();
            if (r == gr && c == gc) break;
            for (int k = 0; k < 4; k++) {
                int nr = r + dr[k], nc = c + dc[k];
                if (nr < 0 || nc < 0 || nr >= R || nc >= C || grid[nr][nc] == 'W') continue;
                if (par[nr][nc].first != -2 || dist[nr][nc] < t) continue;
                par[nr][nc] = {r, c};
                bq.push({nr, nc});
            }
        }
        if (par[gr][gc].first == -2) return path;
        for (pair<int, int> cur = {gr, gc}; cur.first != -1; cur = par[cur.first][cur.second]) path.push_back(cur);
        reverse(path.begin(), path.end());
        return path;
    };
    if (bfs(0).empty()) return {};
    long long lo = 0, hi = min(dist[sr][sc], dist[gr][gc]);
    while (lo < hi) {
        long long mid = lo + (hi - lo + 1) / 2;
        if (!bfs((int)mid).empty()) lo = mid;
        else hi = mid - 1;
    }
    return bfs((int)lo);
}
''',
    "cpp LeetCode class, vector<string>, union-find bottleneck, vector<vector<int>> result, distance helper": r'''
class Solution {
    vector<int> parent;
    int find(int x) {
        while (parent[x] != x) x = parent[x] = parent[parent[x]];
        return x;
    }
public:
    vector<vector<int>> zombieDistances(vector<string>& grid) {  // -1: no zombie can get there
        int R = grid.size(), C = grid[0].size();
        vector<vector<int>> d(R, vector<int>(C, -1));
        deque<pair<int, int>> q;
        for (int r = 0; r < R; r++)
            for (int c = 0; c < C; c++)
                if (grid[r][c] == 'Z') d[r][c] = 0, q.push_back({r, c});
        const int dr[4] = {1, -1, 0, 0}, dc[4] = {0, 0, 1, -1};
        while (!q.empty()) {
            auto [r, c] = q.front();
            q.pop_front();
            for (int k = 0; k < 4; k++) {
                int nr = r + dr[k], nc = c + dc[k];
                if (nr >= 0 && nc >= 0 && nr < R && nc < C && grid[nr][nc] != 'W' && d[nr][nc] == -1) {
                    d[nr][nc] = d[r][c] + 1;
                    q.push_back({nr, nc});
                }
            }
        }
        return d;
    }

    vector<vector<int>> safestPath(vector<string>& grid) {
        int R = grid.size(), C = grid[0].size();
        auto d = zombieDistances(grid);
        auto key = [&](int x) { return d[x / C][x % C] < 0 ? INT_MAX : d[x / C][x % C]; };
        const int dr[4] = {1, -1, 0, 0}, dc[4] = {0, 0, 1, -1};
        int s = -1, g = -1;
        vector<int> cells;
        for (int r = 0; r < R; r++)
            for (int c = 0; c < C; c++) {
                if (grid[r][c] == 'W') continue;
                cells.push_back(r * C + c);
                if (grid[r][c] == 'S') s = r * C + c;
                if (grid[r][c] == 'G') g = r * C + c;
            }
        // Open cells from the safest down until S and G connect: the last one opened sets the best safety.
        sort(cells.begin(), cells.end(), [&](int a, int b) { return key(a) > key(b); });
        parent.resize(R * C);
        iota(parent.begin(), parent.end(), 0);
        vector<char> open(R * C, 0);
        long long best = -1;
        for (int x : cells) {
            open[x] = 1;
            for (int k = 0; k < 4; k++) {
                int nr = x / C + dr[k], nc = x % C + dc[k];
                if (nr >= 0 && nc >= 0 && nr < R && nc < C && open[nr * C + nc]) parent[find(nr * C + nc)] = find(x);
            }
            if (open[s] && open[g] && find(s) == find(g)) {
                best = key(x);
                break;
            }
        }
        if (best < 0) return {};
        vector<int> prev(R * C, -2);
        queue<int> q;
        q.push(s);
        prev[s] = -1;
        while (!q.empty() && prev[g] == -2) {
            int x = q.front();
            q.pop();
            for (int k = 0; k < 4; k++) {
                int nr = x / C + dr[k], nc = x % C + dc[k];
                if (nr < 0 || nc < 0 || nr >= R || nc >= C || grid[nr][nc] == 'W') continue;
                int y = nr * C + nc;
                if (prev[y] == -2 && key(y) >= best) {
                    prev[y] = x;
                    q.push(y);
                }
            }
        }
        vector<vector<int>> path;
        for (int x = g; x != -1; x = prev[x]) path.push_back({x / C, x % C});
        reverse(path.begin(), path.end());
        return path;
    }
};
''',
    "cpp std::, const vector<string>&, widest-path Dijkstra, array result": r'''
std::vector<std::array<int, 2>> solve(const std::vector<std::string>& g) {
    const int R = g.size(), C = g[0].size(), INF = 1e9;
    std::vector<int> d(R * C, INF), q;
    int s = 0, t = 0;
    for (int i = 0; i < R * C; i++) {
        char ch = g[i / C][i % C];
        if (ch == 'Z') d[i] = 0, q.push_back(i);
        if (ch == 'S') s = i;
        if (ch == 'G') t = i;
    }
    auto nbrs = [&](int i) {
        std::vector<int> out;
        int r = i / C, c = i % C;
        if (r > 0) out.push_back(i - C);
        if (r + 1 < R) out.push_back(i + C);
        if (c > 0) out.push_back(i - 1);
        if (c + 1 < C) out.push_back(i + 1);
        return out;
    };
    for (size_t h = 0; h < q.size(); h++)
        for (int j : nbrs(q[h]))
            if (g[j / C][j % C] != 'W' && d[j] == INF) d[j] = d[q[h]] + 1, q.push_back(j);
    std::vector<int> best(R * C, -1);  // the best smallest distance on a way from S to each cell
    std::priority_queue<std::pair<int, int>> pq;
    best[s] = d[s];
    pq.push({d[s], s});
    while (!pq.empty()) {
        auto [w, i] = pq.top();
        pq.pop();
        if (w < best[i]) continue;
        for (int j : nbrs(i)) {
            if (g[j / C][j % C] == 'W') continue;
            int nw = std::min(w, d[j]);
            if (nw > best[j]) best[j] = nw, pq.push({nw, j});
        }
    }
    if (best[t] < 0) return {};
    std::vector<int> prev(R * C, -2), bq = {s};
    prev[s] = -1;
    for (size_t h = 0; h < bq.size() && prev[t] == -2; h++)
        for (int j : nbrs(bq[h]))
            if (g[j / C][j % C] != 'W' && prev[j] == -2 && d[j] >= best[t]) prev[j] = bq[h], bq.push_back(j);
    std::vector<std::array<int, 2>> path;
    for (int i = t; i != -1; i = prev[i]) path.push_back({i / C, i % C});
    std::reverse(path.begin(), path.end());
    return path;
}
''',
    "cpp BUG Manhattan distance to the nearest zombie (ignores walls)": r'''
vector<pair<int, int>> escape(vector<vector<char>>& grid) {
    int R = grid.size(), C = grid[0].size();
    vector<pair<int, int>> zs;
    int sr = 0, sc = 0, gr = 0, gc = 0;
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++) {
            if (grid[r][c] == 'Z') zs.push_back({r, c});
            if (grid[r][c] == 'S') sr = r, sc = c;
            if (grid[r][c] == 'G') gr = r, gc = c;
        }
    vector<vector<int>> dist(R, vector<int>(C, INT_MAX));
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++)
            for (auto [zr, zc] : zs) dist[r][c] = min(dist[r][c], abs(r - zr) + abs(c - zc));
    int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
    auto bfs = [&](int t) {
        vector<pair<int, int>> path;
        if (dist[sr][sc] < t || dist[gr][gc] < t) return path;
        vector<vector<pair<int, int>>> par(R, vector<pair<int, int>>(C, {-2, -2}));
        queue<pair<int, int>> q;
        q.push({sr, sc});
        par[sr][sc] = {-1, -1};
        while (!q.empty()) {
            auto [r, c] = q.front();
            q.pop();
            for (int k = 0; k < 4; k++) {
                int nr = r + dr[k], nc = c + dc[k];
                if (nr < 0 || nc < 0 || nr >= R || nc >= C || grid[nr][nc] == 'W') continue;
                if (par[nr][nc].first != -2 || dist[nr][nc] < t) continue;
                par[nr][nc] = {r, c};
                q.push({nr, nc});
            }
        }
        if (par[gr][gc].first == -2) return path;
        for (pair<int, int> cur = {gr, gc}; cur.first != -1; cur = par[cur.first][cur.second]) path.push_back(cur);
        reverse(path.begin(), path.end());
        return path;
    };
    if (bfs(0).empty()) return {};
    long long lo = 0, hi = min(dist[sr][sc], dist[gr][gc]);
    while (lo < hi) {
        long long mid = lo + (hi - lo + 1) / 2;
        if (!bfs((int)mid).empty()) lo = mid;
        else hi = mid - 1;
    }
    return bfs((int)lo);
}
''',
    "cpp BUG zombie cells treated as walls": r'''
class Solution {
public:
    vector<vector<int>> escape(vector<string>& grid) {
        int R = grid.size(), C = grid[0].size();
        vector<vector<int>> dist(R, vector<int>(C, INT_MAX));
        queue<pair<int, int>> q;
        int sr = 0, sc = 0, gr = 0, gc = 0;
        for (int r = 0; r < R; r++)
            for (int c = 0; c < C; c++) {
                if (grid[r][c] == 'Z') dist[r][c] = 0, q.push({r, c});
                if (grid[r][c] == 'S') sr = r, sc = c;
                if (grid[r][c] == 'G') gr = r, gc = c;
            }
        int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
        while (!q.empty()) {
            auto [r, c] = q.front();
            q.pop();
            for (int k = 0; k < 4; k++) {
                int nr = r + dr[k], nc = c + dc[k];
                if (nr < 0 || nc < 0 || nr >= R || nc >= C || grid[nr][nc] == 'W' || dist[nr][nc] != INT_MAX) continue;
                dist[nr][nc] = dist[r][c] + 1;
                q.push({nr, nc});
            }
        }
        // the best safety by trying every distance value from high to low; zombies' cells are never entered
        vector<int> vals;
        for (auto& row : dist) vals.insert(vals.end(), row.begin(), row.end());
        sort(vals.rbegin(), vals.rend());
        vals.erase(unique(vals.begin(), vals.end()), vals.end());
        for (int t : vals) {
            if (t > min(dist[sr][sc], dist[gr][gc])) continue;
            vector<int> from(R * C, -2);
            queue<int> bq;
            bq.push(sr * C + sc);
            from[sr * C + sc] = -1;
            while (!bq.empty()) {
                int x = bq.front();
                bq.pop();
                for (int k = 0; k < 4; k++) {
                    int nr = x / C + dr[k], nc = x % C + dc[k];
                    if (nr < 0 || nc < 0 || nr >= R || nc >= C) continue;
                    if (grid[nr][nc] == 'W' || grid[nr][nc] == 'Z' || from[nr * C + nc] != -2 || dist[nr][nc] < t)
                        continue;
                    from[nr * C + nc] = x;
                    bq.push(nr * C + nc);
                }
            }
            if (from[gr * C + gc] == -2) continue;
            vector<vector<int>> path;
            for (int x = gr * C + gc; x != -1; x = from[x]) path.push_back({x / C, x % C});
            reverse(path.begin(), path.end());
            return path;
        }
        return {};
    }
};
''',
    "cpp BUG one Dijkstra on (safety, length) labels": r'''
vector<pair<int, int>> escape(vector<vector<char>>& grid) {
    int R = grid.size(), C = grid[0].size();
    vector<int> dist(R * C, INT_MAX);
    queue<int> q;
    int s = 0, g = 0;
    for (int i = 0; i < R * C; i++) {
        if (grid[i / C][i % C] == 'Z') dist[i] = 0, q.push(i);
        if (grid[i / C][i % C] == 'S') s = i;
        if (grid[i / C][i % C] == 'G') g = i;
    }
    int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
    while (!q.empty()) {
        int x = q.front();
        q.pop();
        for (int k = 0; k < 4; k++) {
            int nr = x / C + dr[k], nc = x % C + dc[k];
            if (nr < 0 || nc < 0 || nr >= R || nc >= C || grid[nr][nc] == 'W' || dist[nr * C + nc] != INT_MAX) continue;
            dist[nr * C + nc] = dist[x] + 1;
            q.push(nr * C + nc);
        }
    }
    // label per cell: (safety, -moves), best first; each cell keeps only its best label
    vector<pair<int, int>> label(R * C, {-1, 0});
    vector<int> prev(R * C, -1);
    vector<char> done(R * C, 0);
    priority_queue<tuple<int, int, int>> pq;
    label[s] = {dist[s], 0};
    pq.push({dist[s], 0, s});
    while (!pq.empty()) {
        auto [safe, negMoves, x] = pq.top();
        pq.pop();
        if (done[x]) continue;
        done[x] = 1;
        for (int k = 0; k < 4; k++) {
            int nr = x / C + dr[k], nc = x % C + dc[k];
            if (nr < 0 || nc < 0 || nr >= R || nc >= C || grid[nr][nc] == 'W') continue;
            int y = nr * C + nc;
            pair<int, int> cand = {min(safe, dist[y]), negMoves - 1};
            if (!done[y] && cand > label[y]) {
                label[y] = cand;
                prev[y] = x;
                pq.push({cand.first, cand.second, y});
            }
        }
    }
    if (!done[g]) return {};
    vector<pair<int, int>> path;
    for (int x = g; x != s; x = prev[x]) path.push_back({x / C, x % C});
    path.push_back({s / C, s % C});
    reverse(path.begin(), path.end());
    return path;
}
''',
}

MUST_FAIL = {
    "py BUG plain shortest path (ignores the zombies)": ["a wall between you and the zombie"],
    "cpp BUG Manhattan distance to the nearest zombie (ignores walls)": ["a wall between you and the zombie"],
    "cpp BUG zombie cells treated as walls": ["the only way passes through a zombie"],
    "cpp BUG one Dijkstra on (safety, length) labels": ["safety first, then length"],
}


def expect(name, s):
    """A solution named BUG must fail at least one test (and every test MUST_FAIL lists for it); any other must pass
    every test."""
    all_pass = bool(s.get("base_total")) and s.get("base_passed") == s.get("base_total")
    failed = {r["label"] for r in s.get("results", []) if not r["passed"]}
    if "BUG" in name:
        if all_pass:
            PROBLEMS.append(f"{name}: should fail some tests but passed all")
        missed = [x for x in MUST_FAIL.get(name, []) if x not in failed]
        if missed:
            PROBLEMS.append(f"{name}: should fail {missed}")
    elif not all_pass:
        PROBLEMS.append(f"{name}: {s.get('base_passed')}/{s.get('base_total')}"
                        + (f", error={s['error']}" if s.get("error") else ""))


def show(name, s):
    print(f"{name}: entry={s.get('entry')} {s.get('base_passed')}/{s.get('base_total')}, random fails "
          f"{s.get('failed_random_count')}" + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:4]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:110]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:50]}: "
              f"{r.get('detail', '')[:60]}")


print("\nsample solutions:")
for name, src in PY.items():
    raw = evaluator.run_hidden_tests("zombies", src)
    summary = dict(evaluator.summarize(raw), results=raw.get("results", []))
    show(name, summary)
    expect(name, summary)
for name, src in CPP.items():
    raw = cpp_runner.run("zombies", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append(f"{name}: did not compile ({raw.get('error')})")
        continue
    summary = dict(evaluator.summarize(raw), results=raw["results"])
    show(name, summary)
    expect(name, summary)

shutil.rmtree(SCRATCH, ignore_errors=True)
print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

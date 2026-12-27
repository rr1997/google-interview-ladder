"""Validate problems/lakes.py: reference vs independent brute force, cases, hidden tests, the C++ adapter (statement line,
entry points, the follow-up scope) and sample solutions (Python and C++, correct and buggy) through the real graders
(harness.py via evaluator, and cpp_runner).

    cd interview_room && python3 ../tests/validators/validate_lakes.py
"""
import os
import random
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import lakes, statement_with_marker  # noqa: E402

PROBLEMS = []

# (a) reference vs brute force (the base definition: no land inside a lake), cases
rng = random.Random(8276966)
done = 0
while done < 3000:
    g = lakes._random_grid(rng)
    land = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v]
    if not land:
        continue
    start = rng.choice(land)
    if lakes.analyze(g, *start)[1]:
        continue
    assert lakes.reference(g, *start) == lakes.brute(g, *start), (g, start)
    done += 1
print("reference == brute force on 3000 random maps")
assert lakes.reference(lakes.EXAMPLE, 1, 1) == 1
assert lakes.analyze(lakes.T9, 0, 0) == (1, True) and lakes.brute(lakes.T9, 0, 0) == 0  # where the follow-up differs
for c in lakes.CASES:
    print(f"  {c['id']}: expected {c['expected'][:40]}")

# (b) hidden tests
t0 = time.time()
tests = lakes.hidden_tests()
base = [t for t in tests if t["scope"] == "base"]
follow = [t for t in tests if t["scope"] == "followup"]
print(f"{len(base)} base + {len(follow)} follow-up tests built in {time.time() - t0:.1f}s; follow-up:",
      [t["label"] for t in follow])
assert all(lakes.check(t["expected"], t)[0] for t in tests) and follow

# (c) the C++ adapter: the statement line, and the entry point among helpers with the same parameters
lines = lakes.STATEMENT.splitlines()
i = next(k for k, line in enumerate(lines) if line.startswith("Implement:"))
assert lines[i + 1] == "C++: int count_lakes(vector<vector<int>>& grid, int row, int col)", lines[i + 1]
LAYOUTS = [  # (code, the function the runner must call for both scopes)
    ("class Solution {\n    void dfs(vector<vector<int>>& g, int r, int c) {}\npublic:\n"
     "    int countLakes(vector<vector<int>>& grid, int row, int col) { return 0; }\n};\n", "Solution().countLakes"),
    ("int enclosedWater(vector<vector<int>>& grid, int r, int c) { return 0; }\n"
     "void flood(vector<vector<int>>& g, int r, int c) {}\n", "enclosedWater"),
    ("int islandSize(vector<vector<int>>& g, int r, int c) { return 0; }\n"
     "int lakesOfTheIsland(const vector<vector<int>>& g, int r, int c) { return 0; }\n"
     "int bfs(vector<vector<int>>& g, int r, int c) { return 0; }\n", "lakesOfTheIsland"),
    ("long long solve(vector<vector<int>> grid, size_t r, size_t c) { return 0; }\n"
     "int markLake(vector<vector<int>>& g, int r, int c) { return 0; }\n", "solve"),
    ("void count_lakes(vector<vector<int>>& grid, int row, int col) {}\n", "count_lakes"),
]
for code, want in LAYOUTS:
    funcs = cpp_runner.find_functions(code)
    fb = cpp_runner._choose(funcs, lakes.CPP["base"], [])
    ff = cpp_runner._choose(funcs, lakes.CPP["followup"], [fb])
    assert fb and ff is fb and cpp_runner._call(fb) == want, (code, fb, ff)
print("C++ adapter: statement line, entry points among", len(LAYOUTS),
      "layouts, the same function for the follow-up: ok")

# (d) sample solutions through the real graders
PY = {
    "py explicit-stack flood: island, then the outside, count the holes (correct)": '''
def count_lakes(grid, row, col):
    R, C = len(grid), len(grid[0])
    seen = [[0] * C for _ in range(R)]  # 1 island, 2 outside, 3 enclosed

    def flood(stack, mark, land_only):
        while stack:
            r, c = stack.pop()
            for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if 0 <= nr < R and 0 <= nc < C and not seen[nr][nc] and (not land_only or grid[nr][nc] == 1):
                    seen[nr][nc] = mark
                    stack.append((nr, nc))

    seen[row][col] = 1
    flood([(row, col)], 1, True)
    edge = []
    for r in range(R):
        for c in (range(C) if r in (0, R - 1) else (0, C - 1)):
            if not seen[r][c]:
                seen[r][c] = 2
                edge.append((r, c))
    flood(edge, 2, False)
    holes = 0
    for r in range(R):
        for c in range(C):
            if not seen[r][c]:
                holes += 1
                seen[r][c] = 3
                flood([(r, c)], 3, False)
    return holes
''',
}

CPP = {
    "cpp BFS: island, then the outside from the edge, count the holes (correct, free function)": r'''
int count_lakes(vector<vector<int>>& grid, int row, int col) {
    int R = grid.size(), C = grid[0].size();
    vector<char> mark(R * C, 0);  // 1 island, 2 outside, 3 enclosed
    const int dr[4] = {1, -1, 0, 0}, dc[4] = {0, 0, 1, -1};
    queue<int> q;
    auto bfs = [&](char m, bool landOnly) {
        while (!q.empty()) {
            int k = q.front();
            q.pop();
            int r = k / C, c = k % C;
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr < 0 || nr >= R || nc < 0 || nc >= C) continue;
                int j = nr * C + nc;
                if (mark[j] || (landOnly && grid[nr][nc] != 1)) continue;
                mark[j] = m;
                q.push(j);
            }
        }
    };
    mark[row * C + col] = 1;
    q.push(row * C + col);
    bfs(1, true);
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++)
            if ((r == 0 || r == R - 1 || c == 0 || c == C - 1) && !mark[r * C + c]) {
                mark[r * C + c] = 2;
                q.push(r * C + c);
            }
    bfs(2, false);
    int lakes = 0;
    for (int k = 0; k < R * C; k++)
        if (!mark[k]) {
            lakes++;
            mark[k] = 3;
            q.push(k);
            bfs(3, false);
        }
    return lakes;
}
''',
    "cpp label regions, count those off the edge (correct, Solution class, const grid, long long, void helper)": r'''
class Solution {
public:
    long long countLakes(const vector<vector<int>>& grid, int row, int col) {
        R = grid.size();
        C = grid[0].size();
        comp.assign(R, vector<int>(C, 0));
        markIsland(grid, row, col);
        long long lakes = 0;
        int id = 0;
        for (int r = 0; r < R; r++)
            for (int c = 0; c < C; c++)
                if (comp[r][c] == 0 && !touchesEdge(r, c, ++id)) lakes++;
        return lakes;
    }
private:
    int R = 0, C = 0;
    vector<vector<int>> comp;  // -1 the island, 0 not seen yet, k > 0 the k-th region of other cells
    bool touchesEdge(int r0, int c0, int id) {  // labels the region of (r0, c0) through every non-island cell
        vector<pair<int, int>> st{{r0, c0}};
        comp[r0][c0] = id;
        bool edge = false;
        while (!st.empty()) {
            auto [r, c] = st.back();
            st.pop_back();
            edge |= r == 0 || c == 0 || r == R - 1 || c == C - 1;
            for (auto [dr, dc] : {pair{1, 0}, pair{-1, 0}, pair{0, 1}, pair{0, -1}}) {
                int nr = r + dr, nc = c + dc;
                if (nr >= 0 && nr < R && nc >= 0 && nc < C && comp[nr][nc] == 0) {
                    comp[nr][nc] = id;
                    st.push_back({nr, nc});
                }
            }
        }
        return edge;
    }
    void markIsland(const vector<vector<int>>& g, int r0, int c0) {  // same parameters as countLakes
        vector<pair<int, int>> st{{r0, c0}};
        comp[r0][c0] = -1;
        while (!st.empty()) {
            auto [r, c] = st.back();
            st.pop_back();
            for (auto [dr, dc] : {pair{1, 0}, pair{-1, 0}, pair{0, 1}, pair{0, -1}}) {
                int nr = r + dr, nc = c + dc;
                if (nr >= 0 && nr < R && nc >= 0 && nc < C && g[nr][nc] == 1 && comp[nr][nc] == 0) {
                    comp[nr][nc] = -1;
                    st.push_back({nr, nc});
                }
            }
        }
    }
};
''',
    "cpp paint a copy of the grid with an explicit stack (correct, by value, size_t row and col)": r'''
int numLakes(vector<vector<int>> grid, size_t row, size_t col) {  // 2 island, 3 outside, 4 a counted lake
    int R = grid.size(), C = grid[0].size();
    auto paint = [&](int r0, int c0, bool landOnly, int color) {
        vector<pair<int, int>> st{{r0, c0}};
        grid[r0][c0] = color;
        const int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
        while (!st.empty()) {
            auto [r, c] = st.back();
            st.pop_back();
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr < 0 || nr >= R || nc < 0 || nc >= C) continue;
                int v = grid[nr][nc];
                if (v == 1 || (!landOnly && v == 0)) {
                    grid[nr][nc] = color;
                    st.push_back({nr, nc});
                }
            }
        }
    };
    paint(row, col, true, 2);
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++)
            if ((r == 0 || c == 0 || r == R - 1 || c == C - 1) && grid[r][c] < 2) paint(r, c, false, 3);
    int lakes = 0;
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++)
            if (grid[r][c] < 2) {
                lakes++;
                paint(r, c, false, 4);
            }
    return lakes;
}
''',
    "cpp BUG recursive DFS (overflows the stack on the 1000 x 1000 maps)": r'''
class Solution {
    int R, C;
    vector<vector<int>> mark;
    int fill(vector<vector<int>>& g, int r, int c, int v, bool landOnly) {
        if (r < 0 || r >= R || c < 0 || c >= C || mark[r][c] || (landOnly && g[r][c] != 1)) return 0;
        mark[r][c] = v;
        int size = 1;
        size += fill(g, r + 1, c, v, landOnly);
        size += fill(g, r - 1, c, v, landOnly);
        size += fill(g, r, c + 1, v, landOnly);
        size += fill(g, r, c - 1, v, landOnly);
        return size;
    }
public:
    int countLakes(vector<vector<int>>& grid, int row, int col) {
        R = grid.size();
        C = grid[0].size();
        mark.assign(R, vector<int>(C, 0));
        fill(grid, row, col, 1, true);
        for (int r = 0; r < R; r++)
            for (int c = 0; c < C; c++)
                if (r == 0 || c == 0 || r == R - 1 || c == C - 1) fill(grid, r, c, 2, false);
        int lakes = 0;
        for (int r = 0; r < R; r++)
            for (int c = 0; c < C; c++)
                if (!mark[r][c]) {
                    lakes++;
                    fill(grid, r, c, 3, false);
                }
        return lakes;
    }
};
''',
    "cpp BUG counts all water the edge cannot reach, whichever island closes it": r'''
int count_lakes(vector<vector<int>>& grid, int row, int col) {
    int R = grid.size(), C = grid[0].size();
    vector<vector<char>> seen(R, vector<char>(C, 0));
    auto flood = [&](int r0, int c0) {
        vector<pair<int, int>> st{{r0, c0}};
        seen[r0][c0] = 1;
        const int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
        while (!st.empty()) {
            auto [r, c] = st.back();
            st.pop_back();
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr >= 0 && nr < R && nc >= 0 && nc < C && grid[nr][nc] == 0 && !seen[nr][nc]) {
                    seen[nr][nc] = 1;
                    st.push_back({nr, nc});
                }
            }
        }
    };
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++)
            if ((r == 0 || c == 0 || r == R - 1 || c == C - 1) && grid[r][c] == 0 && !seen[r][c]) flood(r, c);
    int lakes = 0;
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++)
            if (grid[r][c] == 0 && !seen[r][c]) {
                lakes++;
                flood(r, c);
            }
    return lakes;
}
''',
    "cpp water regions that touch only this island (base only: BUG on the islet follow-up)": r'''
class Solution {
public:
    int countLakes(vector<vector<int>>& grid, int row, int col) {
        int R = grid.size(), C = grid[0].size();
        vector<vector<int>> id(R, vector<int>(C, 0));  // 1 this island, 2 water already looked at
        const int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
        vector<pair<int, int>> st{{row, col}};
        id[row][col] = 1;
        while (!st.empty()) {
            auto [r, c] = st.back();
            st.pop_back();
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr >= 0 && nr < R && nc >= 0 && nc < C && grid[nr][nc] == 1 && !id[nr][nc]) {
                    id[nr][nc] = 1;
                    st.push_back({nr, nc});
                }
            }
        }
        int lakes = 0;
        for (int r0 = 0; r0 < R; r0++)
            for (int c0 = 0; c0 < C; c0++) {
                if (grid[r0][c0] != 0 || id[r0][c0]) continue;
                bool lake = true;  // off the edge, and every land cell next to it is this island
                st.push_back({r0, c0});
                id[r0][c0] = 2;
                while (!st.empty()) {
                    auto [r, c] = st.back();
                    st.pop_back();
                    if (r == 0 || c == 0 || r == R - 1 || c == C - 1) lake = false;
                    for (int d = 0; d < 4; d++) {
                        int nr = r + dr[d], nc = c + dc[d];
                        if (nr < 0 || nr >= R || nc < 0 || nc >= C) continue;
                        if (grid[nr][nc] == 1) {
                            if (id[nr][nc] != 1) lake = false;
                        } else if (!id[nr][nc]) {
                            id[nr][nc] = 2;
                            st.push_back({nr, nc});
                        }
                    }
                }
                lakes += lake;
            }
        return lakes;
    }
};
''',
}

# Where each BUG must fail: (label prefix, text in the failure detail). A name with "base only" must also pass every
# base test: its only failure is the follow-up, which C++ runs on the same function, like Python.
CATCH = {
    "cpp BUG recursive DFS (overflows the stack on the 1000 x 1000 maps)": ("large: 1000 x 1000 all land", "crashed"),
    "cpp BUG counts all water the edge cannot reach, whichever island closes it": ("water closed off by two islands",
                                                                                   "returned 1, expected 0"),
    "cpp water regions that touch only this island (base only: BUG on the islet follow-up)": (
        "islet with its own lake (follow-up)", "returned 0, expected 1"),
}


def expect(name, s, raw):
    """A solution named BUG must fail at least one test (where CATCH says); any other must pass every test, the
    follow-up ones too."""
    base_ok = bool(s.get("base_total")) and s.get("base_passed") == s.get("base_total")
    follow_ok = bool(s.get("followup_total")) and s.get("followup_passed") == s.get("followup_total")
    if "BUG" not in name:
        if not (base_ok and follow_ok):
            PROBLEMS.append(f"{name}: base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
                            f"{s.get('followup_passed')}/{s.get('followup_total')}"
                            + (f", error={s['error']}" if s.get("error") else ""))
        return
    if base_ok and follow_ok:
        PROBLEMS.append(f"{name}: should fail some tests but passed all")
    if "base only" in name and not base_ok:
        PROBLEMS.append(f"{name}: should pass every base test, passed {s.get('base_passed')}/{s.get('base_total')}")
    if name in CATCH:
        label, words = CATCH[name]
        if not any(r["label"].startswith(label) and not r["passed"] and words in r.get("detail", "")
                   for r in raw.get("results", [])):
            PROBLEMS.append(f"{name}: should fail {label!r} ({words})")


def show(name, s):
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:4]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:100]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:55]}: "
              f"{r.get('detail', '')[:50]}")
    for r in [r for r in s.get("followup_results", []) if not r["passed"]][:3]:
        print(f"    FOLLOW-UP FAIL {r['label']}: {r.get('detail', '')[:100]}")


for name, src in PY.items():
    raw = evaluator.run_hidden_tests("lakes", src)
    summary = evaluator.summarize(raw)
    show(name, summary)
    expect(name, summary, raw)
for name, src in CPP.items():
    raw = cpp_runner.run("lakes", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append(f"{name}: did not compile")
        continue
    summary = evaluator.summarize(raw)
    show(name, summary)
    expect(name, summary, raw)

# end to end, as after a real interview: the doc (statement with its C++ line, then the code) through
# evaluator.run_tests_for (code extraction, language detection, runner, summary)
src = CPP["cpp BFS: island, then the outside from the edge, count the holes (correct, free function)"]
info = evaluator.run_tests_for({"problem": "lakes"}, statement_with_marker(lakes) + src)
ok = (info["language"] == "C++" and info.get("executed") and info["base_passed"] == info["base_total"] == len(base)
      and info["followup_passed"] == info["followup_total"] == len(follow))
print(f"end to end (C++): language={info['language']} entry={info.get('entry')} base "
      f"{info.get('base_passed')}/{info.get('base_total')} follow-up {info.get('followup_passed')}/"
      f"{info.get('followup_total')} =>", "as expected" if ok else "PROBLEM")
if not ok:
    PROBLEMS.append(f"end to end C++: {info.get('reason') or info.get('error')}")

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

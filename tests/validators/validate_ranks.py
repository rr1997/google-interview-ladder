"""Validate problems/ranks.py: reference vs brute force, cases, the C++ adapter (entry choice, both parameter types) and
sample solutions in Python and C++ through the graders. A solution named BUG must fail some tests (and the ones listed
for it in MUST_FAIL); every other one must pass them all. Scratch files go to tests/validators/_scratch_ranks.

    cd interview_room && python3 ../tests/validators/validate_ranks.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch_ranks")
os.makedirs(SCRATCH, exist_ok=True)
os.environ["TMPDIR"] = SCRATCH  # the runners' temp dirs and the compiler's temp files stay out of /tmp
tempfile.tempdir = SCRATCH
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import ranks as m  # noqa: E402

PROBLEMS = []

# ---------------------------------------------------------------- reference, cases, statement
rng = random.Random(7126128)
for _ in range(400):
    n = rng.randint(1, 6)
    res = m._random_case(rng, n, rng.randint(0, 10)) if n > 1 else []
    assert sorted(m.reference(n, res)) == sorted(m.brute(n, res)), (n, res)
print("reference == brute force on 400 random inputs")
assert m.reference(*m.EXAMPLE) == [(2, 4), (5, 5)] and "Output: [(2, 4), (5, 5)]" in m.STATEMENT
want = {"R1": "[(1, 1)]", "R2": "[]", "R3": "[(1, 1), (2, 2), (3, 3), (4, 4)]", "R4": "[(1, 2), (2, 1)]",
        "R5": "[(1, 1), (4, 4)]", "R6": "[]", "R7": "[]"}
assert {c["id"]: c["expected"] for c in m.CASES if c["id"] in want} == want
lines = m.STATEMENT.splitlines()
i = next(k for k, s in enumerate(lines) if s.startswith("Implement:"))
assert lines[i + 1] == "C++: vector<pair<int, int>> certain_ranks(int n, vector<pair<int, int>>& results)", lines[i + 1]

t0 = time.time()
tests = m.hidden_tests()
print(f"{len(tests)} hidden tests built in {time.time() - t0:.1f}s")
assert len(tests) == 162 and all(t["scope"] == "base" for t in tests)
assert [t["label"] for t in tests] == [t["label"] for t in m.hidden_tests()]
small = [t for t in tests if t["n"] <= 7]
assert all(sorted(t["expected"]) == sorted(m.brute(t["n"], t["results"])) for t in small)
print(f"expected == brute force on the {len(small)} hidden tests with n <= 7")
assert all(m.check(t["expected"], t)[0] for t in tests)
# What the C++ runner hands to check(): lists, not tuples (any order; a map arrives sorted by player).
assert all(m.check([list(x) for x in reversed(t["expected"])], t)[0] for t in tests)
t = tests[0]  # the statement's example: [(2, 4), (5, 5)]
for bad in ([[2, 4]], [[2, 4], [5, 5], [1, 1]], [[4, 2], [5, 5]], [[2, 4, 0], [5, 5]], [[2], [5]], [[2, 4], [2, 4]]):
    assert not m.check(bad, t)[0], bad

# ---------------------------------------------------------------- C++ adapter: entry choice and parameter types
print("C++ entry choice:")
PICKS = [
    ("vector<pair<int,int>> certain_ranks(int n, vector<pair<int,int>>& results) { return {}; }",
     "certain_ranks", ["int", "pairs"]),
    ("class Solution {\npublic:\n    vector<vector<int>> findRanks(int n, vector<vector<int>>& games) { return {}; }\n"
     "};", "Solution().findRanks", ["int", "grid"]),
    # a BFS helper with the same parameters, defined after the main function
    ("std::map<int, int> solve(long long n, const std::vector<std::pair<long long , long long> >& r) { return {}; }\n"
     "int bfs(int src, std::vector<std::vector<int>>& adj) { return 0; }", "solve", ["int", "pairs"]),
    # a graph builder and a counter with the main function's exact signature
    ("vector<vector<int>> buildGraph(int n, vector<vector<int>>& r) { return {}; }\n"
     "vector<vector<int>> getRanks(int n, vector<vector<int>>& r) { return {}; }\n"
     "int countBetter(int p, vector<vector<int>>& g) { return 0; }", "getRanks", ["int", "grid"]),
    ("int reach(int s, vector<vector<int>>& g) { return 0; }\n"
     "vector<array<int, 2>> go(int n, vector<pair<int, int>> games) { return {}; }", "go", ["int", "pairs"]),
]
for code, name, kinds in PICKS:
    f = cpp_runner._choose(cpp_runner.find_functions(code), m.CPP["base"], [])
    got = (cpp_runner._call(f), cpp_runner._resolved(m.CPP["base"], f)["params"]) if f else None
    print(f"    {name}: {'ok' if got == (name, kinds) else 'WRONG ' + repr(got)}")
    if got != (name, kinds):
        PROBLEMS.append(f"entry choice: expected {name} {kinds}, got {got}")
assert cpp_runner._choose(cpp_runner.find_functions("vector<int> f(int n, vector<int>& r) { return {}; }"),
                          m.CPP["base"], []) is None
assert m.cpp_args(tests[0]) == [5, [[4, 3], [4, 2], [3, 2], [1, 2], [2, 5]]]

# ---------------------------------------------------------------- sample solutions through the graders
PY = {
    "py BFS per player with sets (correct)": '''
from collections import defaultdict, deque

def certain_ranks(n, results):
    wins, losses = defaultdict(set), defaultdict(set)
    for a, b in results:
        wins[a].add(b)
        losses[b].add(a)

    def count(start, graph):
        seen = {start}
        q = deque([start])
        while q:
            for v in graph[q.popleft()]:
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        return len(seen) - 1

    out = []
    for p in range(1, n + 1):
        better, worse = count(p, losses), count(p, wins)
        if better + worse == n - 1:
            out.append((p, better + 1))
    return out
''',
    "py BUG direct results only": '''
def certain_ranks(n, results):
    better, worse = {}, {}
    for a, b in results:
        worse[a] = worse.get(a, 0) + 1
        better[b] = better.get(b, 0) + 1
    return [(p, better.get(p, 0) + 1) for p in range(1, n + 1) if better.get(p, 0) + worse.get(p, 0) == n - 1]
''',
}

CPP = {
    "cpp BFS per player, pairs in and out (the statement's signature)": r'''
vector<pair<int, int>> certain_ranks(int n, vector<pair<int, int>>& results) {
    vector<vector<int>> out(n + 1), in(n + 1);
    for (auto& [a, b] : results) {
        out[a].push_back(b);
        in[b].push_back(a);
    }
    auto reach = [&](int s, const vector<vector<int>>& adj) {
        vector<char> seen(n + 1, 0);
        seen[s] = 1;
        queue<int> q;
        q.push(s);
        int cnt = 0;
        while (!q.empty()) {
            int u = q.front();
            q.pop();
            for (int v : adj[u])
                if (!seen[v]) {
                    seen[v] = 1;
                    cnt++;
                    q.push(v);
                }
        }
        return cnt;
    };
    vector<pair<int, int>> res;
    for (int p = 1; p <= n; p++) {
        int better = reach(p, in), worse = reach(p, out);
        if (better + worse == n - 1) res.push_back({p, better + 1});
    }
    return res;
}
''',
    "cpp LeetCode class, vector<vector<int>> in and out, bitset closure": r'''
class Solution {
public:
    vector<vector<int>> findRanks(int n, vector<vector<int>>& results) {
        vector<bitset<1001>> beats(n + 1);
        for (auto& r : results) beats[r[0]][r[1]] = 1;
        for (int k = 1; k <= n; k++)
            for (int i = 1; i <= n; i++)
                if (beats[i][k]) beats[i] |= beats[k];
        vector<vector<int>> res;
        for (int p = 1; p <= n; p++) {
            int worse = beats[p].count(), better = 0;
            for (int q = 1; q <= n; q++) better += beats[q][p];
            if (better + worse == n - 1) res.push_back({p, better + 1});
        }
        return res;
    }
};
''',
    "cpp std::, const ref, long long n, map result, helper with the same parameters": r'''
#include <bits/stdc++.h>

int dfs(int src, std::vector<std::vector<int>>& adj) {  // players reachable from src, iteratively
    std::vector<bool> seen(adj.size(), false);
    std::vector<int> stack = {src};
    seen[src] = true;
    int cnt = 0;
    while (!stack.empty()) {
        int u = stack.back();
        stack.pop_back();
        for (int v : adj[u])
            if (!seen[v]) {
                seen[v] = true;
                cnt++;
                stack.push_back(v);
            }
    }
    return cnt;
}

std::map<int, int> solve(long long n, const std::vector<std::vector<int>>& results) {
    std::vector<std::vector<int>> down(n + 1), up(n + 1);
    for (const auto& r : results) {
        down[r[0]].push_back(r[1]);
        up[r[1]].push_back(r[0]);
    }
    std::map<int, int> rank;
    for (int p = 1; p <= n; p++) {
        int better = dfs(p, up), worse = dfs(p, down);
        if (better + worse == n - 1) rank[p] = better + 1;
    }
    return rank;
}
''',
    "cpp #define int long long, pairs by value with spaces, array result, recursion, own main": r'''
#define int long long
vector<vector<int>> g, rg;
vector<char> vis;
int walk(int u, vector<vector<int>>& adj) {
    vis[u] = 1;
    int c = 1;
    for (int v : adj[u]) if (!vis[v]) c += walk(v, adj);
    return c;
}
vector<array<int, 2>> determinedRanks(int n, vector< pair< int , int > > results) {
    g.assign(n + 1, {});
    rg.assign(n + 1, {});
    for (auto [a, b] : results) g[a].push_back(b), rg[b].push_back(a);
    vector<array<int, 2>> ans;
    for (int p = 1; p <= n; p++) {
        vis.assign(n + 1, 0);
        int worse = walk(p, g) - 1;
        vis.assign(n + 1, 0);
        int better = walk(p, rg) - 1;
        if (better + worse == n - 1) ans.push_back({p, better + 1});
    }
    return ans;
}
signed main() {
    vector<pair<int, int>> r = {{4, 3}, {4, 2}, {3, 2}, {1, 2}, {2, 5}};
    for (auto [p, k] : determinedRanks(5, r)) cout << p << " " << k << "\n";
}
''',
    "cpp BUG direct results only (counts games, not players)": r'''
vector<pair<int, int>> certain_ranks(int n, vector<pair<int, int>>& results) {
    vector<int> wins(n + 1, 0), losses(n + 1, 0);
    for (auto& [a, b] : results) {
        wins[a]++;
        losses[b]++;
    }
    vector<pair<int, int>> res;
    for (int p = 1; p <= n; p++)
        if (wins[p] + losses[p] == n - 1) res.push_back({p, losses[p] + 1});
    return res;
}
''',
    "cpp BUG counts paths (no visited set)": r'''
class Solution {
    int countFrom(int u, vector<vector<int>>& adj) {
        int c = 0;
        for (int v : adj[u]) c += 1 + countFrom(v, adj);
        return c;
    }
public:
    vector<vector<int>> certainRanks(int n, vector<vector<int>>& results) {
        vector<vector<int>> out(n + 1), in(n + 1);
        for (auto& r : results) {
            out[r[0]].push_back(r[1]);
            in[r[1]].push_back(r[0]);
        }
        vector<vector<int>> res;
        for (int p = 1; p <= n; p++) {
            int worse = countFrom(p, out), better = countFrom(p, in);
            if (better + worse == n - 1) res.push_back({p, better + 1});
        }
        return res;
    }
};
''',
    "cpp BUG only players who played (a lone player is missed)": r'''
vector<pair<int, int>> certain_ranks(int n, vector<pair<int, int>>& results) {
    map<int, vector<int>> out, in;
    set<int> players;
    for (auto& [a, b] : results) {
        out[a].push_back(b);
        in[b].push_back(a);
        players.insert(a);
        players.insert(b);
    }
    auto reach = [&](int s, map<int, vector<int>>& adj) {
        set<int> seen = {s};
        vector<int> st = {s};
        while (!st.empty()) {
            int u = st.back();
            st.pop_back();
            for (int v : adj[u])
                if (seen.insert(v).second) st.push_back(v);
        }
        return (int)seen.size() - 1;
    };
    vector<pair<int, int>> res;
    for (int p : players) {
        int better = reach(p, in), worse = reach(p, out);
        if (better + worse == n - 1) res.push_back({p, better + 1});
    }
    return res;
}
''',
}

MUST_FAIL = {
    "py BUG direct results only": ["a chain", "the same result twice"],
    "cpp BUG direct results only (counts games, not players)": ["a chain", "the same result twice"],
    "cpp BUG counts paths (no visited set)": ["a diamond", "the same result twice"],
    "cpp BUG only players who played (a lone player is missed)": ["one player, no games"],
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
    raw = evaluator.run_hidden_tests("ranks", src)
    summary = dict(evaluator.summarize(raw), results=raw.get("results", []))
    show(name, summary)
    expect(name, summary)
for name, src in CPP.items():
    raw = cpp_runner.run("ranks", src)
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

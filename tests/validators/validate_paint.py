"""Validate problems/paint.py: reference vs independent brute force, cases, hidden tests, the C++ adapter (statement line,
entry points, check()) and sample solutions (Python and C++, correct and buggy) through the real graders (harness.py via
evaluator, and cpp_runner).

    cd interview_room && python3 ../tests/validators/validate_paint.py
"""
import os
import random
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import paint, statement_with_marker  # noqa: E402

PROBLEMS = []

# (a) reference vs brute force, cases
rng = random.Random(7624444)
for _ in range(20000):
    n = rng.randint(1, 12)
    arr = [rng.randint(-5, 5) for _ in range(n)]
    qs = []
    for _ in range(rng.randint(0, 10)):
        l = rng.randrange(n)
        qs.append((l, rng.randint(l, n - 1), rng.randint(-9, 9)))
    assert paint.reference(arr, qs) == paint.brute(arr, qs), (arr, qs)
print("reference == brute force on 20000 inputs")
assert paint.reference(*paint.EXAMPLE) == [7, 7, 0, 0, 0]
assert paint.forward_skip_bug([0] * 5, [(2, 2, 3), (1, 3, 2), (0, 4, 1)]) == [1, 2, 3, 2, 1]
for c in paint.CASES:
    print(f"  {c['id']}: expected {c['expected'][:40]}")

# (b) hidden tests (all base: this question has no follow-up tests)
t0 = time.time()
tests = paint.hidden_tests()
print(f"{len(tests)} tests built in {time.time() - t0:.1f}s, large:",
      [(t["label"][:40], len(t["arr"]), len(t["queries"])) for t in tests if t["label"].startswith("large")])
assert all(t["scope"] == "base" for t in tests) and all(paint.check(t["expected"], t)[0] for t in tests)

# (c) the C++ adapter: the statement line, check() on C++ results, and the entry point among helpers
lines = paint.STATEMENT.splitlines()
i = next(k for k, line in enumerate(lines) if line.startswith("Implement:"))
assert lines[i + 1] == "C++: vector<int> apply_updates(vector<int>& arr, vector<vector<int>>& queries)", lines[i + 1]
t = next(t for t in tests if t["label"] == "example from the statement")
ok, detail = paint.check(list(t["arr"]), t)  # what a void function that took arr by value leaves behind
assert not ok and "unchanged" in detail and "vector<int>&" in detail, detail
assert paint.check([7, 7, 0, 0, 1], t) == (False, "index 4: got 1, expected 0")
LAYOUTS = [  # (code, the function the runner must call)
    ("vector<int> sweep(vector<int> arr, vector<vector<int>> queries) { return arr; }\n"
     "vector<int> brute(vector<int> arr, vector<vector<int>>& queries) { return arr; }\n", "sweep"),
    ("class Solution {\npublic:\n    vector<int> applyUpdates(vector<int>& arr, vector<vector<int>>& queries) "
     "{ return arr; }\n    void print(vector<int>& arr, vector<vector<int>>& queries) {}\n};\n",
     "Solution().applyUpdates"),
    ("int find(vector<int>& nxt, int i) { return i; }\n"
     "void apply_updates(vector<int>& arr, const vector<vector<int>>& queries) {}\n", "apply_updates"),
]
for code, want in LAYOUTS:
    f = cpp_runner._choose(cpp_runner.find_functions(code), paint.CPP["base"], [])
    assert f and cpp_runner._call(f) == want, (code, f)
print("C++ adapter: statement line, check() diagnostics, entry points among", len(LAYOUTS), "layouts: ok")

# (d) sample solutions through the real graders
PY = {
    "py backwards union-find with path halving (correct)": '''
def apply_updates(arr, queries):
    nxt = list(range(len(arr) + 1))

    def find(i):
        while nxt[i] != i:
            nxt[i] = nxt[nxt[i]]
            i = nxt[i]
        return i

    for l, r, k in reversed(queries):
        i = find(l)
        while i <= r:
            arr[i] = k
            nxt[i] = i + 1
            i = find(i + 1)
    return arr
''',
    "py BUG union-find skipping in forward order (first write wins)": '''
def apply_updates(arr, queries):
    nxt = list(range(len(arr) + 1))

    def find(i):
        while nxt[i] != i:
            nxt[i] = nxt[nxt[i]]
            i = nxt[i]
        return i

    for l, r, k in queries:
        i = find(l)
        while i <= r:
            arr[i] = k
            nxt[i] = i + 1
            i = find(i + 1)
    return arr
''',
}

CPP = {
    "cpp backwards union-find, Solution class, returns a new vector (correct)": r'''
class Solution {
    vector<int> nxt;  // nxt[i]: the first index >= i not written yet (n when none)
    int find(int i) {
        int root = i;
        while (nxt[root] != root) root = nxt[root];
        while (nxt[i] != root) { int up = nxt[i]; nxt[i] = root; i = up; }
        return root;
    }
public:
    vector<int> applyUpdates(vector<int>& arr, vector<vector<int>>& queries) {
        int n = arr.size();
        vector<int> res(arr);
        nxt.resize(n + 1);
        iota(nxt.begin(), nxt.end(), 0);
        for (int q = (int)queries.size() - 1; q >= 0; q--) {  // the last query to cover an index decides it
            int l = queries[q][0], r = queries[q][1], k = queries[q][2];
            for (int i = find(l); i <= r; i = find(i + 1)) {
                res[i] = k;
                nxt[i] = i + 1;
            }
        }
        return res;
    }
};
''',
    "cpp interval map, free function, void in place (correct)": r'''
void apply_updates(vector<int>& arr, const vector<vector<int>>& queries) {
    int n = arr.size();
    map<int, int> runs;  // start -> value; a run ends where the next one starts (or at n)
    for (int i = 0; i < n; i++) runs.emplace_hint(runs.end(), i, arr[i]);
    auto split = [&](int x) {  // make x the start of a run
        if (x >= n) return runs.end();
        auto it = prev(runs.upper_bound(x));
        if (it->first == x) return it;
        return runs.emplace_hint(next(it), x, it->second);
    };
    for (const auto& q : queries) {
        auto hi = split(q[1] + 1);
        auto lo = split(q[0]);
        runs.erase(lo, hi);
        runs.emplace(q[0], q[2]);
    }
    for (auto it = runs.begin(); it != runs.end(); ++it) {
        int end = next(it) == runs.end() ? n : next(it)->first;
        fill(arr.begin() + it->first, arr.begin() + end, it->second);
    }
}
''',
    "cpp sweep with a max-heap of query indexes, by value, a brute force after it (correct)": r'''
vector<int> sweep(vector<int> arr, vector<vector<int>> queries) {
    int n = arr.size();
    vector<vector<int>> starts(n);
    for (int j = 0; j < (int)queries.size(); j++) starts[queries[j][0]].push_back(j);
    priority_queue<int> live;  // indexes of the queries started so far; the latest on top
    for (int i = 0; i < n; i++) {
        for (int j : starts[i]) live.push(j);
        while (!live.empty() && queries[live.top()][1] < i) live.pop();  // ended: drop it when it reaches the top
        if (!live.empty()) arr[i] = queries[live.top()][2];
    }
    return arr;
}

vector<int> brute(vector<int> arr, vector<vector<int>>& queries) {  // to check small cases by hand
    for (auto& q : queries)
        for (int i = q[0]; i <= q[1]; i++) arr[i] = q[2];
    return arr;
}
''',
    "cpp BUG find() without path compression (O(n * q) on long ranges)": r'''
vector<int> apply_updates(vector<int> arr, vector<vector<int>>& queries) {
    int n = arr.size();
    vector<int> nxt(n + 1);
    for (int i = 0; i <= n; i++) nxt[i] = i;
    auto find = [&](int i) { while (nxt[i] != i) i = nxt[i]; return i; };
    for (int q = (int)queries.size() - 1; q >= 0; q--) {
        int l = queries[q][0], r = queries[q][1], k = queries[q][2];
        for (int i = find(l); i <= r; i = find(i + 1)) {
            arr[i] = k;
            nxt[i] = i + 1;
        }
    }
    return arr;
}
''',
    "cpp BUG union-find skipping in forward order (first write wins)": r'''
class Solution {
public:
    vector<int> applyUpdates(vector<int>& arr, vector<vector<int>>& queries) {
        int n = arr.size();
        vector<int> nxt(n + 1);
        iota(nxt.begin(), nxt.end(), 0);
        auto find = [&](int i) {
            while (nxt[i] != i) { nxt[i] = nxt[nxt[i]]; i = nxt[i]; }
            return i;
        };
        for (auto& q : queries)
            for (int i = find(q[0]); i <= q[1]; i = find(i + 1)) {
                arr[i] = q[2];
                nxt[i] = i + 1;
            }
        return arr;
    }
};
''',
    "cpp BUG void function that takes arr by value (the caller's array never changes)": r'''
void apply_updates(vector<int> arr, vector<vector<int>>& queries) {
    int n = arr.size();
    vector<int> nxt(n + 1);
    iota(nxt.begin(), nxt.end(), 0);
    auto find = [&](int i) {
        while (nxt[i] != i) { nxt[i] = nxt[nxt[i]]; i = nxt[i]; }
        return i;
    };
    for (int q = (int)queries.size() - 1; q >= 0; q--)
        for (int i = find(queries[q][0]); i <= queries[q][1]; i = find(i + 1)) {
            arr[i] = queries[q][2];
            nxt[i] = i + 1;
        }
}
''',
}
# Not listed: the naive O(n * q) loop written with std::fill does the long-range test's 9 x 10^9 writes in about 1.2 s
# (Apple M5), under the runner's 2 s, so the hidden tests cannot catch it in C++ (paint.SPEC says to judge the
# complexity from the code). A plain index loop takes about 2.6 s and times out.

# Where each BUG must fail: (label prefix, text in the failure detail).
CATCH = {
    "py BUG union-find skipping in forward order (first write wins)": ("each update covers the previous one", "index"),
    "cpp BUG find() without path compression (O(n * q) on long ranges)": ("large: n = q = 10^5, long ranges",
                                                                         "timed out"),
    "cpp BUG union-find skipping in forward order (first write wins)": ("each update covers the previous one", "index"),
    "cpp BUG void function that takes arr by value (the caller's array never changes)": ("example from the statement",
                                                                                          "unchanged"),
}


def expect(name, s, raw):
    """A solution named BUG must fail at least one test (where CATCH says); any other must pass every test."""
    passed_all = bool(s.get("base_total")) and s.get("base_passed") == s.get("base_total") \
        and s.get("followup_passed") == s.get("followup_total")
    if "BUG" not in name:
        if not passed_all:
            PROBLEMS.append(f"{name}: base {s.get('base_passed')}/{s.get('base_total')}"
                            + (f", error={s['error']}" if s.get("error") else ""))
        return
    if passed_all:
        PROBLEMS.append(f"{name}: should fail some tests but passed all")
    if name in CATCH:
        label, words = CATCH[name]
        if not any(r["label"].startswith(label) and not r["passed"] and words in r.get("detail", "")
                   for r in raw.get("results", [])):
            PROBLEMS.append(f"{name}: should fail {label!r} ({words})")


def show(name, s):
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, random fails "
          f"{s.get('failed_random_count')}" + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:4]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:110]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:50]}: "
              f"{r.get('detail', '')[:60]}")


for name, src in PY.items():
    raw = evaluator.run_hidden_tests("paint", src)
    summary = evaluator.summarize(raw)
    show(name, summary)
    expect(name, summary, raw)
for name, src in CPP.items():
    raw = cpp_runner.run("paint", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append(f"{name}: did not compile")
        continue
    summary = evaluator.summarize(raw)
    show(name, summary)
    expect(name, summary, raw)

# end to end, as after a real interview: the doc (statement with its C++ line, then the code) through
# evaluator.run_tests_for (code extraction, language detection, runner, summary)
src = CPP["cpp interval map, free function, void in place (correct)"]
info = evaluator.run_tests_for({"problem": "paint"}, statement_with_marker(paint) + src)
ok = info["language"] == "C++" and info.get("executed") and info["base_passed"] == info["base_total"] == len(tests)
print(f"end to end (C++): language={info['language']} entry={info.get('entry')} base "
      f"{info.get('base_passed')}/{info.get('base_total')} =>", "as expected" if ok else "PROBLEM")
if not ok:
    PROBLEMS.append(f"end to end C++: {info.get('reason') or info.get('error')}")

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

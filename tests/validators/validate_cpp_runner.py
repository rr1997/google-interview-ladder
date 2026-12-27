"""Validate cpp_runner's "grid" and "pairs" results, "pairs" and "cgrid" parameters, kind alternatives, and the
CPP_POSTLUDE hook with a scope "entry", on small made-up problems (the real modules have their own validators).
Scratch files go to tests/validators/_scratch_cpp_runner.

    cd interview_room && python3 ../tests/validators/validate_cpp_runner.py
"""
import os
import shutil
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch_cpp_runner")
os.makedirs(SCRATCH, exist_ok=True)
os.environ["TMPDIR"] = SCRATCH  # the runner's temp dirs and the compiler's temp files stay out of /tmp
tempfile.tempdir = SCRATCH
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "interview_room")))
import cpp_runner as R  # noqa: E402

PROBLEMS = []


def expect(what, ok, detail=""):
    print(f"    {'ok  ' if ok else 'FAIL'} {what}" + (f": {detail}" if detail and not ok else ""))
    if not ok:
        PROBLEMS.append(f"{what}: {detail}")


def run_fake(cpp, tests, args, code, **hooks):
    """cpp_runner.run on a made-up problem: check() passes when the result equals the test's "want"."""
    mod = types.SimpleNamespace(CPP=cpp, hidden_tests=lambda: tests, cpp_args=args,
                                check=lambda got, t: (got == t["want"], repr(got)), **hooks)
    real, R.get = R.get, lambda pid: mod
    try:
        return R.run("fake", code)
    finally:
        R.get = real


def passed(out):
    return bool(out["results"]) and all(r["passed"] for r in out["results"])


print("parameter types:")
for typ, kind in [("vector<pair<int,int>>", "pairs"), ("std::vector<std::pair<long long , long long>>", "pairs"),
                  ("vector<pair<unsigned long long, int>>", "pairs"), ("vector<vector<char>>", "cgrid"),
                  ("std::vector<std::vector<std::string>>", "cgrid"), ("vector<vector<int>>", "grid")]:
    got = [k for k, p in R.KIND_RE.items() if p.match(typ)]
    expect(f"{typ} is {kind}", got == [kind], got)
for typ in ("vector<pair<int,string>>", "vector<pair<int,int,int>>", "pair<int,int>", "vector<vector<double>>"):
    expect(f"{typ} is no kind", not any(p.match(typ) for p in R.KIND_RE.values()))
expect("alternatives resolve by type", R._kinds(["int", ("grid", "pairs"), ("svec", "cgrid")],
                                                ["int", "vector<pair<int,int>>", "vector<vector<char>>"])
       == ["int", "pairs", "cgrid"])
sc = {"params": ["vec"], "returns": "int"}
expect("a scope without alternatives is used as it is", R._resolved(sc, {"types": ["vector<int>"]}) is sc)

print("serializing and parsing:")
expect("pairs are sent as a count and the numbers", R._serialize("base", ["pairs"], [[(1, 2), [3, 4]]])
       == "base\n2\n1 2 3 4\n")
expect("a char grid is sent one cell per token", R._serialize("base", ["cgrid"], [["S0", ["Z", "G"]]])
       == "base\n2 2\nS 0\nZ G\n")
expect("grid results parse as lists of lists", R._parse("grid", "3 2 1 2 0 3 7 8 9\n") == [[1, 2], [], [7, 8, 9]])
expect("pairs results parse like grid", R._parse("pairs", "2 2 0 0 2 4 5") == [[0, 0], [4, 5]])
for text in ("2 2 1 2 2 3", "1 3 1 2", "1"):
    try:
        R._parse("pairs", text)
        expect(f"{text!r} is cut short", False, "no error")
    except ValueError as e:
        expect(f"{text!r} is cut short", "cut short" in str(e), str(e))

print("pairs parameter, grid and pairs results (any container of pairs, rows, arrays, tuples or a map):")
TESTS = [{"label": "two", "scope": "base", "n": 5, "ps": [[1, 2], [3, 4]], "want": [[1, 2], [3, 4], [5, 0]]},
         {"label": "none", "scope": "base", "n": 0, "ps": [], "want": [[0, 0]]}]
SC = {"base": {"params": ["int", ("grid", "pairs")], "returns": "pairs", "names": ["f"]}}
ARGS = lambda t: [t["n"], t["ps"]]  # noqa: E731
CODES = {
    "vector<pair<int, int>> in and out":
        "vector<pair<int, int>> f(int n, vector<pair<int, int>>& ps) { auto r = ps; r.push_back({n, 0}); return r; }",
    "vector<vector<int>> in and out":
        "vector<vector<int>> f(int n, const vector<vector<int>>& ps) { auto r = ps; r.push_back({n, 0}); return r; }",
    "long long pairs with spaces, map result":
        "std::map<long long, long long> f(long long n, std::vector< std::pair< long long , long long > > ps) {\n"
        "    std::map<long long, long long> r(ps.begin(), ps.end()); r[n] = 0; return r; }",
    "Solution class, vector<array<int, 2>> result":
        "class Solution { public: vector<array<int, 2>> f(int n, vector<vector<int>> ps) {\n"
        "    vector<array<int, 2>> r; for (auto& p : ps) r.push_back({p[0], p[1]});\n"
        "    r.push_back({n, 0}); return r; } };",
    "#define int long long, tuple result":
        "#define int long long\nvector<tuple<int, int>> f(int n, vector<pair<int, int>> ps) {\n"
        "    vector<tuple<int, int>> r; for (auto [a, b] : ps) r.emplace_back(a, b);\n"
        "    r.emplace_back(n, 0); return r; }\n"
        "signed main() { return 0; }",
}
for name, code in CODES.items():
    out = run_fake(SC, TESTS, ARGS, code)
    expect(name, passed(out), out["error"] or [r["detail"] for r in out["results"]])
out = run_fake(SC, TESTS, ARGS, "vector<int> f(int n, vector<pair<int, int>> ps) { return {n, 7}; }")
expect("a vector<int> result arrives as 1-item rows", out["compiled"] and out["results"][0]["detail"] == "[[5], [7]]",
       out["error"] or out["results"])

print("svec or cgrid parameter:")
TESTS = [{"label": "g", "scope": "base", "grid": ["S0Z", "0WZ"], "want": [[0, 2], [1, 2]]}]
SC = {"base": {"params": [("svec", "cgrid")], "returns": "pairs", "names": ["zs"]}}
ARGS = lambda t: [t["grid"]]  # noqa: E731
LOOP = ("for (int i = 0; i < (int)g.size(); i++) for (int j = 0; j < (int)g[i].size(); j++) "
        "if (g[i][j] == {z}) r.push_back({{i, j}});")
CODES = {
    "vector<string>&": "vector<pair<int, int>> zs(vector<string>& g) { vector<pair<int, int>> r; "
                       + LOOP.format(z="'Z'") + " return r; }",
    "vector<vector<char>>& in a class": "class Solution { public: vector<vector<int>> zs(vector<vector<char>>& g) { "
                                        "vector<vector<int>> r; " + LOOP.format(z="'Z'") + " return r; } };",
    "const vector<vector<string>>&": "vector<pair<int, int>> zs(const vector<vector<string>>& g) { "
                                     "vector<pair<int, int>> r; " + LOOP.format(z='"Z"') + " return r; }",
}
for name, code in CODES.items():
    out = run_fake(SC, TESTS, ARGS, code)
    expect(name, passed(out), out["error"] or [r["detail"] for r in out["results"]])
out = run_fake(SC, TESTS, ARGS, "int zs(int x) { return x; }")
expect("no fitting function names the alternatives", out["error"] == "could not find the entry point: no function "
       "taking (svec or cgrid) (found: zs)", out["error"])

print("CPP_POSTLUDE with a scope entry (a class-based problem):")
TESTS = [{"label": "sum", "scope": "base", "ops": [5, 7, -1, 3], "want": 14},
         {"label": "empty", "scope": "base", "ops": [], "want": 0}]
SC = {"base": {"params": ["vec"], "returns": "int", "entry": "__run_ops"}}
ARGS = lambda t: [t["ops"]]  # noqa: E731
POST = ("static long long __run_ops(const std::vector<long long>& ops) {\n    Acc acc;\n"
        "    for (long long x : ops) acc.add(x);\n    return acc.total();\n}")  # no final newline on purpose
GOOD = ("class Acc {\n    long long s = 0;\npublic:\n    void add(long long x) { s += x; }\n"
        "    long long total() { return s; }\n};")
out = run_fake(SC, TESTS, ARGS, GOOD, CPP_POSTLUDE=POST)
expect("the adapter runs his class", passed(out) and out["entry"] == "__run_ops", out["error"] or out["results"])
out = run_fake(SC, TESTS, ARGS, "long long add(vector<long long>& v) { return -1; }\n" + GOOD, CPP_POSTLUDE=POST)
expect("his own function with the scope's parameters is not taken", passed(out), out["error"] or out["results"])
out = run_fake(SC, TESTS, ARGS, GOOD.replace("    long long total() { return s; }\n", ""), CPP_POSTLUDE=POST)
expect("a missing method is reported where the tests call the code", (out["error"] or "").startswith(
    "the code does not compile (where the tests call the code: ") and "total" in out["error"], out["error"])
out = run_fake(SC, TESTS, ARGS, GOOD.replace("s += x;", "s += x"), CPP_POSTLUDE=POST)
expect("an error in his code keeps its line number", (out["error"] or "").startswith("the code does not compile "
                                                                                     "(code line 4:"), out["error"])
out = run_fake({"base": dict(SC["base"], entry="__nope")}, TESTS, ARGS, GOOD, CPP_POSTLUDE=POST)
expect("an unknown entry is reported", out["error"] == "the C++ test adapter (CPP_POSTLUDE) has no function __nope",
       out["error"])
out = run_fake({"base": {"params": ["vec"], "returns": "int", "names": ["total2"]}}, TESTS, ARGS,
               "long long total2(vector<long long> v) { long long s = 0; for (auto x : v) s += x; return s; }",
               CPP_POSTLUDE="static int __unused_helper() { return 0; }\n")
expect("without an entry, his function is chosen as before", passed(out) and out["entry"] == "total2",
       out["error"] or out["results"])

shutil.rmtree(SCRATCH, ignore_errors=True)
print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

"""Validate problems/coverage.py: reference vs brute force, cases, the C++ adapter (entry choice, row and segment types,
the predefined structs, the token format check() decodes) and sample solutions in Python and C++ through the graders.
A solution named BUG must fail some tests (and the ones listed for it in MUST_FAIL); every other one must pass them all.
Scratch files go to tests/validators/_scratch_coverage.

    cd interview_room && python3 ../tests/validators/validate_coverage.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch_coverage")
os.makedirs(SCRATCH, exist_ok=True)
os.environ["TMPDIR"] = SCRATCH  # the runners' temp dirs and the compiler's temp files stay out of /tmp
tempfile.tempdir = SCRATCH
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import coverage as m  # noqa: E402

PROBLEMS = []

# ---------------------------------------------------------------- reference, cases, statement
rng = random.Random(6806755)
for _ in range(400):
    rows = []
    for _ in range(rng.randint(0, 8)):
        s = rng.randint(0, 25)
        rows.append((rng.choice("ABCDE"), s, s + rng.randint(1, 10)))
    assert m.reference(rows) == m.brute(rows), rows
print("reference == brute force on 400 random inputs")
assert m.reference(m.EXAMPLE) == [(10, 50, ["Abby"]), (60, 80, ["Ben"]), (80, 100, ["Ben", "Carla"]),
                                  (100, 120, ["Carla"]), (150, 300, ["Donna"])]
want = {"C1": "[(10, 50, ['Abby']), (50, 70, ['Ben'])]", "C3": "[(10, 50, ['Abby', 'Apple'])]",
        "C5": "[(10, 70, ['Ann'])]", "C6": "[(10, 30, ['Ann', 'Bob'])]", "C8": "[]"}
assert {c["id"]: c["expected"] for c in m.CASES if c["id"] in want} == want
lines = m.STATEMENT.splitlines()
i = next(k for k, s in enumerate(lines) if s.startswith("Implement:"))
assert lines[i + 1:i + 4] == ["C++: vector<Segment> shift_timeline(vector<Shift>& shifts), with these structs "
                              "(already defined):",
                              "    struct Shift { string name; int start, end; };",
                              "    struct Segment { int start, end; vector<string> names; };"], lines[i + 1:i + 4]

t0 = time.time()
tests = m.hidden_tests()
print(f"{len(tests)} hidden tests built in {time.time() - t0:.1f}s")
assert len(tests) == 214 and all(t["scope"] == "base" for t in tests)
assert [t["label"] for t in tests] == [t["label"] for t in m.hidden_tests()]
small = [t for t in tests if len(t["shifts"]) <= 12]
assert all(t["expected"] == m.brute(t["shifts"]) for t in small)
print(f"expected == brute force on the {len(small)} hidden tests with at most 12 shifts")
assert all(m.check(t["expected"], t)[0] for t in tests)


def tokens(segs, quote=lambda n: "=" + n):
    """What the prelude's __psvec prints for these segments, as cpp_runner parses it (a list of strings)."""
    out = [m.CPP_TAG]
    for s, e, names in segs:
        out += [str(s), str(e), str(len(names))] + [quote(n) for n in names]
    return out


# What the C++ runner hands to check(): the tagged tokens (names in any order inside a segment).
assert all(m.check(tokens([(s, e, n[::-1]) for s, e, n in t["expected"]]), t)[0] for t in tests)
t = tests[0]  # the statement's example
segs = t["expected"]
for bad in (segs[:-1], segs + [(300, 310, ["Eli"])], [(10, 50, ["Abby", "Abby"])] + segs[1:],
            [(10, 50, ["Abby"]), (60, 80, ["Ben"]), (80, 90, ["Ben", "Carla"]), (90, 100, ["Ben", "Carla"])] + segs[3:],
            [(10, 50, [])] + segs[1:], [(10, 49, ["Abby"])] + segs[1:]):
    assert not m.check(tokens(bad), t)[0], bad
assert m.check(tokens([(0, 5, ["A b", "", "x%y"])], lambda n: "=" + n.replace("%", "%25").replace(" ", "%20")),
               {"expected": [(0, 5, ["", "A b", "x%y"])]})[0]
for cut in (tokens(segs)[:-1], tokens(segs)[:3], [m.CPP_TAG, "10", "50", "1", "Abby"]):  # the last: no "=" prefix
    ok, detail = m.check(cut, t)
    assert not ok and "could not be read" in detail, (cut, detail)
assert m.cpp_args(t) == [["Abby 10 50", "Ben 60 100", "Carla 80 120", "Donna 150 300"]]

# ---------------------------------------------------------------- C++ adapter: entry choice and the structs
print("C++ entry choice:")
PICKS = [
    ("vector<Segment> shift_timeline(vector<Shift>& shifts) { return {}; }", "shift_timeline", "vector<Shift>"),
    ("class Solution {\npublic:\n    vector<tuple<int, int, vector<string>>> shiftTimeline("
     "const vector<tuple<string, int, int>>& shifts) { return {}; }\n};",
     "Solution().shiftTimeline", "vector<tuple<string, int, int>>"),
    # helpers with the same parameter type (one void, one merging segments) around the main function
    ("void sortShifts(vector<Shift>& s) {}\nvector<Segment> timeline(vector<Shift> s) { return {}; }\n"
     "vector<Segment> mergeSegments(vector<Segment>& segs) { return segs; }", "timeline", "vector<Shift>"),
    ("vector<int> compress(vector<int>& times) { return times; }\n"
     "auto solve(std::vector<Row> rows) { return std::vector<Piece>{}; }", "solve", "std::vector<Row>"),
    ("vector<Segment> buildEvents(vector<Shift>& s) { return {}; }\n"
     "vector<Segment> whoIsWorking(vector<Shift>& s) { return {}; }", "whoIsWorking", "vector<Shift>"),
]
for code, name, typ in PICKS:
    f = cpp_runner._choose(cpp_runner.find_functions(code), m.CPP["base"], [])
    got = (cpp_runner._call(f), f["types"]) if f else None
    ok = got == (name, [f"__Rows<{typ}>"])
    print(f"    {name}: {'ok' if ok else 'WRONG ' + repr(got)}")
    if not ok:
        PROBLEMS.append(f"entry choice: expected {name} {typ}, got {got}")
for code in ("int count(vector<int>& v) { return 0; }", "vector<string> names(vector<string>& v) { return v; }",
             "void fill(vector<Shift>& s) {}"):
    assert cpp_runner._choose(cpp_runner.find_functions(code), m.CPP["base"], []) is None, code
PASTED = ("// struct Shift { the statement's struct\n"
          "struct Shift {\n    string name;\n    int start, end;\n};\n"
          "struct Segment final { int start, end; vector<string> names;\n"
          "    Segment(int s, int e, vector<string> n) : start(s), end(e), names(n) {} };\n"
          "struct Shift;\nstruct ShiftEvent { int t; };\n")
stripped = cpp_runner._strip(PASTED, m.CPP_STRIP)
assert stripped.count("\n") == PASTED.count("\n") and "string name" not in stripped and "names" not in stripped, stripped
assert "// struct Shift { the statement's struct" in stripped and "struct ShiftEvent { int t; };" in stripped, stripped

# ---------------------------------------------------------------- sample solutions through the graders
PY = {
    "py sweep line with per-name counts (correct)": '''
from collections import defaultdict

def shift_timeline(shifts):
    events = defaultdict(list)
    for name, s, e in shifts:
        events[s].append((name, 1))
        events[e].append((name, -1))
    count, out, prev = defaultdict(int), [], None
    for t in sorted(events):
        active = sorted(count)
        if active:
            if out and out[-1][1] == prev and out[-1][2] == active:
                out[-1] = (out[-1][0], t, active)
            else:
                out.append((prev, t, active))
        for name, d in events[t]:
            count[name] += d
            if not count[name]:
                del count[name]
        prev = t
    return out
''',
    "py BUG a set instead of per-name counts": '''
def shift_timeline(shifts):
    events = {}
    for name, s, e in shifts:
        events.setdefault(s, []).append((name, 1))
        events.setdefault(e, []).append((name, -1))
    active, out, prev = set(), [], None
    for t in sorted(events):
        if active:
            names = sorted(active)
            if out and out[-1][1] == prev and out[-1][2] == names:
                out[-1] = (out[-1][0], t, names)
            else:
                out.append((prev, t, names))
        for name, d in events[t]:
            if d > 0:
                active.add(name)
            else:
                active.discard(name)
        prev = t
    return out
''',
}

CPP = {
    "cpp sweep over a map of events, per-name counts (the statement's signature)": r'''
vector<Segment> shift_timeline(vector<Shift>& shifts) {
    map<int, vector<pair<string, int>>> events;  // time -> (name, +1 or -1)
    for (const Shift& s : shifts) {
        events[s.start].push_back({s.name, +1});
        events[s.end].push_back({s.name, -1});
    }
    map<string, int> onShift;  // name -> how many of their shifts cover the current time
    vector<Segment> timeline;
    int prev = 0;
    for (auto& [t, evs] : events) {
        if (!onShift.empty()) {
            vector<string> names;
            for (auto& [name, cnt] : onShift) names.push_back(name);
            if (!timeline.empty() && timeline.back().end == prev && timeline.back().names == names)
                timeline.back().end = t;
            else
                timeline.push_back({prev, t, names});
        }
        for (auto& [name, d] : evs)
            if ((onShift[name] += d) == 0) onShift.erase(name);
        prev = t;
    }
    return timeline;
}
''',
    "cpp LeetCode class, tuples in and out, sorted event vector, #define int long long, own main": r'''
#define int long long
class Solution {
public:
    vector<tuple<int, int, vector<string>>> shiftTimeline(vector<tuple<string, int, int>>& shifts) {
        vector<tuple<int, int, string>> ev;  // (time, +1 or -1, name)
        for (auto& [name, s, e] : shifts) {
            ev.emplace_back(s, 1, name);
            ev.emplace_back(e, -1, name);
        }
        sort(ev.begin(), ev.end());
        unordered_map<string, int> cnt;
        set<string> active;
        vector<tuple<int, int, vector<string>>> res;
        size_t i = 0;
        while (i < ev.size()) {
            int t = get<0>(ev[i]);
            while (i < ev.size() && get<0>(ev[i]) == t) {
                auto& [time, d, name] = ev[i++];
                if ((cnt[name] += d) == 0) active.erase(name);
                else active.insert(name);
            }
            if (i < ev.size() && !active.empty()) {
                vector<string> names(active.begin(), active.end());
                int next = get<0>(ev[i]);
                if (!res.empty() && get<1>(res.back()) == t && get<2>(res.back()) == names) get<1>(res.back()) = next;
                else res.emplace_back(t, next, names);
            }
        }
        return res;
    }
};
signed main() {
    vector<tuple<string, int, int>> s = {{"Abby", 10, 50}, {"Ben", 60, 100}};
    for (auto& [a, b, n] : Solution().shiftTimeline(s)) cout << a << " " << b << " " << n.size() << "\n";
}
''',
    "cpp the statement's structs pasted (one with a constructor), std::, const ref, heap of ends, sort helper": r'''
#include <bits/stdc++.h>

struct Shift {
    std::string name;
    int start, end;
};

struct Segment {
    int start, end;
    std::vector<std::string> names;
    Segment(int s, int e, std::vector<std::string> n) : start(s), end(e), names(std::move(n)) {}
};

static void sortShifts(std::vector<Shift>& shifts) {
    std::sort(shifts.begin(), shifts.end(), [](const Shift& a, const Shift& b) { return a.start < b.start; });
}

std::vector<Segment> getTimeline(const std::vector<Shift>& input) {
    std::vector<Shift> shifts = input;
    sortShifts(shifts);
    std::set<int> times;
    for (const auto& s : shifts) {
        times.insert(s.start);
        times.insert(s.end);
    }
    using End = std::pair<int, std::string>;
    std::priority_queue<End, std::vector<End>, std::greater<End>> ends;
    std::map<std::string, int> count;
    std::vector<Segment> out;
    size_t next = 0;
    for (auto it = times.begin(); it != times.end(); ++it) {
        int t = *it;
        while (!ends.empty() && ends.top().first == t) {
            if (--count[ends.top().second] == 0) count.erase(ends.top().second);
            ends.pop();
        }
        for (; next < shifts.size() && shifts[next].start == t; next++) {
            count[shifts[next].name]++;
            ends.push({shifts[next].end, shifts[next].name});
        }
        auto after = std::next(it);
        if (after == times.end() || count.empty()) continue;
        std::vector<std::string> names;
        for (const auto& kv : count) names.push_back(kv.first);
        if (!out.empty() && out.back().end == t && out.back().names == names) out.back().end = *after;
        else out.emplace_back(t, *after, names);
    }
    return out;
}
''',
    "cpp own row struct (other member order), names joined into one string, difference map": r'''
struct Row {
    int from, to;
    string who;
};
struct Piece {
    long long a, b;
    string people;  // "Ben, Carla"
};
vector<Piece> solve(vector<Row> rows) {
    map<int, map<string, int>> delta;
    for (auto& r : rows) {
        delta[r.from][r.who]++;
        delta[r.to][r.who]--;
    }
    map<string, int> cnt;
    vector<Piece> res;
    int prev = 0;
    string last;
    for (auto& [t, d] : delta) {
        if (!cnt.empty()) {
            string people;
            for (auto& [n, c] : cnt) people += (people.empty() ? "" : ", ") + n;
            if (!res.empty() && res.back().b == prev && last == people) res.back().b = t;
            else res.push_back({prev, t, people});
            last = people;
        }
        for (auto& [n, c] : d)
            if ((cnt[n] += c) == 0) cnt.erase(n);
        prev = t;
    }
    return res;
}
''',
    "cpp BUG a set instead of per-name counts": r'''
vector<Segment> shift_timeline(vector<Shift>& shifts) {
    map<int, vector<pair<string, int>>> events;
    for (auto& s : shifts) {
        events[s.start].push_back({s.name, 1});
        events[s.end].push_back({s.name, -1});
    }
    set<string> active;
    vector<Segment> out;
    int prev = 0;
    for (auto& [t, evs] : events) {
        if (!active.empty()) {
            vector<string> names(active.begin(), active.end());
            if (!out.empty() && out.back().end == prev && out.back().names == names) out.back().end = t;
            else out.push_back({prev, t, names});
        }
        for (auto& [n, d] : evs) {
            if (d > 0) active.insert(n);
            else active.erase(n);
        }
        prev = t;
    }
    return out;
}
''',
    "cpp BUG never merges equal neighbours": r'''
class Solution {
public:
    vector<Segment> shiftTimeline(vector<Shift>& shifts) {
        map<int, map<string, int>> delta;
        for (auto& s : shifts) {
            delta[s.start][s.name]++;
            delta[s.end][s.name]--;
        }
        map<string, int> cnt;
        vector<Segment> res;
        int prev = -1;
        for (auto& [t, d] : delta) {
            if (prev >= 0 && !cnt.empty()) {
                vector<string> names;
                for (auto& [n, c] : cnt) names.push_back(n);
                res.push_back({prev, t, names});
            }
            for (auto& [n, c] : d)
                if ((cnt[n] += c) == 0) cnt.erase(n);
            prev = t;
        }
        return res;
    }
};
''',
    "cpp BUG events at the same time not grouped (zero-length segments)": r'''
vector<Segment> shift_timeline(vector<Shift>& shifts) {
    vector<pair<int, pair<int, string>>> ev;  // (time, (+1 or -1, name))
    for (auto& s : shifts) {
        ev.push_back({s.start, {1, s.name}});
        ev.push_back({s.end, {-1, s.name}});
    }
    sort(ev.begin(), ev.end());
    map<string, int> cnt;
    vector<Segment> out;
    for (size_t i = 0; i < ev.size(); i++) {
        auto& [t, p] = ev[i];
        if ((cnt[p.second] += p.first) == 0) cnt.erase(p.second);
        if (i + 1 < ev.size() && !cnt.empty()) {
            vector<string> names;
            for (auto& [n, c] : cnt) names.push_back(n);
            if (!out.empty() && out.back().end == t && out.back().names == names) out.back().end = ev[i + 1].first;
            else out.push_back({t, ev[i + 1].first, names});
        }
    }
    return out;
}
''',
}

MUST_FAIL = {
    "py BUG a set instead of per-name counts": ["same person, overlapping shifts"],
    "cpp BUG a set instead of per-name counts": ["same person, overlapping shifts"],
    "cpp BUG never merges equal neighbours": ["same person, back-to-back shifts", "same person, back-to-back, alone"],
    "cpp BUG events at the same time not grouped (zero-length segments)": ["same start time (original follow-up)",
                                                                           "identical shifts"],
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
    raw = evaluator.run_hidden_tests("coverage", src)
    summary = dict(evaluator.summarize(raw), results=raw.get("results", []))
    show(name, summary)
    expect(name, summary)
for name, src in CPP.items():
    raw = cpp_runner.run("coverage", src)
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

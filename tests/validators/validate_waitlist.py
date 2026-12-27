"""Validate problems/waitlist.py: reference vs brute force, cases, the C++ adapter (class and method choice, the
operations it runs, the results check() decodes) and sample solutions in Python and C++ through the graders. A solution
named BUG must fail some tests (and the ones listed for it in MUST_FAIL); every other one must pass all the main tests
(the follow-up test with sizes up to 10^9 is optional). Scratch files go to tests/validators/_scratch_waitlist.

    cd interview_room && python3 ../tests/validators/validate_waitlist.py
"""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch_waitlist")
os.makedirs(SCRATCH, exist_ok=True)
os.environ["TMPDIR"] = SCRATCH  # the runners' temp dirs and the compiler's temp files stay out of /tmp
tempfile.tempdir = SCRATCH
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import waitlist as m  # noqa: E402

PROBLEMS = []

# ---------------------------------------------------------------- reference, cases, statement
rng = random.Random(6958796)
for _ in range(400):
    ops = m._random_ops(rng, rng.randint(1, 30), 6, list("ABCDEFGH"))
    assert m.simulate(m.Reference, ops) == m.simulate(m.Brute, ops), ops
print("reference == brute force on 400 random operation lists")
assert m.simulate(m.Reference, m.EXAMPLE_OPS) == ["A", "D", None, "B"]
want = {"W1": "[None]", "W2": "['A', None]", "W3": "['B', 'A']", "W4": "['B']", "W5": "[None]", "W6": "['B']",
        "W7": "[None]"}
assert {c["id"]: c["expected"] for c in m.CASES if c["id"] in want} == want
lines = m.STATEMENT.splitlines()
i = next(k for k, s in enumerate(lines) if s.startswith("C++:"))
assert lines[i - 1].startswith("  Remove the seated group") and lines[i:i + 2] == [
    "C++: class Waitlist { public: void join(string group_id, int size); void leave(string group_id);",
    '     string allocate_table(int table_size); };   allocate_table returns "" if no group fits.'], lines[i - 1:i + 2]

t0 = time.time()
tests = m.hidden_tests()
print(f"{len(tests)} hidden tests built in {time.time() - t0:.1f}s")
assert len(tests) == 163 and [t["label"] for t in tests if t["scope"] == "followup"] == ["follow-up: sizes up to 10^9"]
assert [t["label"] for t in tests] == [t["label"] for t in m.hidden_tests()]
small = [t for t in tests if len(t["ops"]) <= 40]
assert all(t["expected"] == m.simulate(m.Brute, t["ops"]) for t in small)
print(f"expected == brute force on the {len(small)} hidden tests with at most 40 operations")
assert all(m.check(t["expected"], t)[0] for t in tests)


def tokens(results):
    """What the postlude prints for these allocate results, as cpp_runner parses it (a list of strings)."""
    return [m.CPP_TAG] + [m.CPP_NONE if r is None else "=" + r.replace("%", "%25").replace(" ", "%20")
                          for r in results]


# What the C++ runner hands to check(): the tagged results.
assert all(m.check(tokens(t["expected"]), t)[0] for t in tests)
t = tests[0]  # the statement's example: ['A', 'D', None, 'B']
for bad in (["A", "D", "", "B"][:3], ["A", "C", None, "B"], ["A", "D", "None ", "B"], ["A", "D", None, "B", None],
            [None, "D", None, "B"]):
    assert not m.check(tokens(bad), t)[0], bad
assert m.check(tokens(["a b", None, "x%y"]), {"expected": ["a b", None, "x%y"]})[0]
assert m.cpp_args(t) == [["join", "A", "4", "join", "B", "2", "join", "C", "4", "join", "D", "3", "allocate", "4",
                          "leave", "C", "allocate", "4", "allocate", "1", "allocate", "2"]]

# ---------------------------------------------------------------- C++ adapter: class and method choice
print("C++ class and method choice:")
PICKS = [
    ("class Waitlist {\npublic:\n    void join(string group_id, int size) {}\n    void leave(string group_id) {}\n"
     "    string allocate_table(int table_size) { return \"\"; }\n};", "Waitlist, join, leave, allocate_table"),
    ("class RestaurantWaitlist {\n    void dropIfEmpty(int s) {}\npublic:\n    RestaurantWaitlist() {}\n"
     "    void addGroup(const string& id, int size) {}\n    bool removeGroup(const string& id) { return true; }\n"
     "    optional<string> seatGroup(int tableSize) { return nullopt; }\n};",
     "RestaurantWaitlist, addGroup, removeGroup, seatGroup"),
    # declared in the struct, defined outside it
    ("struct Waitlist {\n    void join(const std::string& g, int s);\n    void leave(const std::string& g);\n"
     "    std::string allocate_table(int t);\n};\nvoid Waitlist::join(const std::string& g, int s) {}\n"
     "void Waitlist::leave(const std::string& g) {}\nstd::string Waitlist::allocate_table(int t) { return \"\"; }",
     "Waitlist, join, leave, allocate_table"),
    # a helper class first, then the waitlist (methods with other names, a private helper)
    ("struct Node {\n    string id;\n    int size;\n    Node(string i, int s) : id(i), size(s) {}\n};\n"
     "class WaitList {\n    void _unlink(Node* n) {}\npublic:\n    void enqueue(string id, int size) {}\n"
     "    void cancel(string id) {}\n    string assign_table(int t) { return \"\"; }\n"
     "    string allocate_table_impl_for_tests(int t) { return \"\"; }\n};",
     "WaitList, enqueue, cancel, assign_table"),
    # no allocate method: the statement's name, so that the compiler reports it missing
    ("class Waitlist {\npublic:\n    void join(string g, int s) {}\n    void leave(string g) {}\n"
     "    string next(int t) { return \"\"; }\n};", "Waitlist, join, leave, allocate_table"),
]
for code, args in PICKS:
    f = cpp_runner._choose(cpp_runner.find_functions(code), m.CPP["base"], [])
    got = cpp_runner._call(f) if f else None
    ok = got == f"__waitlist_ops({args})" and f["types"] == ["__Ops"]
    print(f"    {args}: {'ok' if ok else 'WRONG ' + repr(got)}")
    if not ok:
        PROBLEMS.append(f"class choice: expected {args}, got {got}")
assert cpp_runner._choose(cpp_runner.find_functions("string allocate_table(int t) { return \"\"; }"),
                          m.CPP["base"], []) is None

print("C++ compile errors where the tests call his class:")
GOOD = r'''
class Waitlist {
    map<int, list<string>> bySize;
    unordered_map<string, pair<int, list<string>::iterator>> where;
public:
    void join(string group_id, int size) {
        auto& q = bySize[size];
        q.push_back(group_id);
        where[group_id] = {size, prev(q.end())};
    }
    void leave(string group_id) {
        auto it = where.find(group_id);
        if (it == where.end()) return;
        auto [size, pos] = it->second;
        bySize[size].erase(pos);
        if (bySize[size].empty()) bySize.erase(size);
        where.erase(it);
    }
    string allocate_table(int table_size) {
        auto it = bySize.upper_bound(table_size);
        if (it == bySize.begin()) return "";
        string id = prev(it)->second.front();
        leave(id);
        return id;
    }
};
'''
ERRORS = [
    ("join takes an int id", GOOD.replace("void join(string group_id", "void join(int group_id")
     .replace("q.push_back(group_id);", "q.push_back(to_string(group_id));")
     .replace("where[group_id]", "where[to_string(group_id)]"), "no method join(group_id, size)"),
    ("no allocate method", GOOD.replace("string allocate_table(", "string next_group("),
     "no method allocate_table(table_size)"),
    ("allocate returns void", GOOD.replace("string allocate_table(int table_size) {", "void allocate_table(int t) {"
                                                                                       " int table_size = t;")
     .replace('return "";', "return;").replace("        return id;\n", ""), "allocate_table must return the group id"),
    ("a constructor with arguments", GOOD.replace("public:", "public:\n    explicit Waitlist(int capacity) {}"),
     "the tests create the class with no arguments"),
]
for what, code, message in ERRORS:
    out = cpp_runner.run("waitlist", code)
    err = out["error"] or ""
    ok = err.startswith("the code does not compile (where the tests call the code: ") and message in err
    print(f"    {'ok  ' if ok else 'FAIL'} {what}" + ("" if ok else f": {err}"))
    if not ok:
        PROBLEMS.append(f"compile error for {what}: {err}")

# ---------------------------------------------------------------- sample solutions through the graders
PY = {
    "py OrderedDict per size, map of sizes (correct)": '''
from collections import OrderedDict

class Waitlist:
    def __init__(self):
        self.queues = {}
        self.size_of = {}

    def join(self, group_id, size):
        self.queues.setdefault(size, OrderedDict())[group_id] = True
        self.size_of[group_id] = size

    def leave(self, group_id):
        size = self.size_of.pop(group_id, None)
        if size is not None:
            del self.queues[size][group_id]

    def allocate_table(self, table_size):
        for size in range(min(table_size, 100), 0, -1):
            q = self.queues.get(size)
            if q:
                group_id, _ = q.popitem(last=False)
                del self.size_of[group_id]
                return group_id
        return None
''',
    "py BUG lazy deletion (a stale entry seats a group that left and came back)": '''
from collections import deque

class Waitlist:
    def __init__(self):
        self.queues = {}
        self.waiting = set()

    def join(self, group_id, size):
        self.queues.setdefault(size, deque()).append(group_id)
        self.waiting.add(group_id)

    def leave(self, group_id):
        self.waiting.discard(group_id)

    def allocate_table(self, table_size):
        for size in range(table_size, 0, -1):
            q = self.queues.get(size)
            while q and q[0] not in self.waiting:
                q.popleft()
            if q:
                group_id = q.popleft()
                self.waiting.discard(group_id)
                return group_id
        return None
''',
}

CPP = {
    "cpp the statement's class: map of sizes to lists, iterators by id, floor with upper_bound": GOOD,
    "cpp other names (addGroup/removeGroup/seatGroup), optional result, array of 101 lists": r'''
class RestaurantWaitlist {
    static const int MAX_SIZE = 100;
    list<string> bySize[MAX_SIZE + 1];
    unordered_map<string, pair<int, list<string>::iterator>> pos;
public:
    void addGroup(const string& id, int size) {
        bySize[size].push_back(id);
        pos[id] = {size, prev(bySize[size].end())};
    }
    bool removeGroup(const string& id) {
        auto it = pos.find(id);
        if (it == pos.end()) return false;
        bySize[it->second.first].erase(it->second.second);
        pos.erase(it);
        return true;
    }
    optional<string> seatGroup(int tableSize) {
        for (int s = min(tableSize, MAX_SIZE); s >= 1; s--) {
            if (!bySize[s].empty()) {
                string id = bySize[s].front();
                removeGroup(id);
                return id;
            }
        }
        return nullopt;
    }
};
''',
    "cpp struct with methods defined outside, sets ordered by arrival, #define int long long, own main": r'''
#include <bits/stdc++.h>
#define int long long

struct Waitlist {
    std::map<int, std::set<std::pair<int, std::string>>> bySize;  // size -> (arrival, id)
    std::unordered_map<std::string, std::pair<int, int>> info;     // id -> (size, arrival)
    int clock = 0;
    void join(const std::string& group_id, int size);
    void leave(const std::string& group_id);
    std::string allocate_table(int table_size);
};

void Waitlist::join(const std::string& group_id, int size) {
    info[group_id] = {size, clock};
    bySize[size].insert({clock++, group_id});
}

void Waitlist::leave(const std::string& group_id) {
    auto it = info.find(group_id);
    if (it == info.end()) return;
    auto [size, arrival] = it->second;
    auto& s = bySize[size];
    s.erase({arrival, group_id});
    if (s.empty()) bySize.erase(size);
    info.erase(it);
}

std::string Waitlist::allocate_table(int table_size) {
    auto it = bySize.upper_bound(table_size);
    if (it == bySize.begin()) return "";
    std::string id = std::prev(it)->second.begin()->second;
    leave(id);
    return id;
}

signed main() {
    Waitlist w;
    w.join("A", 4);
    std::cout << w.allocate_table(4) << "\n";
}
''',
    "cpp BUG lazy deletion (a stale entry seats a group that left and came back)": r'''
class Waitlist {
    unordered_map<int, deque<string>> q;
    unordered_set<string> waiting;
public:
    void join(string id, int size) {
        q[size].push_back(id);
        waiting.insert(id);
    }
    void leave(string id) { waiting.erase(id); }  // the queue entry stays; skipped later
    string allocate_table(int t) {
        for (int s = t; s >= 1; s--) {
            auto it = q.find(s);
            if (it == q.end()) continue;
            auto& d = it->second;
            while (!d.empty() && !waiting.count(d.front())) d.pop_front();
            if (!d.empty()) {
                string id = d.front();
                d.pop_front();
                waiting.erase(id);
                return id;
            }
        }
        return "";
    }
};
''',
    "cpp BUG seats the earliest group that fits, not the best size": r'''
class Waitlist {
    list<pair<string, int>> line;
public:
    void join(string id, int size) { line.push_back({id, size}); }
    void leave(string id) { line.remove_if([&](const pair<string, int>& p) { return p.first == id; }); }
    string allocate_table(int t) {
        for (auto it = line.begin(); it != line.end(); ++it)
            if (it->second <= t) {
                string id = it->first;
                line.erase(it);
                return id;
            }
        return "";
    }
};
''',
    "cpp BUG leave of a group that is not waiting throws (map::at)": r'''
class Waitlist {
    map<int, list<string>> bySize;
    unordered_map<string, pair<int, list<string>::iterator>> where;
public:
    void join(string id, int size) {
        auto& l = bySize[size];
        l.push_back(id);
        where[id] = {size, prev(l.end())};
    }
    void leave(string id) {
        auto [size, it] = where.at(id);
        bySize[size].erase(it);
        if (bySize[size].empty()) bySize.erase(size);
        where.erase(id);
    }
    string allocate_table(int t) {
        auto it = bySize.upper_bound(t);
        if (it == bySize.begin()) return "";
        string id = prev(it)->second.front();
        leave(id);
        return id;
    }
};
''',
}

MUST_FAIL = {
    "py BUG lazy deletion (a stale entry seats a group that left and came back)": ["leave, then join again"],
    "cpp BUG lazy deletion (a stale entry seats a group that left and came back)": ["leave, then join again"],
    "cpp BUG seats the earliest group that fits, not the best size": ["exact size wins over an earlier smaller group",
                                                                      "big table, mixed groups"],
    "cpp BUG leave of a group that is not waiting throws (map::at)": ["leave a group that never joined",
                                                                      "leaving after being seated"],
}
FOLLOWUP_PASS = {"cpp the statement's class: map of sizes to lists, iterators by id, floor with upper_bound",
                 "cpp struct with methods defined outside, sets ordered by arrival, #define int long long, own main"}


def expect(name, s):
    """A solution named BUG must fail at least one test (and every test MUST_FAIL lists for it); any other must pass
    every main test (and the follow-up test if FOLLOWUP_PASS lists it)."""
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
    if name in FOLLOWUP_PASS and s.get("followup_passed") != s.get("followup_total"):
        PROBLEMS.append(f"{name}: follow-up {s.get('followup_passed')}/{s.get('followup_total')}")


def show(name, s):
    print(f"{name}: entry={s.get('entry')} {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:4]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:110]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:50]}: "
              f"{r.get('detail', '')[:60]}")


print("\nsample solutions:")
for name, src in PY.items():
    raw = evaluator.run_hidden_tests("waitlist", src)
    summary = dict(evaluator.summarize(raw), results=raw.get("results", []))
    show(name, summary)
    expect(name, summary)
for name, src in CPP.items():
    raw = cpp_runner.run("waitlist", src)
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

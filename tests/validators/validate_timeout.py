"""Validate problems/timeout.py: reference vs brute force, cases, and sample solutions through the real graders."""
import os
import random
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import timeout as m  # noqa: E402

rng = random.Random(9)
for _ in range(20000):
    ev = m.make_log(rng, rng.randint(0, 7), 15, 8, id_hi=rng.choice([9, 10 ** 9]))
    tmo = rng.randint(0, 9)
    assert m.reference(ev, tmo) == m.brute(ev, tmo), (ev, tmo)
    ts = [e[1] for e in ev]
    assert ts == sorted(ts)
print("reference == brute force on 20000 logs; logs sorted")
exp = {c["id"]: c["expected"] for c in m.CASES}
assert [exp[k] for k in ("T1", "T2", "T3", "T4", "T5", "T6", "F2", "F3")] == \
    ["false", "true", "false", "false", "true", "false", "true", "false"], exp
print("case answers:", {k: v for k, v in exp.items() if k != "F1"})
t0 = time.time()
tests = m.hidden_tests()
print(f"{len(tests)} tests built in {time.time() - t0:.1f}s")
assert all(m.check(t["expected"], t)[0] for t in tests)

PY = {
    "py map + look-ahead (correct)": '''
def has_timeout(events, timeout):
    start = {}
    for jid, t, kind in events:
        if kind == 0:
            start[jid] = t
        else:
            if t - start.pop(jid) > timeout:
                return True
    last = events[-1][1] if events else 0
    return any(last - s > timeout for s in start.values())

def has_timeout_low_memory(events, timeout):
    n = len(events)
    for i in range(n):
        jid, s, kind = events[i]
        if kind != 0:
            continue
        j = i + 1
        while j < n and events[j][1] - s <= timeout:
            if events[j][0] == jid and events[j][2] == 1:
                break
            j += 1
        else:
            if j < n:
                return True
            continue
    return False
''',
    "py BUG >=, ignores unfinished; follow-up treats no finish as fine": '''
def has_timeout(events, timeout):
    start = {}
    for jid, t, kind in events:
        if kind == 0:
            start[jid] = t
        elif t - start[jid] >= timeout:
            return True
    return False

def has_timeout_low_memory(events, timeout):
    for i, (jid, s, kind) in enumerate(events):
        if kind == 0:
            for e in events[i + 1:]:
                if e[0] == jid and e[2] == 1:
                    if e[1] - s > timeout:
                        return True
                    break
    return False
''',
    "py BUG every unfinished job counts; follow-up window uses <": '''
class Solution:
    def hasTimeout(self, events, timeout):
        start = {}
        for jid, t, kind in events:
            if kind == 0:
                start[jid] = t
            elif t - start.pop(jid) > timeout:
                return True
        return len(start) > 0
    def hasTimeout2(self, events, timeout):
        n = len(events)
        for i in range(n):
            jid, s, kind = events[i]
            if kind:
                continue
            j = i + 1
            found = False
            while j < n and events[j][1] - s < timeout:
                if events[j][0] == jid and events[j][2] == 1:
                    found = True
                    break
                j += 1
            if not found and j < n:
                return True
        return False
''',
}

CPP = {
    "cpp map + look-ahead (correct)": r'''
bool has_timeout(vector<vector<int>>& events, int timeout) {
    unordered_map<int, int> start;
    for (auto& e : events) {
        if (e[2] == 0) start[e[0]] = e[1];
        else {
            if (e[1] - start[e[0]] > timeout) return true;
            start.erase(e[0]);
        }
    }
    if (events.empty()) return false;
    int last = events.back()[1];
    for (auto& [id, s] : start) if (last - s > timeout) return true;
    return false;
}
bool has_timeout_low_memory(vector<vector<int>>& events, int timeout) {
    int n = events.size();
    for (int i = 0; i < n; i++) {
        if (events[i][2] != 0) continue;
        int id = events[i][0], s = events[i][1];
        int j = i + 1;
        bool done = false;
        while (j < n && events[j][1] - s <= timeout) {
            if (events[j][0] == id && events[j][2] == 1) { done = true; break; }
            j++;
        }
        if (!done && j < n) return true;
    }
    return false;
}
''',
    "cpp BUG overflow (t > s + timeout) and back-scan O(n^2)": r'''
class Solution {
public:
    bool hasTimeout(vector<vector<int>>& events, int timeout) {
        int n = events.size();
        for (int j = 0; j < n; j++) {
            if (events[j][2] != 1) continue;
            for (int i = j - 1; i >= 0; i--) {
                if (events[i][0] == events[j][0]) {
                    if (events[j][1] > events[i][1] + timeout) return true;
                    break;
                }
            }
        }
        if (n == 0) return false;
        for (int i = 0; i < n; i++) {
            if (events[i][2] != 0) continue;
            bool fin = false;
            for (int j = i + 1; j < n; j++) if (events[j][0] == events[i][0]) { fin = true; break; }
            if (!fin && events[n - 1][1] - events[i][1] > timeout) return true;
        }
        return false;
    }
};
''',
}


PROBLEMS = []


def expect(name, s):
    """A solution named BUG must fail at least one test; any other must pass every base test (and every follow-up
    test unless its name says it has no follow-up)."""
    all_base = bool(s.get("base_total")) and s.get("base_passed") == s.get("base_total")
    all_follow = bool(s.get("followup_total")) and s.get("followup_passed") == s.get("followup_total")
    if "BUG" in name:
        if all_base and all_follow:
            PROBLEMS.append(f"{name}: should fail some tests but passed all")
    elif not all_base or ("no follow-up" not in name and not all_follow):
        PROBLEMS.append(f"{name}: base {s.get('base_passed')}/{s.get('base_total')}, "
                        f"follow-up {s.get('followup_passed')}/{s.get('followup_total')}")


def show(name, s):
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:6]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:100]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:60]}: {r.get('detail', '')[:50]}")
    for r in [r for r in s.get("followup_results", []) if not r["passed"]][:4]:
        print(f"    FOLLOW-UP FAIL {r['label']}: {r.get('detail', '')[:90]}")
    for r in s.get("followup_results", []):
        if "large" in r["label"] and r["passed"]:
            print(f"    F-LARGE ok {r.get('ms')} ms {r['label'][:60]}")


for name, src in PY.items():
    summary = evaluator.summarize(evaluator.run_hidden_tests("timeout", src))
    show(name, summary)
    expect(name, summary)
for name, src in CPP.items():
    raw = cpp_runner.run("timeout", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append(f"{name}: did not compile")
        continue
    summary = evaluator.summarize(raw)
    show(name, summary)
    expect(name, summary)

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

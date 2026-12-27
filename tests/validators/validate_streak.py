"""Validate problems/streak.py: references vs independent brute force, cases, and sample solutions through the graders."""
import os
import random
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import streak  # noqa: E402

rng = random.Random(5)
for _ in range(20000):
    days = [rng.randint(-6, 6) for _ in range(rng.randint(0, 12))]
    assert streak.reference(days) == streak.brute(days), days
    assert streak.reference_ordered(days) == streak.brute_ordered(days), days
print("references == brute force on 20000 inputs")
assert streak.reference(streak.EXAMPLE) == 4 and streak.reference_ordered(streak.FOLLOWUP_EXAMPLE) == 4
for c in streak.CASES:
    print(f"  {c['id']}: expected {c['expected'][:40]}")
assert [c["expected"] for c in streak.CASES if c["id"] in ("T1", "T2", "T3", "T4", "T7")] == ["3", "0", "1", "4", "1"]
assert [c["expected"] for c in streak.CASES if c["id"] in ("F2", "F3", "F4")] == ["2", "2", "1"]
t0 = time.time()
tests = streak.hidden_tests()
print(f"{sum(t['scope'] == 'base' for t in tests)} base + {sum(t['scope'] == 'followup' for t in tests)} follow-up "
      f"tests built in {time.time() - t0:.1f}s")
big = [t for t in tests if t["label"].startswith(("large", "follow-up large"))]
print("large expected:", [(t["label"][:40], t["expected"]) for t in big])
assert all(streak.check(t["expected"], t)[0] for t in tests)

PY = {
    "py set + start check, ordered dp": '''
def longest_streak(days):
    s = set(days)
    best = 0
    for d in s:
        if d - 1 not in s:
            e = d
            while e + 1 in s:
                e += 1
            best = max(best, e - d + 1)
    return best

def longest_ordered_streak(days):
    run = {}
    for d in days:
        run[d] = run.get(d - 1, 0) + 1
    return max(run.values(), default=0)
''',
    "py LeetCode class, sort, follow-up named longestConsecutive2": '''
class Solution:
    def longestConsecutive(self, nums):
        if not nums:
            return 0
        nums = sorted(nums)
        best = cur = 1
        for i in range(1, len(nums)):
            if nums[i] == nums[i - 1]:
                continue
            cur = cur + 1 if nums[i] == nums[i - 1] + 1 else 1
            best = max(best, cur)
        return best
    def longestConsecutive2(self, nums):
        run = {}
        for d in nums:
            run[d] = run.get(d - 1, 0) + 1
        return max(run.values()) if run else 0
''',
    "py BUG no start check + follow-up skips repeats": '''
def longest_streak(days):
    s = set(days)
    best = 0
    for d in s:
        e = d
        while e + 1 in s:
            e += 1
        best = max(best, e - d + 1)
    return best

def longest_ordered_streak(days):
    run = {}
    for d in days:
        if d in run:
            continue
        run[d] = run.get(d - 1, 0) + 1
    return max(run.values(), default=0)
''',
    "py BUG sort scan resets on duplicates, best only in loop": '''
def longest_streak(days):
    days = sorted(days)
    best, cur = 0, 1
    for i in range(1, len(days)):
        if days[i] == days[i - 1] + 1:
            cur += 1
        else:
            cur = 1
        best = max(best, cur)
    return best
''',
}

CPP = {
    "cpp set + guard, ordered dp (correct)": r'''
class Solution {
public:
    int longestConsecutive(vector<int>& nums) {
        unordered_set<int> s(nums.begin(), nums.end());
        int best = 0;
        for (int x : s) {
            if (x != INT_MIN && s.count(x - 1)) continue;
            int y = x;
            while (y != INT_MAX && s.count(y + 1)) y++;
            best = max(best, (int)((long long)y - x + 1));
        }
        return best;
    }
    int longestOrderedStreak(vector<int>& nums) {
        unordered_map<long long, int> run;
        int best = 0;
        for (int x : nums) {
            auto it = run.find((long long)x - 1);
            int v = (it == run.end() ? 0 : it->second) + 1;
            run[x] = v;
            best = max(best, v);
        }
        return best;
    }
};
''',
    "cpp BUG overflow (x + 1) and loops over the vector": r'''
int longest_streak(vector<int>& days) {
    unordered_set<int> s(days.begin(), days.end());
    int best = 0;
    for (int x : days) {
        if (s.count(x - 1)) continue;
        int len = 1;
        while (s.count(x + len)) len++;
        best = max(best, len);
    }
    return best;
}
int longest_ordered_streak(vector<int>& days) {
    int n = days.size(), best = 0;
    vector<int> dp(n, 1);
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < i; j++) if (days[j] == days[i] - 1) dp[i] = max(dp[i], dp[j] + 1);
        best = max(best, dp[i]);
    }
    return best;
}
''',
    "cpp sort scan (correct), no follow-up": r'''
int longestStreak(vector<int> days) {
    if (days.empty()) return 0;
    sort(days.begin(), days.end());
    int best = 1, cur = 1;
    for (size_t i = 1; i < days.size(); i++) {
        if (days[i] == days[i - 1]) continue;
        if ((long long)days[i] == (long long)days[i - 1] + 1) cur++; else cur = 1;
        best = max(best, cur);
    }
    return best;
}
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
    for r in s.get("failed_named", [])[:5]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:110]}")
    for r in s.get("large", []):
        print(f"    LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:60]}: {r.get('detail', '')[:70]}")
    for r in s.get("followup_results", []):
        if "large" in r["label"]:
            print(f"    F-LARGE {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:60]}: {r.get('detail', '')[:60]}")
    for r in [r for r in s.get("followup_results", []) if not r["passed"]][:3]:
        print(f"    FOLLOW-UP FAIL {r['label']}: {r.get('detail', '')[:100]}")


for name, src in PY.items():
    summary = evaluator.summarize(evaluator.run_hidden_tests("streak", src))
    show(name, summary)
    expect(name, summary)
for name, src in CPP.items():
    raw = cpp_runner.run("streak", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append(f"{name}: did not compile")
        continue
    summary = evaluator.summarize(raw)
    show(name, summary)
    expect(name, summary)

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

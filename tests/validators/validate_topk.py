"""Validate problems/topk.py: checker vs brute force, cases, and sample solutions through the real graders."""
import os
import itertools
import json
import random
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room")))
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
from problems import topk  # noqa: E402

rng = random.Random(1)
# 1. The checker agrees with "maximum total views over all k-subsets".
for _ in range(3000):
    views = [rng.randint(-3, 4) for _ in range(rng.randint(1, 9))]
    cnt = Counter(views)
    ids = list(cnt)
    k = rng.randint(0, len(ids))
    best = max(sum(cnt[x] for x in s) for s in itertools.combinations(ids, k))
    for s in itertools.combinations(ids, k):
        for perm in (list(s), list(reversed(s))):
            assert topk.valid_top_k(views, k, perm) == (sum(cnt[x] for x in s) == best), (views, k, s)
    assert topk.valid_top_k(views, k, topk.reference(views, k))
    if k:
        assert not topk.valid_top_k(views, k, topk.reference(views, k)[:-1])
        assert not topk.valid_top_k(views, k, [ids[0]] * k) or k == 1
    assert not topk.valid_top_k(views, k, topk.reference(views, k) + [99])
print("checker == brute force on 3000 inputs")

# 2. Word reference vs an independent ordering (count desc, word asc) by pairwise comparison.
for _ in range(2000):
    qs = [rng.choice(["a", "ab", "abc", "b", "ba", "c"]) for _ in range(rng.randint(1, 10))]
    cnt = Counter(qs)
    k = rng.randint(0, len(cnt))
    ref = topk.reference_words(qs, k)
    assert len(ref) == k
    for a, b in zip(ref, ref[1:]):
        assert cnt[a] > cnt[b] or (cnt[a] == cnt[b] and a < b)
    rest = set(cnt) - set(ref)
    assert all(cnt[r] < cnt[ref[-1]] or (cnt[r] == cnt[ref[-1]] and r > ref[-1]) for r in rest) if ref else True
print("word reference ok")

# 3. Cases: executable docs give the stated expected answers.
for c in topk.CASES:
    ns = {}
    try:
        exec(c["doc"], {}, ns)
    except SyntaxError:
        print(f"  {c['id']}: description only")
        continue
    if "views" in ns:
        got = topk.reference(ns["views"], ns["k"])
        assert c["id"] == "T1" or str(got) == c["expected"], (c["id"], got, c["expected"])
    else:
        assert str(topk.reference_words(ns["queries"], ns["k"])) == c["expected"], c["id"]
    print(f"  {c['id']}: {c['expected']}")
t0 = time.time()
tests = topk.hidden_tests()
print(f"{sum(t['scope'] == 'base' for t in tests)} base + {sum(t['scope'] == 'followup' for t in tests)} follow-up tests"
      f" built in {time.time() - t0:.1f}s")
assert all(topk.check(t["expected"], t)[0] for t in tests)
assert topk.check([3], {"scope": "base", "views": [4, 4, 7, 7, 9], "k": 1, "expected": [4]})[0] is False
assert topk.check([7], {"scope": "base", "views": [4, 4, 7, 7, 9], "k": 1, "expected": [4]})[0] is True

PY = {
    "py heap + sort words": '''
import heapq
from collections import Counter
def top_k_videos(views, k):
    c = Counter(views)
    return heapq.nlargest(k, c, key=c.get)
def top_k_queries(queries, k):
    c = Counter(queries)
    return sorted(c, key=lambda w: (-c[w], w))[:k]
''',
    "py LeetCode class, bucket sort, follow-up named topKFrequent2": '''
from collections import Counter
class Solution:
    def topKFrequent(self, nums, k):
        c = Counter(nums)
        b = [[] for _ in range(len(nums) + 1)]
        for x, f in c.items():
            b[f].append(x)
        out = []
        for f in range(len(nums), 0, -1):
            for x in b[f]:
                if len(out) == k:
                    return out
                out.append(x)
        return out
    def topKFrequent2(self, words, k):
        c = Counter(words)
        return sorted(c, key=lambda w: (-c[w], w))[:k]
''',
    "py BUG buckets size n": '''
from collections import Counter
def top_k_videos(views, k):
    c = Counter(views)
    b = [[] for _ in range(len(views))]
    for x, f in c.items():
        b[f].append(x)
    out = []
    for f in range(len(views) - 1, 0, -1):
        out += b[f]
    return out[:k]
''',
    "py BUG pick max k times + reversed tie order": '''
from collections import Counter
def top_k_videos(views, k):
    c = dict(Counter(views))
    out = []
    for _ in range(k):
        best = max(c, key=c.get)
        out.append(best)
        del c[best]
    return out
def top_k_queries(queries, k):
    c = Counter(queries)
    return sorted(c, key=lambda w: (c[w], w), reverse=True)[:k]
''',
}

CPP = {
    "cpp min-heap + comparator (correct)": r'''
class Solution {
public:
    vector<int> topKFrequent(vector<int>& nums, int k) {
        unordered_map<int,int> cnt;
        for (int x : nums) cnt[x]++;
        priority_queue<pair<int,int>, vector<pair<int,int>>, greater<pair<int,int>>> pq;
        for (auto& [x, c] : cnt) { pq.push({c, x}); if ((int)pq.size() > k) pq.pop(); }
        vector<int> out;
        while (!pq.empty()) { out.push_back(pq.top().second); pq.pop(); }
        return out;
    }
    vector<string> topKFrequent(vector<string>& words, int k) {
        unordered_map<string,int> cnt;
        for (auto& w : words) cnt[w]++;
        auto worse = [&](const pair<int,string>& a, const pair<int,string>& b) {
            return a.first != b.first ? a.first > b.first : a.second < b.second; };
        priority_queue<pair<int,string>, vector<pair<int,string>>, decltype(worse)> pq(worse);
        for (auto& [w, c] : cnt) { pq.push({c, w}); if ((int)pq.size() > k) pq.pop(); }
        vector<string> out;
        while (!pq.empty()) { out.push_back(pq.top().second); pq.pop(); }
        reverse(out.begin(), out.end());
        return out;
    }
};
''',
    "cpp BUG count array with offset + no reverse": r'''
vector<int> top_k_videos(vector<int>& views, int k) {
    vector<int> cnt(200001, 0);
    for (int x : views) cnt[x + 100000]++;
    vector<pair<int,int>> v;
    for (int i = 0; i < 200001; i++) if (cnt[i]) v.push_back({cnt[i], i - 100000});
    sort(v.rbegin(), v.rend());
    vector<int> out;
    for (int i = 0; i < k; i++) out.push_back(v[i].second);
    return out;
}
vector<string> top_k_queries(vector<string>& queries, int k) {
    map<string,int> cnt;
    for (auto& q : queries) cnt[q]++;
    auto worse = [](const pair<int,string>& a, const pair<int,string>& b) {
        return a.first != b.first ? a.first > b.first : a.second < b.second; };
    priority_queue<pair<int,string>, vector<pair<int,string>>, decltype(worse)> pq(worse);
    for (auto& [w, c] : cnt) { pq.push({c, w}); if ((int)pq.size() > k) pq.pop(); }
    vector<string> out;
    while (!pq.empty()) { out.push_back(pq.top().second); pq.pop(); }
    return out;
}
''',
    "cpp BUG select max k times (O(k*d))": r'''
vector<int> topK(vector<int>& views, int k) {
    unordered_map<int,int> cnt;
    for (int x : views) cnt[x]++;
    vector<pair<int,int>> v(cnt.begin(), cnt.end());
    vector<int> out;
    for (int t = 0; t < k; t++) {
        int bi = -1;
        for (int i = 0; i < (int)v.size(); i++) if (v[i].second >= 0 && (bi < 0 || v[i].second > v[bi].second)) bi = i;
        out.push_back(v[bi].first);
        v[bi].second = -1;
    }
    return out;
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
    fails = [r for r in s.get("failed_named", [])]
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in fails[:4]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:110]}")
    for r in s.get("large", []):
        if not r["passed"]:
            print(f"    LARGE FAIL {r['label']}: {r.get('detail', '')[:90]}")
    bad_f = [r for r in s.get("followup_results", []) if not r["passed"]]
    for r in bad_f[:2]:
        print(f"    FOLLOW-UP FAIL {r['label']}: {r.get('detail', '')[:100]}")


for name, src in PY.items():
    summary = evaluator.summarize(evaluator.run_hidden_tests("topk", src))
    show(name, summary)
    expect(name, summary)
for name, src in CPP.items():
    raw = cpp_runner.run("topk", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append(f"{name}: did not compile")
        continue
    summary = evaluator.summarize(raw)
    show(name, summary)
    expect(name, summary)

print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

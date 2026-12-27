"""Validate problems/validfirst.py and cpp_runner_next.py.

(a) references vs an independent brute force over every arrangement, and the checker on every arrangement;
(b) the cases' expected answers and the wrong answers quoted in their "catches"; the hidden tests' shape;
(c) correct sample solutions in Python and C++ (C++ through cpp_runner_next) pass every base and follow-up test;
(d) buggy samples fail exactly the tests meant to catch them;
(e) regression: every C++ sample of validate_timeout / validate_streak / validate_pairs / validate_topk produces the
    same generated program and the same results through cpp_runner_next as through cpp_runner.
Run it with nice -n 19 (a live interview may be running). --full also runs validate_timeout, validate_streak and
validate_pairs end to end with cpp_runner_next in place of cpp_runner. Scratch files go to files/_scratch_validfirst
and are removed at the end.
"""
import ast
import itertools
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2] / "interview_room"
FILES = Path(__file__).resolve().parent
SCRATCH = FILES / "_scratch_validfirst"
SCRATCH.mkdir(exist_ok=True)
os.environ["TMPDIR"] = str(SCRATCH)  # the runners' temp dirs and the compiler's temp files stay out of /tmp
tempfile.tempdir = str(SCRATCH)
sys.path.insert(0, str(ROOT))
import cpp_runner  # noqa: E402
cpp_runner_next = cpp_runner  # cpp_runner_next.py (the staging copy for validfirst's hooks) was merged into cpp_runner.py
import evaluator  # noqa: E402
from problems import validfirst as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []
START = time.time()


def ok_of(P, w):  # the prefix rule, written without str.startswith
    return len(w) >= len(P) and all(a == b for a, b in zip(P, w))


def moved(a, b):
    return sum(x != y for x, y in zip(a, b))


def test_of(P, words, scope):
    return {"label": "t", "scope": scope, "P": P, "words": words, "valid_count": sum(ok_of(P, w) for w in words),
            "min_moves": m.min_moves(P, words, scope == "followup")}


# ---------------------------------------------------------------- (a) brute force and the checker
def explore(P, words, check_all):
    """Every arrangement of the positions. Returns the fewest changed slots (by position, by value) for the base and
    for the follow-up; with check_all, also compares the checker's verdict on every arrangement."""
    ok = [ok_of(P, w) for w in words]
    V = sum(ok)
    want = [w for w in words if ok_of(P, w)]
    tb, tf = test_of(P, words, "base"), test_of(P, words, "followup")
    big = 10 ** 9
    bi = bv = fi = fv = big
    for perm in itertools.permutations(range(len(words))):
        arr = [words[i] for i in perm]
        first = all(ok[i] for i in perm[:V])
        kept = first and arr[:V] == want
        value = moved(arr, words)
        if check_all:
            assert m.check(arr, tb)[0] == (first and value <= tb["min_moves"]), (P, words, arr, m.check(arr, tb))
            assert m.check(arr, tf)[0] == (kept and value <= tf["min_moves"]), (P, words, arr, m.check(arr, tf))
        if not first:
            continue
        ident = sum(p != i for i, p in enumerate(perm))
        bi, bv = min(bi, ident), min(bv, value)
        if list(perm[:V]) == sorted(perm[:V]):
            fi = min(fi, ident)
        if kept:
            fv = min(fv, value)
    return bi, bv, fi, fv


rng = random.Random(905)
checked_all = brute_n = costlier = by_value_lower = 0
for it in range(20000):
    n = rng.randint(0, 8)
    P = rng.choice(["", "a", "b", "ab", "ba", "abc", "aa", "c", "bca"])
    words = [P + "".join(rng.choice("abc") for _ in range(rng.randint(0, 2))) if P and rng.random() < 0.5
             else "".join(rng.choice("abc") for _ in range(rng.randint(1, 4))) for _ in range(n)]
    ok = [ok_of(P, w) for w in words]
    V = sum(ok)
    assert ok == [w.startswith(P) for w in words]
    ref, reff = m.reference(P, words), m.reference_in_order(P, words)
    tb, tf = test_of(P, words, "base"), test_of(P, words, "followup")
    assert m.check(ref, tb)[0] and m.check(reff, tf)[0], (P, words)
    for r in (ref, reff):
        assert sorted(r) == sorted(words) and all(ok_of(P, w) for w in r[:V]) and not any(ok_of(P, w) for w in r[V:])
    assert reff[:V] == [w for w in words if ok_of(P, w)]
    pos = m.partition(range(n), lambda i: ok[i])
    posf = m.partition_in_order(range(n), lambda i: ok[i])
    assert moved(pos, range(n)) == tb["min_moves"] == moved(ref, words) == 2 * (V - sum(ok[:V]))
    assert moved(posf, range(n)) == tf["min_moves"] >= moved(reff, words)
    if n <= 6:
        bi, bv, fi, fv = explore(P, words, check_all=n <= 5 and checked_all < 4000)
        checked_all += n <= 5 and checked_all < 4000
        assert bi == bv == tb["min_moves"], (P, words, bi, bv, tb["min_moves"])
        assert fi == tf["min_moves"] and fv <= fi, (P, words, fi, fv, tf["min_moves"])
        if n <= 5:
            assert m.brute_min_moves(P, words) == bi and m.brute_min_moves(P, words, True) == fi
        brute_n += 1
        costlier += fi > bi
        by_value_lower += fv < fi
print(f"(a) 20000 random inputs: references pass the checker; on {brute_n} inputs with n <= 6 a brute force over "
      f"every arrangement confirms the minimum (base 2m, also by value; follow-up (V - f) + m, higher than the base on "
      f"{costlier} of them, lower by value on {by_value_lower} because of repeated words); the checker agrees with an "
      f"independent verdict on every arrangement of {checked_all} inputs ({time.time() - START:.0f}s)")

bad_outputs = [(None, "returned None"), (5, "returned 5"), (["ad", 3, "cat"], "returned"),
               (["ad", "awe", "apple", "cat"], "not a rearrangement"),
               (["ad", "awe", "apple", "cat", "cat"], "missing"),
               (["cat", "ad", "awe", "apple", "dog"], "after"), (["ad", "awe", "apple", "dog", "cat"], "slots changed")]
tex = test_of(*m.EXAMPLE, "base")
for got, why in bad_outputs:
    res = m.check(got, tex)
    assert not res[0] and why in res[1], (got, res)
assert m.check(("ad", "awe", "apple", "cat", "dog"), tex)[0]
assert "lost their order" in m.check(["apple", "ad", "awe", "cat"], test_of(*m.FOLLOWUP_EXAMPLE, "followup"))[1]
print("    the checker rejects None, numbers, non-strings, lost or extra words, wrong groups, extra moves, lost order")


# ---------------------------------------------------------------- (b) cases, quoted wrong answers, test shape
def sim_stable(P, w):  # extra array, std::stable_partition, sorting by validity, erase-and-insert
    return [x for x in w if x.startswith(P)] + [x for x in w if not x.startswith(P)]


def sim_lomuto(P, w):  # a single write pointer that swaps every valid word forward
    a, k = list(w), 0
    for i in range(len(a)):
        if a[i].startswith(P):
            a[k], a[i] = a[i], a[k]
            k += 1
    return a


def sim_unbounded(P, w):  # inner pointer loops with no bound of their own (Python raises IndexError)
    a = list(w)
    i, j = 0, len(a) - 1
    while i < j:
        while a[i].startswith(P):
            i += 1
        while not a[j].startswith(P):
            j -= 1
        if i < j:
            a[i], a[j] = a[j], a[i]
    return a


def sim_if_else(P, w):  # if / else-if two pointers: minimal, but the valid words lose their order
    a = list(w)
    i, j = 0, len(a) - 1
    while i < j:
        if a[i].startswith(P):
            i += 1
        elif not a[j].startswith(P):
            j -= 1
        else:
            a[i], a[j] = a[j], a[i]
            i, j = i + 1, j - 1
    return a


def sim_cross(P, w):  # bounded inner loops, but no i < j check before the swap
    a, n = list(w), len(w)
    i, j = 0, n - 1
    while i < j:
        while i < n and a[i].startswith(P):
            i += 1
        while j >= 0 and not a[j].startswith(P):
            j -= 1
        if i == n or j < 0:
            break
        a[i], a[j] = a[j], a[i]
    return a


def sim_step_both(P, w):  # moves both pointers on every step
    a = list(w)
    i, j = 0, len(a) - 1
    while i < j:
        if not a[i].startswith(P) and a[j].startswith(P):
            a[i], a[j] = a[j], a[i]
        i, j = i + 1, j - 1
    return a


def sim_restart(P, w):  # for every invalid word, scan for a valid one from the end again: O(n^2) calls
    a, n = list(w), len(w)
    for i in range(n):
        if not a[i].startswith(P):
            for j in range(n - 1, i, -1):
                if a[j].startswith(P):
                    a[i], a[j] = a[j], a[i]
                    break
    return a


def raises(f, *args):
    try:
        f(*args)
    except IndexError:
        return True
    return False


cases = {c["id"]: c for c in m.CASES}
assert list(cases) == ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "F1", "F2", "F3", "F4"], list(cases)
EXP = {"T1": '["apple", "ad", "awe", "cat"]: 2 moves (one swap)',
       "T2": '["ab", "a", "abc"]: 0 moves, nothing changes',
       "T3": '["do", "cat", "god"]: 0 moves, nothing changes',
       "T4": "[]: 0 moves, nothing changes",
       "T5": '["ant", "cow", "bee", "dog"]: 2 moves (one swap)',
       "T6": '["apply", "apple", "app", "app", "cat", "ap"]: 4 moves (only slots 0, 3, 4 and 5 change; they may pair '
             'up either way)',
       "F2": '["ann", "amy", "al", "bob", "cid"]: 5 moves ("bob" and "cid" may be in either order)',
       "F3": '["ann", "amy", "cid", "dan", "bob"]: 3 moves'}
docs = {}
for cid, want in EXP.items():
    c, ns = cases[cid], {}
    exec(c["doc"], {}, ns)
    P, words = docs[cid] = ns["P"], ns["words"]
    in_order = cid.startswith("F")
    ref = (m.reference_in_order if in_order else m.reference)(P, words)
    assert c["expected"] == want and want.startswith(m._fmt(ref) + ": "), (cid, c["expected"])
    bi, bv, fi, fv = explore(P, words, check_all=True)
    assert f" {fi if in_order else bi} moves" in " " + want.split(": ", 1)[1], (cid, bi, fi)
    assert c["doc"].startswith(f'P = "{P}"\nwords = ')
t1, t2, t3, t5, t6 = (docs[k] for k in ("T1", "T2", "T3", "T5", "T6"))
assert sim_stable(*t1) == sim_lomuto(*t1) == ["ad", "awe", "apple", "cat"] and moved(sim_stable(*t1), t1[1]) == 4
assert raises(sim_unbounded, *t2) and raises(sim_unbounded, *t3) and ok_of("a", "a") and not ok_of("dog", "do")
assert sim_cross(*t5) == ["cow", "ant", "bee", "dog"] and sim_step_both(*t5) == ["bee", "ant", "cow", "dog"]
assert len(list(set(w for w in t6[1] if ok_of(t6[0], w))) + [w for w in t6[1] if not ok_of(t6[0], w)]) == 5
f2, f3 = docs["F2"], docs["F3"]
assert sim_if_else(*f2) == m.reference(*f2) == ["al", "ann", "amy", "cid", "bob"]
assert sim_stable(*f3) == ["ann", "amy", "bob", "cid", "dan"] and moved(sim_stable(*f3), f3[1]) == 5
assert cases["F1"]["doc"] == m.FOLLOWUP_DOC
assert m.reference_in_order(*m.FOLLOWUP_EXAMPLE) == ["ad", "awe", "apple", "cat"]
assert m.min_moves(*m.FOLLOWUP_EXAMPLE, True) == 4 and m.reference(*m.FOLLOWUP_EXAMPLE) == ["apple", "ad", "awe", "cat"]
assert m._fmt(m.reference(*m.EXAMPLE)) in m.STATEMENT and "Implement: move_valid_first(words)" in m.STATEMENT
assert 'isValid("cat") -> false' in m.STATEMENT and m._fmt(m.EXAMPLE[1]) in m.STATEMENT
print("(b) case answers match the references and the brute force; quoted wrong answers reproduced (stable / write "
      "pointer on T1, IndexError on T2 and T3, crossed swap and step-both on T5, a set on T6, two pointers on F2, "
      "stable on F3)")

t0 = time.time()
tests = m.hidden_tests()
build = time.time() - t0
labels = [t["label"] for t in tests]
assert len(set(labels)) == len(labels)
kinds = [("large " if "large" in t["label"] else "small ") + t["scope"] for t in tests]
order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
assert order == ["small base", "small followup", "large base", "large followup"], order
for t in tests:  # evaluator.summarize groups base results by the "random" and "large" prefixes
    lab = t["label"]
    if t["scope"] == "base":
        assert ("large" in lab) == lab.startswith("large"), lab
        assert lab.startswith("large") or ("random" in lab) == lab.startswith("random"), lab
    else:
        assert lab.startswith("follow-up") and ("large" in lab) == lab.startswith("follow-up large"), lab
    assert t["timeout"] == 10 and t["cpp_timeout"] == (3 if "large" in lab else 2), lab
    assert set(t) == {"label", "scope", "P", "words", "expected", "valid_count", "min_moves", "timeout", "cpp_timeout"}
    assert re.fullmatch(r"[a-z]*", t["P"]) and all(re.fullmatch(r"[a-z]+", w) for w in t["words"]), lab
    assert len(t["words"]) <= 200000 and m.check(t["expected"], t)[0], lab
assert sum(x.startswith("random") for x in labels) == 150
assert sum(x.startswith("follow-up: random") for x in labels) == 40
B = [t for t in tests if t["scope"] == "base"]
F = [t for t in tests if t["scope"] == "followup"]
LB = [t for t in B if t["label"].startswith("large")]
LF = [t for t in F if t["label"].startswith("follow-up large")]
for t in LB + LF:  # distinct words, so every needless move shows; minimum recomputed on positions
    w, n = t["words"], len(t["words"])
    flags = [ok_of(t["P"], x) for x in w]
    part = m.partition_in_order if t["scope"] == "followup" else m.partition
    assert len(set(w)) == n == 200000 and moved(part(range(n), lambda i: flags[i]), range(n)) == t["min_moves"]
    assert moved(t["expected"], w) == t["min_moves"], t["label"]
assert [t["min_moves"] for t in LB] == [200000, 2, 100000, 0, 0] and [t["min_moves"] for t in LF] == [150000, 200000,
                                                                                                    100001]
assert LB[0]["P"] == "a" and LB[0]["words"][:1] == ["baaaa"] and LB[0]["words"][-1].startswith("a")  # = T7's doc
assert LF[0]["words"][:2] == ["baaaa", "aaaaa"] and moved(sim_stable("a", LF[0]["words"]), LF[0]["words"]) == 200000
assert moved(sim_stable("a", LF[2]["words"]), LF[2]["words"]) == 200000 and moved(sim_stable("a", LB[1]["words"]),
                                                                                  LB[1]["words"]) == 200000
rand = [t for t in tests if "random" in t["label"]]
mix = {"empty": sum(not t["words"] for t in rand),
       "all valid": sum(bool(t["words"]) and t["valid_count"] == len(t["words"]) for t in rand),
       "none valid": sum(bool(t["words"]) and t["valid_count"] == 0 for t in rand),
       "repeats": sum(len(set(t["words"])) < len(t["words"]) for t in rand), "P empty": sum(t["P"] == "" for t in rand)}
assert all(v >= 5 for v in mix.values()), mix
print(f"    {len(B)} base + {len(F)} follow-up tests ({len(LB)} + {len(LF)} large) built in {build:.2f}s; order, "
      f"labels and limits right; large minimums recomputed; random mix {mix}")

# entry points: the Python picker and the C++ chooser
def ns_of(code):
    ns = {"__name__": "candidate"}
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [
    ("def isValid(s):\n    return True\ndef move_valid_first(words):\n    pass\n"
     "def move_valid_first_in_order(words):\n    pass\n", "move_valid_first", "move_valid_first_in_order"),
    ("class Solution:\n    def isValid(self, s):\n        return True\n    def moveValidFirst(self, words):\n"
     "        return words\n    def moveValidFirst2(self, words):\n        return 0\n",
     "Solution.moveValidFirst", "Solution.moveValidFirst2"),
    ("def is_valid(s):\n    return True\ndef count_valid(words):\n    return 0\ndef rearrange_array(words):\n    pass\n"
     "def rearrange_stable(words):\n    pass\n", "rearrange_array", "rearrange_stable"),
    ("def helper(words):\n    return words\ndef reorder(words):\n    pass\n", "reorder", None),
    ("def stable_partition(words):\n    pass\n", "stable_partition", "stable_partition"),
    ("def valid(w):\n    return True\ndef solve(words):\n    pass\n", "solve", None),
]
for code, base, fu in PICKS:
    ns = ns_of(code)
    assert m._pick(ns, False)[1] == base, (code, m._pick(ns, False)[1])
    try:
        got = m._pick(ns, True)[1]
    except EntryNotFound:
        got = None
    assert got == fu, (code, got)
R = cpp_runner_next
cfuncs = R.find_functions(R._strip(r'''
bool isValid(const string& s) { return true; }
void printWords(const vector<string>& w) { for (auto& x : w) cout << x << ' '; }
class Solution {
public:
    void moveValidFirstInOrder(vector<string>& words) {}
    vector<string> moveValidFirst(vector<string>& words) { return words; }
};
void debugDump(vector<string>& w) {}''', m.CPP_STRIP))
cb = R._choose(cfuncs, m.CPP["base"], [])
cf = R._choose(cfuncs, m.CPP["followup"], [cb])
assert (cb["name"], cf["name"]) == ("moveValidFirst", "moveValidFirstInOrder"), (cb, cf)
assert R._choose(R.find_functions("void printAll(vector<string>& w) {}\nvoid fix(vector<string>& w) {}\n"),
                 m.CPP["base"], [])["name"] == "fix"
for ret, want in (("int", True), ("static int", True), ("public: size_t", True), ("long long", True), ("bool", True),
                  ("inline bool", True), ("unsigned", True), ("void", False), ("vector<string>", False),
                  ("auto", False), ("string", False), ("vector<string>&", False)):
    assert R._scalar_return(ret) == want, ret
print(f"    entry points: Python picks {len(PICKS)} layouts right (stubs, LeetCode class, foo2, lone follow-up-like "
      f"name); the C++ chooser skips the stub and print/debug helpers; scalar returns recognised")

# CPP_STRIP: his declarations and stubs go, keeping line breaks; anything else stays
STUBS = [
    "bool isValid(string s);",
    "bool isValid(const string &s) { if (s.empty()) { return false; } return s[0] == '{'; }",
    'static bool isValid(const std::string& s) {\n    // pretend P = "a" }\n    return s.rfind("a}", 0) == 0;\n}',
    "bool Solution::isValid(string s) const {\n    return s.size() > 0;\n}",
    "bool isValid(string_view s);",
    "inline bool isValid(const char* s) { return *s == 'a'; }",
    "virtual bool isValid(string s) override;",
    "bool isValid (std::string const& word) noexcept { return true; }",
]
for s in STUBS:
    out = R._strip("int a;\n" + s + "\nint b;\n", m.CPP_STRIP)
    assert out == "int a;\n" + "\n" * s.count("\n") + "\nint b;\n", (s, out)
member = ("class Solution {\npublic:\n    bool isValid(string s) const { return true; }\n"
          "    void f(vector<string>& w) {}\n};")
assert R._strip(member, m.CPP_STRIP) == member.replace("bool isValid(string s) const { return true; }", "")
KEEP = ["bool isValidWord(string s) { return true; }", "bool ok = isValid(words[i]);",
        "bool isValid(string s, string p) { return true; }", "    if (isValid(w)) cnt++;", "return isValid(s);",
        "bool isValid(true);"]
for s in KEEP:
    assert R._strip(s, m.CPP_STRIP) == s, s
print(f"    CPP_STRIP removes {len(STUBS) + 1} declaration / stub forms (member, out-of-class, braces inside strings "
      f"and comments) with line numbers kept, and leaves {len(KEEP)} look-alikes alone")


# ---------------------------------------------------------------- (c) and (d) sample solutions through the graders
PY = {
    "py two pointers + write pointer, own isValid stub (correct)": '''
def isValid(s):              # stub so I can test; the real API is given
    return s.startswith("a")


def move_valid_first(words):
    i, j = 0, len(words) - 1
    while i < j:
        while i < j and isValid(words[i]):
            i += 1
        while i < j and not isValid(words[j]):
            j -= 1
        if i < j:
            words[i], words[j] = words[j], words[i]
            i += 1
            j -= 1


def move_valid_first_in_order(words):
    k = 0
    for i in range(len(words)):
        if isValid(words[i]):
            words[k], words[i] = words[i], words[k]
            k += 1


w = ["ad", "awe", "cat", "apple", "dog"]
move_valid_first(w)
print(w)
''',
    "py LeetCode class, self.isValid stub, follow-up moveValidFirst2 returns the count (correct)": '''
class Solution:
    def isValid(self, s):
        return s[:1] == "a"      # stub

    def moveValidFirst(self, words):
        l, r = 0, len(words) - 1
        while l < r:
            if self.isValid(words[l]):
                l += 1
            elif not self.isValid(words[r]):
                r -= 1
            else:
                words[l], words[r] = words[r], words[l]
                l += 1
                r -= 1
        return words

    def moveValidFirst2(self, words):
        k = 0
        for i, w in enumerate(words):
            if self.isValid(w):
                if i != k:
                    words[k], words[i] = words[i], words[k]
                k += 1
        return k
''',
    "py BUG extra array (stable); follow-up pop/insert per word (O(n^2))": '''
def move_valid_first(words):
    good = [w for w in words if isValid(w)]
    bad = [w for w in words if not isValid(w)]
    words[:] = good + bad


def move_valid_first_in_order(words):
    k = 0
    for i in range(len(words)):
        if isValid(words[i]):
            words.insert(k, words.pop(i))
            k += 1
''',
    "py BUG pointer loops without their own bounds; follow-up two pointers (order lost)": '''
def move_valid_first(words):
    i, j = 0, len(words) - 1
    while i < j:
        while isValid(words[i]):
            i += 1
        while not isValid(words[j]):
            j -= 1
        if i < j:
            words[i], words[j] = words[j], words[i]


def move_valid_first_in_order(words):
    i, j = 0, len(words) - 1
    while i < j:
        if isValid(words[i]):
            i += 1
        elif not isValid(words[j]):
            j -= 1
        else:
            words[i], words[j] = words[j], words[i]
            i += 1
            j -= 1
''',
    "py BUG single write pointer (too many moves); follow-up right, with an lru_cache helper": '''
from functools import lru_cache


@lru_cache(maxsize=None)
def valid(w):
    return isValid(w)


def move_valid_first(words):
    k = 0
    for i, w in enumerate(words):
        if valid(w):
            words[k], words[i] = words[i], words[k]
            k += 1


def move_valid_first_in_order(words):
    k = 0
    for i in range(len(words)):
        if valid(words[i]):
            words[k], words[i] = words[i], words[k]
            k += 1
''',
}

CPP = {
    "cpp two pointers + write pointer, isValid declared, main() with a test (correct)": r'''
#include <bits/stdc++.h>
using namespace std;

bool isValid(string s);   // given API

// two pointers: i skips valid words, j skips invalid words, swap the misplaced pair
void move_valid_first(vector<string>& words) {
    int i = 0, j = (int)words.size() - 1;
    while (i < j) {
        while (i < j && isValid(words[i])) i++;
        while (i < j && !isValid(words[j])) j--;
        if (i < j) swap(words[i++], words[j--]);
    }
}

void move_valid_first_in_order(vector<string>& words) {
    int k = 0;
    for (int i = 0; i < (int)words.size(); i++) {
        if (isValid(words[i])) {
            if (i != k) swap(words[k], words[i]);
            k++;
        }
    }
}

int main() {
    vector<string> w = {"ad", "awe", "cat", "apple", "dog"};
    move_valid_first(w);
    for (auto& s : w) cout << s << " ";
}
''',
    "cpp LeetCode class: member isValid stub, std::partition, follow-up returns the count (correct)": r'''
class Solution {
public:
    bool isValid(const string& s) {          // stub so it compiles (pretend P = "a")
        return !s.empty() && s[0] == 'a';
    }

    vector<string> moveValidFirst(vector<string>& words) {
        partition(words.begin(), words.end(), [&](const string& w) { return isValid(w); });
        return words;
    }

    int moveValidFirstInOrder(vector<string>& words) {
        int k = 0;
        for (int i = 0; i < (int)words.size(); i++)
            if (isValid(words[i])) swap(words[k++], words[i]);
        return k;
    }
};
''',
    "cpp own isValid with a body, Solution::isValid defined outside the class, follow-up by value (correct)": r'''
// my own version so the file compiles; the real API replaces it
bool isValid(const string& s) {
    string P = "a";
    if (s.size() < P.size()) { return false; }
    return s.compare(0, P.size(), P) == 0;   // "}" in a comment is fine
}

class Solution {
public:
    bool isValid(string s);
    void rearrange(vector<string>& words) {
        int l = 0, r = words.size() - 1;
        while (l < r) {
            if (isValid(words[l])) { l++; continue; }
            if (!isValid(words[r])) { r--; continue; }
            swap(words[l], words[r]);
            l++; r--;
        }
    }
    vector<string> rearrangeStable(vector<string> words) {
        int k = 0;
        for (int i = 0; i < (int)words.size(); i++)
            if (isValid(words[i])) swap(words[k++], words[i]);
        return words;
    }
};

bool Solution::isValid(string s) { return s.find("a") == 0; }
''',
    "cpp BUG stable_partition; follow-up erase + insert per word (O(n^2))": r'''
void moveValidFirst(vector<string>& words) {
    stable_partition(words.begin(), words.end(), isValid);
}

void moveValidFirstInOrder(vector<string>& words) {
    int k = 0;
    for (int i = 0; i < (int)words.size(); i++) {
        if (isValid(words[i])) {
            string w = words[i];
            words.erase(words.begin() + i);
            words.insert(words.begin() + k, w);
            k++;
        }
    }
}
''',
    "cpp BUG no i < j check before the swap; follow-up two pointers (order lost)": r'''
void move_valid_first(vector<string>& words) {
    int n = words.size();
    int i = 0, j = n - 1;
    while (i < j) {
        while (i < n && isValid(words[i])) i++;
        while (j >= 0 && !isValid(words[j])) j--;
        if (i == n || j < 0) break;
        swap(words[i], words[j]);
    }
}

void move_valid_first_in_order(vector<string>& words) {
    int i = 0, j = (int)words.size() - 1;
    while (i < j) {
        if (isValid(words[i])) i++;
        else if (!isValid(words[j])) j--;
        else swap(words[i++], words[j--]);
    }
}
''',
    "cpp BUG restarts the right pointer from the end for every word (O(n^2) calls), no follow-up": r'''
void moveValidFirst(vector<string>& words) {
    int n = words.size();
    for (int i = 0; i < n; i++) {
        if (isValid(words[i])) continue;
        for (int j = n - 1; j > i; j--) {
            if (isValid(words[j])) { swap(words[i], words[j]); break; }
        }
    }
}
''',
    "cpp BUG size_t j = words.size() - 1 (empty array); follow-up right": r'''
class Solution {
public:
    void moveValidFirst(vector<string>& words) {
        size_t i = 0, j = words.size() - 1;
        while (i < j) {
            if (isValid(words[i])) i++;
            else if (!isValid(words[j])) j--;
            else swap(words[i++], words[j--]);
        }
    }
    void moveValidFirstInOrder(vector<string>& words) {
        size_t k = 0;
        for (size_t i = 0; i < words.size(); i++)
            if (isValid(words[i])) swap(words[k++], words[i]);
    }
};
''',
}


def fails(sim, group):
    out = set()
    for t in group:
        try:
            ok = m.check(sim(t["P"], list(t["words"])), t)[0]
        except IndexError:
            ok = False
        if not ok:
            out.add(t["label"])
    return out


TL = {c["id"]: c["label"] for c in m.CASES}
LBL, LFL = [t["label"] for t in LB], [t["label"] for t in LF]
SMALL_B, SMALL_F = [t for t in B if t not in LB], [t for t in F if t not in LF]
stable_b, stable_f = fails(sim_stable, B), fails(sim_stable, SMALL_F)
lomuto_b, unbounded_b, cross_b, ifelse_f = (fails(sim_lomuto, B), fails(sim_unbounded, B), fails(sim_cross, B),
                                            fails(sim_if_else, F))
empty_b = {t["label"] for t in B if not t["words"]}
assert unbounded_b == {t["label"] for t in B if len(t["words"]) >= 2 and t["valid_count"] in (0, len(t["words"]))}
assert cross_b == {t["label"] for t in B if len(t["words"]) >= 2 and 0 < t["valid_count"] < len(t["words"])}
assert not fails(sim_restart, SMALL_B) and not fails(sim_if_else, B) and not fails(sim_lomuto, F)
assert {LBL[1], LBL[2]} == stable_b & set(LBL) == lomuto_b & set(LBL) and set(LFL) <= ifelse_f
assert fails(sim_stable, LF) == {LFL[0], LFL[2]} and fails(sim_step_both, SMALL_B)
print(f"(d) the bugs, simulated: stable fails {len(stable_b)} base + {len(stable_f)} small follow-up tests, the single "
      f"write pointer {len(lomuto_b)}, unbounded pointers {len(unbounded_b)} (all or none valid), the unchecked swap "
      f"{len(cross_b)} (every mixed input), two pointers {len(ifelse_f)} follow-up tests (order)")

EXPECT = {
    "py two pointers + write pointer, own isValid stub (correct)": {"all_pass": True},
    "py LeetCode class, self.isValid stub, follow-up moveValidFirst2 returns the count (correct)": {"all_pass": True},
    "py BUG extra array (stable); follow-up pop/insert per word (O(n^2))": {
        "only_base": stable_b, "within_fu": stable_f | set(LFL), "fail": sorted(stable_f) + [LFL[0], LFL[2]],
        "pass": [TL["T2"], TL["T3"], TL["T4"], LBL[0], LBL[3], LBL[4]],
        "detail": {TL["T1"]: "4 slots changed where 2 is the minimum", LBL[1]: "200000 slots changed"}},
    "py BUG pointer loops without their own bounds; follow-up two pointers (order lost)": {
        "only_base": unbounded_b, "only_fu": ifelse_f, "fail": [TL["T2"], TL["T3"], LBL[3], LBL[4], TL["F2"]],
        "pass": [TL["T1"], TL["T4"], TL["T5"], TL["T6"], LBL[0], LBL[1], LBL[2]],
        "detail": {TL["T2"]: "IndexError", TL["T3"]: "IndexError", TL["F2"]: "lost their order"}},
    "py BUG single write pointer (too many moves); follow-up right, with an lru_cache helper": {
        "only_base": lomuto_b, "only_fu": set(), "fail": [TL["T1"], LBL[1], LBL[2]], "pass": [LBL[0], LBL[3], LBL[4]]},
    "cpp two pointers + write pointer, isValid declared, main() with a test (correct)": {"all_pass": True},
    "cpp LeetCode class: member isValid stub, std::partition, follow-up returns the count (correct)": {
        "all_pass": True},
    "cpp own isValid with a body, Solution::isValid defined outside the class, follow-up by value (correct)": {
        "all_pass": True},
    "cpp BUG stable_partition; follow-up erase + insert per word (O(n^2))": {
        "only_base": stable_b, "only_fu": stable_f | set(LFL), "timeouts": 3,
        "detail": {LFL[0]: "timed out", LFL[1]: "timed out", LFL[2]: "timed out", TL["T1"]: "4 slots changed"}},
    "cpp BUG no i < j check before the swap; follow-up two pointers (order lost)": {
        "only_base": cross_b, "only_fu": ifelse_f, "fail": [TL["T1"], TL["T5"]], "pass": [TL["T2"], TL["T3"], TL["T4"]],
        "detail": {TL["T5"]: "after"}},
    "cpp BUG restarts the right pointer from the end for every word (O(n^2) calls), no follow-up": {
        "only_base": {LBL[0], LBL[2], LBL[4]}, "only_fu": {t["label"] for t in F}, "timeouts": 3,
        "detail": {LBL[0]: "timed out", LBL[2]: "timed out", LBL[4]: "timed out"}},
    "cpp BUG size_t j = words.size() - 1 (empty array); follow-up right": {
        "only_base": empty_b, "only_fu": set(), "detail": {TL["T4"]: "crashed"}},
}
SUMMARY = []


def verify(name, raw):
    exp = EXPECT[name]
    res = raw.get("results") or []
    if not res:
        return [f"no results ({raw.get('error')})"]
    failed = {r["label"] for r in res if not r["passed"]}
    fb = {r["label"] for r in res if not r["passed"] and r["scope"] == "base"}
    ff = failed - fb
    det = {r["label"]: r.get("detail", "") for r in res}
    out = [] if len(res) == len(tests) else [f"{len(res)} results for {len(tests)} tests"]
    if exp.get("all_pass") and failed:
        first = sorted(failed)[0]
        out.append(f"{len(failed)} failures, e.g. {first}: {det[first][:140]}")
    for key, got in (("only_base", fb), ("only_fu", ff)):
        if key in exp:
            extra, missing = got - exp[key], exp[key] - got
            if extra:
                out.append(f"{key}: unexpected failures {sorted(extra)[:4]}")
            if missing:
                out.append(f"{key}: should fail {sorted(missing)[:4]}")
    if "within_fu" in exp and ff - exp["within_fu"]:
        out.append(f"unexpected follow-up failures {sorted(ff - exp['within_fu'])[:4]}")
    out += [f"should fail: {x}" for x in exp.get("fail", []) if x not in failed]
    out += [f"should pass: {x} ({det.get(x)})" for x in exp.get("pass", []) if x in failed]
    out += [f"{x}: detail {det.get(x)!r} lacks {w!r}" for x, w in exp.get("detail", {}).items()
            if w not in det.get(x, "")]
    if "timeouts" in exp:
        n_to = sum("timed out" in d for d in det.values())
        if n_to != exp["timeouts"]:
            out.append(f"{n_to} timeouts, expected {exp['timeouts']}")
    return out


def report(name, raw):
    s = evaluator.summarize(raw)
    res = raw.get("results") or []
    print(f"{name}: entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}" + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:3]:
        print(f"    FAIL {r['label']}: {r.get('detail', '')[:110]}")
    for r in res:
        if "large" in r["label"] and (not r["passed"] or r["label"] in (LBL[0], LFL[0])):
            print(f"    {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms')} ms {r['label'][:58]}: "
                  f"{r.get('detail', '')[:80]}")
    bad = verify(name, raw)
    print("    =>", "as expected" if not bad else "PROBLEM: " + "; ".join(bad))
    if bad:
        PROBLEMS.append((name, bad))
    SUMMARY.append((name, s.get("base_passed"), s.get("base_total"), s.get("followup_passed"), s.get("followup_total"),
                    sum("timed out" in (r.get("detail") or "") for r in res)))


print(f"\n(c)/(d) sample solutions ({time.time() - START:.0f}s)")
for name, src in PY.items():
    report(name, evaluator.run_hidden_tests("validfirst", src))
for name, src in CPP.items():
    raw = cpp_runner_next.run("validfirst", src)
    if not raw.get("compiled"):
        print(name, "DID NOT COMPILE:", raw.get("error"))
        PROBLEMS.append((name, ["did not compile"]))
        continue
    report(name, raw)


# ---------------------------------------------------------------- (e) regression: cpp_runner_next vs cpp_runner
class _KeepDir:
    """Stands in for the tempfile module inside a runner, so that the generated candidate.cpp can be read back."""

    def __init__(self, path):
        self.path = path

    def TemporaryDirectory(self):
        path = self.path

        class _Dir:
            def __enter__(self):
                shutil.rmtree(path, ignore_errors=True)
                path.mkdir(parents=True)
                return str(path)

            def __exit__(self, *exc):
                return False
        return _Dir()


def cpp_samples(script):
    for node in ast.parse((FILES / script).read_text()).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "CPP" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit(f"no CPP samples in {script}")


def run_with(runner, tag, pid, src):
    saved = runner.tempfile
    runner.tempfile = _KeepDir(SCRATCH / tag)
    try:
        raw = runner.run(pid, src)
    finally:
        runner.tempfile = saved
    cpp = SCRATCH / tag / "candidate.cpp"
    return raw, cpp.read_text() if cpp.exists() else None


def outcome(r):
    return r["label"], r["scope"], r["passed"], bool(r.get("skipped")), r.get("detail")


def noisy(a, b):
    """A difference that a rerun of the same program can produce: a test near its time limit, or a program with
    undefined behaviour that crashes with a different signal (the unchanged cpp_runner flips between "bus error" and
    "segmentation fault" on such a sample from run to run)."""
    da, db = a.get("detail") or "", b.get("detail") or ""
    crash = da.startswith("crashed") and db.startswith("crashed") and outcome(a)[:4] == outcome(b)[:4]
    return crash or "timed out" in da + db or a.get("skipped") or b.get("skipped")


print(f"\n(e) regression: the earlier modules' C++ samples through cpp_runner and cpp_runner_next "
      f"({time.time() - START:.0f}s)")
TOP = ("language", "compiled", "entry", "error", "warning", "ignored", "compile_error")
reg_samples = reg_tests = 0
noise = []
for script, pid in (("validate_timeout.py", "timeout"), ("validate_streak.py", "streak"),
                    ("validate_pairs.py", "pairs"), ("validate_topk.py", "topk")):
    for name, src in cpp_samples(script).items():
        for attempt in (1, 2):
            (ro, so), (rn, sn) = run_with(cpp_runner, "old", pid, src), run_with(cpp_runner_next, "new", pid, src)
            diffs = [(a, b) for a, b in zip(ro["results"], rn["results"]) if outcome(a) != outcome(b)]
            if not diffs or not all(noisy(a, b) for a, b in diffs):
                break
        bad = []
        if so is None or so != sn:
            bad.append("generated programs differ" if so and sn else "no program generated")
        if {k: ro.get(k) for k in TOP} != {k: rn.get(k) for k in TOP}:
            bad.append(f"top-level fields differ: {[k for k in TOP if ro.get(k) != rn.get(k)]}")
        if len(ro["results"]) != len(rn["results"]):
            bad.append(f"{len(ro['results'])} vs {len(rn['results'])} results")
        if diffs and all(noisy(a, b) for a, b in diffs) and so == sn:
            noise.append((pid, name[:40], [f"{a['label'][:40]}: {a.get('detail')} / {b.get('detail')}"
                                           for a, b in diffs]))
        elif diffs:
            bad.append(f"{len(diffs)} results differ, e.g. {outcome(diffs[0][0])} vs {outcome(diffs[0][1])}")
        reg_samples += 1
        reg_tests += len(ro["results"])
        passed = sum(r["passed"] for r in rn["results"])
        print(f"    {pid:8s} {name[:72]:72s} {passed:4d}/{len(rn['results'])} passed, "
              + ("identical program and results" if not bad and not diffs else "identical program; results differ "
                 "only by nondeterminism (below)" if not bad else "PROBLEM: " + "; ".join(bad)))
        if bad:
            PROBLEMS.append((f"regression {pid}: {name}", bad))
print(f"    {reg_samples} samples, {reg_tests} test results compared"
      + (f"; differences a rerun of the same program also shows (time limit, crash signal of undefined "
         f"behaviour): {noise}" if noise else ""))


def full_regression():
    """Run the earlier validate scripts end to end, once as they are and once with cpp_runner_next standing in for
    cpp_runner, and compare their output (timings masked)."""
    wrap = ("import runpy, sys; sys.dont_write_bytecode = True; sys.path.insert(0, {root!r}); {swap}"
            "runpy.run_path({script!r}, run_name='__main__')")
    swap = "import cpp_runner as cpp_runner_next; sys.modules['cpp_runner'] = cpp_runner_next; "
    mask = re.compile(r"\d+(?:\.\d+)? ?(?:ms|s)\b")
    for script in ("validate_timeout.py", "validate_streak.py", "validate_pairs.py"):
        outs = []
        for sw in ("", swap):
            code = wrap.format(root=str(ROOT), swap=sw, script=str(FILES / script))
            p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=1800)
            outs.append((p.returncode, mask.sub("#", p.stdout).splitlines()))
        (rc0, a), (rc1, b) = outs
        diff = [(x, y) for x, y in zip(a, b) if x != y] + ([("length", (len(a), len(b)))] if len(a) != len(b) else [])
        print(f"    {script}: exit {rc0} / {rc1} (cpp_runner / cpp_runner_next), {len(a)} output lines, "
              + ("identical" if not diff and rc0 == rc1 else f"{len(diff)} lines differ: {diff[:2]}"))
        if diff or rc0 != rc1:
            PROBLEMS.append((f"full regression {script}", diff[:3]))


if "--full" in sys.argv:
    print(f"    --full: the validate scripts end to end ({time.time() - START:.0f}s)")
    full_regression()

shutil.rmtree(SCRATCH, ignore_errors=True)
print(f"\n{len(SUMMARY)} samples: " + "; ".join(f"{n.split(' ')[0]} {n.split(' ', 1)[1][:38]}: {bp}/{bt} + {fp}/{ft}"
                                               + (f" ({to} timeouts)" if to else "")
                                               for n, bp, bt, fp, ft, to in SUMMARY))
print(f"SUMMARY ({time.time() - START:.0f}s):", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): "
      f"{PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

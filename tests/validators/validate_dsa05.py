"""Validate problems/dsa05.py (Product type-ahead): references vs brute force and two other algorithms on random
inputs, cases and the wrong answers their texts quote, hidden tests (order, keys, limits, labels, constraints, answers),
check() diagnostics, entry points (Python _pick and the C++ choosers), sample solutions through the real graders
(harness.py and cpp_runner), end to end through evaluator.run_tests_for, and prompt rendering (dsa05 is added to
problems.IDS in memory only).

    python3 validate_dsa05.py            everything
    python3 validate_dsa05.py cpp BUG    only the sample solutions whose names contain one of the words"""
import os
import itertools
import json
import random
import shutil
import subprocess
import sys
import time
from bisect import bisect_left, bisect_right
from pathlib import Path

ROOM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room"))
sys.path.insert(0, ROOM)
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
import problems  # noqa: E402

if "dsa05" not in problems.IDS:
    problems.IDS.append("dsa05")  # in memory only: the file is not touched
from problems import cases_for_prompt, get, statement_with_marker  # noqa: E402
from problems import dsa05 as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []
ONLY = sys.argv[1:]
SCRATCH = Path(__file__).resolve().parent / "dsa05_validate_tmp"  # the candidate file for the Python harness


def run_python(src):
    """evaluator.run_hidden_tests, but the harness process first adds dsa05 to problems.IDS (in memory), since the
    module is not registered yet."""
    SCRATCH.mkdir(exist_ok=True)
    path = SCRATCH / "candidate.py"
    path.write_text(src)
    boot = (f"import sys; sys.path.insert(0, {ROOM!r}); import problems; problems.IDS.append('dsa05'); "
            f"sys.argv = ['harness.py', 'dsa05', {str(path)!r}]; import harness; harness.main()")
    p = subprocess.run([sys.executable, "-I", "-c", boot], capture_output=True, text=True, timeout=900, cwd=ROOM)
    lines = [ln for ln in p.stdout.strip().splitlines() if ln.startswith("{")]
    if not lines:
        return {"error": "test runner crashed: " + (p.stderr.strip()[-400:] or "no output")}
    return json.loads(lines[-1])


# ---------------------------------------------------------------------------------------------------------------
# Independent algorithms (none uses m.reference's bisect-per-prefix or m.past)
# ---------------------------------------------------------------------------------------------------------------
def two_pointers(products, word):
    lo, hi, out = 0, len(products) - 1, []
    for i, c in enumerate(word):
        while lo <= hi and (len(products[lo]) <= i or products[lo][i] != c):
            lo += 1
        while lo <= hi and (len(products[hi]) <= i or products[hi][i] != c):
            hi -= 1
        out.append(products[lo:min(lo + 3, hi + 1)])
    return out


def trie_suggest(products, word):
    root = {}
    for p in sorted(products):  # the first three names through a node are its suggestions
        node = root
        for ch in p:
            node = node.setdefault(ch, {"#": []})
            if len(node["#"]) < 3:
                node["#"].append(p)
    out, node = [], root
    for ch in word:
        node = node.get(ch) if node is not None else None
        out.append(list(node["#"]) if node else [])
    return out


def trie_counts(products, queries):
    root = {}
    for p in products:
        node = root
        for ch in p:
            node = node.setdefault(ch, {"#": 0})
            node["#"] += 1
    out = []
    for q in queries:
        node = root
        for ch in q:
            node = node.get(ch) if node else None
        out.append(node["#"] if node else 0)
    return out


def key_counts(products, queries):
    """bisect with a key: the names whose first |q| letters equal q."""
    return [bisect_right(products, q, key=lambda p, k=len(q): p[:k]) - bisect_left(products, q, key=lambda p, k=len(q):
                                                                                     p[:k]) for q in queries]


# (a) references vs brute force and the independent algorithms, both scopes
t0 = time.time()
rng = random.Random(1268 * 7)
for it in range(20000):
    letters = rng.choice(("ab", "abc", "az", "yz", "xyz", "mno", m.ALPHABET))
    longest = rng.randint(1, 7)
    products = m.random_catalog(rng, rng.randint(1, 14), letters, longest)
    assert products and products == sorted(set(products)), products
    word = m.random_word(rng, products, letters, longest)
    ref = m.reference(products, word)
    assert ref == m.brute(products, word) == two_pointers(products, word) == trie_suggest(products, word), (products,
                                                                                                          word)
    queries = [m.random_query(rng, products, letters, longest) for _ in range(rng.randint(1, 8))]
    assert all(queries), queries
    cnt = m.reference_counts(products, queries)
    assert cnt == m.brute_counts(products, queries) == trie_counts(products, queries) == key_counts(products, queries)
tiny = ["".join(t) for k in (1, 2) for t in itertools.product("az", repeat=k)]  # every catalog over a and z, every
words = ["".join(t) for k in (1, 2, 3) for t in itertools.product("az", repeat=k)]  # word and query up to 3 letters
combos = 0
for r in range(1, len(tiny) + 1):
    for sub in itertools.combinations(tiny, r):
        products = sorted(sub)
        for w in words:
            assert m.reference(products, w) == m.brute(products, w) == two_pointers(products, w), (products, w)
            combos += 1
        assert m.reference_counts(products, words) == m.brute_counts(products, words) == trie_counts(products, words)
assert m.past("az") == "a{" and m.past("zz") == "z{" and "zzzz" < m.past("z") and m.past("go") == "gp"
print(f"(a) reference == brute force == two pointers == trie on 20000 random inputs, and counts == brute force == "
      f"trie == bisect with a key; exhaustive over every catalog of a/z names up to 2 letters ({combos} catalog-word "
      f"pairs, all queries up to 3 letters); {time.time() - t0:.1f}s")

# ---------------------------------------------------------------------------------------------------------------
# Models of the wrong solutions (each returns what the buggy code returns)
# ---------------------------------------------------------------------------------------------------------------
def model_upper(products, word):
    """upper_bound(prefix) (or products[mid] <= prefix) as the block's start, then the prefix check."""
    out = []
    for i in range(1, len(word) + 1):
        pre = word[:i]
        lo = bisect_right(products, pre)
        out.append([p for p in products[lo:lo + 3] if p.startswith(pre)])
    return out


def model_nocheck(products, word):
    """The three names after lower_bound (the end checked), no prefix check."""
    out = []
    for i in range(1, len(word) + 1):
        lo = bisect_left(products, word[:i])
        out.append(products[lo:lo + 3])
    return out


def model_fewer(products, word):
    """Stops at the first letter without a match (that letter's empty list is not added)."""
    ref = m.reference(products, word)
    return ref[:next((i for i, x in enumerate(ref) if not x), len(ref))]


def model_lt(products, word):
    """The two narrowing pointers with lo < hi instead of lo <= hi."""
    lo, hi, out = 0, len(products) - 1, []
    for i, c in enumerate(word):
        while lo < hi and (len(products[lo]) <= i or products[lo][i] != c):
            lo += 1
        while lo < hi and (len(products[hi]) <= i or products[hi][i] != c):
            hi -= 1
        out.append(products[lo:min(lo + 3, hi + 1)])
    return out


def model_nolen(products, word):
    """Python's two pointers without the length check: products[lo][i] raises IndexError on a short name."""
    lo, hi, out = 0, len(products) - 1, []
    for i, c in enumerate(word):
        while lo <= hi and products[lo][i] != c:
            lo += 1
        while lo <= hi and products[hi][i] != c:
            hi -= 1
        out.append(products[lo:min(lo + 3, hi + 1)])
    return out


def model_contains(products, word):
    return [[p for p in products if word[:i] in p][:3] for i in range(1, len(word) + 1)]


def model_hi_last(products, word):
    """A hand-written lower bound with hi = n - 1 (it never returns n), then no prefix check."""
    out = []
    for i in range(1, len(word) + 1):
        lo = min(bisect_left(products, word[:i]), len(products) - 1)
        out.append(products[lo:lo + 3])
    return out


def cnt_equal(products, queries):
    """upper_bound(q) - lower_bound(q): only the names equal to q."""
    return [bisect_right(products, q) - bisect_left(products, q) for q in queries]


def cnt_upper_left(products, queries):
    """upper_bound(q) as the left end: a name equal to q is left out."""
    return [bisect_left(products, m.past(q)) - bisect_right(products, q) for q in queries]


def cnt_plus_z(products, queries):
    return [bisect_left(products, q + "z") - bisect_left(products, q) for q in queries]


def carry(q):
    s, i = list(q), len(q) - 1
    while i >= 0 and s[i] == "z":
        s[i], i = "a", i - 1
    if i < 0:
        return None
    s[i] = chr(ord(s[i]) + 1)
    return "".join(s)


def cnt_carry(products, queries):
    """The right end at q's last letter raised with a carry; all z's: the end of the list."""
    out = []
    for q in queries:
        c = carry(q)
        out.append((len(products) if c is None else bisect_left(products, c)) - bisect_left(products, q))
    return out


def lists(text):
    """A case's expected text back to lists."""
    return json.loads(text)


# (b) cases: answers, docs, and the wrong answers their texts quote
C = {c["id"]: c for c in m.CASES}
assert [c["id"] for c in m.CASES] == ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "F1", "F2", "F3", "F4"]
assert all(set(c) == {"id", "label", "expected", "catches", "doc"} for c in m.CASES)
NS = {}
for c in m.CASES:
    if c["id"] == "F1":
        assert c["doc"] == m.FOLLOWUP_DOC
        continue
    if c["id"] in ("T8", "F4"):
        continue  # descriptions of large hidden tests, checked in (c)
    ns = {}
    exec(c["doc"], {}, ns)
    NS[c["id"]] = ns
    products = ns["products"]
    assert products == sorted(set(products)) and all(p.isalpha() and p.islower() for p in products), c["id"]
    if c["id"].startswith("T"):
        assert list(ns) == ["products", "word"], c["id"]
        exp = m.reference(products, ns["word"])
        assert exp == m.brute(products, ns["word"]) == lists(c["expected"]), c["id"]
    else:
        assert list(ns) == ["products", "queries"], c["id"]
        exp = m.reference_counts(products, ns["queries"])
        assert exp == m.brute_counts(products, ns["queries"]) == lists(c["expected"]), c["id"]
    if c["id"] != "T1":
        assert ("Correct: " + c["expected"]) in c["catches"], c["id"]
P = {k: v["products"] for k, v in NS.items()}
W = {k: v.get("word") for k, v in NS.items()}
Q = {k: v.get("queries") for k, v in NS.items()}
# T1: upper_bound loses "mouse" after "mouse"; four names match "m" and "mo"
assert model_upper(P["T1"], W["T1"])[-1] == ["mousepad", "mousetrap"] and model_upper(P["T1"], W["T1"])[:4] == \
    m.reference(P["T1"], W["T1"])[:4]
assert [p for p in P["T1"] if p.startswith("m")] == ["mouse", "mousepad", "mousetrap", "movie"]
assert all(x == ["mouse", "mousepad", "mousetrap"] for x in m.reference(P["T1"], W["T1"]))
assert '["mouse", "mousepad", "mousetrap"] after every letter' in C["T1"]["catches"]
# T2: two lists when stopping early; no prefix check keeps apple, apply, apron
assert len(model_fewer(P["T2"], W["T2"])) == 2
assert model_nocheck(P["T2"], W["T2"])[2:] == [["apple", "apply", "apron"]] * 2
assert bisect_left(P["T2"], "ape") == 0
# T3: lower_bound is the end; hi = n - 1 without the check gives cat three times
assert bisect_left(P["T3"], "d") == len(P["T3"]) and model_hi_last(P["T3"], W["T3"]) == [["cat"]] * 3
# T4: no prefix check
assert model_nocheck(P["T4"], W["T4"])[2:] == [["car", "card", "cat"], ["card", "cat", "dog"]]
# T5: lo < hi keeps abc; lower_bound("abd") is the end
assert model_lt(P["T5"], W["T5"]) == [["abc"]] * 3 and bisect_left(P["T5"], "abd") == 1 == len(P["T5"])
# T6: contains
assert model_contains(P["T6"], W["T6"]) == [["apple", "pineapple", "snapple"]] * 3
# T7: two pointers without the length check fail on "a"; the name "a" comes before "ab"
try:
    model_nolen(P["T7"], W["T7"])
    PROBLEMS.append(("T7", ["two pointers without the length check did not fail"]))
except IndexError:
    pass
assert m.reference(P["T7"], W["T7"])[0][:2] == ["a", "ab"]
# F2 and F3
assert cnt_equal(P["F2"], Q["F2"]) == [1, 0, 0, 0, 0] and cnt_upper_left(P["F2"], Q["F2"]) == [5, 2, 7, 1, 0]
assert cnt_plus_z(P["F3"], Q["F3"]) == [2, 0, 1, 1, 1, 2] and cnt_carry(P["F3"], Q["F3"])[0] == 4
assert cnt_carry(P["F3"], Q["F3"])[1:] == m.reference_counts(P["F3"], Q["F3"])[1:]  # only "az" goes wrong
# statement, follow-up and SPEC
assert m.reference(*m.EXAMPLES[0]) == [["mobile", "moneypot", "monitor"]] * 2 + [["mouse", "mousepad"]] * 3
assert m.reference(*m.EXAMPLES[1]) == [["baggage", "bags", "banner"]] * 2 + [["baggage", "bags"], ["bags"]]
assert m.reference_counts(*m.FOLLOWUP_EXAMPLE) == [5, 2, 2, 0, 0] and "Output: [5, 2, 2, 0, 0]" in m.FOLLOWUP_DOC
for prods, w in m.EXAMPLES:
    assert f"products = {m._fmt(prods)}, word = \"{w}\"" in m.STATEMENT
assert f"queries = {m._fmt(m.FOLLOWUP_EXAMPLE[1])}" in m.FOLLOWUP_DOC and m._fmt(m.EX1) in m.FOLLOWUP_DOC
assert "vector<vector<string>> suggest(const vector<string>& products, const string& word)" in m.STATEMENT
assert "vector<int> count_matches(const vector<string>& products, const vector<string>& queries)" in m.FOLLOWUP_DOC
assert m.CPP_BASE in m.SPEC and m.CPP_COUNT in m.SPEC and m.CPP_REFERENCE == m.CPP_BASE + "\n" + m.CPP_COUNT
assert "[1, 0, 0, 0, 0]" in m.SPEC and "[5, 2, 7, 1, 0]" in m.SPEC and "[2, 0, 1, 1, 1, 2]" in m.SPEC
for x in ("1 <= n <= 10^6", "10^7 letters", "1 to 3000", "2 x 10^4"):
    assert x in m.STATEMENT, x
print("(b) case answers:", {k: (v["expected"] if len(v["expected"]) < 50 else v["expected"][:47] + "...")
                            for k, v in C.items() if k not in ("T8", "F1", "F4")})
print("    quoted wrong answers verified: T1 upper_bound, T2 two lists and no prefix check, T3 end and hi = n - 1, T4 "
      "no prefix check, T5 lo < hi, T6 contains, T7 IndexError, F2 equal-only and upper-left, F3 q + z and the carry; "
      "the examples and the SPEC's code checked")

# (c) hidden tests: order, keys, limits, labels, constraints, answers; check() diagnostics
t0 = time.time()
tests = m.hidden_tests()
build = time.time() - t0
assert tests == m.hidden_tests()  # deterministic
labels = [t["label"] for t in tests]
assert len(set(labels)) == len(labels)
kinds = [("large " if t["label"].startswith(("large", "follow-up large")) else "small ") + t["scope"] for t in tests]
order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
assert order == ["small base", "small followup", "large base", "large followup"], order
LB = [t for t in tests if t["label"].startswith("large")]
LF = [t for t in tests if t["label"].startswith("follow-up large")]
SB = [t for t in tests if t["scope"] == "base" and t not in LB]
SF = [t for t in tests if t["scope"] == "followup" and t not in LF]
for t in tests:
    lab, base = t["label"], t["scope"] == "base"
    assert set(t) == {"label", "scope", "products", "word" if base else "queries", "expected", "timeout",
                      "cpp_timeout"}, lab
    assert t["timeout"] == 10 and t["cpp_timeout"] == (3 if t in LB + LF else 2), lab
    if base:
        assert ("large" in lab) == lab.startswith("large") and ("random" in lab) == lab.startswith("random"), lab
    else:
        assert lab.startswith("follow-up") and ("large" in lab) == lab.startswith("follow-up large"), lab
        assert ("random" in lab) == lab.startswith("follow-up: random"), lab
    prods = t["products"]
    assert 1 <= len(prods) <= 10 ** 6 and sum(map(len, prods)) <= 10 ** 7, lab
    assert all(prods[i] < prods[i + 1] for i in range(len(prods) - 1)), lab  # sorted and distinct
    assert all(1 <= len(p) <= 3000 and p.isascii() and p.isalpha() and p.islower() for p in prods), lab
    if base:
        w = t["word"]
        assert 1 <= len(w) <= 2 * 10 ** 4 and w.isascii() and w.isalpha() and w.islower(), lab
        assert len(t["expected"]) == len(w), lab
    else:
        qs = t["queries"]
        assert 1 <= len(qs) <= 2 * 10 ** 5 and sum(map(len, qs)) <= 2 * 10 ** 6, lab
        assert all(1 <= len(q) <= 2 * 10 ** 4 and q.isascii() and q.isalpha() and q.islower() for q in qs), lab
    assert m.check(t["expected"], t)[0], lab
for t in SB:
    assert t["expected"] == m.brute(t["products"], t["word"]) == two_pointers(t["products"], t["word"]), t["label"]
for t in SF:
    assert t["expected"] == m.brute_counts(t["products"], t["queries"]) == key_counts(t["products"], t["queries"])
for t in LB:
    assert t["expected"] == two_pointers(t["products"], t["word"]), t["label"]  # O(n + L), independent
for t in LF:
    assert t["expected"] == key_counts(t["products"], t["queries"]), t["label"]
assert sum(x.startswith("random") for x in labels) == 150 and sum(x.startswith("follow-up: random") for x in labels) \
    == 40
assert len(SB) == 174 and len(SF) == 55 and len(LB) == 3 and len(LF) == 2, (len(SB), len(SF), len(LB), len(LF))


def differs(ts, model, counts=False):
    """Labels of the tests whose answer the model gets wrong (an exception counts as wrong)."""
    out = set()
    for t in ts:
        try:
            got = model(t["products"], t["queries"] if counts else t["word"])
        except (IndexError, ValueError):
            got = None
        if got != t["expected"]:
            out.add(t["label"])
    return out


cov = {"upper_bound": len(differs(SB, model_upper)), "no prefix check": len(differs(SB, model_nocheck)),
       "fewer lists": len(differs(SB, model_fewer)), "lo < hi": len(differs(SB, model_lt)),
       "no length check": len(differs(SB, model_nolen)), "contains": len(differs(SB, model_contains)),
       "fu equal only": len(differs(SF, cnt_equal, True)), "fu upper left": len(differs(SF, cnt_upper_left, True)),
       "fu q + z": len(differs(SF, cnt_plus_z, True)), "fu carry": len(differs(SF, cnt_carry, True))}
assert min(cov.values()) >= 5, cov
print(f"(c) {len(SB)} small base (150 random) + {len(SF)} small follow-up (40 random) + {len(LB)} + {len(LF)} large "
      f"tests, built in {build:.2f}s, deterministic, in order, within the constraints; small answers == brute force, "
      f"large answers == two pointers / bisect with a key")
print("    small tests that catch each mistake:", cov)
for t in LB + LF:
    size = f"word {len(t['word']):,}" if t["scope"] == "base" else f"{len(t['queries']):,} queries"
    print(f"    {t['label'][:86]:86} {len(t['products']):>9,} names, {size}")
L1, L2, L3 = LB
F1L, F2L = LF
# T8 and F4 describe the large tests
deep = L1["products"][-3:]
assert deep[0] == "z" and len(deep[1]) == 101 and len(deep[2]) == 200 and deep[1] == deep[2][:100] + "e"
assert L1["word"].startswith(deep[2]) and len(L1["word"]) == 20000 and L1["products"][:-3] == L2["products"]
assert L1["expected"][0] == deep and all(x == deep[1:] for x in L1["expected"][1:100])
assert all(x == [deep[2]] for x in L1["expected"][100:200]) and not any(L1["expected"][200:])
cat = L2["products"]
assert 990000 <= len(cat) <= 999000 and sum(p.startswith(m.STEM) and len(p) == 25 for p in cat) == 100000
assert sum(len(p) <= 5 and set(p) <= set(m.DENSE) for p in cat) == len(cat) - 100000
assert len(L2["word"]) == 20000 and L2["word"].startswith("abcdq") and sum(map(bool, L2["expected"])) == 4
assert F1L["products"] == F2L["products"] == cat and len(F2L["queries"]) == 200000
assert set(F2L["queries"]) <= set(m.DENSE + "q") | {"qw"} | {a + b for a in m.DENSE for b in m.DENSE}
one = [c for q, c in zip(F2L["queries"], F2L["expected"]) if len(q) == 1 and q != "q"]
two = [c for q, c in zip(F2L["queries"], F2L["expected"]) if len(q) == 2 and q != "qw"]
assert 54000 < sum(one) / len(one) < 58000 and 3300 < sum(two) / len(two) < 3700, (sum(one) / len(one),
                                                                                  sum(two) / len(two))
assert {c for q, c in zip(F2L["queries"], F2L["expected"]) if q in ("q", "qw")} == {100000}
print(f"    T8 and F4 match their tests; F4's blocks: {sum(one) / len(one):,.0f} names for one letter, "
      f"{sum(two) / len(two):,.0f} for two; mean block {sum(F1L["expected"]) / 200000:,.0f} (mixed queries) and "
      f"{sum(F2L['expected']) / 200000:,.0f} (F4)")
# check(): Python lists, tuples and C++ tokens; diagnostics
ex = {"scope": "base", "products": m.EX1, "word": "mouse", "expected": m.reference(m.EX1, "mouse")}
cpp_tokens = []
for row in ex["expected"]:
    cpp_tokens += [f"@{len(row)}"] + ["#" + x for x in row]
assert m.check(ex["expected"], ex)[0] and m.check(tuple(map(tuple, ex["expected"])), ex)[0]
assert m.check(cpp_tokens, ex)[0] and m._lists(["@0"]) == [[]] and m._lists([]) == [] and m._lists(["#a"]) is None
assert not m.check("mobile", ex)[0] and not m.check(None, ex)[0] and not m.check(["mobile", "mouse"], ex)[0]
assert not m.check([[1, 2]], ex)[0] and "one per typed letter" in m.check(None, ex)[1]
t1 = {"scope": "base", "products": P["T1"], "word": W["T1"], "expected": m.reference(P["T1"], W["T1"])}
assert "upper_bound" in m.check(model_upper(P["T1"], W["T1"]), t1)[1]
assert "more than three" in m.check([P["T1"]] * 5, t1)[1]
t2 = {"scope": "base", "products": P["T2"], "word": W["T2"], "expected": m.reference(P["T2"], W["T2"])}
assert "every letter needs a list" in m.check(model_fewer(P["T2"], W["T2"]), t2)[1]
assert "without checking the prefix" in m.check(model_nocheck(P["T2"], W["T2"]), t2)[1]
t6 = {"scope": "base", "products": P["T6"], "word": W["T6"], "expected": m.reference(P["T6"], W["T6"])}
assert "contains the typed text" in m.check(model_contains(P["T6"], W["T6"]), t6)[1]
assert "not in the catalog" in m.check([["apples"], ["apple"], ["apple"]], t6)[1]
assert "lexicographic order" in m.check([["mobile", "monitor", "moneypot"]] + ex["expected"][1:], ex)[1]
assert "only 2 of the 3" in m.check([["mobile", "moneypot"]] + ex["expected"][1:], ex)[1]
fu = {"scope": "followup", "products": P["F2"], "queries": Q["F2"], "expected": m.reference_counts(P["F2"], Q["F2"])}
assert m.check([6, 2, 7, 1, 0], fu)[0] and m.check((6, 2, 7, 1, 0), fu)[0] and m.check([6.0, 2, 7, 1, 0], fu)[0]
assert not m.check([6, 2, 7, 1], fu)[0] and not m.check([True, 2, 7, 1, 0], fu)[0] and not m.check("62710", fu)[0]
assert "upper_bound(q) as the right end" in m.check([1, 0, 0, 0, 0], fu)[1]
assert "upper_bound(q) as the left end" in m.check([5, 2, 7, 1, 0], fu)[1]
fz = {"scope": "followup", "products": P["F3"], "queries": Q["F3"], "expected": m.reference_counts(P["F3"], Q["F3"])}
assert 'q + "z"' in m.check(cnt_plus_z(P["F3"], Q["F3"]), fz)[1]
assert "carry" in m.check(cnt_carry(P["F3"], Q["F3"]), fz)[1]
big = m.check(L1["expected"][:1] + [[]] * 19999, L1)
assert not big[0] and "the first 2 letters" not in big[1] and len(big[1]) < 400, big
print("    check(): Python lists and tuples and the C++ printer's tokens accepted; diagnostics name upper_bound, more "
      "than three, missing lists, no prefix check, contains, names not in the catalog, the order, too few, and in the "
      "follow-up the equal-only and upper-left ends, q + \"z\" and the carry")

# (d) entry points: Python _pick and the C++ choosers
def ns_of(code):
    ns = {"__name__": "candidate"}
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [  # (code, base entry, follow-up entry)
    ("def lower_bound(arr, x):\n    return 0\ndef starts_with(s, p):\n    return True\n"
     "def suggest(products, word):\n    return [['a']]\ndef count_matches(products, queries):\n    return [7]\n",
     "suggest", "count_matches"),
    ("class Solution:\n    def suggestedProducts(self, products, searchWord):\n        return [['a']]\n"
     "    def countMatches(self, products, queries):\n        return [7]\n",
     "Solution.suggestedProducts", "Solution.countMatches"),
    ("def count(products, prefix):\n    return 0\ndef batch_counts(products, queries):\n    return [7]\n"
     "def search_suggestions(products, searchWord):\n    return [['a']]\ndef binary_search(products, prefix):\n"
     "    return 0\n", "search_suggestions", "batch_counts"),
    ("def find_suggestions(products, word):\n    return [['a']]\ndef lower(products, p):\n    return 0\n",
     "find_suggestions", None),
    ("def typeahead(catalog, text):\n    return [['a']]\ndef count_prefix(products, prefix):\n    return 0\n",
     "typeahead", None),
    ("def solve(products, word):\n    return [['a']]\ndef solve_follow_up(products, queries):\n    return [7]\n",
     "solve", "solve_follow_up"),
    ("def helper(products, prefix, k=3):\n    return []\ndef get_suggestions(products, word):\n    return [['a']]\n"
     "def prefix_counts(products, prefixes):\n    return [7]\n", "get_suggestions", "prefix_counts"),
    ("def suggest_brute(products, word):\n    return [['b']]\ndef suggest_fast(products, word):\n    return [['a']]\n",
     "suggest_fast", None),
]
for code, base, fu in PICKS:
    ns = ns_of(code)
    assert m._pick(ns, False)[1] == base, (code, m._pick(ns, False)[1])
    try:
        got = m._pick(ns, True)[1]
    except EntryNotFound:
        got = None
    assert got == fu, (code, got)
run = m.entry(ns_of(PICKS[0][0]))
assert run.label == "suggest" and run({"scope": "base", "products": ["a"], "word": "a"}) == [["a"]]
assert run({"scope": "followup", "products": ["a"], "queries": ["a"]}) == [7]
try:
    m.entry(ns_of("def count_matches(products, queries):\n    return [7]\n"))
    PROBLEMS.append(("entry", ["a lone follow-up function was taken for the base"]))
except EntryNotFound:
    pass
assert getattr(cpp_runner._choose, "takes_chooser", False), "cpp_runner has no chooser hook"
CPP_LAYOUTS = [  # (code, base entry, follow-up entry)
    ("int lowerBound(const vector<string>& products, const string& target) { return 0; }\n"
     "bool startsWith(const string& s, const string& prefix) { return true; }\n"
     "vector<vector<string>> suggest(const vector<string>& products, const string& word) { return {}; }\n"
     "vector<int> count_matches(const vector<string>& products, const vector<string>& queries) { return {}; }\n",
     "suggest", "count_matches"),
    ("class Solution {\npublic:\n    vector<vector<string>> suggestedProducts(vector<string>& products, string "
     "searchWord) { return {}; }\n    vector<int> countMatches(vector<string>& products, vector<string>& queries) "
     "{ return {}; }\n};\n", "Solution().suggestedProducts", "Solution().countMatches"),
    ("vector<string> top3(const vector<string>& products, const string& prefix) { return {}; }\n"
     "std::vector<std::vector<std::string>> suggest(std::vector<std::string> products, std::string_view word) "
     "{ return {}; }\n", "suggest", None),
    ("vector<vector<string>>\nsuggest(const vector<string>& products, const string& word) { return {}; }\n",
     "suggest", None),
    ("typedef vector<vector<string>> vvs;\nunsigned int lb(const vector<string>& p, const string& w) { return 0; }\n"
     "vvs suggest(const vector<string>& p, const string& w) { return {}; }\n", "suggest", None),
    ("auto suggest(const vector<string>& p, const string& w) { return vector<vector<string>>(); }\n", "suggest", None),
    ("int lowerBound(const vector<string>& p, const string& w) { return 0; }\n", None, None),
    ("vector<long long> prefixCounts(const vector<string>& p, const vector<string>& q) { return {}; }\n"
     "vector<vector<string>> getSuggestions(vector<string>& p, string w) { return {}; }\n", "getSuggestions",
     "prefixCounts"),
    ("int countPrefix(const vector<string>& p, const string& q) { return 0; }\n"
     "vector<int> solve2(vector<string>& p, vector<string>& qs) { return {}; }\n", None, "solve2"),
]
for code, base, fu in CPP_LAYOUTS:
    funcs = cpp_runner.find_functions(code)
    cb = cpp_runner._choose(funcs, m.CPP["base"], [])
    cf = cpp_runner._choose(funcs, m.CPP["followup"], [cb] if cb else [])
    got = (cpp_runner._call(cb) if cb else None, cpp_runner._call(cf) if cf else None)
    assert got == (base, fu), (code, got)
    assert cb is None or cb["types"][1] == m.WORD_TYPE
print(f"(d) entry points: Python picks {len(PICKS)} layouts right (helpers, LeetCode class, a one-query count helper "
      f"next to the batch, find_suggestions, solve_follow_up, prefixes, the last of two suggesters; a lone follow-up "
      f"is not the base); the C++ choosers pick {len(CPP_LAYOUTS)} layouts right (int and bool helpers skipped, "
      f"string_view, std::, the type on the line above, a typedef, auto, vector<long long>, solve2)")
other = cpp_runner._choose(cpp_runner.find_functions("long long f(vector<int>& a, int k) { return 0; }"),
                           {"params": ["vec", "int"], "returns": "int", "names": ["f"]}, [])
assert other and other["name"] == "f" and other["types"] == ["vector<int>", "int"]  # other problems: unchanged

# (e) sample solutions through the real graders
PY = {}
PY["py bisect (correct)"] = r'''
from bisect import bisect_left


def suggest(products, word):
    result = []
    lo = 0
    prefix = ""
    for c in word:
        prefix += c
        lo = bisect_left(products, prefix, lo)
        top = []
        for name in products[lo:lo + 3]:
            if not name.startswith(prefix):
                break
            top.append(name)
        result.append(top)
    return result


def count_matches(products, queries):
    out = []
    for q in queries:
        first = bisect_left(products, q)
        last = bisect_left(products, q[:-1] + chr(ord(q[-1]) + 1), first)
        out.append(last - first)
    return out
'''
PY["py LeetCode class: two pointers, bisect with a key (correct)"] = r'''
from bisect import bisect_left, bisect_right


class Solution:
    def suggestedProducts(self, products, searchWord):
        lo, hi = 0, len(products) - 1
        res = []
        for i, c in enumerate(searchWord):
            while lo <= hi and (len(products[lo]) <= i or products[lo][i] != c):
                lo += 1
            while lo <= hi and (len(products[hi]) <= i or products[hi][i] != c):
                hi -= 1
            res.append(products[lo:min(lo + 3, hi + 1)])
        return res

    def countMatches(self, products, queries):
        res = []
        for q in queries:
            k = len(q)
            res.append(bisect_right(products, q, key=lambda p: p[:k]) - bisect_left(products, q, key=lambda p: p[:k]))
        return res
'''
PY["py trie (correct)"] = r'''
def suggest(products, word):
    root = {}
    for p in products:
        node = root
        for ch in p:
            if ch not in node:
                node[ch] = {"$": []}
            node = node[ch]
            if len(node["$"]) < 3:
                node["$"].append(p)
    res, node = [], root
    for ch in word:
        if node is not None:
            node = node.get(ch)
        res.append(node["$"] if node is not None else [])
    return res


def count_matches(products, queries):
    root = {}
    for p in products:
        node = root
        for ch in p:
            if ch not in node:
                node[ch] = {"#": 0}
            node = node[ch]
            node["#"] += 1
    out = []
    for q in queries:
        node = root
        for ch in q:
            node = node.get(ch)
            if node is None:
                break
        out.append(node["#"] if node is not None else 0)
    return out
'''
PY["py BUG bisect_right per prefix (upper bound)"] = PY["py bisect (correct)"].replace(
    "lo = bisect_left(products, prefix, lo)", "lo = bisect_right(products, prefix, lo)").replace(
    "from bisect import bisect_left", "from bisect import bisect_left, bisect_right")
PY["py BUG two pointers without the length check"] = PY["py LeetCode class: two pointers, bisect with a key (correct)"
                                                         ].replace("(len(products[lo]) <= i or products[lo][i] != c)",
                                                                   "products[lo][i] != c").replace(
    "(len(products[hi]) <= i or products[hi][i] != c)", "products[hi][i] != c")
PY["py BUG follow-up: bisect_right(q) as the right end"] = PY["py bisect (correct)"].replace(
    "last = bisect_left(products, q[:-1] + chr(ord(q[-1]) + 1), first)", "last = bisect_right(products, q)").replace(
    "from bisect import bisect_left", "from bisect import bisect_left, bisect_right")
PY["py BUG brute force (times out)"] = r'''
def suggest(products, word):
    res = []
    for i in range(1, len(word) + 1):
        prefix = word[:i]
        res.append([p for p in products if p.startswith(prefix)][:3])
    return res


def count_matches(products, queries):
    return [sum(1 for p in products if p.startswith(q)) for q in queries]
'''
for name in ("py BUG bisect_right per prefix (upper bound)", "py BUG two pointers without the length check",
             "py BUG follow-up: bisect_right(q) as the right end"):
    assert PY[name].count("bisect_right") + PY[name].count("products[lo][i] != c") >= 2, name

CPP = {}
CPP["cpp Rahil style: binary search helpers (correct)"] = r'''
int lowerBound(const vector<string>& products, const string& target) {
    int lo = 0, hi = products.size();
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (products[mid] < target) lo = mid + 1;
        else hi = mid;
    }
    return lo;
}

bool startsWith(const string& s, const string& prefix) {
    if (s.size() < prefix.size()) return false;
    for (int i = 0; i < prefix.size(); i++) {
        if (s[i] != prefix[i]) return false;
    }
    return true;
}

vector<vector<string>> suggest(const vector<string>& products, const string& word) {
    vector<vector<string>> ans;
    string prefix = "";
    for (char c : word) {
        prefix += c;
        int idx = lowerBound(products, prefix);
        vector<string> cur;
        for (int k = idx; k < products.size() && k < idx + 3; k++) {
            if (!startsWith(products[k], prefix)) break;
            cur.push_back(products[k]);
        }
        ans.push_back(cur);
    }
    return ans;
}

vector<int> count_matches(const vector<string>& products, const vector<string>& queries) {
    vector<int> ans;
    for (const string& q : queries) {
        int left = lowerBound(products, q);
        int lo = left, hi = products.size();       // the first name whose first |q| letters come after q
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (products[mid].compare(0, q.size(), q) <= 0) lo = mid + 1;
            else hi = mid;
        }
        ans.push_back(lo - left);
    }
    return ans;
}
'''
CPP["cpp the SPEC's reference (correct)"] = m.CPP_REFERENCE
CPP["cpp class: two pointers and an upper_bound comparator (correct)"] = r'''
class Solution {
public:
    vector<vector<string>> suggestedProducts(vector<string>& products, string searchWord) {
        int l = 0, r = (int)products.size() - 1;
        vector<vector<string>> res;
        for (int i = 0; i < (int)searchWord.size(); i++) {
            char c = searchWord[i];
            while (l <= r && ((int)products[l].size() <= i || products[l][i] != c)) l++;
            while (l <= r && ((int)products[r].size() <= i || products[r][i] != c)) r--;
            vector<string> cur;
            for (int k = l; k <= r && k < l + 3; k++) cur.push_back(products[k]);
            res.push_back(cur);
        }
        return res;
    }
    vector<int> countMatches(vector<string>& products, vector<string>& queries) {
        vector<int> res;
        for (string& q : queries) {
            auto first = lower_bound(products.begin(), products.end(), q);
            auto last = upper_bound(first, products.end(), q, [](const string& key, const string& name) {
                return name.compare(0, key.size(), key) > 0;
            });
            res.push_back(last - first);
        }
        return res;
    }
};
'''
CPP["cpp trie with the first three names and counts (correct)"] = r'''
struct Node {
    Node* next[26] = {};
    vector<string> top;
    int count = 0;
};

Node* build(const vector<string>& products) {
    Node* root = new Node();
    for (const string& p : products) {
        Node* cur = root;
        for (char c : p) {
            if (!cur->next[c - 'a']) cur->next[c - 'a'] = new Node();
            cur = cur->next[c - 'a'];
            cur->count++;
            if (cur->top.size() < 3) cur->top.push_back(p);
        }
    }
    return root;
}

vector<vector<string>> suggest(const vector<string>& products, const string& word) {
    Node* cur = build(products);
    vector<vector<string>> res;
    for (char c : word) {
        if (cur) cur = cur->next[c - 'a'];
        res.push_back(cur ? cur->top : vector<string>());
    }
    return res;
}

vector<int> count_matches(const vector<string>& products, const vector<string>& queries) {
    Node* root = build(products);
    vector<int> res;
    for (const string& q : queries) {
        Node* cur = root;
        for (char c : q) {
            cur = cur->next[c - 'a'];
            if (!cur) break;
        }
        res.push_back(cur ? cur->count : 0);
    }
    return res;
}
'''
CPP["cpp BUG off-by-one: products[mid] <= prefix (an upper bound)"] = CPP[
    "cpp Rahil style: binary search helpers (correct)"].replace(
    "int idx = lowerBound(products, prefix);", "int idx = upperBound(products, prefix);").replace(
    "bool startsWith(", """int upperBound(const vector<string>& products, const string& target) {
    int lo = 0, hi = products.size();
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (products[mid] <= target) lo = mid + 1;
        else hi = mid;
    }
    return lo;
}

bool startsWith(""", 1)
CPP["cpp BUG off-by-one: two pointers with l < r"] = CPP[
    "cpp class: two pointers and an upper_bound comparator (correct)"].replace(
    "while (l <= r && ((int)products[l]", "while (l < r && ((int)products[l]").replace(
    "while (l <= r && ((int)products[r]", "while (l < r && ((int)products[r]")
CPP["cpp BUG missed edge case: stops at the first letter without a match"] = m.CPP_REFERENCE.replace(
    "        result.push_back(top);\n", "        if (top.empty()) break;\n        result.push_back(top);\n")
CPP["cpp BUG missed edge case: three names after lower_bound, no prefix check"] = CPP[
    "cpp Rahil style: binary search helpers (correct)"].replace(
    "            if (!startsWith(products[k], prefix)) break;\n", "")
CPP["cpp BUG O(n^2): every name at every letter (substr), and every name per query"] = r'''
vector<vector<string>> suggestedProducts(vector<string>& products, string searchWord) {
    vector<vector<string>> ans;
    string prefix = "";
    for (char c : searchWord) {
        prefix += c;
        vector<string> temp;
        for (string& p : products) {
            if (p.substr(0, prefix.size()) == prefix) temp.push_back(p);
            if (temp.size() == 3) break;
        }
        ans.push_back(temp);
    }
    return ans;
}

vector<int> countMatches(vector<string>& products, vector<string>& queries) {
    vector<int> ans;
    for (string& q : queries) {
        int c = 0;
        for (string& p : products) if (p.substr(0, q.size()) == q) c++;
        ans.push_back(c);
    }
    return ans;
}
'''
CPP["cpp BUG O(n^2): the binary search helper takes the vector by value"] = CPP[
    "cpp Rahil style: binary search helpers (correct)"].replace(
    "int lowerBound(const vector<string>& products, const string& target) {",
    "int lowerBound(vector<string> products, string target) {")
CPP["cpp BUG wrong follow-up: upper_bound(q) - lower_bound(q)"] = m.CPP_BASE + r'''
vector<int> count_matches(const vector<string>& products, const vector<string>& queries) {
    vector<int> res;
    for (const string& q : queries) {
        auto first = lower_bound(products.begin(), products.end(), q);
        auto last = upper_bound(products.begin(), products.end(), q);
        res.push_back(last - first);
    }
    return res;
}
'''
CPP["cpp BUG wrong follow-up: q + 'z' as the right end"] = m.CPP_BASE + r'''
vector<int> count_matches(const vector<string>& products, const vector<string>& queries) {
    vector<int> res;
    for (const string& q : queries) {
        int first = lower_bound(products.begin(), products.end(), q) - products.begin();
        int last = lower_bound(products.begin(), products.end(), q + "z") - products.begin();
        res.push_back(last - first);
    }
    return res;
}
'''
CPP["cpp BUG wrong follow-up: the last letter raised with a carry"] = m.CPP_BASE + r'''
vector<int> count_matches(const vector<string>& products, const vector<string>& queries) {
    vector<int> res;
    for (const string& q : queries) {
        auto first = lower_bound(products.begin(), products.end(), q);
        string next = q;
        int i = (int)next.size() - 1;
        while (i >= 0 && next[i] == 'z') {      // z rolls over to a and carries
            next[i] = 'a';
            i--;
        }
        auto last = products.end();
        if (i >= 0) {
            next[i]++;
            last = lower_bound(products.begin(), products.end(), next);
        }
        res.push_back(last - first);
    }
    return res;
}
'''
CPP["cpp BUG O(count) follow-up: walking the block to count"] = m.CPP_BASE + r'''
vector<int> count_matches(const vector<string>& products, const vector<string>& queries) {
    vector<int> res;
    for (const string& q : queries) {
        int i = lower_bound(products.begin(), products.end(), q) - products.begin();
        int c = 0;
        while (i < (int)products.size() && products[i].compare(0, q.size(), q) == 0) {
            c++;
            i++;
        }
        res.push_back(c);
    }
    return res;
}
'''
CPP["cpp base only: two pointers (no follow-up)"] = CPP[
    "cpp class: two pointers and an upper_bound comparator (correct)"].split("    vector<int> countMatches")[0] + "};\n"
CPP["cpp scan that stops at the first letter without a match (informational: passes, as SPEC says)"] = r'''
vector<vector<string>> suggest(const vector<string>& products, const string& word) {
    vector<vector<string>> res(word.size());
    string prefix;
    for (int i = 0; i < (int)word.size(); i++) {
        prefix += word[i];
        for (const string& p : products) {
            if (p.compare(0, prefix.size(), prefix) == 0) {
                res[i].push_back(p);
                if (res[i].size() == 3) break;
            }
        }
        if (res[i].empty()) break;      // nothing matches now, so nothing will match later
    }
    return res;
}
''' + "\n" + m.CPP_COUNT
for a, b in (("cpp BUG off-by-one: products[mid] <= prefix (an upper bound)", "upperBound(products, prefix)"),
             ("cpp BUG off-by-one: two pointers with l < r", "while (l < r && ((int)products[r]"),
             ("cpp BUG missed edge case: stops at the first letter without a match", "if (top.empty()) break;"),
             ("cpp BUG missed edge case: three names after lower_bound, no prefix check", "for (int k = idx;"),
             ("cpp BUG O(n^2): the binary search helper takes the vector by value", "lowerBound(vector<string> p"),
             ("cpp base only: two pointers (no follow-up)", "suggestedProducts")):
    assert b in CPP[a] and CPP[a] != CPP["cpp Rahil style: binary search helpers (correct)"], a
assert "startsWith(products[k]" not in CPP["cpp BUG missed edge case: three names after lower_bound, no prefix check"]
assert "countMatches" not in CPP["cpp base only: two pointers (no follow-up)"]

B = [t for t in tests if t["scope"] == "base"]
F = [t for t in tests if t["scope"] == "followup"]
BL, FL = {t["label"] for t in B}, {t["label"] for t in F}
LB1, LB2, LB3 = (t["label"] for t in LB)
LF1, LF2 = (t["label"] for t in LF)
TL = {c["id"]: c["label"] for c in m.CASES}
NONE = (set(), set())
EXPECT = {  # name: {"base": (must fail, may fail), "fu": (...), "detail": {label: text}, "all_pass": True}
    "py bisect (correct)": {"all_pass": True},
    "py LeetCode class: two pointers, bisect with a key (correct)": {"all_pass": True},
    "py trie (correct)": {"all_pass": True},
    "py BUG bisect_right per prefix (upper bound)": {"base": (differs(B, model_upper), set()), "fu": NONE,
                                                     "detail": {TL["T1"]: "upper_bound"}},
    "py BUG two pointers without the length check": {"base": (differs(B, model_nolen), set()), "fu": NONE,
                                                     "detail": {TL["T7"]: "IndexError"}},
    "py BUG follow-up: bisect_right(q) as the right end": {
        "base": NONE, "fu": (differs(F, cnt_equal, True), set()), "detail": {TL["F2"]: "upper_bound(q) as the right"}},
    "py BUG brute force (times out)": {
        "base": ({LB1, LB2}, set()), "fu": ({LF1, LF2}, set()),
        "detail": {LB1: "timed out", LB2: "timed out", LF1: "timed out", LF2: "not run"}},
    "cpp Rahil style: binary search helpers (correct)": {"all_pass": True},
    "cpp the SPEC's reference (correct)": {"all_pass": True},
    "cpp class: two pointers and an upper_bound comparator (correct)": {"all_pass": True},
    "cpp trie with the first three names and counts (correct)": {"all_pass": True},
    "cpp BUG off-by-one: products[mid] <= prefix (an upper bound)": {
        "base": (differs(B, model_upper), set()), "fu": NONE, "detail": {TL["T1"]: "upper_bound"}},
    "cpp BUG off-by-one: two pointers with l < r": {
        "base": (differs(B, model_lt), set()), "fu": NONE,
        "detail": {TL["T5"]: "'abc' does not start with the typed text"}},
    "cpp BUG missed edge case: stops at the first letter without a match": {
        "base": (differs(B, model_fewer), set()), "fu": NONE, "detail": {TL["T2"]: "every letter needs a list"}},
    "cpp BUG missed edge case: three names after lower_bound, no prefix check": {
        "base": (differs(B, model_nocheck), set()), "fu": NONE, "detail": {TL["T4"]: "without checking the prefix"}},
    "cpp BUG O(n^2): every name at every letter (substr), and every name per query": {
        "base": ({LB1, LB2}, set()), "fu": ({LF1, LF2}, set()),
        "detail": {LB1: "timed out", LB2: "timed out", LF1: "timed out", LF2: "not run"}},
    "cpp BUG O(n^2): the binary search helper takes the vector by value": {  # the follow-up uses the helper too
        "base": ({LB1, LB2}, set()), "fu": ({LF1, LF2}, set()),
        "detail": {LB1: "timed out", LB2: "timed out", LF1: "timed out", LF2: "not run"}},
    "cpp BUG wrong follow-up: upper_bound(q) - lower_bound(q)": {
        "base": NONE, "fu": (differs(F, cnt_equal, True), set()), "detail": {TL["F2"]: "upper_bound(q) as the right"}},
    "cpp BUG wrong follow-up: q + 'z' as the right end": {
        "base": NONE, "fu": (differs(F, cnt_plus_z, True), set()), "detail": {TL["F3"]: 'q + "z"'}},
    "cpp BUG wrong follow-up: the last letter raised with a carry": {
        "base": NONE, "fu": (differs(F, cnt_carry, True), set()), "detail": {TL["F3"]: "carry"}},
    "cpp BUG O(count) follow-up: walking the block to count": {
        "base": NONE, "fu": ({LF1, LF2}, set()), "detail": {LF1: "timed out", LF2: "timed out"}},
    "cpp base only: two pointers (no follow-up)": {"base": NONE, "fu": (FL, set()),
                                                   "detail": {TL["F2"]: "no follow-up function"}},
    "cpp scan that stops at the first letter without a match (informational: passes, as SPEC says)": {
        "all_pass": True},
}
for name in list(PY) + list(CPP):
    assert name in EXPECT, name
for name in ("py BUG bisect_right per prefix (upper bound)", "py BUG two pointers without the length check",
             "cpp BUG off-by-one: two pointers with l < r", "cpp BUG missed edge case: stops at the first letter "
             "without a match", "cpp BUG missed edge case: three names after lower_bound, no prefix check"):
    assert EXPECT[name]["base"][0] & {LB1, LB2}, name  # the large tests see these mistakes too
assert {LF1, LF2} <= EXPECT["cpp BUG wrong follow-up: upper_bound(q) - lower_bound(q)"]["fu"][0]
assert LF1 in EXPECT["cpp BUG wrong follow-up: q + 'z' as the right end"]["fu"][0]  # the stem queries ending before z


def verify(name, raw):
    exp = EXPECT[name]
    res = raw.get("results") or []
    if not res:
        return [f"no results ({raw.get('error')})"]
    det = {r["label"]: r.get("detail", "") for r in res}
    fb = {r["label"] for r in res if not r["passed"] and r["scope"] == "base"}
    ff = {r["label"] for r in res if not r["passed"] and r["scope"] == "followup"}
    if "informational" in name:  # deliberately slow: a timeout on a busy machine is not a defect
        timed_out = {r["label"] for r in res if not r["passed"] and "large" in r["label"]
                     and "timed out" in r.get("detail", "")}
        fb, ff = fb - timed_out, ff - timed_out
    out = []
    if len(res) != len(tests):
        out.append(f"{len(res)} results for {len(tests)} tests")
    if exp.get("all_pass") and fb | ff:
        out.append(f"{len(fb | ff)} failures, e.g. {[(x, det[x][:70]) for x in sorted(fb | ff)[:3]]}")
    # Margin: a correct solution should need at most about half the time limit. Wall-clock times swing with machine
    # load, so between half and 80% of the limit this is only a warning; above 80% grading could time out.
    slow_ms, risky_ms = (1500, 2400) if raw.get("language") == "C++" else (6000, 8000)
    slow = [(r["label"][:40], r["ms"]) for r in res if r["passed"] and r["ms"] > slow_ms]
    if exp.get("all_pass") and slow and "informational" not in name:
        risky = [(x, ms) for x, ms in slow if ms > risky_ms]
        if risky:
            out.append(f"passes too close to the time limit {risky[:3]}")
        else:
            print(f"      warning (busy machine?): slow passes {slow[:3]}")
    for key, got in (("base", fb), ("fu", ff)):
        if key in exp:
            want, may = exp[key]
            extra, missing = got - want - may, want - got
            if extra:
                out.append(f"{key}: unexpected failures {[(x, det[x][:60]) for x in sorted(extra)[:4]]}")
            if missing:
                out.append(f"{key}: should fail {sorted(missing)[:4]}")
    out += [f"{x[:40]}: detail {det.get(x, '')[:90]!r} lacks {w!r}" for x, w in exp.get("detail", {}).items()
            if w not in det.get(x, "")]
    return out


def report(name, raw, secs):
    s = evaluator.summarize(raw)
    print(f"  {name}: entry={raw.get('entry')} base {s['base_passed']}/{s['base_total']}, follow-up "
          f"{s['followup_passed']}/{s['followup_total']}, random fails {s['failed_random_count']} ({secs:.0f}s)"
          + (f", error={raw['error']}" if raw.get("error") else ""))
    for r in s["failed_named"][:2]:
        print(f"      FAIL {r['label'][:46]}: {r.get('detail', '')[:110]}")
    fu_fail = [r for r in s["followup_results"] if not r["passed"] and "large" not in r["label"]]
    for r in fu_fail[:1]:
        print(f"      FAIL {r['label'][:46]}: {r.get('detail', '')[:110]}")
    for r in raw.get("results", []):
        if r["label"].startswith(("large", "follow-up large")):
            print(f"      {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms'):>5} ms {r['label'][:72]}"
                  + ("" if r["passed"] else f": {r.get('detail', '')[:40]}"))
    bad = verify(name, raw)
    print("      =>", "as expected" if not bad else "PROBLEM: " + "; ".join(bad))
    if bad:
        PROBLEMS.append((name, bad))


print("(e) sample solutions through the real graders")
for name, src in PY.items():
    if not ONLY or any(o in name for o in ONLY):
        t0 = time.time()
        raw = run_python(src)
        raw["language"] = "Python"
        report(name, raw, time.time() - t0)
for name, src in CPP.items():
    if ONLY and not any(o in name for o in ONLY):
        continue
    t0 = time.time()
    raw = cpp_runner.run("dsa05", src)
    if not raw.get("compiled"):
        print("  ", name, "DID NOT RUN:", raw.get("error"))
        PROBLEMS.append((name, ["did not run: " + str(raw.get("error"))]))
        continue
    report(name, raw, time.time() - t0)

if not ONLY:
    # (f) end to end, as after a real interview: the statement, two pasted cases and the code, through run_tests_for
    def doc_with(code):
        text = statement_with_marker(m)
        cut = text.index(evaluator.MARKER)
        blocks = "".join(f">>> Test case {c['id']} (from interviewer) >>>\n{c['doc']}\n<<< end of test case <<<\n"
                         for c in m.CASES if c["id"] in ("T2", "F1"))
        return text[:cut] + blocks + text[cut:] + code
    evaluator.run_hidden_tests = lambda pid, source: run_python(source)  # in this process only
    for lang, src in (("Python", PY["py bisect (correct)"]),
                      ("C++", CPP["cpp Rahil style: binary search helpers (correct)"]),
                      ("C++", m.CPP_REFERENCE)):
        info = evaluator.run_tests_for({"problem": "dsa05"}, doc_with(src))
        ok = (info["language"] == lang and info.get("executed") and info["base_passed"] == info["base_total"]
              == len(B) and info["followup_passed"] == info["followup_total"] == len(F))
        print(f"(f) end to end ({lang}): language={info['language']} entry={info.get('entry')} base "
              f"{info.get('base_passed')}/{info.get('base_total')} follow-up {info.get('followup_passed')}/"
              f"{info.get('followup_total')} =>", "as expected" if ok else "PROBLEM")
        if not ok:
            PROBLEMS.append((f"end to end {lang}", [str(info.get("reason") or info.get("error"))]))

    # (g) prompt rendering, with dsa05 in problems.IDS in memory only
    import server  # noqa: E402
    mod = get("dsa05")
    stmt = statement_with_marker(mod)
    cases = cases_for_prompt(mod)
    prompt = server.build_prompt({"problem": "dsa05", "level": "L4", "persona": server.PERSONAS[0]})
    assert stmt.rstrip().endswith(problems.MARKER) and m.STATEMENT in stmt
    assert all(f"- {c['id']} ({c['label']})" in cases for c in m.CASES) and "Expected output: [6, 2, 7, 1, 0]" in cases
    assert "{{" not in prompt and m.SPEC in prompt and m.STATEMENT in prompt and m.TITLE in prompt and cases in prompt
    cat = [c for c in problems.catalog() if c["id"] == "dsa05"]
    assert cat and cat[0]["title"] == "Product type-ahead" and cat[0]["kind"] == "coding" and cat[0]["levels"] == ["L4"]
    with open(f"{ROOM}/problems/__init__.py") as fh:
        assert '"dsa05"' in fh.read()  # registered in problems.IDS since the module went live
    print(f"(g) statement_with_marker ({len(stmt)} chars), cases_for_prompt ({len(cases.splitlines())} lines) and "
          f"server.build_prompt ({len(prompt)} chars) render; catalog() lists it; __init__.py registers it")

    # (h) other problems' C++ through cpp_runner are unaffected (dsa05 patches nothing)
    vt = open(Path(__file__).resolve().parent / "validate_transform.py").read()
    k = vt.index('"cpp two pointers + runs (correct)": r\'\'\'') + len('"cpp two pointers + runs (correct)": r\'\'\'')
    for pid, src in (("transform", vt[k:vt.index("\'\'\'", k)]), ("dsa04", get("dsa04").CPP_REFERENCE)):
        raw = cpp_runner.run(pid, src)
        s_ = evaluator.summarize(raw)
        ok = s_["base_passed"] == s_["base_total"] > 0 and s_["followup_passed"] == s_["followup_total"] > 0
        print(f"(h) {pid}'s correct C++: base {s_['base_passed']}/{s_['base_total']}, follow-up "
              f"{s_['followup_passed']}/{s_['followup_total']} =>", "as expected" if ok else "PROBLEM")
        if not ok:
            PROBLEMS.append((f"{pid} regression", [str(raw.get("error"))]))

shutil.rmtree(SCRATCH, ignore_errors=True)
print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

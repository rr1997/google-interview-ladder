"""Validate problems/dsa04.py (Formula evaluator): references vs brute force and Python's own parser, cases and the
wrong answers their texts quote, hidden tests (order, keys, limits, constraints), check() diagnostics, entry points
(Python _pick and the C++ chooser hook), sample solutions through the real graders (harness.py via evaluator, and
cpp_runner), end to end through evaluator.run_tests_for, and prompt rendering (dsa04 added to problems.IDS in memory).

    python3 validate_dsa04.py            everything
    python3 validate_dsa04.py cpp BUG    only the sample solutions whose names contain one of the words"""
import os
import json
import random
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from functools import reduce
from pathlib import Path

ROOM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interview_room"))
sys.path.insert(0, ROOM)
sys.setrecursionlimit(200000)
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
import problems  # noqa: E402

if "dsa04" not in problems.IDS:
    problems.IDS.append("dsa04")  # in memory only: the file is not touched
from problems import cases_for_prompt, get, statement_with_marker  # noqa: E402
from problems import dsa04 as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []
LL_MIN, LL_MAX, INT_MIN, INT_MAX = -2 ** 63, 2 ** 63 - 1, -2 ** 31, 2 ** 31 - 1
ONLY = sys.argv[1:]
SCRATCH = Path(__file__).resolve().parent / "dsa04_validate_tmp"  # candidate files for the Python harness


def run_python(src):
    """evaluator.run_hidden_tests, but the harness process first adds dsa04 to problems.IDS (in memory), since the
    module is not registered yet."""
    SCRATCH.mkdir(exist_ok=True)
    path = SCRATCH / "candidate.py"
    path.write_text(src)
    boot = (f"import sys; sys.path.insert(0, {ROOM!r}); import problems; problems.IDS.append('dsa04'); "
            f"sys.argv = ['harness.py', 'dsa04', {str(path)!r}]; import harness; harness.main()")
    p = subprocess.run([sys.executable, "-I", "-c", boot], capture_output=True, text=True, timeout=420, cwd=ROOM)
    lines = [ln for ln in p.stdout.strip().splitlines() if ln.startswith("{")]
    if not lines:
        return {"error": "test runner crashed: " + (p.stderr.strip()[-400:] or "no output")}
    return json.loads(lines[-1])


def tdiv2(a, b):
    """Rounding toward zero, written differently from m.tdiv."""
    q = a // b
    return q + 1 if q < 0 and q * b != a else q


def alt_eval(expr, multi):
    """A second one-pass evaluator, character by character (independent of m's regex tokenizer). It also checks the
    constraints: valid grammar, names, arity, spaces only between tokens, numbers (|x| <= 10^18, no leading zeros),
    every partial result inside long long, no division by 0. Returns (value, depth)."""
    s, n, i = expr, len(expr), 0
    stack, depth, value, expect_value = [], 0, None, True
    while i < n:
        c = s[i]
        if c == " ":
            i += 1
            continue
        if expect_value:
            if c.isalpha():
                j = i
                while j < n and s[j].isalpha():
                    j += 1
                name = s[i:j]
                assert name in ("add", "sub", "mult", "div"), name
                while j < n and s[j] == " ":
                    j += 1
                assert j < n and s[j] == "(", (expr[:80], j)
                stack.append([name, []])
                depth = max(depth, len(stack))
                i = j + 1
                continue
            j = i + 1 if c == "-" else i
            k = j
            while k < n and s[k].isdigit():
                k += 1
            digits = s[j:k]
            assert digits and (digits == "0" or digits[0] != "0"), (expr[:80], i)
            value = int(s[i:k])
            assert abs(value) <= 10 ** 18
            i = k
            expect_value = False
        else:
            if c == ",":
                assert stack
                i += 1
                expect_value = True
                continue
            assert c == ")" and stack, (expr[:80], i)
            name, args = stack.pop()
            assert multi or len(args) == 2
            acc = args[0]
            for x in args[1:]:
                if name == "div":
                    assert x != 0
                    acc = tdiv2(acc, x)
                else:
                    acc = acc + x if name == "add" else acc - x if name == "sub" else acc * x
                assert LL_MIN <= acc <= LL_MAX
            value = acc
            i += 1
        if stack:  # a finished value is an argument of the innermost open call; ',' or ')' must follow
            stack[-1][1].append(value)
    assert not stack and value is not None and not expect_value, expr[:80]
    return value, depth


def by_eval(expr, multi):
    """Python's own parser, for shallow formulas."""
    def fn(name):
        def f(*args):
            assert multi or len(args) == 2
            return reduce(lambda a, b: m.OPS[name](a, b), args)
        return f
    return eval(expr, {"__builtins__": {}}, {k: fn(k) for k in m.NAMES})


# (a) references vs brute force vs Python's parser on random small inputs, both scopes
t0 = time.time()
rng = random.Random(6814472 * 7)
for it in range(12000):
    multi = it % 2 == 1
    text, v = m.random_formula(rng, rng.randint(0, 6), multi, p=rng.choice((0, 0.2, 0.5, 0.9)),
                               big=rng.choice((0, 0.1, 0.3)))
    text = m._gap(rng, 0.3) + text + m._gap(rng, 0.3)
    ref = m.reference_multi(text) if multi else m.reference(text)
    assert ref == v == m.brute(text, multi) == by_eval(text, multi) == alt_eval(text, multi)[0], text
    if not multi:
        assert m.reference_multi(text) == ref, text  # the follow-up's rules contain the base problem
for a in range(-60, 61):  # rounding toward zero, three ways
    for b in [x for x in range(-13, 14) if x]:
        assert m.tdiv(a, b) == tdiv2(a, b) == int(Fraction(a, b)) == int(a / b), (a, b)
try:
    m.reference("add(1, 2, 3)")
    PROBLEMS.append(("reference accepted three arguments", ""))
except ValueError:
    pass
print(f"(a) reference == brute force == Python's parser == a second evaluator on 12000 random inputs (half "
      f"follow-up), {time.time() - t0:.1f}s; rounding toward zero checked three ways; reference rejects 3 arguments")


# (b) cases: answers, docs, and the wrong answers their texts quote
def model(t_expr, fold, number=int):
    return m._value(t_expr, fold, number)


def wrap(v):
    return (v + 2 ** 31) % 2 ** 32 - 2 ** 31


FLOOR = lambda name, args: reduce(lambda a, b: a // b if name == "div" else m.OPS[name](a, b), args)  # noqa: E731
INT32 = lambda name, args: reduce(lambda a, b: wrap(m.OPS[name](a, b)), args)  # noqa: E731
DOUBLE = lambda name, args: reduce(  # noqa: E731
    lambda a, b: int(float(a) / float(b)) if name == "div" else m.OPS[name](a, b), args)
SWAP = lambda name, args: m.OPS[name](*args[::-1]) if name in ("sub", "div") else m.OPS[name](*args)  # noqa: E731
ZERO = lambda name, args: reduce(m.OPS[name], args, {"sub": 0, "div": 1}[name]) if name in ("sub", "div") \
    else reduce(m.OPS[name], args)  # noqa: E731
REVERSE = lambda name, args: reduce(m.OPS[name], args[::-1])  # noqa: E731
TWO = lambda name, args: reduce(m.OPS[name], args[:2])  # noqa: E731
NEG = lambda name, args: -args[0] if name == "sub" and len(args) == 1 else reduce(m.OPS[name], args)  # noqa: E731

C = {c["id"]: c for c in m.CASES}
assert len(m.CASES) == 11 and [c["id"] for c in m.CASES] == ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "F1", "F2",
                                                               "F3", "F4"]
E = {}
for c in m.CASES:
    if c["id"] == "F1":
        assert c["doc"] == m.FOLLOWUP_DOC
        continue
    ns = {}
    exec(c["doc"], {}, ns)
    assert list(ns) == ["expr"], c["id"]
    E[c["id"]] = ns["expr"]
    multi = c["id"].startswith("F")
    val, depth = alt_eval(ns["expr"], multi)
    exp = m.reference_multi(ns["expr"]) if multi else m.reference(ns["expr"])
    assert c["expected"] == str(exp) == str(val), c["id"]
    if depth < 50:
        assert m.brute(ns["expr"], multi) == by_eval(ns["expr"], multi) == exp, c["id"]
    assert ("correct: " + c["expected"]) in c["catches"].lower(), c["id"]
assert [C[k]["expected"] for k in ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "F2", "F3", "F4")] == [
    "-120", "-6", "18", "13000000000", "13", "333333333333333333", "10000", "17", "-315", "-3"]
assert model(E["T2"], FLOOR) == -8 and m.tdiv(-7, 2) == m.tdiv(7, -2) == -3 and -7 // 2 == 7 // -2 == -4
assert "mult " in E["T3"] and " )" in E["T3"] and E["T3"].startswith("  ") and E["T3"].endswith("  ")
assert 100000 * 100000 % 2 ** 32 == 1410065408 and wrap(3000000000) < 0 and 3000000000 > INT_MAX
assert model(E["T4"], INT32, lambda s: wrap(int(s))) == 115098112
assert model(E["T5"], SWAP) == 9 and E["T5"].index(",") < E["T5"].index("5)")  # the first ',' is inside div(20, 5)
assert model(E["T6"], DOUBLE) == 333333333333333312 and float(999999999999999999) == 1e18
assert len(E["T7"]) == 80001 and alt_eval(E["T7"], False)[1] == 10000
assert model(E["F2"], ZERO) == -13 and model(E["F2"], REVERSE) == -9 and model(E["F2"], TWO) == 29
assert model(E["F3"], NEG) == 315
assert m.reference(m.EXAMPLES[0]) == 5 and m.reference(m.EXAMPLES[1]) == 9 and "Output: 5 " in m.STATEMENT
assert "Output: 9 " in m.STATEMENT and all(f'expr = "{x}"' in m.STATEMENT for x in m.EXAMPLES)
assert m.reference_multi(m.FOLLOWUP_EXAMPLE) == 28 and "Output: 28 " in m.FOLLOWUP_DOC
assert f'expr = "{m.FOLLOWUP_EXAMPLE}"' in m.FOLLOWUP_DOC and m.tdiv(20, -3) == -6
assert "long long evaluate(const std::string& expr)" in m.STATEMENT
assert "long long evaluate_multi(const std::string& expr)" in m.FOLLOWUP_DOC
assert m.CPP_BASE in m.SPEC and m.CPP_LOOP in m.SPEC and m.CPP_LOOP in m.CPP_MULTI
assert "3 x 10^6 characters" in m.STATEMENT and "3 x 10^6 characters" in m.SPEC
print("(b) case answers:", {k: v["expected"] for k, v in C.items() if k != "F1"})
print("    quoted wrong answers verified: T2 floor -8, T4 int 115098112, T5 swapped 9, T6 double 333333333333333312, "
      "F2 from 0/1 -13, reversed -9, two arguments 29, F3 sub(5) = -5 gives 315; examples and SPEC code checked")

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
DEPTH = {}
for t in tests:
    lab = t["label"]
    assert set(t) == {"label", "scope", "expr", "expected", "timeout", "cpp_timeout"}, lab
    assert t["timeout"] == 10 and t["cpp_timeout"] == (3 if t in LB + LF else 2), lab
    if t["scope"] == "base":
        assert ("large" in lab) == lab.startswith("large"), lab
        assert ("random" in lab) == lab.startswith("random"), lab
    else:
        assert lab.startswith("follow-up"), lab
        assert ("large" in lab) == lab.startswith("follow-up large"), lab
        assert ("random" in lab) == lab.startswith("follow-up: random"), lab
    assert set(t["expr"]) <= set("adsubmltiv()-, 0123456789") and 1 <= len(t["expr"]) <= 3 * 10 ** 6, lab
    val, DEPTH[lab] = alt_eval(t["expr"], t["scope"] == "followup")
    assert val == t["expected"] and DEPTH[lab] <= 10000, lab
    if t["scope"] == "base":
        assert m.reference_multi(t["expr"]) == t["expected"], lab  # the follow-up solution also solves the base
    assert m.check(t["expected"], t)[0], lab
for t in SB + SF:
    multi = t["scope"] == "followup"
    assert m.brute(t["expr"], multi) == t["expected"], t["label"]
    if DEPTH[t["label"]] < 50:
        assert by_eval(t["expr"], multi) == t["expected"], t["label"]
assert sum(x.startswith("random") for x in labels) == 150 and sum(x.startswith("follow-up: random") for x in labels) \
    == 40
assert len(SB) == 178 and len(SF) == 55 and len(LB) == 4 and len(LF) == 3, (len(SB), len(SF), len(LB), len(LF))


def differs(ts, fold, number=int):
    out = []
    for t in ts:
        try:
            if m._value(t["expr"], fold, number) != t["expected"]:
                out.append(t["label"])
        except ArithmeticError:
            out.append(t["label"])
    return out


cov = {"floor": len(differs(SB, FLOOR)), "int32": len(differs(SB, INT32, lambda s: wrap(int(s)))),
       "double": len(differs(SB, DOUBLE)), "swap": len(differs(SB, SWAP)),
       "bare": sum("(" not in t["expr"] for t in SB),
       "name space": sum(bool(re.search(r"[a-z] +\(", t["expr"])) for t in SB),
       "space before , or )": sum(bool(re.search(r"[\d)] +[,)]", t["expr"])) for t in SB),
       "fu floor": len(differs(SF, FLOOR)), "fu zero start": len(differs(SF, ZERO)),
       "fu reverse": len(differs(SF, REVERSE)), "fu two args": len(differs(SF, TWO)),
       "fu sub(x) = -x": len(differs(SF, NEG)),
       "fu one-arg calls": sum(bool(re.search(r"\([^(),]*\)", t["expr"])) for t in SF)}
assert min(cov.values()) >= 4, cov
assert cov["floor"] >= 20 and cov["int32"] >= 40 and cov["swap"] >= 60 and cov["fu reverse"] >= 15, cov
print(f"(c) {len(SB)} small base (150 random) + {len(SF)} small follow-up (40 random) + {len(LB)} + {len(LF)} large "
      f"tests, built in {build:.2f}s, deterministic, in order, valid (grammar, names, arity, 64-bit partial results, "
      f"no division by 0, depth <= 10,000, at most 3 x 10^6 characters); answers match a second evaluator, and the "
      f"brute force and Python's parser on the small ones")
print("    small tests that catch each mistake:", cov)
for t in LB + LF:
    print(f"    {t['label'][:80]:80} {len(t['expr']):>9,} chars, depth {DEPTH[t['label']]:>5}, value {t['expected']}")
assert max(len(t["expr"]) for t in LB + LF if "nested" in t["label"]) <= 130000  # memory: depth x length stays small
assert min(len(t["expr"]) for t in LB + LF if "nested" not in t["label"]) >= 2600000
assert all(t["expected"] != 0 for t in LB + LF)
ft = {"scope": "base", "expr": "add(div(-7, 2), div(7, -2))", "expected": -6}
assert m.check(-6, ft) == (True, "-6 for 'add(div(-7, 2), div(7, -2))'") and m.check(-6.0, ft)[0]
assert not m.check(True, ft)[0] and not m.check("-6", ft)[0] and not m.check(None, ft)[0]
assert "rounding div down" in m.check(-8, ft)[1] and "expected -6 for" in m.check(-8, ft)[1]
assert "32-bit int" in m.check(115098112, {"scope": "base", "expr": E["T4"], "expected": 13000000000})[1]
assert "floating point" in m.check(333333333333333312, {"scope": "base", "expr": E["T6"], "expected": 333333333333333333})[1]
assert "swapping" in m.check(9, {"scope": "base", "expr": E["T5"], "expected": 13})[1]
fu = {"scope": "followup", "expr": E["F2"], "expected": 17}
assert "starting sub at 0" in m.check(-13, fu)[1] and "reverse order" in m.check(-9, fu)[1]
assert "first two arguments" in m.check(29, fu)[1]
assert "sub(x) as -x" in m.check(315, {"scope": "followup", "expr": E["F3"], "expected": -315})[1]
assert m.check(5, LB[1])[1] == f"returned 5, expected {LB[1]['expected']}"
print("    check(): ints and integral floats accepted, bools and strings refused; diagnostics name floor division, "
      "int overflow, double division, swapped arguments, the fold's start, reversed folds, two arguments, sub(x) = -x")


# (d) entry points: Python _pick and the C++ chooser
def ns_of(code):
    ns = {"__name__": "candidate"}
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [
    ("def tokenize(s):\n    return []\ndef evaluate(expr):\n    return 1\ndef evaluate_multi(expr):\n    return 2\n",
     "evaluate", "evaluate_multi"),
    ("def parse(s, i):\n    return 0\ndef helper(s):\n    return 0\ndef evaluate_expression(s):\n    return 1\n",
     "evaluate_expression", None),
    ("class Solution:\n    def parse(self):\n        return 0\n    def evaluate(self, expression):\n        return 1\n"
     "    def evaluateMulti(self, expression):\n        return 2\n", "Solution.evaluate", "Solution.evaluateMulti"),
    ("def evaluate_multi(expr):\n    return 2\ndef skip_spaces(s):\n    return 0\n", "evaluate_multi", "evaluate_multi"),
    ("def multiply(x):\n    return 0\ndef calc(expr):\n    return 1\ndef calc2(expr):\n    return 2\n", "calc", "calc2"),
    ("def is_valid(s):\n    return True\ndef run_formula(s):\n    return 1\n", "run_formula", None),
    ("def evaluate(expr, i=0):\n    return 1\ndef read_number(s):\n    return 0\n", "evaluate", None),
    ("def solve(s):\n    return 1\ndef solve_many(s):\n    return 2\ndef evaluateBinary(s):\n    return 3\n",
     "solve", "solve_many"),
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
assert run.label == "evaluate" and run({"scope": "base", "expr": "1"}) == 1 and run({"scope": "followup", "expr": "1"}) == 2
assert getattr(cpp_runner._choose, "takes_chooser", False), "the C++ chooser hook is not installed"
CPP_LAYOUTS = [  # (code, base entry, follow-up entry)
    ("vector<string> tokenize(const string& s) { return {}; }\nlong long helper(string& s, int& i) { return 0; }\n"
     "long long evaluate(string expr) { return 0; }\n", "evaluate", None),
    ("class Solution {\npublic:\n    long long evaluate(const std::string &expr) { return 0; }\n"
     "    long long evaluateMulti(const string& expr) { return 0; }\n};\n", "Solution().evaluate",
     "Solution().evaluateMulti"),
    ("int multiply(string s) { return 0; }\nlong long evaluate(string_view s) { return 0; }\n", "evaluate", None),
    ("long long mult(long long a, long long b) { return a * b; }\n"
     "long long evaluate_multi(const string& s) { return 0; }\n", "evaluate_multi", "evaluate_multi"),
    ("void print(const string& s) {}\nstring trim(string s) { return s; }\nll calc(string& s) { return 0; }\n"
     "ll calc2(string& s) { return 0; }\n", "calc", "calc2"),
    ("long long parse(const string& s, size_t& i) { return 0; }\nlong long solve(string s) { return 0; }\n"
     "long long evaluate(const string& s) { return 0; }\n", "evaluate", None),
    ("pair<long long, int> evaluate(const string& s) { return {}; }\n", None, None),
    ("long long\nevaluate(const string& s) { return 0; }\n", "evaluate", None),
]
for code, base, fu in CPP_LAYOUTS:
    funcs = cpp_runner.find_functions(code)
    cb = cpp_runner._choose(funcs, m.CPP["base"], [])
    cf = cpp_runner._choose(funcs, m.CPP["followup"], [cb] if cb else [])
    got = (cpp_runner._call(cb) if cb else None, cpp_runner._call(cf) if cf else None)
    assert got == (base, fu), (code, got)
    assert all(f["types"] == [m.TEXT_TYPE] for f in (cb, cf) if f)
print(f"(d) entry points: Python picks {len(PICKS)} layouts right (helpers, LeetCode class, a lone follow-up, "
      f"multiply vs multi, calc2, evaluateBinary); the C++ chooser hook picks {len(CPP_LAYOUTS)} layouts right "
      f"(helpers and tokenize skipped, string / std::string& / string_view / string&, typedef return, never a helper "
      f"as the follow-up)")
other = cpp_runner._choose(cpp_runner.find_functions("long long f(vector<int>& a, int k) { return 0; }"),
                           {"params": ["vec", "int"], "returns": "int", "names": ["f"]}, [])
assert other and other["name"] == "f" and other["types"] == ["vector<int>", "int"]  # other problems: unchanged

# (e) sample solutions through the real graders
PY = {}
PY["py recursive descent with a shared index (correct)"] = r'''
import sys
sys.setrecursionlimit(100000)


def tdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def apply(name, a, b):
    if name == "add":
        return a + b
    if name == "sub":
        return a - b
    if name == "mult":
        return a * b
    return tdiv(a, b)


def evaluate(expr):
    s, n = expr, len(expr)
    i = 0

    def skip():
        nonlocal i
        while i < n and s[i] == ' ':
            i += 1

    def parse():
        nonlocal i
        skip()
        if s[i] == '-' or s[i].isdigit():
            j = i + 1
            while j < n and s[j].isdigit():
                j += 1
            v = int(s[i:j])
            i = j
            return v
        j = i
        while s[j].isalpha():
            j += 1
        name = s[i:j]
        i = j
        skip()
        i += 1
        a = parse()
        skip()
        i += 1
        b = parse()
        skip()
        i += 1
        return apply(name, a, b)

    return parse()


def evaluate_multi(expr):
    s, n = expr, len(expr)
    i = 0

    def skip():
        nonlocal i
        while i < n and s[i] == ' ':
            i += 1

    def parse():
        nonlocal i
        skip()
        if s[i] == '-' or s[i].isdigit():
            j = i + 1
            while j < n and s[j].isdigit():
                j += 1
            v = int(s[i:j])
            i = j
            return v
        j = i
        while s[j].isalpha():
            j += 1
        name = s[i:j]
        i = j
        skip()
        i += 1
        acc = parse()
        while True:
            skip()
            c = s[i]
            i += 1
            if c == ')':
                return acc
            acc = apply(name, acc, parse())

    return parse()
'''
PY["py LeetCode class with a stack (correct)"] = r'''
class Solution:
    def run(self, expr, multi):
        stack = []          # [name, args] for every open call
        value = None
        i, n = 0, len(expr)
        while i < n:
            c = expr[i]
            if c in ' ,(':
                i += 1
            elif c.isalpha():
                j = i
                while expr[j].isalpha():
                    j += 1
                stack.append([expr[i:j], []])
                i = j
            elif c == ')':
                name, args = stack.pop()
                v = args[0]
                for x in args[1:]:
                    if name == 'add':
                        v += x
                    elif name == 'sub':
                        v -= x
                    elif name == 'mult':
                        v *= x
                    else:
                        q = abs(v) // abs(x)
                        v = q if (v < 0) == (x < 0) else -q
                value = v
                if stack:
                    stack[-1][1].append(v)
                i += 1
            else:
                j = i + 1
                while j < n and expr[j].isdigit():
                    j += 1
                value = int(expr[i:j])
                if stack:
                    stack[-1][1].append(value)
                i = j
        return value

    def evaluate(self, expression):
        return self.run(expression, False)

    def evaluateMulti(self, expression):
        return self.run(expression, True)
'''
PY["py BUG div with // (rounds down)"] = PY["py recursive descent with a shared index (correct)"].replace(
    "    return tdiv(a, b)\n", "    return a // b\n")
PY["py BUG recursion limit never raised"] = PY["py recursive descent with a shared index (correct)"].replace(
    "import sys\nsys.setrecursionlimit(100000)\n", "")
PY["py BUG follow-up: sub starts at 0, div at 1"] = PY["py recursive descent with a shared index (correct)"].replace(
    """        acc = parse()
        while True:
            skip()
            c = s[i]
            i += 1
            if c == ')':
                return acc
            acc = apply(name, acc, parse())""", """        acc = 0 if name in ('add', 'sub') else 1
        acc = apply(name, acc, parse())
        while True:
            skip()
            c = s[i]
            i += 1
            if c == ')':
                return acc
            acc = apply(name, acc, parse())""")
PY["py BUG assumes the formula is a call"] = PY["py recursive descent with a shared index (correct)"].replace(
    "    return parse()\n\n\ndef evaluate_multi", "    if '(' not in s:\n        raise ValueError('no call')\n"
    "    return parse()\n\n\ndef evaluate_multi").replace(
    "            acc = apply(name, acc, parse())\n\n    return parse()\n",
    "            acc = apply(name, acc, parse())\n\n    if '(' not in s:\n        raise ValueError('no call')\n"
    "    return parse()\n")
assert PY["py BUG div with // (rounds down)"] != PY["py recursive descent with a shared index (correct)"]
assert PY["py BUG follow-up: sub starts at 0, div at 1"].count("acc = 0 if") == 1
assert PY["py BUG assumes the formula is a call"].count("raise ValueError") == 2

CPP = {}
CPP["cpp Rahil style: recursion with helpers (correct)"] = r'''
long long readNumber(string& s, int& i) {
        bool neg = false;
        if (s[i] == '-') { neg = true; i++; }
        long long num = 0;
        while (i < s.size() && isdigit(s[i])) {
                num = num * 10 + (s[i] - '0');
                i++;
            }
        return neg ? -num : num;
    }

void skipSpaces(string& s, int& i) {
        while (i < s.size() && s[i] == ' ') i++;
    }

long long helper(string& s, int& i) {
        skipSpaces(s, i);
        if (s[i] == '-' || isdigit(s[i])) return readNumber(s, i);
        string name = "";
        while (isalpha(s[i])) name += s[i++];
        skipSpaces(s, i);
        i++;
        long long a = helper(s, i);
        skipSpaces(s, i);
        i++;
        long long b = helper(s, i);
        skipSpaces(s, i);
        i++;
        if (name == "add") return a + b;
        if (name == "sub") return a - b;
        if (name == "mult") return a * b;
        return a / b;
    }

long long evaluate(string expr) {
        int i = 0;
        return helper(expr, i);
    }

long long helper_multi(string& s, int& i) {
        skipSpaces(s, i);
        if (s[i] == '-' || isdigit(s[i])) return readNumber(s, i);
        string name = "";
        while (isalpha(s[i])) name += s[i++];
        skipSpaces(s, i);
        i++;
        vector<long long> args;
        while (true) {
                args.push_back(helper_multi(s, i));
                skipSpaces(s, i);
                if (s[i] == ')') { i++; break; }
                i++;
            }
        long long ans = args[0];
        for (int k = 1; k < args.size(); k++) {
                if (name == "add") ans += args[k];
                else if (name == "sub") ans -= args[k];
                else if (name == "mult") ans *= args[k];
                else ans /= args[k];
            }
        return ans;
    }

long long evaluate_multi(string expr) {
        int i = 0;
        return helper_multi(expr, i);
    }
'''
CPP["cpp the SPEC's reference (correct)"] = m.CPP_REFERENCE
CPP["cpp class with a stack and a tokenize helper (correct)"] = r'''
class Solution {
public:
    vector<string> tokenize(const string& s) {
        vector<string> tokens;
        int i = 0, n = s.size();
        while (i < n) {
            if (s[i] == ' ') { i++; continue; }
            if (s[i] == '(' || s[i] == ')' || s[i] == ',') { tokens.push_back(string(1, s[i])); i++; continue; }
            int j = i;
            if (s[j] == '-') j++;
            while (j < n && isalnum(s[j])) j++;
            tokens.push_back(s.substr(i, j - i));
            i = j;
        }
        return tokens;
    }
    long long apply(const string& op, long long a, long long b) {
        if (op == "add") return a + b;
        if (op == "sub") return a - b;
        if (op == "mult") return a * b;
        return a / b;
    }
    long long run(const string& expr) {
        vector<string> t = tokenize(expr);
        stack<string> ops;
        stack<vector<long long>> args;
        long long last = 0;
        for (auto& tok : t) {
            if (tok == "(" || tok == ",") continue;
            if (isalpha(tok[0])) { ops.push(tok); args.push({}); continue; }
            long long v;
            if (tok == ")") {
                vector<long long>& a = args.top();
                string op = ops.top(); ops.pop();
                v = a[0];
                for (size_t k = 1; k < a.size(); k++) v = apply(op, v, a[k]);
                args.pop();
            } else v = stoll(tok);
            if (args.empty()) last = v; else args.top().push_back(v);
        }
        return last;
    }
    long long evaluate(const string& expr) { return run(expr); }
    long long evaluateMulti(const string& expr) { return run(expr); }
};
'''
CPP["cpp base only, with a tokenize helper (no follow-up)"] = r'''
vector<string> tokenize(string s) {
    vector<string> out;
    string cur;
    for (char c : s) {
        if (c == ' ') continue;
        if (c == '(' || c == ')' || c == ',') {
            if (!cur.empty()) { out.push_back(cur); cur = ""; }
            out.push_back(string(1, c));
        } else cur += c;
    }
    if (!cur.empty()) out.push_back(cur);
    return out;
}

long long go(vector<string>& t, int& k) {
    string tok = t[k++];
    if (tok[0] == '-' || isdigit(tok[0])) return stoll(tok);
    k++;
    long long a = go(t, k);
    k++;
    long long b = go(t, k);
    k++;
    if (tok == "add") return a + b;
    if (tok == "sub") return a - b;
    if (tok == "mult") return a * b;
    return a / b;
}

long long evaluate(string s) {
    vector<string> t = tokenize(s);
    int k = 0;
    return go(t, k);
}
'''
CPP["cpp BUG int arithmetic and stoi"] = r'''
int helper(string& s, int& i) {
    while (s[i] == ' ') i++;
    if (s[i] == '-' || isdigit(s[i])) {
        int j = i + 1;
        while (j < (int)s.size() && isdigit(s[j])) j++;
        int v = stoi(s.substr(i, j - i));
        i = j;
        return v;
    }
    string name;
    while (isalpha(s[i])) name += s[i++];
    while (s[i] != '(') i++;
    i++;
    int a = helper(s, i);
    while (s[i] != ',') i++;
    i++;
    int b = helper(s, i);
    while (s[i] != ')') i++;
    i++;
    if (name == "add") return a + b;
    if (name == "sub") return a - b;
    if (name == "mult") return a * b;
    return a / b;
}
long long evaluate(string expr) {
    int i = 0;
    return helper(expr, i);
}
int helper_multi(string& s, int& i) {
    while (s[i] == ' ') i++;
    if (s[i] == '-' || isdigit(s[i])) {
        int j = i + 1;
        while (j < (int)s.size() && isdigit(s[j])) j++;
        int v = stoi(s.substr(i, j - i));
        i = j;
        return v;
    }
    string name;
    while (isalpha(s[i])) name += s[i++];
    while (s[i] != '(') i++;
    i++;
    int acc = helper_multi(s, i);
    while (true) {
        while (s[i] == ' ') i++;
        if (s[i++] == ')') return acc;
        int b = helper_multi(s, i);
        if (name == "add") acc += b;
        else if (name == "sub") acc -= b;
        else if (name == "mult") acc *= b;
        else acc /= b;
    }
}
long long evaluate_multi(string expr) {
    int i = 0;
    return helper_multi(expr, i);
}
'''
CPP["cpp BUG spaces: name read up to '(' and one character skipped after an argument"] = r'''
long long parse(const string& s, int& i) {
    while (s[i] == ' ') i++;
    if (s[i] == '-' || isdigit(s[i])) {
        bool neg = s[i] == '-';
        if (neg) i++;
        long long v = 0;
        while (isdigit(s[i])) v = v * 10 + (s[i++] - '0');
        return neg ? -v : v;
    }
    int open = s.find('(', i);
    string name = s.substr(i, open - i);
    i = open + 1;
    long long a = parse(s, i);
    i++;
    long long b = parse(s, i);
    i++;
    if (name == "add") return a + b;
    if (name == "sub") return a - b;
    if (name == "mult") return a * b;
    return a / b;
}
long long evaluate(const std::string& expr) {
    int i = 0;
    return parse(expr, i);
}
''' + m.CPP_MULTI
CPP["cpp BUG two stacks, second argument popped first (b - a, b / a)"] = r'''
long long evaluate(const string& s) {
    stack<string> ops;
    stack<long long> vals;
    int i = 0, n = s.size();
    while (i < n) {
        char c = s[i];
        if (c == ' ' || c == ',' || c == '(') { i++; continue; }
        if (isalpha(c)) {
            string name;
            while (i < n && isalpha(s[i])) name += s[i++];
            ops.push(name);
            continue;
        }
        if (c == ')') {
            long long a = vals.top(); vals.pop();
            long long b = vals.top(); vals.pop();
            string op = ops.top(); ops.pop();
            long long r = op == "add" ? a + b : op == "sub" ? a - b : op == "mult" ? a * b : a / b;
            vals.push(r);
            i++;
            continue;
        }
        bool neg = c == '-';
        if (neg) i++;
        long long v = 0;
        while (i < n && isdigit(s[i])) v = v * 10 + (s[i++] - '0');
        vals.push(neg ? -v : v);
    }
    return vals.top();
}
'''
CPP["cpp BUG double division"] = m.CPP_REFERENCE.replace(
    "return a / b;                                     // div: C++ / rounds toward zero",
    "return (long long)((double)a / b);").replace("else acc /= b;", "else acc = (long long)((double)acc / b);")
assert CPP["cpp BUG double division"].count("(double)") == 2
CPP["cpp BUG follow-up: arguments folded in the order the stack pops them"] = m.CPP_BASE + r'''
long long evaluate_multi(const string& s) {
    vector<string> ops;
    vector<long long> vals;
    vector<int> marks;
    size_t i = 0, n = s.size();
    while (i < n) {
        char c = s[i];
        if (c == ' ' || c == ',') { i++; continue; }
        if (isalpha(c)) {
            string name;
            while (isalpha(s[i])) name += s[i++];
            while (s[i] != '(') i++;
            i++;
            ops.push_back(name);
            marks.push_back(vals.size());
            continue;
        }
        if (c == ')') {
            vector<long long> args;
            while ((int)vals.size() > marks.back()) { args.push_back(vals.back()); vals.pop_back(); }
            marks.pop_back();
            string op = ops.back(); ops.pop_back();
            long long acc = args[0];
            for (size_t k = 1; k < args.size(); k++) {
                if (op == "add") acc += args[k];
                else if (op == "sub") acc -= args[k];
                else if (op == "mult") acc *= args[k];
                else acc /= args[k];
            }
            vals.push_back(acc);
            i++;
            continue;
        }
        bool neg = c == '-';
        if (neg) i++;
        long long v = 0;
        while (i < n && isdigit(s[i])) v = v * 10 + (s[i++] - '0');
        vals.push_back(neg ? -v : v);
    }
    return vals.back();
}
'''
CPP["cpp BUG follow-up: the argument loop runs while s[i] == ','"] = m.CPP_BASE + r'''
long long parse_multi(const string& s, size_t& i) {
    while (s[i] == ' ') i++;
    if (s[i] == '-' || isdigit(s[i])) {
        bool neg = s[i] == '-';
        if (neg) i++;
        long long v = 0;
        while (isdigit(s[i])) v = v * 10 + (s[i++] - '0');
        return neg ? -v : v;
    }
    size_t start = i;
    while (isalpha(s[i])) i++;
    string name = s.substr(start, i - start);
    while (s[i] != '(') i++;
    i++;
    long long acc = parse_multi(s, i);
    while (s[i] == ',') {
        i++;
        long long b = parse_multi(s, i);
        if (name == "add") acc += b;
        else if (name == "sub") acc -= b;
        else if (name == "mult") acc *= b;
        else acc /= b;
    }
    while (s[i] != ')') i++;
    i++;
    return acc;
}
long long evaluate_multi(const string& expr) {
    size_t i = 0;
    return parse_multi(expr, i);
}
'''
CPP["cpp BUG O(n^2): evaluate an innermost call, rebuild the string, repeat"] = r'''
long long evaluate(string s) {
    while (true) {
        int close = s.find(')');
        if (close == (int)string::npos) break;
        int open = s.rfind('(', close);
        int start = open;
        while (start > 0 && (isalpha(s[start - 1]) || s[start - 1] == ' ')) start--;
        string name;
        for (int k = start; k < open; k++) if (s[k] != ' ') name += s[k];
        string inside = s.substr(open + 1, close - open - 1);
        int comma = inside.find(',');
        long long a = stoll(inside.substr(0, comma)), b = stoll(inside.substr(comma + 1));
        long long v = name == "add" ? a + b : name == "sub" ? a - b : name == "mult" ? a * b : a / b;
        s = s.substr(0, start) + to_string(v) + s.substr(close + 1);
    }
    return stoll(s);
}
'''
CPP["cpp BUG O(n^2): the string passed by value at every call"] = m.CPP_REFERENCE.replace(
    "const string& s, size_t& i", "string s, size_t& i")
assert CPP["cpp BUG O(n^2): the string passed by value at every call"].count("string s, size_t& i") == 2
CPP["cpp BUG O(n^2) follow-up: arguments inserted at the front of a vector"] = m.CPP_BASE + r'''
long long evaluate_multi(const string& s) {
    stack<string> ops;
    stack<long long> vals;
    stack<int> marks;
    size_t i = 0, n = s.size();
    while (i < n) {
        char c = s[i];
        if (c == ' ' || c == ',') { i++; continue; }
        if (isalpha(c)) {
            string name;
            while (isalpha(s[i])) name += s[i++];
            while (s[i] != '(') i++;
            i++;
            ops.push(name);
            marks.push(vals.size());
            continue;
        }
        if (c == ')') {
            vector<long long> args;
            while ((int)vals.size() > marks.top()) { args.insert(args.begin(), vals.top()); vals.pop(); }
            marks.pop();
            string name = ops.top(); ops.pop();
            long long acc = args[0];
            for (size_t k = 1; k < args.size(); k++) {
                if (name == "add") acc += args[k];
                else if (name == "sub") acc -= args[k];
                else if (name == "mult") acc *= args[k];
                else acc /= args[k];
            }
            vals.push(acc);
            i++;
            continue;
        }
        bool neg = c == '-';
        if (neg) i++;
        long long v = 0;
        while (i < n && isdigit(s[i])) v = v * 10 + (s[i++] - '0');
        vals.push(neg ? -v : v);
    }
    return vals.top();
}
'''
CPP["cpp BUG O(n^2): spaces erased one at a time"] = r'''
long long parse(const string& s, int& i) {
    if (s[i] == '-' || isdigit(s[i])) {
        int j = i + 1;
        while (j < (int)s.size() && isdigit(s[j])) j++;
        long long v = stoll(s.substr(i, j - i));
        i = j;
        return v;
    }
    int open = s.find('(', i);
    string name = s.substr(i, open - i);
    i = open + 1;
    long long a = parse(s, i);
    i++;
    long long b = parse(s, i);
    i++;
    if (name == "add") return a + b;
    if (name == "sub") return a - b;
    if (name == "mult") return a * b;
    return a / b;
}
long long evaluate(string expr) {
    for (int k = 0; k < (int)expr.size(); ) {
        if (expr[k] == ' ') expr.erase(k, 1);
        else k++;
    }
    int i = 0;
    return parse(expr, i);
}
'''
CPP["cpp substring recursion, O(n * depth) (informational: passes, as SPEC says)"] = r'''
string trim(string s) {
    int l = 0, r = s.size() - 1;
    while (l <= r && s[l] == ' ') l++;
    while (r >= l && s[r] == ' ') r--;
    return s.substr(l, r - l + 1);
}
long long evaluate(string expr) {
    string s = trim(expr);
    if (s[0] == '-' || isdigit(s[0])) return stoll(s);
    int open = s.find('(');
    string name = trim(s.substr(0, open));
    int depth = 0, comma = -1;
    for (int i = open + 1; i < (int)s.size(); i++) {
        if (s[i] == '(') depth++;
        else if (s[i] == ')') depth--;
        else if (s[i] == ',' && depth == 0) { comma = i; break; }
    }
    long long a = evaluate(s.substr(open + 1, comma - open - 1));
    long long b = evaluate(s.substr(comma + 1, s.size() - comma - 2));
    if (name == "add") return a + b;
    if (name == "sub") return a - b;
    if (name == "mult") return a * b;
    return a / b;
}
long long evaluate_multi(string expr) {
    string s = trim(expr);
    if (s[0] == '-' || isdigit(s[0])) return stoll(s);
    int open = s.find('(');
    string name = trim(s.substr(0, open));
    vector<string> parts;
    int depth = 0, last = open + 1;
    for (int i = open + 1; i < (int)s.size() - 1; i++) {
        if (s[i] == '(') depth++;
        else if (s[i] == ')') depth--;
        else if (s[i] == ',' && depth == 0) { parts.push_back(s.substr(last, i - last)); last = i + 1; }
    }
    parts.push_back(s.substr(last, s.size() - 1 - last));
    long long acc = evaluate_multi(parts[0]);
    for (int k = 1; k < (int)parts.size(); k++) {
        long long b = evaluate_multi(parts[k]);
        if (name == "add") acc += b;
        else if (name == "sub") acc -= b;
        else if (name == "mult") acc *= b;
        else acc /= b;
    }
    return acc;
}
'''


# Python models of the buggy C++ parsers (exact, or "unknown" where the C++ hits undefined behaviour)
class Unknown(Exception):
    pass


class Broken(Exception):
    pass


def cfold(name, args, div=m.tdiv):
    """A fold in C++ long long: division by zero or signed overflow is undefined behaviour (Unknown)."""
    acc = args[0]
    for x in args[1:]:
        if name == "div" and x == 0:
            raise Unknown()
        acc = div(acc, x) if name == "div" else m.OPS[name](acc, x)
        if not LL_MIN <= acc <= LL_MAX:
            raise Unknown()
    return acc


C_REVERSE = lambda name, args: cfold(name, args[::-1])  # noqa: E731  (with two arguments: b - a, b / a)
C_DOUBLE = lambda name, args: cfold(name, args, lambda a, b: int(float(a) / float(b)))  # noqa: E731


def m_spaces(expr):
    """An exact replica of the C++ BUG spaces solution: the name is everything up to the next '(' (trailing spaces
    included, so an unknown name falls through to div), and after each argument exactly one character is skipped,
    whatever it is. Reading past the end, dividing by 0, overflow and runaway recursion are undefined (Unknown);
    find() failing restarts from 0 forever (a stack overflow: Broken)."""
    s, n, i = expr, len(expr), 0

    def at(k):
        if k < n:
            return s[k]
        if k == n:
            return "\0"
        raise Unknown()

    def parse(depth):
        nonlocal i
        if depth > 12000:  # deeper than any valid formula: garbage recursion, a crash somewhere before ~64,000
            raise Unknown()
        while at(i) == " ":
            i += 1
        if at(i) == "-" or at(i).isdigit():
            neg = at(i) == "-"
            i += neg
            v = 0
            while at(i).isdigit():
                v = v * 10 + int(s[i])
                i += 1
            if v > LL_MAX:
                raise Unknown()
            return -v if neg else v
        o = s.find("(", i)
        if o < 0:
            raise Broken()
        name = s[i:o]
        i = o + 1
        a = parse(depth + 1)
        i += 1
        b = parse(depth + 1)
        i += 1
        return cfold(name if name in ("add", "sub", "mult") else "div", [a, b])
    return parse(0)


def m_comma(expr):
    """The C++ follow-up whose argument loop runs while s[i] == ',' and then skips to the next ')'."""
    s, i = expr, 0

    def parse():
        nonlocal i
        while s[i] == " ":
            i += 1
        if s[i] == "-" or s[i].isdigit():
            j = i + 1
            while j < len(s) and s[j].isdigit():
                j += 1
            v = int(s[i:j])
            i = j
            return v
        j = i
        while s[j].isalpha():
            j += 1
        name = s[i:j]
        i = s.index("(", j) + 1
        acc = parse()
        while i < len(s) and s[i] == ",":
            i += 1
            acc = cfold(name, [acc, parse()])
        k = s.find(")", i)
        if k < 0:
            raise Unknown()  # it would run past the end of the string
        i = k + 1
        return acc
    return parse()


def m_int(expr, multi):
    """int arithmetic with stoi: a literal outside int aborts (Broken); otherwise every step wraps to 32 bits."""
    if any(not INT_MIN <= int(x) <= INT_MAX for x in re.findall(r"-?\d+", expr)):
        raise Broken()
    def fold(name, args):
        try:
            return reduce(lambda a, b: wrap(m.OPS[name](a, b)), args)
        except ZeroDivisionError:  # a divisor that wrapped to 0: undefined
            raise Unknown() from None
    return m._value(expr, fold, int)


def predict(ts, fn):
    """(labels predicted to fail, labels whose outcome is undefined) for model fn(t) -> value."""
    fail, unknown = set(), set()
    for t in ts:
        try:
            if fn(t) != t["expected"]:
                fail.add(t["label"])
        except Unknown:
            unknown.add(t["label"])
        except (Broken, ArithmeticError, ValueError, IndexError, RecursionError):
            fail.add(t["label"])
    return fail, unknown


B = [t for t in tests if t["scope"] == "base"]
F = [t for t in tests if t["scope"] == "followup"]
L = {t["label"]: t for t in tests}
LBL = [t["label"] for t in LB]
LFL = [t["label"] for t in LF]
DENSE, DEEP_B, SPACES = LBL[1], LBL[2], LBL[3]
FLAT, TREE, DEEP_F = LFL
DEEP = {x for x, d in DEPTH.items() if d >= 900}  # Python's default limit is 1,000 frames
assert DEEP == {LBL[0], DEEP_B, DEEP_F}, DEEP
FU = {t["label"] for t in F}
TL = {c["id"]: c["label"] for c in m.CASES}

P_FLOOR = predict(B, lambda t: m._value(t["expr"], FLOOR)), predict(F, lambda t: m._value(t["expr"], FLOOR))
P_ZERO_PY = predict(F, lambda t: m._value(t["expr"], ZERO))
P_BARE = {t["label"] for t in tests if "(" not in t["expr"]}
P_INT = predict(B, lambda t: m_int(t["expr"], False)), predict(F, lambda t: m_int(t["expr"], True))
P_SPACES = predict(B, lambda t: m_spaces(t["expr"]))
P_SWAP = predict(B, lambda t: m._value(t["expr"], C_REVERSE))
P_DOUBLE = predict(B, lambda t: m._value(t["expr"], C_DOUBLE)), predict(F, lambda t: m._value(t["expr"], C_DOUBLE))
P_REVERSE = predict(F, lambda t: m._value(t["expr"], C_REVERSE))
P_COMMA = predict(F, lambda t: m_comma(t["expr"]))
for name, (fail, unk) in {"floor": P_FLOOR[0], "int": P_INT[0], "spaces": P_SPACES, "swap": P_SWAP,
                          "double": P_DOUBLE[0], "reverse": P_REVERSE, "comma": P_COMMA}.items():
    assert fail, name
assert TL["T2"] in P_FLOOR[0][0] and TL["T4"] in P_INT[0][0] and TL["T3"] in P_SPACES[0]
assert TL["T5"] in P_SWAP[0] and TL["T6"] in P_DOUBLE[0][0] and TL["F2"] in P_REVERSE[0] and TL["F2"] in P_ZERO_PY[0]
assert TL["F4"] in P_COMMA[0] and m_comma(E["F4"]) == 1 and TL["T1"] in P_BARE
print("    bug models: floor", len(P_FLOOR[0][0]), "+", len(P_FLOOR[1][0]), "| int", len(P_INT[0][0]), "+",
      len(P_INT[1][0]), "| spaces", len(P_SPACES[0]), "| swapped", len(P_SWAP[0]), f"({len(P_SWAP[1])} undefined)",
      "| double", len(P_DOUBLE[0][0]), "+", len(P_DOUBLE[1][0]), "| reversed", len(P_REVERSE[0]),
      f"({len(P_REVERSE[1])} undefined)", "| comma loop", len(P_COMMA[0]), "| fold from 0/1", len(P_ZERO_PY[0]),
      "| bare", len(P_BARE))

EXPECT = {
    "py recursive descent with a shared index (correct)": {"all_pass": True},
    "py LeetCode class with a stack (correct)": {"all_pass": True},
    "py BUG div with // (rounds down)": {"base": P_FLOOR[0], "fu": P_FLOOR[1],
                                         "detail": {TL["T2"]: "rounding div down"}},
    "py BUG recursion limit never raised": {"base": (DEEP & {t["label"] for t in B}, set()),
                                            "fu": ({DEEP_F}, set()),
                                            "detail": {LBL[0]: "RecursionError", DEEP_B: "RecursionError"}},
    "py BUG follow-up: sub starts at 0, div at 1": {"base": (set(), set()), "fu": P_ZERO_PY,
                                                    "detail": {TL["F2"]: "starting sub at 0"}},
    "py BUG assumes the formula is a call": {"base": ({x for x in P_BARE if L[x]["scope"] == "base"}, set()),
                                             "fu": ({x for x in P_BARE if L[x]["scope"] == "followup"}, set()),
                                             "detail": {TL["T1"]: "ValueError"}},
    "cpp Rahil style: recursion with helpers (correct)": {"all_pass": True},
    "cpp the SPEC's reference (correct)": {"all_pass": True},
    "cpp class with a stack and a tokenize helper (correct)": {"all_pass": True},
    "cpp base only, with a tokenize helper (no follow-up)": {"base": (set(), set()), "fu": (FU, set()),
                                                            "detail": {TL["F2"]: "no follow-up function"}},
    "cpp BUG int arithmetic and stoi": {"base": P_INT[0], "fu": P_INT[1],
                                        "detail": {TL["T4"]: "crashed (abort)"}},
    "cpp BUG spaces: name read up to '(' and one character skipped after an argument": {
        "base": P_SPACES, "fu_ok_unless_skipped": True},
    "cpp BUG two stacks, second argument popped first (b - a, b / a)": {
        "base": P_SWAP, "fu": (FU, set()), "detail": {TL["T5"]: "returned 9, expected 13"}},
    "cpp BUG double division": {"base": P_DOUBLE[0], "fu": P_DOUBLE[1],
                                "detail": {TL["T6"]: "floating point"}},
    "cpp BUG follow-up: arguments folded in the order the stack pops them": {
        "base": (set(), set()), "fu": P_REVERSE, "detail": {TL["F2"]: "reverse order"}},
    "cpp BUG follow-up: the argument loop runs while s[i] == ','": {
        "base": (set(), set()), "fu": P_COMMA, "detail": {TL["F4"]: "returned 1, expected -3"}},
    "cpp BUG O(n^2): evaluate an innermost call, rebuild the string, repeat": {
        "base": ({DENSE}, set()), "fu": (FU, set()), "detail": {DENSE: "timed out"}},
    "cpp BUG O(n^2): the string passed by value at every call": {
        "base": ({DENSE}, set()), "fu": ({FLAT, TREE, DEEP_F}, set()),
        "detail": {DENSE: "timed out", FLAT: "timed out", TREE: "timed out", DEEP_F: "not run"}},
    "cpp BUG O(n^2) follow-up: arguments inserted at the front of a vector": {
        "base": (set(), set()), "fu": ({FLAT}, set()), "detail": {FLAT: "timed out"}},
    "cpp BUG O(n^2): spaces erased one at a time": {
        "base": ({DENSE, SPACES}, set()), "fu": (FU, set()), "detail": {DENSE: "timed out", SPACES: "timed out"}},
    "cpp substring recursion, O(n * depth) (informational: passes, as SPEC says)": {"all_pass": True},
}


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
    slow = [(r["label"][:40], r["ms"]) for r in res if r["passed"] and r["ms"] > 1500]
    if exp.get("all_pass") and slow and "informational" not in name:
        risky = [(x, ms) for x, ms in slow if ms > 2400]
        if risky:
            out.append(f"passes too close to the 3 s limit {risky[:3]}")
        else:
            print(f"      warning (busy machine?): slow passes {slow[:3]}")
    for key, got in (("base", fb), ("fu", ff)):
        if key in exp:
            want, unknown = exp[key]
            extra, missing = got - want - unknown, want - got
            if extra:
                out.append(f"{key}: unexpected failures {[(x, det[x][:60]) for x in sorted(extra)[:4]]}")
            if missing:
                out.append(f"{key}: should fail {sorted(missing)[:4]}")
    if exp.get("fu_ok_unless_skipped"):
        bad = [x for x in ff if "not run" not in det[x]]
        if bad:
            out.append(f"follow-up failures {bad[:3]}")
    out += [f"{x}: detail {det.get(x)!r} lacks {w!r}" for x, w in exp.get("detail", {}).items()
            if w not in det.get(x, "")]
    return out


def show(name, raw, secs):
    s = evaluator.summarize(raw)
    print(f"  {name}: entry={raw.get('entry')} base {s['base_passed']}/{s['base_total']}, follow-up "
          f"{s['followup_passed']}/{s['followup_total']}, random fails {s['failed_random_count']} ({secs:.0f}s)"
          + (f", error={raw['error']}" if raw.get("error") else ""))
    for r in s["failed_named"][:3]:
        print(f"      FAIL {r['label'][:50]}: {r.get('detail', '')[:100]}")
    for r in raw.get("results", []):
        if r["label"].startswith(("large", "follow-up large")):
            print(f"      {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms'):>5} ms {r['label'][:60]}"
                  + ("" if r["passed"] else f": {r.get('detail', '')[:40]}"))


def report(name, raw, secs):
    show(name, raw, secs)
    bad = verify(name, raw)
    print("      =>", "as expected" if not bad else "PROBLEM: " + "; ".join(bad))
    if bad:
        PROBLEMS.append((name, bad))


print("(e) sample solutions through the real graders")
for name, src in PY.items():
    if not ONLY or any(o in name for o in ONLY):
        t0 = time.time()
        report(name, run_python(src), time.time() - t0)
for name, src in CPP.items():
    if ONLY and not any(o in name for o in ONLY):
        continue
    t0 = time.time()
    raw = cpp_runner.run("dsa04", src)
    if not raw.get("compiled"):
        print("  ", name, "DID NOT RUN:", raw.get("error"))
        PROBLEMS.append((name, ["did not run: " + str(raw.get("error"))]))
        continue
    report(name, raw, time.time() - t0)

if not ONLY:
    # (f) end to end, as after a real interview: statement, two pasted cases and the code, through run_tests_for
    def doc_with(code):
        text = statement_with_marker(m)
        cut = text.index(evaluator.MARKER)
        blocks = "".join(f">>> Test case {c['id']} (from interviewer) >>>\n{c['doc']}\n<<< end of test case <<<\n"
                         for c in m.CASES if c["id"] in ("T3", "F1"))
        return text[:cut] + blocks + text[cut:] + code
    evaluator.run_hidden_tests = lambda pid, source: run_python(source)  # in this process only
    for lang, src in (("Python", PY["py recursive descent with a shared index (correct)"]),
                      ("C++", CPP["cpp Rahil style: recursion with helpers (correct)"]),
                      ("C++", m.CPP_REFERENCE.replace("const string&", "const std::string&"))):
        info = evaluator.run_tests_for({"problem": "dsa04"}, doc_with(src))
        ok = (info["language"] == lang and info.get("executed") and info["base_passed"] == info["base_total"]
              and info["followup_passed"] == info["followup_total"] == len(F))
        print(f"(f) end to end ({lang}): language={info['language']} entry={info.get('entry')} base "
              f"{info.get('base_passed')}/{info.get('base_total')} follow-up {info.get('followup_passed')}/"
              f"{info.get('followup_total')} =>", "as expected" if ok else "PROBLEM")
        if not ok:
            PROBLEMS.append((f"end to end {lang}", [str(info.get("reason") or info.get("error"))]))
    plain = evaluator.detect_language(m.CPP_REFERENCE)
    print(f"    note: C++ without std::, vector<, #include, int main( or cout << is detected as {plain!r} by "
          f"evaluator.detect_language, so its hidden tests do not run (the statement's signature has std::string)")

    # (g) prompt rendering, with dsa04 in problems.IDS in memory only
    import server  # noqa: E402
    mod = get("dsa04")
    stmt = statement_with_marker(mod)
    cases = cases_for_prompt(mod)
    prompt = server.build_prompt({"problem": "dsa04", "level": "L4", "persona": server.PERSONAS[0]})
    assert stmt.rstrip().endswith(problems.MARKER) and m.STATEMENT in stmt
    assert all(c["id"] in cases for c in m.CASES) and "Expected output: 13000000000" in cases
    assert "{{" not in prompt and m.SPEC in prompt and m.STATEMENT in prompt and "Formula evaluator" in prompt
    cat = [c for c in problems.catalog() if c["id"] == "dsa04"]
    assert cat and cat[0]["title"] == "Formula evaluator" and cat[0]["kind"] == "coding" and cat[0]["topic"] == "Strings"
    with open(f"{ROOM}/problems/__init__.py") as fh:
        assert '"dsa04"' in fh.read()  # registered in problems.IDS since the module went live
    print(f"(g) statement_with_marker ({len(stmt)} chars), cases_for_prompt ({len(cases.splitlines())} lines) and "
          f"server.build_prompt ({len(prompt)} chars) render; catalog() lists it; __init__.py registers it")

    # (h) regression: another problem's C++ through cpp_runner with the hook installed (it must be unaffected)
    vt = open(Path(__file__).resolve().parent / "validate_transform.py").read()
    k = vt.index('"cpp two pointers + runs (correct)": r\'\'\'') + len('"cpp two pointers + runs (correct)": r\'\'\'')
    raw = cpp_runner.run("transform", vt[k:vt.index("\'\'\'", k)])
    s_ = evaluator.summarize(raw)
    ok = s_["base_passed"] == s_["base_total"] > 0 and s_["followup_passed"] == s_["followup_total"] > 0
    print(f"(h) transform's correct C++ with the hook installed: base {s_['base_passed']}/{s_['base_total']}, "
          f"follow-up {s_['followup_passed']}/{s_['followup_total']} =>", "as expected" if ok else "PROBLEM")
    if not ok:
        PROBLEMS.append(("transform regression", [str(raw.get("error"))]))

shutil.rmtree(SCRATCH, ignore_errors=True)
print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

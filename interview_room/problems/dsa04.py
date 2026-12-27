"""Formula evaluator. Day 4 of the 30-day plan (Strings, Matrix & Simulation, Stack & Monotonic Stack): a Google L4
onsite question from June 2025 (leetcode.com/discuss/post/6814472, round 2 of a loop that ended in a reject): "Solve the
expression: add(1 , mult(2 , div(4, 2))). Handle all edge cases, then multiple follow-ups like multiple integer support,
what could go wrong." The candidate "was able to give code with all edge cases". Other Google loops asked the same
question (dates are the posts'): an L4 phone screen (post 5037740, Apr 2024: add(2,mul(div(2,sub(5,1)),pow(2,3))); the
interviewer asked about decimals and negative powers and insisted on the recursive solution; feedback "inefficient
coding"), a phone screen (5426887, Jul 2024: floating-point numbers like 2e3, "hint for C++ users: use strtod()"), and
onsites (5881956, Oct 2024: add, sub, divide, modulus, multiply and power; 6033289, L3, Nov 2024:
add(sub(-5,10),mul(5,pow(2,5))), solved with a stack; 6251197, L4, Jan 2025: add(5, mul(2, pow(5,2))), only half coded
in time; 6567819, L4, Mar 2025: MULT(4,ADD(1,SUB(10,3))) = 32, "a variation of Parse Lisp Expression"). The sheet pairs
it with LeetCode 1106 "Parsing A Boolean Expression". The spreadsheet story, the rounding rule, the sizes, the
one-or-more-arguments version of the follow-up, the traps and the rest are this room's version.

C++ hidden tests: cpp_runner has no parameter kind for one string with spaces, so each CPP scope here carries its own
"chooser", which cpp_runner._choose calls (see the C++ section below)."""
import operator
import random
import re
from fractions import Fraction
from functools import reduce

from .common import EntryNotFound, _accepts, _candidates, _norm, is_int, short

ID = "dsa04"
TITLE = "Formula evaluator"
LEVELS = ["L4"]
TOPIC = "Strings"
SOURCE = ("30-day plan, Day 4: Google L4 onsite, June 2025 (leetcode.com/discuss/post/6814472; follow-ups: multiple "
          "integer support, what could go wrong); also asked in Google loops in 2024 and 2025 (posts 5037740, 5426887, "
          "5881956, 6033289, 6251197, 6567819); practice: LeetCode 1106 (and 736)")

STATEMENT = """Problem: Formula evaluator

A spreadsheet stores some cells as formulas written as nested function calls,
for example add(1 , mult(2 , div(4, 2))). A formula is either an integer or a
function call; every function takes exactly two arguments, and each argument is
again a formula:
    add(a, b) = a + b          sub(a, b) = a - b
    mult(a, b) = a * b         div(a, b) = a / b, rounded toward zero
Spaces can appear anywhere except inside a name or a number. Given a valid
formula of up to 3 x 10^6 characters, return its value.

Example 1: expr = "add(1 , mult(2 , div(4, 2)))"
Output: 5     (div(4, 2) = 2, mult(2, 2) = 4, add(1, 4) = 5)

Example 2: expr = "sub(div(-7, 2), mult(-3, 4))"
Output: 9     (div(-7, 2) = -3, because it rounds toward zero; mult(-3, 4) = -12)

Implement: long long evaluate(const std::string& expr)
  (Python: evaluate(expr) -> int)"""

EXAMPLES = ["add(1 , mult(2 , div(4, 2)))", "sub(div(-7, 2), mult(-3, 4))"]

FOLLOWUP_DOC = """FOLLOW-UP: the functions now take one or more arguments:
    add(a, b, c, ...) = a + b + c + ...     sub(a, b, c, ...) = a - b - c - ...
    mult(a, b, c, ...) = a * b * c * ...    div(a, b, c, ...) = ((a / b) / c) / ...
Every division still rounds toward zero, and a function with one argument
returns it: sub(5) = 5.

Example: expr = "add(1, 2, mult(2, 3, 4), sub(10, 1, 2), div(100, 5, -3))"
Output: 28    (1 + 2 + 24 + 7 + (-6))

Write it as a new function: long long evaluate_multi(const std::string& expr)
  (Python: evaluate_multi(expr) -> int)"""

FOLLOWUP_EXAMPLE = "add(1, 2, mult(2, 3, 4), sub(10, 1, 2), div(100, 5, -3))"
NAMES = ("add", "sub", "mult", "div")
LIMIT = 2 ** 62  # generated test values stay within +-2^62: inside long long with room to spare
TOKEN = re.compile(r"([a-z]+)|(-?\d+)|(\))")
INNERMOST = re.compile(r"(" + "|".join(NAMES) + r") *\(([-\d ,]+)\)")


def tdiv(a, b):
    """Integer division rounded toward zero (C++ and Java /), not down (Python //)."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


OPS = {"add": operator.add, "sub": operator.sub, "mult": operator.mul, "div": tdiv}


def _value(expr, fold, number=int):
    """One left-to-right pass with an explicit stack of open calls, so any depth works. A valid formula is fully
    described by its names (each opens a call), numbers and ')' (each closes the innermost call), so spaces, '(' and
    ',' can be skipped. fold(name, args) gives a call's value."""
    stack, value = [], None
    for name, num, _ in TOKEN.findall(expr):
        if name:
            stack.append((name, []))
            continue
        value = number(num) if num else fold(*stack.pop())
        if stack:
            stack[-1][1].append(value)
    return value


def _fold2(name, args):
    if len(args) != 2:
        raise ValueError(f"{name} has {len(args)} arguments; the main problem has exactly two")
    return OPS[name](*args)


def _fold(name, args):
    return reduce(OPS[name], args)


def reference(expr):
    return _value(expr, _fold2)


def reference_multi(expr):
    return _value(expr, _fold)


def brute(expr, multi=False):
    """Independent check: evaluate an innermost call (one with only numbers inside), write its value back into the
    string and repeat; division through Fraction (int() of a Fraction rounds toward zero). O(n) per call."""
    s = expr
    while True:
        m = INNERMOST.search(s)
        if m is None:
            return int(s)
        name, args = m.group(1), [int(x) for x in m.group(2).split(",")]
        if not multi and len(args) != 2:
            raise ValueError(m.group(0))
        acc = args[0]
        for x in args[1:]:
            acc = {"add": acc + x, "sub": acc - x, "mult": acc * x}[name] if name != "div" else int(Fraction(acc, x))
        s = s[:m.start()] + str(acc) + s[m.end():]


def brute_multi(expr):
    return brute(expr, multi=True)


# ------------------------------------------------------------------------------------------------ test generation
def _gap(rng, p):
    return " " * rng.choice((1, 1, 1, 2, 3)) if rng.random() < p else ""


def _call_text(rng, name, args, p):
    """name(arg, arg, ...): a space after each comma most of the time, other spaces with chance p at each gap."""
    out = [name, _gap(rng, p / 3), "(", _gap(rng, p)]
    for k, a in enumerate(args):
        if k:
            out += [_gap(rng, p), ",", " " if rng.random() > p else _gap(rng, p)]
        out.append(a)
    out += [_gap(rng, p), ")"]
    return "".join(out)


def _apply(name, vals):
    """The fold of vals by name, or None if it divides by 0 or a partial result leaves [-LIMIT, LIMIT]."""
    acc = vals[0]
    for x in vals[1:]:
        if name == "div" and x == 0:
            return None
        acc = OPS[name](acc, x)
        if abs(acc) > LIMIT:
            return None
    return acc


def _pick_op(rng, vals):
    """A random function that accepts these argument values (add and sub more often), with its value."""
    for name in (rng.choice(("add", "add", "add", "sub", "sub", "sub", "mult", "mult", "div", "div")),
                 "sub", "add", "div", "mult"):
        v = _apply(name, vals)
        if v is not None:
            return name, v
    return None, None


def small_number(rng, big=0.12):
    r = rng.random()
    if r < big:
        return rng.choice((-1, 1)) * rng.randint(2 ** 31, 10 ** 18)
    if r < big + 0.18:
        return rng.randint(-10 ** 6, 10 ** 6)
    return rng.randint(-12, 12)


def random_formula(rng, depth, multi=False, p=0.25, big=0.12, leaf=0.0):
    """A random valid formula at most `depth` calls deep, as (text, value); below the top, 30% are numbers."""
    if depth == 0 or rng.random() < leaf:
        v = small_number(rng, big)
        return str(v), v
    k = rng.choice((1, 2, 2, 3, 3, 4, 5)) if multi else 2
    for _ in range(20):
        parts = [random_formula(rng, depth - 1, multi, p, big, 0.3) for _ in range(k)]
        name, v = _pick_op(rng, [v for _, v in parts])
        if name:
            return _call_text(rng, name, [t for t, _ in parts], p), v
    v = small_number(rng, 0)
    return str(v), v


def _emit(rng, out, depth, arity, leaf, p, budget=None):
    """Append a formula to the list of text pieces `out` and return its value: a full tree of calls `depth` levels
    deep, or (budget given) a tree with exactly `budget` numbers, where each call splits its share at random among
    arity(rng) arguments (one argument keeps it whole). A call's name is written once its argument values are known;
    a call that no function can take is drawn again."""
    if (depth == 0 if budget is None else budget == 1 and rng.random() < 0.85):
        v = leaf(rng)
        out.append(str(v))
        return v
    while True:
        slot = len(out)
        out.append(None)
        if budget is None:
            parts = [None] * arity(rng)
        elif budget == 1:
            parts = [1]
        else:
            cuts = sorted(rng.sample(range(1, budget), min(arity(rng), budget) - 1))
            parts = [b - a for a, b in zip([0] + cuts, cuts + [budget])]
        vals = []
        for j, part in enumerate(parts):
            if j:
                out.append(_gap(rng, p) + ", " + _gap(rng, p))
            vals.append(_emit(rng, out, None if budget else depth - 1, arity, leaf, p, part))
        out.append(_gap(rng, p) + ")")
        name, v = _pick_op(rng, vals)
        if name:
            out[slot] = name + _gap(rng, p / 3) + "(" + _gap(rng, p)
            return v
        del out[slot:]


def balanced(rng, depth, arity, leaf, p, budget=None):
    out = []
    v = _emit(rng, out, depth, arity, leaf, p, budget)
    return "".join(out), v


def deep(rng, levels, arity, sibling, inner=("7", 7)):
    """A chain of `levels` nested calls; the chain sits at a random argument of each call, next to small sibling
    formulas. Built from the inside out, without recursion."""
    text, v = inner
    heads, tails = [], []
    for _ in range(levels):
        while True:
            k = arity(rng)
            sibs = [sibling(rng) for _ in range(k - 1)]
            at = rng.randrange(k)
            name, nv = _pick_op(rng, [s[1] for s in sibs[:at]] + [v] + [s[1] for s in sibs[at:]])
            if name:
                break
        heads.append(name + "(" + "".join(s[0] + ", " for s in sibs[:at]))
        tails.append("".join(", " + s[0] for s in sibs[at:]) + ")")
        v = nv
    return "".join(reversed(heads)) + text + "".join(tails), v


def spaced(rng, text, most):
    """text with 0 to `most` spaces in every gap next to a parenthesis or a comma, and at both ends."""
    return re.sub(r"(?<=[(,)])|(?=[(,)])|^|$", lambda _: " " * rng.randint(0, most), text)


# ------------------------------------------------------------------------------------------------ C++ reference
# Validated by the module's validator (it runs through cpp_runner and passes every hidden test). SPEC quotes it.
CPP_BASE = r"""long long parse(const string& s, size_t& i) {   // reads the formula that starts at i, leaves i after it
    while (s[i] == ' ') i++;
    if (s[i] == '-' || isdigit(s[i])) {               // a number
        bool neg = s[i] == '-';
        if (neg) i++;
        long long v = 0;
        while (isdigit(s[i])) v = v * 10 + (s[i++] - '0');
        return neg ? -v : v;
    }
    size_t start = i;                                 // a call: name ( formula , formula )
    while (isalpha(s[i])) i++;
    string name = s.substr(start, i - start);
    while (s[i] != '(') i++;
    i++;
    long long a = parse(s, i);
    while (s[i] != ',') i++;
    i++;
    long long b = parse(s, i);
    while (s[i] != ')') i++;
    i++;
    if (name == "add") return a + b;
    if (name == "sub") return a - b;
    if (name == "mult") return a * b;
    return a / b;                                     // div: C++ / rounds toward zero
}

long long evaluate(const string& expr) {
    size_t i = 0;
    return parse(expr, i);
}
"""
CPP_MULTI = r"""long long parse_multi(const string& s, size_t& i) {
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
    long long acc = parse_multi(s, i);                // the fold starts from the FIRST argument
    while (true) {
        while (s[i] == ' ') i++;
        if (s[i++] == ')') return acc;                // otherwise it was a ','
        long long b = parse_multi(s, i);
        if (name == "add") acc += b;
        else if (name == "sub") acc -= b;
        else if (name == "mult") acc *= b;
        else acc /= b;
    }
}

long long evaluate_multi(const string& expr) {
    size_t i = 0;
    return parse_multi(expr, i);
}
"""
CPP_REFERENCE = CPP_BASE + "\n" + CPP_MULTI
CPP_LOOP = CPP_MULTI[CPP_MULTI.index("    long long acc"):CPP_MULTI.index("\nlong long evaluate_multi")].rstrip()


def _fmt(expr):
    return f'expr = "{expr}"'


def _case(cid, label, expr, catches, multi=False):
    exp = reference_multi(expr) if multi else reference(expr)
    return {"id": cid, "label": label, "expected": str(exp), "catches": catches, "doc": _fmt(expr)}


T7_DOC = 'expr = "add(1, " * 10000 + "0" + ")" * 10000'
CASES = [
    _case("T1", "a bare number", "-120",
          "code that always expects a call: it reads an empty name and then looks for '(' (s.find('(') is npos, an "
          "index past the end), or takes the '-' for the start of a name. A whole formula can be a single number. "
          "Correct: -120"),
    _case("T2", "negative division", "add(div(-7, 2), div(7, -2))",
          "rounding down instead of toward zero: Python's // (or math.floor of a float division) gives -4 for both "
          "divisions, so -8. C++ / and Java / round toward zero, as the statement says. Correct: -6"),
    _case("T3", "spaces in every gap", "  mult ( 3 ,sub( 10 , 4 ) )  ",
          "reading the name up to '(' keeps the space (\"mult \" is no known function); stepping over exactly one "
          "character after an argument, expecting ',' or ')' right there; not skipping the spaces before the first "
          "token or before a closing parenthesis. Correct: 18"),
    _case("T4", "values past 32 bits", "add(mult(100000, 100000), 3000000000)",
          "int arithmetic: 100000 * 100000 overflows int (it wraps to 1410065408), and stoi(\"3000000000\") throws "
          "std::out_of_range, so the program aborts; with int everywhere the answer comes out as 115098112. Use long "
          "long throughout (stoll, or digit by digit into a long long). Correct: 13000000000"),
    _case("T5", "argument order and the top-level comma", "sub(div(20, 5), sub(1, 10))",
          "a stack that pops the second argument first and then computes b - a and b / a gives 9; splitting the "
          "arguments at the first ',' (the one inside div(20, 5)) or at the first ')' instead of the matching one "
          "gives garbage or a crash. Correct: 13"),
    _case("T6", "division of 18-digit numbers", "div(999999999999999999, 3)",
          "dividing in floating point ((double)a / b, or Python's a / b) before rounding: a double keeps 53 bits "
          "(about 16 digits), so 999999999999999999 becomes 10^18 and the result 333333333333333312. Correct: "
          "333333333333333333"),
    {"id": "T7", "label": "10,000 nested levels", "expected": "10000", "doc": T7_DOC,
     "catches": "recursion depth and repeated work: Python stops at about 1,000 levels (RecursionError) unless he "
                "raises sys.setrecursionlimit or uses a stack; C++ recursion is fine here (about 130 bytes per level "
                "in the reference). Substring recursion (copy the arguments, recurse on the copies) copies and "
                "rescans the rest of the formula at every level, about 4 x 10^8 characters here (1.5 x 10^10 at "
                "3 x 10^6 characters nested 10,000 deep), and a std::string passed by value copies the whole formula "
                "at every call: both still finish on this input, so ask for the complexity. Correct: 10000"},
    {"id": "F1", "label": "the follow-up statement", "expected": "28 for the example",
     "catches": "use this to give the follow-up: it pastes the one-or-more-arguments version into the doc",
     "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: sub and div fold from the left", "add(sub(10, 1, 2), div(100, 5, 2))",
          "the fold's start and order: starting sub from 0 and div from 1 (0 - 10 - 1 - 2 and 1 / 100 / 5 / 2) "
          "gives -13; folding in the order a stack pops the arguments (2 - 1 - 10 and 2 / 5 / 100) gives -9; using "
          "only the first two arguments gives 29. Correct: 17", multi=True),
    _case("F3", "follow-up: one argument", "mult(sub(5), add(7), div(-9))",
          "code that expects a ',' (or a second argument) after the first one breaks; reading sub(5) as -5 (Lisp's "
          "unary minus) gives 315. A function with one argument returns it. Correct: -315", multi=True),
    _case("F4", "follow-up: spaces in a long argument list", "add( 1 ,2 , mult( 2,3 ,4 ) ,  -30 )",
          "after each argument, skip the spaces before deciding between ',' and ')': a loop that runs while s[i] "
          "== ',' right after an argument sees the space, stops, and drops the rest of the list (here it returns "
          "1); also the space between '(' and the first argument. Correct: -3", multi=True),
]

SPEC = """Clarifications (reveal only when asked):
- expr is always a valid formula, so the main problem needs no input checks ("what could go wrong" is a discussion
  follow-up). It has 1 to 3 x 10^6 characters and nests at most 10,000 calls deep.
- The names are exactly add, sub, mult and div, in lowercase; each takes exactly two arguments. The whole formula can
  be a single number, like "-120".
- A number is an optional '-' and then digits: no '+', no leading zeros, no decimal point. Its absolute value is at
  most 10^18.
- Every intermediate result fits in a signed 64-bit integer (long long); results above 2^31 are common. Python ints
  are fine.
- div rounds toward zero, like / in C++ and Java: div(-7, 2) = -3 and div(7, -2) = -3. The divisor is never 0.
- Spaces (only the space character) can appear in any gap between tokens: after a name, around parentheses and
  commas, and at both ends; never inside a name or a number.
- Return the value. A built-in eval (Python's eval, JavaScript's eval) is not allowed: parse it yourself.
Key insight: a formula is a tree written in prefix order (the name, then the arguments), with the grammar
formula = number | name "(" formula "," formula ")". So one left-to-right pass is enough: a function that reads one
whole formula from a SHARED index and leaves the index just after it (recursive descent), or an explicit stack of
open calls. Each character is read once: O(n) time, O(depth) extra space.
Reference approaches:
- Recursive descent (the validated C++ below): parse(s, i) skips spaces; a '-' or a digit starts a number; otherwise
  it reads the name, steps past '(', parses the first argument, steps past ',', parses the second, steps past ')' and
  applies the function. The string goes by const reference and the index by reference. O(n) time, O(depth) stack:
  this parse uses about 130 bytes of stack per level, so the default 8 MB stack holds about 64,000 levels (10,000 is
  fine). In Python, recursion stops at about 1,000 levels unless he calls sys.setrecursionlimit.
- Explicit stack, one pass: on a name, push a new call (its name and an empty argument list); on a number, append it
  to the top call's arguments; on ')', pop the call, apply it and append the result to the new top call (with an empty
  stack, it is the answer). Same O(n) and O(depth), no recursion limit. With two stacks (names and values), the value
  on top at ')' is the SECOND argument. Tokenizing first (a vector of tokens) is fine too: O(n) extra memory.
- Substring recursion: find the call's '(' and its top-level ',' (with a depth counter), copy the two argument
  substrings and recurse on the copies. Correct, but every level copies and rescans its whole substring: O(n * depth)
  time and memory (1.5 x 10^10 for 3 x 10^6 characters nested 10,000 deep). The hidden tests cannot show it: they keep
  the deep formulas short, because such code holds depth x length bytes at once (over 5 GB at 800,000 characters). So
  judge it from the code: accept it as a first answer, then push ("how many times is each character read?").
- Brute force: repeatedly find an innermost call (only numbers inside), compute it and write the number back into the
  string. O(n) per call, O(n^2) overall: it times out on the 2.8-million-character hidden test.
- A std::string passed BY VALUE at every recursive call copies the whole formula each time: O(n * calls), so O(n^2).
  It times out on the wide hidden tests too: point at the parameter.
C++ reference (base):
""" + CPP_BASE + """Traps to grill (paste the cases with --case):
- T1 a bare number. T2 div rounds toward zero (Python's // and floor round down). T3 spaces in every gap. T4 values
  past 32 bits (int overflows; stoi throws). T5 argument order and the top-level comma (a stack's pop order; splitting
  at the first ',' or the first ')'). T6 div of 18-digit numbers (double division loses the last digits). T7 10,000
  levels (Python's recursion limit; substring copies; a string passed by value).
- Ask for time and space, the worst case for his approach (deep nesting, long formulas), and how deep his recursion
  can go.
- The hidden tests also have formulas of 2.6 to 2.8 million characters (a full tree of 262,143 calls, one that is
  mostly spaces, and in the follow-up a call with 600,001 arguments and a tree with 1 to 5 arguments per call): any
  O(n^2) rebuilding of the string, erasing spaces one by one, or inserting arguments at the front of a vector times
  out on them.
Hint ladder: 1. "Write down the rule for what a formula can look like. What does it tell you about how to read one?"
2. "Say parse(i) returns the value of the formula that starts at index i. What does it do when s[i] is a letter?"
3. "Let all the levels share one index (pass it by reference): each call reads exactly one formula and leaves the
index just after it, so every character is read once." For a stack-minded candidate: "When you reach a ')', what do
you need to finish that call, and where is it?"
Plan: base clarified, explained, coded and dry-run by about minute 20. If he codes in C++, ask him to keep the
signature from the statement (long long evaluate(const std::string& expr)): the room recognizes C++ by std::,
vector<, #include or cout, and runs the hidden tests only then. Grill it (T1 and T3 on parsing details, T2 and
T4 on arithmetic, T5 if he used a stack or split the string, T6, T7 on complexity and depth). Then give the follow-up
with --case F1, let him code it, and grill it with F2 to F4. Spend the remaining time on "what could go wrong"
(discussion (a)): it was the real round's last follow-up.
Follow-up F1 (coded; the real round's "multiple integer support"): every function takes one or more arguments; sub
and div fold from the left (sub(a, b, c) = a - b - c and div(a, b, c) = (a / b) / c, each step rounded toward zero);
one argument returns it (sub(5) = 5). Same limits; every partial result fits in 64 bits. Solution: only the call rule
of the grammar changes, to name "(" formula ("," formula)* ")". After the first argument, loop: skip spaces; on ')'
stop, otherwise step past ',' and fold the next argument into a running value that starts from the FIRST argument
(not from 0 or 1). In C++, parse_multi is parse with everything after the '(' replaced by:
""" + CPP_LOOP + """
and evaluate_multi calls it. In a stack solution, pop the call's arguments and fold them in their original order (they
come off the stack reversed), or fold each argument into the top call as it arrives. O(n) time, O(depth) space.
Traps: F2 (the fold's start and order: starting from 0 and 1 gives -13, the stack's reversed order -9, only the first
two arguments 29; correct 17), F3 (one argument: code that expects a ','; sub(5) read as -5), F4 (spaces before ','
and ')' in a long list). Hints: 1. "Which part of your grammar changes?" 2. "After the first argument, what can come
next, and when do you stop?"
Discussion follow-ups:
(a) What could go wrong (the real round asked this): invalid input (an unknown name like pow, a missing or extra ')'
    or ',', an empty argument as in add(1, ), a lone '-', text after the formula, an empty string, a number too big for
    64 bits); division by zero (a spreadsheet shows #DIV/0!); overflow (check with __builtin_add_overflow,
    __builtin_sub_overflow and __builtin_mul_overflow, and LLONG_MIN / -1; or use __int128 or big integers); nesting
    deeper than the stack (C++ recursion crashes with a segfault, not an exception; Python raises RecursionError; use
    an explicit stack or a depth limit with a clear error). Reporting errors: throw an exception with the position and
    the reason, or return std::optional<long long> or a {value, error, position} struct; an expect(c) helper checks
    each expected character, and after the formula only spaces may remain. Ask for the message for "add(1, 2": the
    ')' is missing at position 8, the end of the string.
(b) Other Google rounds added decimals (2.5, 2e3: parse with strtod or stod, compute in double, compare with a
    tolerance), pow (a negative exponent gives a fraction; integer pow by squaring with overflow checks) and mod (C++ %
    takes the sign of the dividend). Keep a table from name to function (an unordered_map of lambdas) so a new
    function is one line and the arity check lives in one place.
(c) Recompute a formula many times (a spreadsheet recalculates): parse it once into a tree (or postfix code for a
    stack machine) and evaluate that. With cell references (add(A1, mult(B2, 3))) the cells form a dependency graph:
    evaluate in topological order, report cycles (a circular-reference error), and after an edit recompute only the
    cells downstream of it. LeetCode 736 "Parse Lisp Expression" adds variables with scopes (let).
(d) Streaming: the formula arrives in chunks (a huge file, a socket). The explicit-stack version is a state machine
    (the stack plus a partly read token) that can take chunk after chunk; plain recursion cannot pause between chunks.
(e) Recursion or a stack? Recursive descent is shorter and mirrors the grammar; the stack has no depth limit and can
    stream. The interviewer in the April 2024 phone screen (post 5037740) insisted on recursion and still marked the
    candidate down for "inefficient coding": whichever he picks must be one pass.
Calibration (L4): Strong Hire = asks about spaces, negative numbers, the value range, how div rounds and the nesting
depth without prompting; writes a one-pass parser (recursive descent with a shared index, or a stack) with clean
helpers and at most a slip; states O(n) time and O(depth) space and the recursion-depth limit; tests a bare number,
spaces and negatives himself; codes F1 by turning the call rule into a loop with the fold starting from the first
argument; gives concrete answers to "what could go wrong" (error positions, division by zero, overflow checks, an
explicit stack for deep input). Hire = one pass after at most one nudge (for example from substring recursion to a
shared index), minor parsing bugs (spaces, a stack's pop order) fixed when shown, correct complexity, F1 working with
little help, a reasonable error-handling discussion. Leaning Hire = only substring recursion or the substitution
loop, or several bugs found by the interviewer (spaces, negative numbers, rounding, int overflow); F1 partly done.
Leaning No Hire = cannot handle nested calls without heavy hints, or numbers with several digits or a minus sign
still broken; unclear complexity. No Hire or below = no working evaluator.
Worked dry run (recursive descent) on example 1, expr = "add(1 , mult(2 , div(4, 2)))" (28 characters; i is the
index): parse at 0 reads "add" and steps past the '(' at 3; first argument 1 (i = 5); skips the space and the ',' at
6; second argument: skips the space at 7, reads "mult", '(' at 12; its first argument 2 (i = 14); ',' at 15; its
second argument: "div" at 17, '(' at 20, then 4, the ',' at 22, 2 (i = 25), ')' at 25: div(4, 2) = 2 and i = 26;
')' at 26: mult(2, 2) = 4 and i = 27; ')' at 27: add(1, 4) = 5 and i = 28, the end. Each character was read once.
The stack version on the same input: add( opens [add: ]; 1 gives [add: 1]; mult( opens [mult: ] on top; 2 gives
[mult: 2]; div( opens [div: ]; 4 and 2 give [div: 4, 2]; ')' closes div = 2, so [mult: 2, 2]; ')' closes mult = 4,
so [add: 1, 4]; ')' closes add = 5 with the stack empty: the answer."""

# ------------------------------------------------------------------------------------------------ entry points
# Names are compared lowercased, without underscores and without "multiply" (so a helper named multiply never looks
# like the follow-up's "multi").
BASE_ORDER = ["evaluate", "evaluateexpression", "evaluateformula", "evaluateexpr", "evalexpression", "evalexpr",
              "evalformula", "evaluatestring", "parseandevaluate", "evaluatenested", "calculate", "calculateformula",
              "calc", "compute", "computeformula", "solve", "solveexpression", "solveformula", "eval"]
FOLLOWUP_ORDER = ["evaluatemulti", "evaluatemultiple", "evaluatemultiargs", "evaluatemultiarg", "evaluatemany",
                  "evaluatemanyargs", "evaluatevariadic", "evaluatenary", "evalmulti", "calculatemulti", "computemulti",
                  "solvemulti", "evaluateformulamulti", "evaluatemultiformula", "evaluatefollowup"]
FOLLOW_KEYS = ("multi", "variadic", "vararg", "many", "anyarg", "follow")
MAIN_KEYS = ("eval", "calc", "comput", "solve", "formula", "expr", "result")
HELPER_KEYS = ("token", "lex", "split", "trim", "strip", "skip", "space", "digit", "isnum", "readnum", "parsenum",
               "getnum", "number", "toint", "tonum", "print", "debug", "show", "dump", "valid", "check", "test",
               "helper", "dfs", "inner")
NUMBERED = re.compile(r"(?:evaluate|eval|calculate|calc|compute|solve)\w*?(?:2|ii|v2|new)")


def _key(label):
    return _norm(label).replace("multiply", "")


def _choice(labels, followup):
    """Index of the entry point among the labels of the candidate's one-argument functions, or None. Base: a name from
    the statement, then names that look like an evaluator, then any non-helper; a lone follow-up function serves the
    base too. Follow-up: only a follow-up name, or an evaluator name with a 2 / v2 / new suffix: never a helper."""
    keys = [_key(x) for x in labels]
    follow = [any(k in key for k in FOLLOW_KEYS) for key in keys]
    helper = [any(k in key for k in HELPER_KEYS) for key in keys]
    idx = range(len(keys))
    if followup:
        groups = (sorted((i for i in idx if keys[i] in FOLLOWUP_ORDER), key=lambda i: FOLLOWUP_ORDER.index(keys[i])),
                  [i for i in idx if follow[i] and not helper[i]][::-1],
                  [i for i in idx if NUMBERED.fullmatch(keys[i])][::-1])
    else:
        main = [i for i in idx if not follow[i]]
        groups = (sorted((i for i in main if keys[i] in BASE_ORDER), key=lambda i: BASE_ORDER.index(keys[i])),
                  [i for i in main if not helper[i] and any(k in keys[i] for k in MAIN_KEYS)][::-1],
                  [i for i in main if not helper[i]][::-1],
                  sorted((i for i in idx if follow[i]), key=lambda i: keys[i] not in FOLLOWUP_ORDER),
                  main[::-1])
    return next((g[0] for g in groups if g), None)


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 1)]
    i = _choice([label for label, _ in cands], followup)
    if i is None:
        raise EntryNotFound("no " + ("follow-up function (evaluate_multi) taking (expr)" if followup
                                     else "function taking (expr)") + " found")
    return cands[i][1], cands[i][0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        if t["scope"] == "followup":
            return _pick(ns, True)[0](t["expr"])
        return fn(t["expr"])
    run.label = label
    return run


# ------------------------------------------------------------------------------------------------ C++
# cpp_runner passes integers, integer vectors, grids and space-free word lists, but not one string with spaces, which
# is this question's input. So each CPP scope carries a "chooser": cpp_runner._choose calls it instead of its own
# signature matching (only for scopes that have one, so every other problem is unaffected).
# _cpp_choose takes the candidate's function with one string parameter (string, std::string or string_view; by value,
# const reference or reference) and presents it to the driver as taking a "vec" of type TEXT_TYPE: the expression
# travels as its character codes (cpp_args), so the spaces survive. TEXT_TYPE (CPP_PRELUDE) reads the codes straight
# from cin's buffer (cin >> long long costs about 0.5 us a number in libc++: 1.4 s for 2.8 million) and hides begin()
# and end(), so the driver's per-character read loop finds nothing left to read; the candidate's function receives a
# plain std::string. If cpp_runner gets a string kind of its own, this hook can go.
TEXT_TYPE = "__Text"
CPP_PRELUDE = """struct __Text : std::string {  // the expression, read from its character codes (see dsa04.py)
    explicit __Text(size_t n) : std::string(n, ' ') {
        std::streambuf* in = std::cin.rdbuf();
        for (size_t k = 0; k < n; k++) {
            int c = in->sbumpc(), v = 0;
            while (c != EOF && (c < '0' || c > '9')) c = in->sbumpc();
            for (; c >= '0' && c <= '9'; c = in->sbumpc()) v = v * 10 + (c - '0');
            (*this)[k] = (char)v;
        }
    }
    char* begin() { return nullptr; }
    char* end() { return nullptr; }
};
"""
CPP_STRING = re.compile(r"^(?:std::)?(?:string|string_view|basic_string<char>)$")


def _printable(ret):
    """False for return types the driver cannot print as a number: containers, pointers, references, void. (An empty
    one means the type sits on the line above: allowed.)"""
    t = re.sub(r"/\*.*?\*/|\b(?:public|private|protected)\s*:|\b(?:static|inline|virtual|constexpr|friend|const)\b",
               " ", ret)
    return not re.search(r"[<*&]|\bvoid\b", t)


def _cpp_choose(funcs, followup):
    fits = [f for f in funcs if len(f["types"]) == 1 and CPP_STRING.match(f["types"][0]) and _printable(f["ret"])]
    i = _choice([f["name"] for f in fits], followup)
    return None if i is None else dict(fits[i], types=[TEXT_TYPE])


CPP = {"base": {"params": ["vec"], "returns": "int", "chooser": lambda funcs, sc, taken: _cpp_choose(funcs, False),
                "names": ["evaluate", "evaluateExpression", "evaluate_expression", "evaluateFormula", "calculate",
                          "solve"]},
       "followup": {"params": ["vec"], "returns": "int", "chooser": lambda funcs, sc, taken: _cpp_choose(funcs, True),
                    "require": FOLLOW_KEYS, "names": ["evaluate_multi", "evaluateMulti", "evaluate_multiple",
                                                      "evaluateMultiple", "evaluate_variadic", "evaluateVariadic"]}}



def cpp_args(t):
    return [list(t["expr"].encode())]


# ------------------------------------------------------------------------------------------------ checking
def _wrap32(v):
    return (v + 2 ** 31) % 2 ** 32 - 2 ** 31


def _int_fold(name, args):  # C++ int: every step cut to 32 bits
    return reduce(lambda a, b: _wrap32(OPS[name](a, b)), args)


BUG_MODELS = [  # (scope, fold, number parser, what it means): the values that common bugs return
    ("any", lambda name, args: reduce(operator.floordiv if name == "div" else OPS[name], args), int,
     "what rounding div down gives (floor, Python //); div rounds toward zero"),
    ("any", _int_fold, lambda s: _wrap32(int(s)), "what 32-bit int arithmetic gives (overflow)"),
    ("any", lambda name, args: reduce(
        (lambda a, b: int(float(a) / float(b))) if name == "div" else OPS[name], args), int,
     "what dividing in floating point gives (a double keeps about 16 digits)"),
    ("base", lambda name, args: OPS[name](*args[::-1]) if name in ("sub", "div") else OPS[name](*args), int,
     "what swapping the arguments of sub and div gives (b - a, b / a: a stack's pop order)"),
    ("followup", lambda name, args: reduce(OPS[name], args, 0 if name == "sub" else 1) if name in ("sub", "div")
     else reduce(OPS[name], args), int, "what starting sub at 0 and div at 1 gives; the fold starts at argument one"),
    ("followup", lambda name, args: reduce(OPS[name], args[::-1]), int,
     "what folding the arguments in reverse order gives (a stack's pop order)"),
    ("followup", lambda name, args: reduce(OPS[name], args[:2]), int, "what using only the first two arguments gives"),
    ("followup", lambda name, args: -args[0] if name == "sub" and len(args) == 1 else reduce(OPS[name], args), int,
     "what reading sub(x) as -x gives; one argument returns it"),
]


def _why(res, t):
    if len(t["expr"]) > 5000:
        return ""
    hits = []
    for scope, fold, number, text in BUG_MODELS:
        if scope in ("any", t["scope"]):
            try:
                if _value(t["expr"], fold, number) == res:
                    hits.append(text)
            except (ArithmeticError, ValueError, TypeError, KeyError, IndexError):
                pass
    if not hits and res == _wrap32(t["expected"]):
        hits.append("the right value cut to 32 bits (int overflow)")
    return "; ".join(hits)


def check(got, t):
    exp, expr = t["expected"], t["expr"]
    if is_int(got):
        res = got
    elif isinstance(got, float) and got.is_integer():
        res = int(got)
    else:
        return False, f"returned {short(got)}; expected the integer {exp}"
    shown = f" for {short(expr, 90)}" if len(expr) <= 90 else ""
    if res == exp:
        return True, f"{res}{shown}"
    why = _why(res, t)
    return False, f"returned {res}, expected {exp}{shown}" + (f": {why}" if why else "")


# ------------------------------------------------------------------------------------------------ hidden tests
def hidden_tests():
    tests = []

    # "expr" is the formula; "timeout" and "cpp_timeout" are the runners' time limits in seconds.
    def add(label, expr, scope="base", cpp_timeout=2):
        exp = reference_multi(expr) if scope == "followup" else reference(expr)
        tests.append({"label": label, "scope": scope, "expr": expr, "expected": exp, "timeout": 10,
                      "cpp_timeout": cpp_timeout})

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], ns["expr"]

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example 1 from the statement", EXAMPLES[0])
    add("example 2 from the statement", EXAMPLES[1])
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        add(*case(cid))
    for label, expr in [
            ("a single digit", "7"), ("zero", "0"), ("a number with spaces around it", "   15   "),
            ("a negative times a negative", "mult(-4, -5)"), ("div: both negative", "div(-9, -2)"),
            ("div: a smaller negative dividend", "div(-3, 7)"), ("div: exact", "div(-8, 2)"),
            ("the first argument is a call", "add(mult(2, 3), 4)"),
            ("both arguments are calls", "mult(add(1, 2), sub(10, 4))"),
            ("nested in the first argument, three levels", "sub(sub(sub(10, 1), 2), 3)"),
            ("nested in the second argument, three levels", "sub(10, sub(1, sub(2, 3)))"),
            ("no spaces at all", "add(1,mult(2,div(4,2)))"),
            ("a space between a name and its parenthesis", "add (1, 2)"),
            ("spaces before the closing parentheses", "sub(div(9, 2 ) , 1 )"),
            ("13-digit numbers", "add(1234567890123, -9876543210987)"),
            ("an int overflow in the middle", "div(mult(100000, 100000), 100000)"),
            ("zero as an argument", "add(0, sub(0, 5))"),
            ("the biggest numbers: 10^18", "sub(-1000000000000000000, 1000000000000000000)"),
            ("the extremes: 2^63 - 1", "add(mult(1000000000000000000, 9), 223372036854775807)"),
            ("the extremes: -2^63", "sub(mult(-1000000000000000000, 9), 223372036854775808)")]:
        add(label, expr)
    rng = random.Random(6814472)
    for i in range(150):
        depth = rng.choice((0,) + (1, 2, 2, 3, 3, 4, 5) * 3)
        text, _ = random_formula(rng, depth, p=rng.choice((0, 0.15, 0.3, 0.6)), big=rng.choice((0, 0.12, 0.3)))
        add(f"random #{i + 1}", _gap(rng, 0.15) + text + _gap(rng, 0.15))

    add("follow-up: example", FOLLOWUP_EXAMPLE, "followup")
    for cid in ("F2", "F3", "F4"):
        add(*case(cid), scope="followup")
    for label, expr in [
            ("two arguments: example 1", EXAMPLES[0]), ("two arguments: example 2", EXAMPLES[1]),
            ("a bare number", "-5"), ("one argument at every level", "add(sub(div(mult(7))))"),
            ("div folds, rounding toward zero at each step", "div(-100, 3, 2)"),
            ("a call in the middle of the arguments", "sub(100, add(1, 2, 3), 4)"),
            ("a zero factor", "mult(5, 0, -3)"),
            ("64-bit products", "mult(1000000, 1000000, -1000000)"),
            ("ten arguments", "add(1, 2, 3, 4, 5, 6, 7, 8, 9, 10)"),
            ("sub with five arguments", "sub(1, 2, 3, 4, 5)"),
            ("nested calls with several arguments", "mult(add(1, 2, 3), sub(10, 2, 3), div(64, 2, 2, 2))")]:
        add("follow-up: " + label, expr, "followup")
    for i in range(40):
        text, _ = random_formula(rng, rng.choice((1, 2, 2, 3, 3, 4)), multi=True, p=rng.choice((0, 0.2, 0.5)),
                                 big=rng.choice((0, 0.1, 0.25)))
        add(f"follow-up: random #{i + 1}", text, "followup")

    def two(r):
        return 2

    def leaf(r):
        return small_number(r, 0.04)

    def nonzero(make):  # a large formula whose value is 0 would hide too many mistakes
        while True:
            text, v = make()
            if v:
                return text

    def sibling(r):  # a number, or now and then a small call
        if r.random() < 0.7:
            v = r.randint(-99, 99)
            return str(v), v
        return balanced(r, 1, two, lambda q: q.randint(-99, 99), 0.05)

    # The wide tests have 2.6 to 2.8 million characters: memcpy is so fast that rebuilding or copying the string
    # for every call (O(n^2)) needs that many to time out clearly (those solutions need 15 to over 45 s), while the
    # reference takes about 0.25 s, half of it preparing the input. The deep tests stay short (at most 130,000
    # characters): code that copies the string at every level holds depth x length bytes at once, 1 to 2 GB here, and
    # over 5 GB at 800,000.
    add("large: 10,000 nested levels, add(1, add(1, ... add(1, 0) ...)) (the T7 case)", case("T7")[1], cpp_timeout=3)
    add("large: a full tree of 262,143 calls (2.8 million characters)",
        nonzero(lambda: balanced(rng, 18, two, leaf, 0.05)), cpp_timeout=3)
    add("large: 10,000 nested levels with a small formula next to each",
        nonzero(lambda: deep(rng, 10000, two, sibling)), cpp_timeout=3)
    add("large: 2.7 million characters, mostly spaces",
        spaced(rng, nonzero(lambda: balanced(rng, 12, two, leaf, 0)), 260), cpp_timeout=3)

    args = [rng.randint(-99, 99) for _ in range(600000)]
    add("follow-up large: sub with 600,001 arguments", "sub(100000000000000000, " + ", ".join(map(str, args)) + ")",
        "followup", cpp_timeout=3)
    add("follow-up large: a tree of 260,000 numbers with 1 to 5 arguments per call", nonzero(lambda: balanced(
        rng, None, lambda r: r.randint(1, 5), lambda r: r.randint(-999, 999), 0.05, budget=260000)), "followup",
        cpp_timeout=3)
    add("follow-up large: 10,000 nested levels with 1 to 3 arguments each",
        nonzero(lambda: deep(rng, 10000, lambda r: r.randint(1, 3), sibling)), "followup", cpp_timeout=3)
    return tests

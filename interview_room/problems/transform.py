"""Calibration curve. Day 2 (Foundations), item 1 of the 30-day interview sheet: LeetCode 360 "Sort Transformed
Array", reported in three Google L4 loops. A 2022 loop (leetcode.com/discuss/post/2543199) and a 2021 virtual onsite
(post 1632229) asked it in the same words: "Given a calculation class where you initialize values for a, b, c, and the
following function f(x) = ax^2 + bx + c, and a list of numbers, apply this function to all values in the list.
class Calculation { int a; int b; int c; int[] calculate(int[] arr) }. Follow-up: We want the output array to be
sorted. Can we do better than O(n log n)?" (the 2021 candidate failed; he thought the answer was to find the vertex and
use two pointers). An MTV onsite in 2020 (post 741384): "Modify a sorted array by operating f(x) on each element and
return a sorted array, f(x) = ax^2 + bx + c. This was more of a math question: parabolic curves, differentiating the
curve." The calibration story, the value ranges, the cubic follow-up, the traps and the rest are this room's version."""
import inspect
import operator
import random

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "transform"
TITLE = "Calibration curve"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = ("30-day interview sheet, Day 2 item 1: LeetCode 360, Google L4 loops 2020, 2021 and 2022 "
          "(leetcode.com/discuss posts 741384, 1632229, 2543199); the cubic follow-up is this room's")

STATEMENT = """Problem: Calibration curve

A sensor's raw readings are converted with a calibration curve
f(x) = a*x^2 + b*x + c, where a, b and c are integers.
Given the raw readings nums, sorted in non-decreasing order, apply f to every
reading and return the calibrated values sorted in non-decreasing order.

Example: nums = [-4, -2, 2, 4], a = 1, b = 3, c = 5
Output: [3, 9, 15, 33]    (f(-4) = 9, f(-2) = 3, f(2) = 15, f(4) = 33)

Implement: sort_transformed(nums, a, b, c) -> list"""

EXAMPLE = ([-4, -2, 2, 4], 1, 3, 5)

FOLLOWUP_DOC = """FOLLOW-UP: a new sensor needs a cubic calibration curve:
g(x) = a*x^3 + b*x^2 + c*x + d, where a, b, c and d are integers.
nums is still sorted in non-decreasing order. Return the calibrated values
sorted in non-decreasing order. Sorting them works; can you do it in O(n)?

Example: nums = [-3, -1, 0, 1, 2, 3], a = 1, b = 0, c = -3, d = 0
Output: [-18, -2, 0, 2, 2, 18]    (in input order: -18, 2, 0, -2, 2, 18)

Write it as a new function: sort_transformed_cubic(nums, a, b, c, d) -> list"""

FOLLOWUP_EXAMPLE = ([-3, -1, 0, 1, 2, 3], 1, 0, -3, 0)
FOLLOW_KEYS = ("cubic", "cube", "three", "poly", "deg", "follow", "3")
MAIN_KEYS = ("sort", "transform", "calib", "calc", "apply", "solve", "curve")
BASE_NAMES = {"sorttransformed", "sorttransformedarray", "sorttransform", "transformsort", "transformandsort",
              "sortcalibrated", "calibrate", "calibrateandsort", "calculate", "solve"}
FOLLOWUP_NAMES = {"sorttransformedcubic", "sorttransformedarraycubic", "sortcubic", "sorttransformcubic",
                  "sortcalibratedcubic", "calibratecubic", "cubicsort", "sortcubictransformed"}
# First parameter names of helpers that evaluate the curve at one point, like f(x, a, b, c): same arity as the answer.
POINT_PARAMS = {"x", "v", "val", "value", "num", "number", "n", "t", "i", "p", "y", "z", "e", "k", "xi", "point",
                "item", "elem", "reading", "r"}


def reference(nums, a, b, c):
    """Two pointers from the ends: for a >= 0 the largest value left is at one of the ends (fill the output from the
    back); for a < 0 the smallest value left is (fill from the front)."""
    vals = [(a * x + b) * x + c for x in nums]
    n = len(vals)
    out = [0] * n
    lo, hi = 0, n - 1
    if a >= 0:
        for k in range(n - 1, -1, -1):
            if vals[lo] > vals[hi]:
                out[k] = vals[lo]
                lo += 1
            else:
                out[k] = vals[hi]
                hi -= 1
    else:
        for k in range(n):
            if vals[lo] < vals[hi]:
                out[k] = vals[lo]
                lo += 1
            else:
                out[k] = vals[hi]
                hi -= 1
    return out


def brute(nums, a, b, c):
    """Independent check: apply f to every reading, then sort."""
    return sorted(a * x * x + b * x + c for x in nums)


def runs(vals):
    """Cut vals into maximal monotone runs (equal neighbours never end a run); falling runs come back reversed."""
    out, start, way = [], 0, 0
    for i in range(1, len(vals)):
        step = (vals[i] > vals[i - 1]) - (vals[i] < vals[i - 1])
        if step and way and step != way:
            seg = vals[start:i]
            out.append(seg if way > 0 else seg[::-1])
            start, way = i, 0
        elif step:
            way = step
    if vals:
        seg = vals[start:]
        out.append(seg if way >= 0 else seg[::-1])
    return out


def merge(p, q):
    out, i, j, n, m = [], 0, 0, len(p), len(q)
    while i < n and j < m:
        if p[i] <= q[j]:
            out.append(p[i])
            i += 1
        else:
            out.append(q[j])
            j += 1
    out.extend(p[i:])
    out.extend(q[j:])
    return out


def reference_cubic(nums, a, b, c, d):
    """Cut the values into monotone runs (at most 3: g' has at most two roots) and merge them: O(n)."""
    out = []
    for run in runs([((a * x + b) * x + c) * x + d for x in nums]):
        out = merge(out, run)
    return out


def brute_cubic(nums, a, b, c, d):
    """Independent check: apply g to every reading, then sort."""
    return sorted(a * x ** 3 + b * x ** 2 + c * x + d for x in nums)


def _fmt(xs):
    return "[" + ", ".join(map(str, xs)) + "]"


def _case(cid, label, nums, coef, catches):
    exp = reference_cubic(nums, *coef) if len(coef) == 4 else reference(nums, *coef)
    doc = f"nums = {_fmt(nums)}\n" + "\n".join(f"{k} = {v}" for k, v in zip("abcd", coef))
    return {"id": cid, "label": label, "expected": _fmt(exp), "catches": catches, "doc": doc}


CASES = [
    _case("T1", "the curve opens downward (a < 0)", [-4, -2, 2, 4], (-1, 3, 5),
          "filling from the back with the larger end even though a < 0: when the curve opens downward the ends hold "
          "the SMALLEST values, so the output must be filled from the front with the smaller end (gives "
          "[-23, -5, 7, 1]); correct: [-23, -5, 1, 7]"),
    _case("T2", "a falling line (a = 0, b < 0)", [-3, -1, 0, 2, 2, 5], (0, -2, 1),
          "treating a = 0 as 'a line, so the values are already sorted' and returning them in input order (gives "
          "[7, 3, 1, -3, -3, -9]: the line falls because b < 0); the turning point -b / (2a) divides by zero "
          "(ZeroDivisionError in Python, a crash in C++). Correct: [-9, -3, -3, 1, 3, 7]"),
    _case("T3", "a flat curve (a = 0, b = 0)", [-2, 0, 0, 3], (0, 0, -7),
          "every value is c: dividing by a for the turning point crashes; on a tie, writing one value and moving "
          "both pointers writes only two of the four values (gives [0, 0, -7, -7]); a set gives [-7]. Correct: "
          "[-7, -7, -7, -7]"),
    _case("T4", "one reading", [5], (-2, 3, 1),
          "a loop while left < right stops when the pointers meet and never writes the last reading (gives [0]); "
          "correct: [-34]"),
    _case("T5", "equal values at both ends (b = 0)", [-3, -1, -1, 0, 1, 3], (2, 0, -5),
          "ties between the two ends (13 and 13, then -3 and -3): writing one value and moving both pointers drops "
          "values (gives [0, 0, -5, -3, -3, 13]); deduplicating with a set gives [-5, -3, 13]. Each step must write "
          "exactly one value and move exactly one pointer. Correct: [-5, -3, -3, -3, 13, 13]"),
    _case("T6", "the turning point is past the last reading", [-7, -5, -2, -2, 0, 4], (1, -12, 3),
          "a > 0, but the turning point (x = 6) is to the right of every reading, so the values only fall: a "
          "turning-point split that assumes the vertex lies inside the readings (an index past the end), or a search "
          "for the lowest value that waits for the values to rise again, goes wrong. Correct: "
          "[-29, 3, 31, 31, 88, 136]"),
    _case("T7", "values near 10^14", [-100000, -99999, 0, 99999, 100000], (10000, 10000, 10000),
          "C++ overflow: a * x * x in int wraps (x * x alone overflows once |x| > 46,340), and a vector<int> result "
          "cannot hold 10^14 either; use long long (1LL * a * x * x) and return vector<long long>. Also a tie: "
          "x = -100000 and x = 99999 give the same value. Correct: [10000, 99997000030000, 99999000010000, "
          "99999000010000, 100001000010000]"),
    {"id": "F1", "label": "the follow-up statement", "expected": "[-18, -2, 0, 2, 2, 18] for the example",
     "catches": "use this to give the follow-up: it pastes the cubic version into the doc", "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: a falling cubic with a bump", [-3, -2, -1, 0, 1, 2, 3], (-1, 0, 12, 0),
          "the largest value (16 at x = 2) and the smallest (-16 at x = -2) are both in the middle: the base two "
          "pointers fail (filling from the front because a < 0 gives [-9, -16, -11, 0, 9, 11, 16]), and so does code "
          "that assumes the runs go up, down, up (true only for a > 0; here they go down, up, down). Correct: "
          "[-16, -11, -9, 0, 9, 11, 16]"),
    _case("F3", "follow-up: a = 0 (a parabola again)", [-4, -1, 0, 2, 3], (0, -2, 4, 1),
          "the turning points from g'(x) = 3a*x^2 + 2b*x + c = 0 divide by 3a (ZeroDivisionError in Python, a "
          "crash or inf in C++); reusing the base two pointers keyed on the cubic's a (0, so fill from the back) "
          "gives [-47, -5, 1, 1, -5]: with a = 0 the curve is a parabola that opens downward (b < 0). Correct: "
          "[-47, -5, -5, 1, 1]"),
    _case("F4", "follow-up: values near 10^18", [-100000, -99999, -1, 0, 99999, 100000], (1000, -1000, -1000, 1000),
          "C++: int overflows long before 10^18; pow() and double keep only 53 bits (about 16 digits), so "
          "g(100000) = 999989999900001000 comes out as 999989999900001024 and g(-100000) as "
          "-1000009999899998976. Use long long throughout (Horner's rule ((a*x + b)*x + c)*x + d stays in range). "
          "Correct: [-1000009999899999000, -999980000000000000, 0, 1000, 999960000400000000, 999989999900001000]"),
]

SPEC = """Clarifications (reveal only when asked):
- nums has 0 to 2 x 10^5 readings, sorted in non-decreasing order (the statement says so); repeats are allowed. For
  an empty list, return an empty list.
- Each reading is an integer from -10^5 to 10^5, negatives included.
- a, b and c are integers from -10^4 to 10^4. Any of them can be 0 or negative: a = 0 makes f a straight line
  (rising if b > 0, falling if b < 0, constant if b = 0 too).
- |f(x)| reaches about 10^14 (10^4 x 10^10), far above 2^31 - 1: 64-bit integers are needed (long long in C++, and
  return vector<long long>). Python ints are fine.
- Return all n values, repeats included, in non-decreasing order. A new list is expected; changing nums is fine too.
- Keep the function from the statement: the hidden tests call sort_transformed(nums, a, b, c). If he wants the real
  round's Calculation class (a, b and c set in the constructor, calculate(arr)), it can be a thin wrapper around it.
Key insight: f is a parabola (a > 0 opens up, a < 0 opens down, a = 0 is a line). Over the sorted readings the
values fall then rise (a > 0), rise then fall (a < 0), or only rise or only fall (a = 0, or the turning point -b / 2a
outside the readings). For a > 0 the largest value left is always at one of the two ENDS of the readings not placed
yet (a convex function takes its maximum over an interval at an endpoint): compare f at both ends, write the larger
at the back of the output and move that pointer inward. For a < 0 the smallest value left is at an end: write the
smaller at the front. a = 0 works with either branch (a line is both convex and concave). O(n) time, O(1) extra space
besides the output.
Reference approaches:
- Map, then sort: O(n log n). Fine as a first answer; then ask "the readings are sorted: can you use that?" and push
  for O(n) (this is the real round's follow-up).
- Two pointers from the ends (the key insight): O(n). Ties between the ends can go either way, but each step must
  write exactly one value and move exactly one pointer; loop while left <= right.
- Turning-point split: compute the vertex -b / (2a), split the readings there (binary search) and merge the two
  halves outward like merge sort (the left half read backwards); for a < 0 merge largest-first and reverse. O(n).
  Correct but fiddly, and where the 2021 candidate got stuck: a = 0 needs its own case (division by zero); the vertex
  is rarely an integer (C++ integer division rounds toward zero, Python's // rounds down: either can put a reading on
  the wrong side; split on the sign of the slope 2*a*x + b instead, or use a double); the vertex can lie outside the
  readings (a split at 0 or n). If he goes this way and stalls, ask where the largest value can be.
- Also O(n) and division-free: compute the values, negate them if a < 0, find the lowest one, then merge the part
  before it (read backwards) with the part from it on (for a < 0, negate back and reverse).
Traps to grill (paste the cases with --case):
- T1 a < 0: filling from the back with the larger end is wrong when the curve opens downward.
- T2 a = 0, b < 0: a falling line ("a = 0 means already sorted" is wrong); the vertex divides by zero.
- T3 a = 0, b = 0: every value is c (division by zero again; a set drops repeats; a tie bug loses values).
- T4 a single reading (the empty list is in the hidden tests): a loop while left < right never writes the last one.
- T5 b = 0 with repeats and negatives: equal values at both ends; writing one value and moving both pointers drops one.
- T6 the turning point past the last reading: a > 0 but the values only fall; a vertex split that assumes the vertex
  is inside the readings, or a search for the lowest point that waits for the values to rise again.
- T7 (C++): values near 10^14: a * x * x in int overflows (x * x alone does once |x| > 46,340), and so does a
  vector<int> result. Use long long (1LL * a * x * x) and vector<long long>.
- Ask why the two pointers are correct (the endpoint argument), the time and space, and what changes when a < 0. The
  hidden tests have 200,000 readings: sorting passes; an O(n^2) insertion loop times out on the falling ones, but an
  insertion whose shifting is done by memmove (Python bisect.insort, C++ vector::insert) still passes them in 1 to 5 s:
  judge the complexity from the code.
Hint ladder: 1. "Draw f over the sorted readings for a > 0. What shape do the values make?" 2. "Among the readings
not placed yet, where can the largest value be?" 3. "Compare f at the two ends: the larger one is the largest of
everything left. Where does it go in the output?"
Plan: base clarified, explained, coded and dry-run by about minute 20 (map-and-sort first is fine; push for O(n)
right after it). Grill it (T1, T2 or T3, T5; T7 if C++). Then give the follow-up with --case F1, let him code it, and
grill it with F2 to F4. Use the remaining time for the discussion follow-ups.
Follow-up F1 (coded; this room's addition, in the spirit of the 2020 round's "parabolic curves, differentiating the
curve"): the curve is a cubic g(x) = a*x^3 + b*x^2 + c*x + d. Clarify when asked: same readings (sorted, up to
2 x 10^5, each from -10^5 to 10^5); a, b, c and d are integers from -1000 to 1000, so |g(x)| is at most about
1.00001 x 10^18 and fits in a signed 64-bit integer. a can be 0 (then g is the base problem: a parabola, a line or a
constant).
Why the two pointers break: a cubic can rise, fall and rise again (a > 0) or fall, rise and fall (a < 0), so the
largest or the smallest value left can sit at a turning point in the middle (the example shows it; F2 too).
Solution: compute the values and cut them into maximal monotone runs (a run goes on while the values keep one
direction; equal neighbours never end a run), reverse the falling runs and merge the runs (two-way merges or a heap).
A cubic gives at most 3 runs, because g'(x) = 3a*x^2 + 2b*x + c has at most two roots, so g is monotone on at most
three intervals: O(n) time, O(n) space. The math route works too: the turning points are the roots of g'(x) = 0;
split the readings there (binary search) and merge the three monotone pieces. Its pitfalls: a = 0 (dividing by 3a),
no real roots (b^2 - 3ac <= 0: g is monotone, and sqrt of a negative fails), and floating-point roots (safe here
because the readings are integers, but he should say why). Sorting the values is O(n log n): accept it, then push.
Traps: F2 a falling cubic (a < 0) whose largest and smallest values are both in the middle: the base two pointers
fail, and so does code that assumes the runs go up, down, up. F3 a = 0: the derivative route divides by zero, and
reusing the base two pointers keyed on the cubic's a (0, so fill from the back) is wrong because the parabola opens
downward. F4 (C++): values near 10^18: int overflows; pow() and double keep only 53 bits (about 16 digits), so values
above 2^53 (about 9 x 10^15) come out wrong in the last digits; use long long (Horner's rule ((a*x + b)*x + c)*x + d
stays in range). Also: a reading exactly at a turning point, repeated readings (flat stretches), and the reading where
the direction turns must land in exactly one run. As in the base, a memmove-based insertion can pass the hidden tests.
Hints: 1. "Why did two pointers work for the parabola? Does that still hold for a cubic?" 2. "Into how many monotone
pieces can a cubic cut the readings? How do you sort a list made of a few sorted pieces?"
Discussion follow-ups:
(a) The readings are not sorted: sort them first, O(n log n). With f(x) = x the problem is sorting itself, so no
    comparison-based method beats that in general; small integer readings allow counting sort, O(n + range).
(b) Floating-point coefficients: the two pointers only compare values, so they still work; the vertex split must
    handle rounding, and nearly equal values may come out in either order.
(c) A stream of sorted readings (a > 0): readings right of the vertex arrive with rising values and those left of it
    with falling values. Push the left ones on a stack; after the vertex, each new value v lets you pop and output
    every stacked value <= v, then output v. Memory = the readings left of the vertex. For a < 0 the smallest values
    are at both ends of the stream, so nothing can be output before it ends (or output the largest first).
(d) Many queries (a, b, c) on the same readings: each full answer costs O(n) just to write, so O(n) per query is
    optimal. If a query only asks for the k-th smallest value: find the vertex split by binary search, then take the
    k-th smallest of two sorted sequences (as in "median of two sorted arrays"): O(log n) per query.
(e) Parallel: computing the values is a parallel map; the answer is the merge of two sorted runs, which splits into
    independent pieces by binary-searching matching cut points in both runs (parallel merge).
(f) Prove the invariant: for a >= 0, f is convex, so on [nums[l], nums[r]] its maximum is at an endpoint and
    max(f(nums[l]), f(nums[r])) is the largest value left; by induction the output is filled correctly from the back.
    For a < 0, apply the same argument to -f.
Calibration (L4): Strong Hire = asks about the sorted input, a = 0 and the value range (64 bits) without prompting;
reaches the O(n) two pointers quickly (map-and-sort first is fine) and proves them with the endpoint argument;
handles a < 0 and a = 0 in one clean loop and tests ties and a < 0 himself; codes F1 with runs and merging (or the
derivative with every degenerate case) and explains why there are at most 3 runs. Hire = O(n) after at most one hint
(the shape of the values), correct code with minor bugs fixed when shown, correct complexity; F1 working with some
help (sorting accepted after a push). Leaning Hire = only map-and-sort, or O(n) after several hints; a < 0 or a = 0
bugs found by the interviewer; F1 partly done. Leaning No Hire = no O(n) even with hints, or a < 0, a = 0 or
overflow bugs he does not fix; unclear complexity. No Hire or below = no working solution."""


def _first_param(fn):
    try:
        ps = [p for p in inspect.signature(fn).parameters.values()
              if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    except (TypeError, ValueError):
        return ""
    return ps[0].name.lower() if ps else ""


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 5 if followup else 4)]
    names = [_norm(label) for label, _ in cands]
    is_f = [any(k in n for k in FOLLOW_KEYS) for n in names]
    point = [_first_param(fn) in POINT_PARAMS for _, fn in cands]
    if followup:
        exact = [c for c, n in zip(cands, names) if n in FOLLOWUP_NAMES]
        keyed = [c for c, f, p in zip(cands, is_f, point) if f and not p]
        hit = exact[-1] if exact else keyed[-1] if keyed else None
        if hit is None:  # e.g. sort_transformed2(nums, a, b, c, d), or the base function with an optional d
            base_fn, base_label = _pick(ns, False)
            others = [c for c, p in zip(cands, point) if not p and c[0] != base_label]
            hit = others[-1] if others else (base_label, base_fn) if _accepts(base_fn, 5) else None
    else:
        exact = [c for c, n in zip(cands, names) if n in BASE_NAMES]
        keyed = [c for c, n, f, p in zip(cands, names, is_f, point)
                 if not f and not p and any(k in n for k in MAIN_KEYS)]
        rest = [c for c, f, p in zip(cands, is_f, point) if not f and not p]
        loose = [c for c, f in zip(cands, is_f) if not f]
        hit = exact[0] if exact else keyed[0] if keyed else rest[-1] if rest else loose[-1] if loose else None
    if hit is None:
        raise EntryNotFound("no " + ("follow-up function (sort_transformed_cubic) taking (nums, a, b, c, d)"
                                     if followup else "function taking (nums, a, b, c)") + " found")
    return hit[1], hit[0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        if t["scope"] == "followup":
            return _pick(ns, True)[0](list(t["nums"]), t["qa"], t["qb"], t["qc"], t["qd"])
        return fn(list(t["nums"]), t["qa"], t["qb"], t["qc"])
    run.label = label
    return run


CPP = {"base": {"params": ["vec", "int", "int", "int"], "returns": "vec", "exclude": FOLLOW_KEYS, "void_param": 0,
                "names": ["sort_transformed", "sortTransformed", "sortTransformedArray", "sort_transformed_array",
                          "calculate", "solve"]},
       "followup": {"params": ["vec", "int", "int", "int", "int"], "returns": "vec", "require": FOLLOW_KEYS,
                    "void_param": 0, "names": ["sort_transformed_cubic", "sortTransformedCubic", "sort_cubic",
                                               "sortCubic", "sortTransformedArrayCubic"]}}


def cpp_args(t):
    args = [t["nums"], t["qa"], t["qb"], t["qc"]]
    return args + [t["qd"]] if t["scope"] == "followup" else args


def _ints(got, limit):
    """The result as a list of ints, or None when it is not a sequence of integers."""
    if isinstance(got, (str, bytes, dict, set, frozenset)) or not hasattr(got, "__iter__"):
        return None
    out = []
    for v in got:
        if isinstance(v, bool) or (isinstance(v, float) and not v.is_integer()):
            return None
        try:
            out.append(int(v) if isinstance(v, float) else operator.index(v))
        except TypeError:
            return None
        if len(out) > limit:
            break
    return out


def _wrap32(v):
    return (v + 2 ** 31) % 2 ** 32 - 2 ** 31


def check(got, t):
    exp = t["expected"]
    res = _ints(got, len(exp))
    if res is None:
        return False, f"returned {short(got)}; expected a list of {len(exp)} integers"
    if res == exp:
        return True, f"{len(res)} values" + (f": {short(res, 80)}" if len(res) <= 8 else "")
    if len(res) != len(exp):
        return False, f"returned {len(res)}{'+' if len(res) > len(exp) else ''} values, expected {len(exp)}: " \
                      f"{short(res, 100)}"
    if sorted(res) == exp:
        if res == exp[::-1]:
            return False, f"the right values, but in decreasing order: {short(res, 100)}"
        i = next(k for k in range(len(res)) if res[k] != exp[k])
        return False, (f"the right values in the wrong order (index {i}: {res[i]}, expected {exp[i]}): "
                       f"{short(res, 100)}")
    if sorted(res) == sorted(map(_wrap32, exp)):
        return False, f"the right values cut to 32 bits (int overflow): {short(res, 100)}"
    i = next(k for k in range(len(res)) if res[k] != exp[k])
    return False, f"wrong value at index {i}: {res[i]}, expected {exp[i]} (returned {short(res, 100)})"


def hidden_tests():
    tests = []

    # "qa" to "qd" are the curve's coefficients; "timeout" and "cpp_timeout" are the runners' time limits in seconds.
    def add(label, nums, qa, qb, qc, cpp_timeout=2):
        tests.append({"label": label, "scope": "base", "nums": nums, "qa": qa, "qb": qb, "qc": qc,
                      "expected": reference(nums, qa, qb, qc), "timeout": 10, "cpp_timeout": cpp_timeout})

    def add2(label, nums, qa, qb, qc, qd, cpp_timeout=2):
        tests.append({"label": label, "scope": "followup", "nums": nums, "qa": qa, "qb": qb, "qc": qc, "qd": qd,
                      "expected": reference_cubic(nums, qa, qb, qc, qd), "timeout": 10, "cpp_timeout": cpp_timeout})

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], [ns[k] for k in ("nums", "a", "b", "c", "d") if k in ns]

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example from the statement", *EXAMPLE)
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6", "T7"):
        label, args = case(cid)
        add(label, *args)
    add("no readings", [], 1, 2, 3)
    add("one reading, a = 0 and b = 0", [-8], 0, 0, 4)
    add("a rising line (a = 0, b > 0)", [-5, -1, 0, 3, 3], 0, 3, -2)
    add("all readings equal", [4, 4, 4, 4], -3, 5, 1)
    add("two equal readings, a < 0", [7, 7], -1, 0, 0)
    add("negative readings only, f(x) = x^2", [-9, -6, -3, -1], 1, 0, 0)
    add("a < 0, the values only fall", [1, 2, 5, 9], -1, -4, 0)
    add("a < 0, the values only rise", [-6, -3, -3, 0], -2, 4, 9)
    add("turning point exactly at a reading", [-1, 0, 1, 2, 3], 1, -2, 1)
    add("turning point at 0.75, between two readings", [-2, -1, 0, 1, 2, 3], 2, -3, 0)
    add("turning point at -0.25, between two readings", [-3, -1, 0, 2], 2, 1, 0)
    add("a < 0, turning point at 0.75", [-2, -1, 0, 1, 2, 3], -2, 3, 0)
    add("x * x overflows a 32-bit int (x = -46341 and 46341)", [-46341, 46341], 1, 0, 0)
    add("the extremes: x = -100000 and 100000, a = b = c = -10000", [-100000, 0, 100000], -10000, -10000, -10000)
    rng = random.Random(360)
    for i in range(150):
        n = rng.randint(0, 12)
        span = rng.choice((3, 6, 10))
        nums = sorted(rng.randint(-span, span) for _ in range(n))
        qa = 0 if rng.random() < 0.25 else rng.choice((-3, -2, -1, 1, 2, 3))
        qb = 0 if rng.random() < 0.2 else rng.randint(-8, 8)
        qc = rng.randint(-5, 5)
        add(f"random n={n} a={qa} b={qb} c={qc} #{i + 1}", nums, qa, qb, qc)

    add2("follow-up: example", *FOLLOWUP_EXAMPLE)
    for cid in ("F2", "F3", "F4"):
        label, args = case(cid)
        add2(label, *args)
    add2("follow-up: no readings", [], 1, 2, 3, 4)
    add2("follow-up: one reading", [3], -2, 5, 1, -7)
    add2("follow-up: a = b = 0 (a falling line)", [-2, 0, 1, 5], 0, 0, -3, 2)
    add2("follow-up: all coefficients 0", [-1, 2, 2], 0, 0, 0, 0)
    add2("follow-up: no turning point (x^3 + x)", [-3, -1, 0, 2], 1, 0, 1, 0)
    add2("follow-up: a falling cubic with no turning point", [-4, -2, 1, 3], -2, 0, -1, 5)
    add2("follow-up: a rising cubic with a bump", [-4, -2, -1, 0, 1, 3], 1, 1, -5, 0)
    add2("follow-up: repeated readings around both turning points", [-2, -2, -1, -1, 1, 1, 2, 2], 1, 0, -3, 0)
    add2("follow-up: equal values from a wiggle (x^3 - x)", [-2, -1, 0, 1, 2], 1, 0, -1, 0)
    add2("follow-up: both turning points between two readings", [-1, 0, 1, 2], 100, -150, 63, 0)
    for i in range(40):
        n = rng.randint(0, 10)
        nums = sorted(rng.randint(-5, 5) for _ in range(n))
        if i % 2:  # a(x - p)(x - q)(x - r) + d: both turning points among the readings
            qa = rng.choice((-2, -1, 1, 2))
            p, q, r = (rng.randint(-4, 4) for _ in range(3))
            qb, qc, qd = -qa * (p + q + r), qa * (p * q + q * r + r * p), -qa * p * q * r + rng.randint(-3, 3)
        else:
            qa = 0 if rng.random() < 0.2 else rng.randint(-2, 2)
            qb, qc, qd = rng.randint(-4, 4), rng.randint(-8, 8), rng.randint(-5, 5)
        add2(f"follow-up: random n={n} a={qa} b={qb} c={qc} d={qd} #{i + 1}", nums, qa, qb, qc, qd)

    # The two falling tests come first: an O(n^2) insertion makes about n^2 / 2 = 2 x 10^10 moves on them (over 3 s in
    # C++ element by element); V-shaped values need half that, and memmove-based insertion (bisect.insort,
    # vector::insert) takes 1 to 5 s, so those can pass: SPEC says to judge the complexity from the code.
    n = 100000
    full = list(range(-n, n))
    spread = sorted(rng.choices(range(-n, n + 1), k=2 * n))
    left = sorted(rng.choices(range(-n, 1), k=2 * n))
    dense = sorted(rng.choices(range(-1000, 1001), k=2 * n))
    add("large: 200,000 random readings, a = 0 and b = -10,000 (a falling line)", spread, 0, -10000, 10000,
        cpp_timeout=3)
    add("large: 200,000 readings left of the turning point, a = 1 (the values only fall)", left, 1, -2, 3,
        cpp_timeout=3)
    add("large: 200,000 readings -100,000..99,999, a = 10,000 (values near 10^14)", full, 10000, -9999, 10000,
        cpp_timeout=3)
    add("large: 200,000 random readings, a = -10,000 (values near -10^14)", spread, -10000, 7777, -10000,
        cpp_timeout=3)
    add("large: 200,000 random readings from -1,000 to 1,000 (many repeats), a = 7", dense, 7, 3, -11, cpp_timeout=3)

    add2("follow-up large: 200,000 random readings, a = -1,000 (values near -10^18)", spread, -1000, 999, 1000, -999,
         cpp_timeout=3)
    add2("follow-up large: 200,000 random readings, a = 0 (a parabola, b = 1,000)", spread, 0, 1000, -999, 7,
         cpp_timeout=3)
    add2("follow-up large: 200,000 readings -100,000..99,999, a = 1,000 (values near 10^18)", full, 1000, -1000,
         -1000, 1000, cpp_timeout=3)
    return tests

"""Campus split. Day 6 of the 30-day plan (Binary Search, Linked List): a Google L4 onsite question from June 2025
(leetcode.com/discuss/post/6826135, round 2): "Gven set of points in cartesian plane representing rectangles, find a
vertical line defined by it's x co-oardinate which divides the plane into two halfs of equal total areas. NOTE: Given
rectangles cannot overlap with each other. The veritical line should pass through the rectangles. It was an open ended
question and things were expected to get clarified by asking questions. Interviewer didn't give any example and I was
the one supposed to come up with example." The candidate explained a brute force and "binary search with sorting with
O(NlogN) time complexity", found the code "very implementation heavy", "missed few edge cases" and expected H/LH.
Other Google loops asked the same question (dates are the posts'): an L4 onsite (post 5167015, May 2024: "find the line
x=? which divides the area equally. There were a few follow ups after I coded the original question"; 2 SH and 2 LH
overall), an L4 screen with overlapping rectangles (posts 5584385 and 5587195, Aug 2024: solved with a binary search
over integer x, cleared), an L4 onsite (post 6526906, Mar 2025; follow-ups: "What if rectangles can overlap? Can this be
solved efficiently?") and an L4 pre-screen with a horizontal line through rectangular cakes (post 6567819, Mar 2025:
N = 10^5, huge coordinates; its examples give y = 4 for [(1,1), (5,4)], [(2,5), (6,8)], the lowest of the lines that
work, and y = 4.33 for a fractional split). The closest LeetCode problem is 3453 "Separate Squares I" (3454 "Separate
Squares II" is the overlapping version). The campus story, the smallest-line rule, the limits, the traps and the rest
are this room's version; the follow-up is the overlap one from post 6526906.

C++ hidden tests: the answer is a double, but cpp_runner's driver prints floating-point results rounded to integers
(and parses "int" results with int()). So both CPP scopes say they return "svec" (a list of words), and CPP_PRELUDE
adds non-template overloads of the driver's __psvec for every arithmetic type: they print a number as the one-word list
"1 <value>" with max_digits10 digits, and check() reads the word back exactly. Each scope also has a "chooser" (see
cpp_runner._choose): it accepts one vector<vector<int>> (or long long, or double) parameter and skips helpers such as
a totalArea(rects)."""
import itertools
import math
import numbers
import random
import re
from decimal import Decimal
from fractions import Fraction

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "dsa06"
TITLE = "Campus split"
LEVELS = ["L4"]
TOPIC = "Geometry"
SOURCE = ("30-day plan, Day 6: Google L4 onsite, June 2025 (leetcode.com/discuss/post/6826135); the same question in "
          "Google loops in 2024 and 2025 (leetcode.com/discuss/post/5167015, May 2024; posts 5584385 and 5587195, Aug "
          "2024, overlapping rectangles; post 6526906, Mar 2025, follow-ups: overlapping rectangles, more efficient; "
          "post 6567819, Mar 2025, a horizontal line through cakes); practice: LeetCode 3453 (3454 for the follow-up)")

STATEMENT = """Problem: Campus split

A campus map shows every building as an axis-aligned rectangle [x1, y1, x2, y2]:
(x1, y1) is its bottom-left corner and (x2, y2) its top-right corner. Buildings
never overlap (they may touch). Two maintenance teams will split the campus along
a north-south line x = c: everything left of the line goes to one team and
everything right of it to the other; a building the line crosses is split between
them. Return c such that both teams get the same total building area. If several
values of c work, return the smallest one. Answers within 10^-5 of the exact value
are accepted.

Example 1: rects = [[0, 0, 4, 1], [1, 1, 3, 4], [5, -2, 6, 0]]
Output: 2.25   (the total area is 12; left of x = 2.25: 2.25 * 1 + 1.25 * 3 = 6)

Example 2: rects = [[0, 0, 1, 2], [4, 0, 6, 1]]
Output: 1      (every c from 1 to 4 leaves area 2 on each side; 1 is the smallest)

Constraints: 1 <= n <= 2 * 10^5 buildings; all coordinates are integers with
-10^9 <= x1 < x2 <= 10^9 and -10^9 <= y1 < y2 <= 10^9; the total area of all
buildings is at most 10^10.

Implement: double split_line(vector<vector<int>>& rects)
  (Python: split_line(rects) -> float)"""

EXAMPLES = [[[0, 0, 4, 1], [1, 1, 3, 4], [5, -2, 6, 0]], [[0, 0, 1, 2], [4, 0, 6, 1]]]

FOLLOWUP_DOC = """FOLLOW-UP: the map now merges several surveys, so rectangles may overlap (an annex
drawn over its main building, or the same building listed twice). Ground covered by
several rectangles counts once. Return the smallest c such that the covered area
left of the line x = c equals the covered area right of it. Same limits as before
(the sum of the n rectangles' areas is still at most 10^10).

Example: rects = [[0, 0, 4, 2], [0, 0, 1, 2], [3, 1, 6, 4]]
Output: 3.5    (the covered area is 16: 8 on each side; counting the overlaps
                twice would give 3.3)

Write it as a new function: double split_line_overlap(vector<vector<int>>& rects)
  (Python: split_line_overlap(rects) -> float)"""

FOLLOWUP_EXAMPLE = [[0, 0, 4, 2], [0, 0, 1, 2], [3, 1, 6, 4]]
TOL = 1e-5
SPAN = 10 ** 9
AREA_LIMIT = 10 ** 10


# ------------------------------------------------------------------------------------------------ references
def strips(rects):
    """Sorted distinct x-edges xs, and for each strip [xs[k], xs[k + 1]] the total height of the rectangles spanning it:
    the rate at which the area left of the line grows there."""
    delta = {}
    for x1, y1, x2, y2 in rects:
        h = y2 - y1
        delta[x1] = delta.get(x1, 0) + h
        delta[x2] = delta.get(x2, 0) - h
    xs = sorted(delta)
    hs, cur = [], 0
    for x in xs[:-1]:
        cur += delta[x]
        hs.append(cur)
    return xs, hs


def union_strips(rects):
    """Like strips, but a strip's height is the length of the union of the y-intervals of the rectangles spanning it
    (the follow-up: covered ground counts once). Sort and merge per strip, O(n^2 log n): for small inputs."""
    xs = sorted({x for r in rects for x in (r[0], r[2])})
    hs = []
    for a, b in itertools.pairwise(xs):
        covered, reach = 0, None
        for s, e in sorted((r[1], r[3]) for r in rects if r[0] <= a and b <= r[2]):
            if reach is None or e > reach:
                covered += e - (s if reach is None else max(s, reach))
                reach = e
        hs.append(covered)
    return xs, hs


def split_bounds(xs, hs):
    """(lo, hi) as Fractions: the smallest and the largest c whose left area is exactly half of the total. The area is
    continuous and never decreases, so the lines that work form [lo, hi]; lo < hi when the half falls in a gap."""
    areas = [h * (b - a) for a, b, h in zip(xs, xs[1:], hs)]
    total = sum(areas)
    lo = hi = None
    acc = 0
    for k, s in enumerate(areas):
        if s and 2 * (acc + s) >= total:
            lo = xs[k] + Fraction(total - 2 * acc, 2 * hs[k])
            break
        acc += s
    acc = 0
    for k in range(len(areas) - 1, -1, -1):
        s = areas[k]
        if s and 2 * (acc + s) >= total:
            hi = xs[k + 1] - Fraction(total - 2 * acc, 2 * hs[k])
            break
        acc += s
    return lo, hi


def split_exact(rects, overlap=False):
    return split_bounds(*(union_strips(rects) if overlap else strips(rects)))


def reference(rects):
    """One sorted sweep over the x-edges; the answer is solved exactly inside the first strip that reaches half."""
    return float(split_exact(rects)[0])


def reference_overlap(rects):
    return float(split_exact(rects, overlap=True)[0])


def _left_areas(rects, xs, overlap):
    """Exact covered area left of each x in xs, computed from scratch for every x (no sweep, no slopes)."""
    if not overlap:
        return [sum((y2 - y1) * min(max(x - x1, 0), x2 - x1) for x1, y1, x2, y2 in rects) for x in xs]
    ys = sorted({y for r in rects for y in (r[1], r[3])})
    col = []  # covered height of each column of the compressed grid, cell by cell
    for a, b in itertools.pairwise(xs):
        col.append(sum(d - c for c, d in itertools.pairwise(ys)
                       if any(r[0] <= a and b <= r[2] and r[1] <= c and d <= r[3] for r in rects)))
    out, acc = [0], 0
    for (a, b), h in zip(itertools.pairwise(xs), col):
        acc += h * (b - a)
        out.append(acc)
    return out


def brute_exact(rects, overlap=False):
    """Independent check for small inputs: the left area is linear between consecutive edges, so evaluate it at every
    edge from scratch (O(n^2); the overlap version marks covered cells of the compressed grid) and solve the linear
    equation in the first stretch that reaches half (and, for the largest c, the last one that leaves half)."""
    xs = sorted({x for r in rects for x in (r[0], r[2])})
    f = _left_areas(rects, xs, overlap)
    total = f[-1]
    lo = hi = None
    for k in range(len(xs) - 1):
        if 2 * f[k + 1] >= total:
            lo = xs[k] + Fraction(total - 2 * f[k], 2) * (xs[k + 1] - xs[k]) / (f[k + 1] - f[k])
            break
    for k in range(len(xs) - 2, -1, -1):
        if 2 * f[k] <= total:
            hi = xs[k] + Fraction(total - 2 * f[k], 2) * (xs[k + 1] - xs[k]) / (f[k + 1] - f[k])
            break
    return lo, hi


def brute(rects):
    return float(brute_exact(rects)[0])


def brute_overlap(rects):
    return float(brute_exact(rects, overlap=True)[0])


# ------------------------------------------------------------------------------------------------ C++ references
CPP_BINARY = r"""double split_line(vector<vector<int>>& rects) {
    double total = 0, lo = 2e9, hi = -2e9;          // total <= 10^10: exact in a double
    for (auto& r : rects) {
        total += 1.0 * (r[2] - r[0]) * (r[3] - r[1]);
        lo = min(lo, (double)r[0]);
        hi = max(hi, (double)r[2]);
    }
    for (int it = 0; it < 100; it++) {               // 2 x 10^9 / 2^100: down to neighbouring doubles
        double mid = (lo + hi) / 2, left = 0;
        for (auto& r : rects)                        // the area left of x = mid
            left += (r[3] - r[1]) * max(0.0, min(mid, (double)r[2]) - r[0]);
        if (2 * left < total) lo = mid;              // less than half: the answer is to the right
        else hi = mid;                               // half or more: mid works or is too far right
    }
    return hi;
}
"""

CPP_SWEEP = r"""double split_line(vector<vector<int>>& rects) {
    vector<pair<int, long long>> edges;              // (x, change of the total height at x)
    long long total = 0;
    for (auto& r : rects) {
        long long h = r[3] - r[1];
        total += h * (r[2] - r[0]);
        edges.push_back({r[0], h});
        edges.push_back({r[2], -h});
    }
    sort(edges.begin(), edges.end());
    long long area = 0, height = 0;                  // area left of edges[i].first; height of the strip after it
    for (size_t i = 0; i + 1 < edges.size(); i++) {
        height += edges[i].second;
        long long strip = height * (edges[i + 1].first - edges[i].first);
        if (strip > 0 && 2 * (area + strip) >= total)   // >=: the smallest c when the half ends a strip
            return edges[i].first + (total - 2.0 * area) / (2.0 * height);
        area += strip;
    }
    return edges.back().first;                       // not reached: some strip always reaches half
}
"""

CPP_OVERLAP = r"""struct Cover {                                     // segment tree over the sorted distinct y's
    vector<long long> ys;                            // leaf j is the stretch [ys[j], ys[j + 1]]
    vector<int> cnt;                                 // rectangles covering the whole node
    vector<long long> len;                           // covered length inside the node
    Cover(const vector<long long>& y) : ys(y), cnt(4 * y.size()), len(4 * y.size()) {}
    void add(int node, int l, int r, int ql, int qr, int v) {   // the node holds leaves [l, r)
        if (qr <= l || r <= ql) return;
        if (ql <= l && r <= qr) cnt[node] += v;
        else {
            int m = (l + r) / 2;
            add(2 * node, l, m, ql, qr, v);
            add(2 * node + 1, m, r, ql, qr, v);
        }
        len[node] = cnt[node] ? ys[r] - ys[l] : (r - l == 1 ? 0 : len[2 * node] + len[2 * node + 1]);
    }
};

double split_line_overlap(vector<vector<int>>& rects) {
    vector<long long> ys;
    for (auto& r : rects) { ys.push_back(r[1]); ys.push_back(r[3]); }
    sort(ys.begin(), ys.end());
    ys.erase(unique(ys.begin(), ys.end()), ys.end());
    auto at = [&](long long y) { return int(lower_bound(ys.begin(), ys.end(), y) - ys.begin()); };
    vector<array<long long, 4>> ev;                  // (x, +1 at x1 or -1 at x2, y1, y2)
    for (auto& r : rects) {
        ev.push_back({r[0], 1, r[1], r[3]});
        ev.push_back({r[2], -1, r[1], r[3]});
    }
    sort(ev.begin(), ev.end());
    Cover cover(ys);
    int m = ys.size() - 1;
    vector<long long> x0, width, height;             // the strips with something covered
    long long total = 0;
    for (size_t i = 0; i + 1 < ev.size(); i++) {
        cover.add(1, 0, m, at(ev[i][2]), at(ev[i][3]), ev[i][1]);
        long long w = ev[i + 1][0] - ev[i][0], h = cover.len[1];   // after every event at this x
        if (w > 0 && h > 0) {
            x0.push_back(ev[i][0]); width.push_back(w); height.push_back(h);
            total += w * h;
        }
    }
    long long area = 0;
    for (size_t k = 0; k < x0.size(); k++) {
        long long strip = width[k] * height[k];
        if (2 * (area + strip) >= total) return x0[k] + (total - 2.0 * area) / (2.0 * height[k]);
        area += strip;
    }
    return 0;                                        // not reached
}
"""
CPP_REFERENCE = CPP_SWEEP + "\n" + CPP_OVERLAP


# ------------------------------------------------------------------------------------------------ cases
def _fmt(rects):
    return "[" + ", ".join("[" + ", ".join(map(str, r)) + "]" for r in rects) + "]"


def _show(v):
    """An exact answer for people: 2.25, -7.25 or 1 when the decimal ends within 7 places, else 4.555556 (= 41/9)."""
    v = Fraction(v)
    d = v.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d == 1:
        text = f"{float(v):.7f}".rstrip("0").rstrip(".")
        if Fraction(text) == v:
            return text
    return f"{float(v):.6f} (= {v.numerator}/{v.denominator})"


def _case(cid, label, rects, catches, overlap=False):
    return {"id": cid, "label": label, "expected": _show(split_exact(rects, overlap)[0]), "catches": catches,
            "doc": f"rects = {_fmt(rects)}"}


CASES = [
    _case("T1", "the line crosses stacked buildings", [[0, 0, 6, 1], [2, 1, 4, 5], [7, 0, 9, 3]],
          "handling one building at a time: sorting by x1, adding whole areas until half is passed and then cutting "
          "only that building ([2, 1, 4, 5]) ignores [0, 0, 6, 1], which the line crosses too (gives 3). Between "
          "x = 2 and x = 4 the area grows by 1 + 4 = 5 per unit. Correct: 3.6"),
    _case("T2", "the half falls in a gap", [[0, 0, 2, 3], [5, 1, 6, 7]],
          "several lines work: every c from 2 to 5 leaves 6 on each side, and the statement asks for the smallest. "
          "Comparing with > instead of >= in a sweep, or a binary search that moves lo when both sides are equal, "
          "gives 5; stopping as soon as both sides are equal (as the 2024 write-up's binary search does) stops at "
          "the first mid inside the gap (3 for the range [0, 6]). Correct: 2"),
    _case("T3", "negative coordinates", [[-9, -5, -6, -1], [-4, -3, -2, -2]],
          "a search range that starts at 0 (lo = 0, or a minimum initialised to 0): every building is left of x = 0, "
          "so a binary search on [0, max x2] ends at 0 (gives 0). Correct: -7.25"),
    _case("T4", "a fractional answer", [[1, 1, 4, 2], [2, 2, 3, 6]],
          "an integer-only search (binary search over integer x, as in the 2024 write-up of this question, post "
          "5587195): the left area is 1 at x = 2 and 6 at x = 3, so no integer splits the total of 7 (gives 3); "
          "halving the total with integer division (7 / 2 = 3) gives 2.4. Correct: 2.5"),
    _case("T5", "areas beyond 32 bits", [[0, 0, 60000, 60000], [70000, 0, 130000, 30000]],
          "C++ overflow: 60000 * 60000 = 3.6 x 10^9 does not fit in an int (2^31 - 1 is about 2.1 x 10^9), so int "
          "areas or an int total wrap around; long long area = (x2 - x1) * (y2 - y1) still multiplies in int. Use "
          "1LL * (x2 - x1) * (y2 - y1), or doubles. Correct: 45000"),
    _case("T6", "two buildings 2 x 10^9 apart", [[-1000000000, 0, -999999999, 1], [999999998, 0, 1000000000, 1]],
          "precision: a float keeps 24 bits, so near 10^9 it holds only multiples of 64; 40 halvings of the range "
          "[-10^9, 10^9] leave an error of about 0.002 (it takes about 48 to get within 10^-5, so use 100); and a loop "
          "while (hi - lo > 1e-7) never ends, because neighbouring doubles near 10^9 are 1.2 x 10^-7 apart. "
          "Correct: 999999998.5"),
    {"id": "T7", "label": "200,000 columns", "expected": "100000",
     "catches": "complexity: computing the area left of every edge from scratch is O(n^2), about 2 x 10^10 steps "
                "here even when it stops at the answer; a binary search on c (O(n) per step, 100 steps) or one "
                "sorted sweep (O(n log n)) takes well under a second. The left area reaches half exactly at the "
                "edge x = 100000. Correct: 100000",
     "doc": "rects = [[i, 0, i + 1, i % 1000 + 1] for i in range(200000)]"},
    {"id": "F1", "label": "the follow-up statement", "expected": "3.5 for the example",
     "catches": "use this to give the follow-up: it pastes the overlapping version into the doc",
     "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: the same building listed twice", [[2, 0, 5, 4], [2, 0, 5, 4], [6, 0, 7, 1]],
          "counting overlaps twice (the base solution, or adding up the heights of the rectangles over a strip) "
          "gives 3.5625: the copy must count once. Removing exact duplicates fixes only this case, not F3 or F4. "
          "Correct: 3.625", overlap=True),
    _case("F3", "follow-up: overlapping walls in one strip", [[0, 0, 2, 3], [1, 2, 4, 5], [1, 4, 2, 8]],
          "between x = 1 and x = 2 the three rectangles cover y from 0 to 3, 2 to 5 and 4 to 8: the covered height "
          "is 8 (sort the intervals by start and merge them), not 3 + 3 + 4 = 10 (gives 1.65). Correct: 1.6875",
          overlap=True),
    _case("F4", "follow-up: a building inside another", [[0, 0, 4, 6], [1, 2, 3, 3], [5, 0, 6, 1]],
          "merging that sets the end of the merged interval to the next interval's end instead of the larger of the "
          "two: (0, 6) then (2, 3) leaves a covered height of 3 between x = 1 and x = 3 (gives 2.166667); counting "
          "the inner building again gives 2.071429. Correct: 2.083333 (= 25/12)", overlap=True),
]

SPEC = """Clarifications (reveal only when asked):
- n is from 1 to 2 x 10^5. Every rectangle has a positive width and height (x1 < x2, y1 < y2). The order of rects is
  arbitrary (not sorted).
- Coordinates are integers from -10^9 to 10^9: negatives are allowed. Widths and heights fit in an int (at most
  2 x 10^9), but areas do not: one building can have area 10^10 > 2^31 - 1. The total area is at most 10^10, so it
  fits in a long long, and a double holds every integer area exactly (below 2^53).
- Buildings never overlap with positive area; they may share edges or corners. Overlaps are the follow-up.
- The line may cross buildings (the real round: "the vertical line should pass through the rectangles"); a crossed
  building's area is split in proportion to the widths on each side. The y-coordinates matter only through heights.
- If the half falls where no building is (a gap in x), every c in the gap works: return the smallest, which is the
  edge where the left area first reaches half (example 2). The 2025 cake version of this question (post 6567819) also
  gave the lowest line in its example.
- Return a double; within 10^-5 of the exact value is accepted. The exact answer is a fraction:
  c = x_k + (T / 2 - A(x_k)) / H, so floating point is fine but integers are not.
- The real round started vague ("open ended ... things were expected to get clarified by asking questions"); reward
  him for asking about overlaps, cutting buildings, gaps, negative coordinates, sizes and precision.
Key insight: let A(c) be the building area left of the line x = c. As c moves right, A grows at a rate equal to the
total height H(c) of the buildings the line crosses, and H changes only at building edges (+h at x1, -h at x2). So A is
continuous, never decreasing, and linear between consecutive edges. Two consequences: (1) "A(c) >= T / 2" is monotone
in c, so binary search on c works (today's pattern); (2) one sorted sweep over the 2n edges finds the strip where A
passes T / 2, and the linear equation inside that strip gives c exactly.
Reference approaches (T = total area, R = 2 x 10^9 the coordinate range):
- Binary search on the answer (the validated C++ below): lo = min x1, hi = max x2; each step computes A(mid) in O(n)
  (sum of h * clamp(mid - x1, 0, w)); if 2 * A(mid) < T then lo = mid, else hi = mid; return hi. A fixed 100 steps
  (R / 2^100 is below double precision) is safer than an epsilon loop. O(n log(R / eps)), about 100n: 2 x 10^7 steps.
  Using "<" (not "<=") makes it converge to the SMALLEST c when the half falls in a gap. Rounding: with T <= 10^10,
  the error of a double sum is far below 10^-5.
- Sort + sweep (exact up to one division): edges (x1, +h) and (x2, -h) sorted by x; walk them keeping the height of
  the current strip and the area so far (long long); in the first strip whose area brings the total to >= T / 2,
  return x_k + (T - 2 * area) / (2 * height). Skip empty strips (height 0) so nothing divides by 0. O(n log n) time,
  O(n) space. Equal x's need no special order: a strip of width 0 has no area.
- Binary search over the sorted distinct edges with an O(n) area check, then the same interpolation: O(n log n).
  This is what the June 2025 candidate meant by "binary search with sorting".
- Brute force: evaluate A at every distinct edge from scratch (O(n) each) and solve inside the first strip that
  reaches half: O(n^2), up to 8 x 10^10 steps for n = 2 x 10^5. Fine as a first idea, then push.
C++ reference (binary search):
""" + CPP_BINARY + """C++ reference (sort + sweep, exact):
""" + CPP_SWEEP + """Common bugs and wrong approaches:
- One building at a time (T1): sort by x1, add whole areas until half is passed, then cut only the current building.
  Wrong because buildings stacked above each other share x-ranges: every building the line crosses contributes.
- The gap rule (T2): ">" instead of ">=", a binary search that moves lo when 2 * A(mid) == T, the middle of the gap,
  or returning as soon as both sides are equal: all can return a c that works but is not the smallest.
- A search range from 0 or a max initialised to 0 (T3: all coordinates negative).
- Integer-only search (T4), as in the August 2024 write-up (post 5587195: integer mid, l = mid + 1, r = mid - 1): the
  answer is rarely an integer. Also T / 2 in integer division, an int return type, or (lo + hi) / 2 on ints.
- int overflow (T5): (x2 - x1) * (y2 - y1) and the total need 64 bits; long long a = w * h with int w, h still
  overflows. Doubles are fine (exact below 2^53).
- Precision and termination (T6): float; too few iterations; while (hi - lo > 1e-7) never ends near 10^9 (doubles
  there are 1.2 x 10^-7 apart: use a fixed number of iterations); comparing doubles with == to stop early.
- Interpolation slips in the sweep: returning an edge of the strip instead of solving inside it, applying the height
  change at x after computing the strip that starts at x, or dividing by the height of an empty strip.
- O(n^2) (T7), and sorting inside the binary search loop (O(n log n) per step, still fine but wasteful).
Traps to grill (paste the cases with --case):
- T1 stacked buildings (the line crosses two at once). T2 a gap: which c and why the smallest. T3 negative
  coordinates. T4 a fractional answer (integer search, integer halving). T5 (C++) areas past 32 bits. T6 range and
  precision near 10^9. T7 complexity on 200,000 buildings.
- Ask for the time and space of his approach and why the binary search predicate is monotone (A never decreases).
- The hidden tests also cover: one building, touching buildings, a building 2 x 10^9 wide or tall, the area limit
  10^10, a gap after several buildings, and five tests with 200,000 buildings (scattered over the whole map, stacked
  bands with about 2,000 crossing any line near the middle, two mirrored halves with a gap, one building of area
  5 x 10^9 among small ones, and T7). An O(n^2) solution needs 11 to 25 s on each of them against a 3 s limit;
  100-step binary search and the sweep take about 0.8 s, mostly reading the input.
Hint ladder: 1. "Move the line from far left to far right. How does the area on its left change?" 2. "It only grows.
What can you do with a quantity that only grows, if you can compute it for any c?" (binary search, O(n) per check).
3. "Between two neighbouring edges, how fast does the left area grow?" 4. "Sort the edges, keep the total height of
the buildings the line crosses (+h at x1, -h at x2) and the area so far; stop in the strip where the area passes half
and solve for c." For the gap: "Your answer for example 2 is 4; the statement asks for the smallest c. Which one is
it, and where in your loop does that come from?"
Plan: base clarified, explained, coded and dry-run by about minute 20 (a binary search with an O(n) check is a fine
answer; ask what its precision and iteration count are). Ask him to keep the statement's signature (double
split_line(vector<vector<int>>& rects)). Grill it (T2 on the smallest c, T1 if he cuts one building, T3 or T4 on his
range and types, T5 if C++, T6 on iterations and precision, T7 on complexity). Then give the follow-up with --case F1,
let him code at least the per-strip version, and grill it with F2 to F4. Use the remaining time for the discussion
follow-ups.
Follow-up F1 (coded; the real follow-up of post 6526906: "What if rectangles can overlap? Can this be solved
efficiently?"): ground covered by several rectangles counts once. First ask him what "overlap" should mean: if
overlapping area counted twice, nothing changes (the base solution never uses the no-overlap rule); counted once is
the follow-up. Solution: the same sweep over x, but a strip's height is now the length of the UNION of the y-intervals
of the rectangles spanning it. Per strip, sort the active intervals and merge them (keep the furthest end): O(n^2 log
n), fine for a few thousand rectangles and a good first answer. Efficient: a segment tree over the sorted distinct
y's storing, per node, how many rectangles cover the whole node and the covered length inside it (covered length =
the node's full length if its count > 0, else the sum of its children); +1 over [y1, y2) at x1, -1 at x2, and the
root holds the strip's covered height: O(n log n). Then the same scan as the base: total, then the first strip that
reaches half. Binary search on c also works but needs a union sweep per step: O(100 n log n).
C++ reference (follow-up, segment tree):
""" + CPP_OVERLAP + """Traps: F2 the same building twice (the base solution gives 3.5625; only removing exact duplicates
does not fix F3 and F4), F3 partial overlaps in one strip (adding the heights gives 1.65; merge the intervals), F4 a
building inside another (a merge that takes the next interval's end gives 2.166667: the end must be the max). Also a
gap with overlaps on one side, and in the hidden tests three cases with 80,000 to 200,000 rectangles where the
per-strip merge times out (100,000 bands drawn as 2 overlapping pieces, 80,000 nested strips, a map with 60,000
buildings listed twice); the segment tree passes them. Hints: 1. "In one strip between two edges, what is the covered
height now?" 2. "You have the y-intervals of the rectangles over this strip. How do you get the length of their
union?" 3. "Can you keep that union length up to date as rectangles start and end, instead of rebuilding it?"
Discussion follow-ups:
(a) A horizontal line instead (the 2025 cake pre-screen, LeetCode 3453): swap the roles of x and y.
(b) Split the campus among k teams (k - 1 lines): the same sweep, recording where A passes T / k, 2T / k, ...:
    O(n log n + k). A binary search per line costs O(k n log R).
(c) Many queries "split p : 1 - p": precompute A at every sorted edge (prefix sums), then binary search the strip and
    interpolate: O(log n) per query after O(n log n).
(d) Buildings added and removed between queries: keep the height changes in a Fenwick tree (or segment tree) over the
    compressed x's with two sums (slope and offset) so A(c) costs O(log n); find c by walking down the tree: O(log n)
    per update and per query (coordinates known in advance, or a balanced tree otherwise).
(e) Huge coordinates (the cake post had numbers up to 10^100): the sweep needs only additions, multiplications and one
    division, so big integers or exact fractions give the exact answer; a binary search on doubles cannot.
(f) Return the exact answer: c = x_k + (T - 2A) / (2H) as a numerator and denominator (reduce by the gcd).
(g) Billions of buildings: map-reduce a histogram of height changes per x-bucket, find the bucket where the area
    passes half, then refine inside that bucket with only the buildings that touch it.
(h) The line may not cut any building: only the gaps and the edges where no building is crossed can work; scan the
    sweep for such a place with A = T / 2, or report that none exists.
Calibration (L4): Strong Hire = clarifies overlaps, cutting, the gap rule, negative coordinates and the area range
without prompting; explains why A is monotone and piecewise linear; codes a binary search (fixed iterations, long
long or double areas) or the exact sweep cleanly and gets the smallest c right; tests a gap and stacked buildings
himself; in F1 says what changes (the union of y-intervals), codes the per-strip merge correctly and explains the
segment tree for O(n log n). Hire = reaches the binary search or the sweep after at most one nudge; minor bugs (the
gap rule, overflow, the search range) fixed when shown; correct complexity; F1 per-strip merge working with a hint
or two. Leaning Hire = only after several hints, or an integer-only search fixed late; F1 discussed but not coded.
Leaning No Hire = only the O(n^2) brute force, or cuts one building at a time (T1) and cannot fix it; unclear
complexity; no F1. No Hire or below = no working solution, or splits the number of buildings rather than the area.
Worked dry run (sweep) on example 1, rects = [[0, 0, 4, 1], [1, 1, 3, 4], [5, -2, 6, 0]], T = 4 + 6 + 2 = 12, so the
left area must reach 6. Edges sorted: (0, +1), (1, +3), (3, -3), (4, -1), (5, +2), (6, -2). At x = 0 the height
becomes 1: strip [0, 1] has area 1 (area = 1 < 6). At x = 1 the height becomes 4: strip [1, 3] has area 8, and
1 + 8 = 9 >= 6, so c = 1 + (12 - 2 * 1) / (2 * 4) = 2.25. The binary search on the same input: lo = 0, hi = 6;
mid = 3: A = 3 + 6 = 9 >= 6, hi = 3; mid = 1.5: A = 1.5 + 1.5 = 3 < 6, lo = 1.5; mid = 2.25: A = 2.25 + 3.75 = 6,
not less than half, so hi = 2.25; every later mid is below 2.25 with A < 6, so lo climbs to 2.25. Example 2: T = 4;
the strip [0, 1] brings the area to exactly 2 = T / 2, so the sweep returns 0 + (4 - 0) / (2 * 2) = 1 right away (a
">" there would skip to the strip [4, 6] and return 4)."""


# ------------------------------------------------------------------------------------------------ entry points
# Names are compared lowercased and without underscores.
BASE_ORDER = ["splitline", "findsplitline", "findsplit", "splitcampus", "campussplit", "findline", "findverticalline",
              "verticalline", "verticalsplit", "findx", "splitx", "findc", "equalarealine", "equalareasplit",
              "findequalsplit", "splitarea", "splitareas", "dividearea", "divideline", "halfarea", "bisectarea",
              "separatesquares", "separaterectangles", "separate", "split", "solve", "answer"]
FOLLOWUP_ORDER = ["splitlineoverlap", "splitlineoverlapping", "splitlineoverlaps", "splitlineunion",
                  "splitlinewithoverlap", "splitlinewithoverlaps", "findsplitoverlap", "findsplitlineoverlap",
                  "splitcampusoverlap", "splitoverlap", "splitoverlapping", "splitunion", "unionsplit", "overlapsplit",
                  "separatesquaresii", "splitlineii", "splitline2", "splitlinefollowup", "followup", "solveoverlap",
                  "solve2"]
BASE_NAMES, FOLLOWUP_NAMES = set(BASE_ORDER), set(FOLLOWUP_ORDER)
FOLLOW_KEYS = ("overlap", "union", "follow", "dedup", "ii")
MAIN_KEYS = ("split", "line", "divid", "half", "equal", "separat", "cut", "fence", "campus", "partition", "bisect",
             "solve", "find", "answer", "vertical")
STRONG_KEYS = ("split", "line", "divid", "separat", "campus", "fence", "partition", "bisect")
HARD_HELPER = ("helper", "debug", "print", "brute", "naive", "slow", "test", "check", "dump", "show")
SOFT_HELPER = ("area", "total", "sum", "length", "len", "interval", "merge", "cover", "height", "width", "event", "edge",
               "sort", "build", "update", "query", "read", "parse", "count", "compress", "tree", "seg", "valid")
NUMBERED = re.compile(r"\w*?(?:split|line|divid|half|equal|separat|cut|fence|campus|partition|bisect|solve|find)\w*?"
                      r"(?:2|v2|new)")


def _key(label):
    return _norm(label)


def _choice(labels, followup):
    """Index of the entry point among the labels of the candidate's one-argument functions, or None. Base: a name from
    the statement, then names that look like the answer, then any non-helper; a lone follow-up function serves the
    base too (with no overlaps the covered area is the total area). Follow-up: a follow-up name or keyword, or a main
    name with a 2 / v2 / new suffix that the base did not take; never a helper. A helper is a name with a helper word
    (helper, debug, brute, ...), or with a word like area, total or merge and none like split or line."""
    keys = [_key(x) for x in labels]
    named = BASE_NAMES | FOLLOWUP_NAMES
    follow = [any(k in key for k in FOLLOW_KEYS) for key in keys]
    helper = [key not in named and (any(k in key for k in HARD_HELPER) or (
        any(k in key for k in SOFT_HELPER) and not any(k in key for k in STRONG_KEYS))) for key in keys]
    numbered = [bool(NUMBERED.fullmatch(key)) for key in keys]
    idx = range(len(keys))
    main = [i for i in idx if not follow[i]]
    base_groups = (sorted((i for i in main if keys[i] in BASE_ORDER), key=lambda i: BASE_ORDER.index(keys[i])),
                   [i for i in main if not helper[i] and not numbered[i] and any(k in keys[i] for k in MAIN_KEYS)][::-1],
                   [i for i in main if not helper[i] and not numbered[i]][::-1],
                   sorted((i for i in idx if follow[i] and not helper[i]), key=lambda i: keys[i] not in FOLLOWUP_ORDER),
                   [i for i in main if not helper[i]][::-1],
                   main[::-1])
    base = next((g[0] for g in base_groups if g), None)
    if not followup:
        return base
    free = [i for i in idx if i != base or follow[i]]  # the base's function answers the follow-up only if named so
    groups = (sorted((i for i in free if keys[i] in FOLLOWUP_ORDER), key=lambda i: FOLLOWUP_ORDER.index(keys[i])),
              [i for i in free if follow[i] and not helper[i]][::-1],
              [i for i in free if numbered[i] and not helper[i]][::-1])
    return next((g[0] for g in groups if g), None)


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 1)]
    i = _choice([label for label, _ in cands], followup)
    if i is None:
        raise EntryNotFound("no " + ("follow-up function (split_line_overlap) taking (rects)" if followup
                                     else "function taking (rects)") + " found")
    return cands[i][1], cands[i][0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        rects = [list(r) for r in t["rects"]]
        if t["scope"] == "followup":
            return _pick(ns, True)[0](rects)
        return fn(rects)
    run.label = label
    return run


# ------------------------------------------------------------------------------------------------ C++
# The driver prints an "svec" result with __psvec. The overloads below are not templates, so for a number they beat the
# driver's template __psvec (which would call .size() on it): a double comes out as "1 2.25", one word with every
# digit, and check() reads it back. Integer results print as integers. Nothing else in the driver changes.
CPP_PRELUDE = r"""#define __DSA06_REAL(T) static void __psvec(const T& r) { \
    std::cout << "1 " << std::defaultfloat << std::setprecision(std::numeric_limits<T>::max_digits10) << r; }
#define __DSA06_INT(T) static void __psvec(const T& r) { std::cout << "1 " << +r; }
__DSA06_REAL(float) __DSA06_REAL(double) __DSA06_REAL(long double)
__DSA06_INT(short) __DSA06_INT(unsigned short) __DSA06_INT(int) __DSA06_INT(unsigned) __DSA06_INT(long)
__DSA06_INT(unsigned long) __DSA06_INT(long long) __DSA06_INT(unsigned long long) __DSA06_INT(char)
__DSA06_INT(signed char) __DSA06_INT(unsigned char) __DSA06_INT(bool)
#undef __DSA06_REAL
#undef __DSA06_INT
"""
CPP_INT = (r"(?:int|long|long\s+long|long\s+int|short|int64_t|int32_t|unsigned|unsigned\s+int|unsigned\s+long\s+long|"
           r"size_t)")
CPP_GRID = re.compile(r"^(?:std::)?vector\s*<\s*(?:std::)?vector\s*<\s*(?:" + CPP_INT + r"|double|float|long\s+double)"
                      r"\s*>\s*>$")


def _printable(ret):
    """False for return types the prelude cannot print as a number: containers, pointers, references, strings, bool and
    void. (An empty one means the type sits on the line above: allowed.)"""
    t = re.sub(r"/\*.*?\*/|\b(?:public|private|protected)\s*:|\b(?:static|inline|virtual|constexpr|friend|const)\b",
               " ", ret)
    return not re.search(r"[<*&]|\b(?:void|bool|string)\b", t)


def _cpp_choose(funcs, followup):
    fits = [f for f in funcs if len(f["types"]) == 1 and CPP_GRID.match(f["types"][0]) and _printable(f["ret"])]
    i = _choice([f["name"] for f in fits], followup)
    return None if i is None else fits[i]


CPP = {"base": {"params": ["grid"], "returns": "svec", "chooser": lambda funcs, sc, taken: _cpp_choose(funcs, False),
                "names": ["split_line", "splitLine", "find_split", "findSplit", "separateSquares", "solve"]},
       "followup": {"params": ["grid"], "returns": "svec", "chooser": lambda funcs, sc, taken: _cpp_choose(funcs, True),
                    "require": FOLLOW_KEYS, "names": ["split_line_overlap", "splitLineOverlap", "split_line_union",
                                                      "splitLineUnion", "separateSquaresII"]}}


def cpp_args(t):
    return [t["rects"]]


# ------------------------------------------------------------------------------------------------ checking
def _value(got):
    """The answer as a float, or None. C++ answers arrive as a one-word list such as ["2.25"] (see CPP_PRELUDE)."""
    if isinstance(got, (list, tuple)) and len(got) == 1 and isinstance(got[0], str):
        try:
            return float(got[0])
        except ValueError:
            return None
    if isinstance(got, bool) or not isinstance(got, (numbers.Real, Decimal)):
        return None
    try:
        return float(got)
    except (TypeError, ValueError, OverflowError):
        return None


def _fmt_x(x):
    if abs(x) >= 1e15:
        return f"{x:.7g}"
    if x == int(x):
        return str(int(x))
    return f"{x:.7f}".rstrip("0").rstrip(".")


def _sides(rects, x, overlap):
    """Approximate (left, right) covered areas for the line x = c (a diagnostic), or None for big inputs."""
    if overlap and len(rects) > 400:
        return None
    xs, hs = union_strips(rects) if overlap else strips(rects)
    total = sum(h * (b - a) for a, b, h in zip(xs, xs[1:], hs))
    left = sum(h * (min(max(x, a), b) - a) for a, b, h in zip(xs, xs[1:], hs))
    return left, total - left


def _why(x, t):
    exp, last = t["expected"], t["last"]
    if exp + TOL < x <= last + TOL:
        return (f"every c from {_fmt_x(exp)} to {_fmt_x(last)} leaves the same area on both sides, and the smallest is "
                f"expected")
    notes = []
    sides = _sides(t["rects"], x, t["scope"] == "followup")
    if sides:
        notes.append(f"that line leaves {sides[0]:.6g} on the left and {sides[1]:.6g} on the right")
    if t["scope"] == "followup" and abs(x - t["twice"]) <= TOL and abs(t["twice"] - exp) > TOL:
        notes.append("that is the split when overlapping area counts twice; covered ground counts once")
    if x == int(x) and abs(exp - round(exp)) > TOL and abs(x - exp) < 1:
        notes.append("an integer, but the exact answer is not one")
    return "; ".join(notes)


def check(got, t):
    exp = t["expected"]
    x = _value(got)
    if x is None:
        return False, f"returned {short(got)}; expected a number (the x-coordinate c), {_fmt_x(exp)}"
    if not math.isfinite(x):
        return False, f"returned {x}; expected {_fmt_x(exp)}"
    if abs(x - exp) <= TOL:
        return True, f"c = {_fmt_x(x)}"
    why = _why(x, t)
    return False, f"returned {_fmt_x(x)}, expected {_fmt_x(exp)}" + (f": {why}" if why else "")


# ------------------------------------------------------------------------------------------------ test inputs
def _overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def disjoint_random(rng, n, lo, hi, maxw, maxh, tries=60):
    """Up to n random non-overlapping rectangles with corners in [lo, hi] (rejection sampling; touching is allowed)."""
    out = []
    for _ in range(n):
        for _ in range(tries):
            x1, y1 = rng.randint(lo, hi - 1), rng.randint(lo, hi - 1)
            r = [x1, y1, min(hi, x1 + rng.randint(1, maxw)), min(hi, y1 + rng.randint(1, maxh))]
            if not any(_overlaps(r, q) for q in out):
                out.append(r)
                break
    return out


def mirror(rects, axis2):
    """The mirror image of rects in the vertical line x = axis2 / 2."""
    return [[axis2 - x2, y1, axis2 - x1, y2] for x1, y1, x2, y2 in rects]


def random_base(rng, i):
    """A small non-overlapping input. A third of them are a group and its mirror image, so that the half falls exactly
    at the group's right edge, often followed by a gap (random rectangles almost never hit that)."""
    kind = i % 3
    if kind == 0:
        return disjoint_random(rng, rng.randint(1, 8), -8, 8, 6, 6)
    if kind == 1:
        left = disjoint_random(rng, rng.randint(1, 4), -9, 0, 5, 5)
        edge = max(r[2] for r in left)
        out = left + mirror(left, 2 * edge + rng.choice((0, 0, 1, 2, 3, 6)))
        rng.shuffle(out)
        return out
    scale = rng.choice((1, 1, 10, 1000, 10 ** 5))
    out = [[x1 * scale, y1, x2 * scale, y2] for x1, y1, x2, y2 in disjoint_random(rng, rng.randint(1, 7), -20, 20, 12, 12)]
    if scale == 10 ** 5 and rng.random() < 0.5:  # near the edges of the map
        shift = rng.choice((-1, 1)) * (SPAN - 2 * 10 ** 6)
        out = [[x1 + shift, y1, x2 + shift, y2] for x1, y1, x2, y2 in out]
    return out


def random_overlap(rng, i):
    """A small follow-up input: rectangles piled on a small area (most overlap); some with copies, nested rectangles or
    a mirrored group with a gap."""
    n = rng.randint(1, 7)
    out = []
    for _ in range(n):
        x1, y1 = rng.randint(-5, 4), rng.randint(-5, 4)
        out.append([x1, y1, min(5, x1 + rng.randint(1, 6)), min(5, y1 + rng.randint(1, 6))])
    kind = i % 4
    if kind == 1:  # copies and rectangles nested in others
        for r in rng.sample(out, min(len(out), 2)):
            if rng.random() < 0.5:
                out.append(list(r))
            elif r[2] - r[0] >= 3 and r[3] - r[1] >= 3:
                out.append([r[0] + 1, r[1] + 1, r[2] - 1, r[3] - 1])
    elif kind == 2:  # the group and its mirror image beyond a gap
        edge = max(r[2] for r in out)
        out += mirror(out, 2 * edge + rng.choice((0, 2, 5)))
    rng.shuffle(out)
    return out


def scattered(rng, n, x_lo=-SPAN, x_hi=SPAN, cols=500, maxw=2000, maxh=50):
    """n non-overlapping buildings, one in each cell of a grid over [x_lo, x_hi] x [-10^9, 10^9] (random order)."""
    rows = -(-n // cols)
    cw, ch = (x_hi - x_lo) // cols, 2 * SPAN // rows
    out = []
    for i in range(n):
        c, r = divmod(i, rows)
        w, h = rng.randint(1, min(maxw, cw)), rng.randint(1, min(maxh, ch))
        x1, y1 = x_lo + c * cw + rng.randint(0, cw - w), -SPAN + r * ch + rng.randint(0, ch - h)
        out.append([x1, y1, x1 + w, y1 + h])
    rng.shuffle(out)
    return out


def bands(rng, n, spread=10 ** 6, maxw=40000, hmin=1, hmax=3):
    """n stacked horizontal bands, each with its own x-range inside [-spread, spread]: about n * maxw / (4 * spread) of
    them (2,000 by default) cross any vertical line near the middle, and the edges are nearly all distinct."""
    out, y = [], -SPAN
    for _ in range(n):
        h, w = rng.randint(hmin, hmax), rng.randint(1, maxw)
        x1 = rng.randint(-spread, spread - w)
        out.append([x1, y, x1 + w, y + h])
        y += h + rng.randint(0, 1)
    rng.shuffle(out)
    return out


def band_pieces(rng, n, reach=12000):
    """n stacked bands [-a, y, b, y + h] that all cross x = 0 (a and b from 2 to reach, h from 3 to 5), each drawn as
    two overlapping rectangles whose union is exactly the band: side by side overlapping in x, or one above the other
    overlapping in y. Returns (pieces, bands)."""
    tiles, pieces, y = [], [], -SPAN
    for _ in range(n):
        h = rng.randint(3, 5)
        a, b = -rng.randint(2, reach), rng.randint(2, reach)
        tiles.append([a, y, b, y + h])
        if rng.random() < 0.5:
            m1 = rng.randint(a + 1, b - 2)
            m2 = rng.randint(m1 + 1, b - 1)
            pieces += [[a, y, m2, y + h], [m1, y, b, y + h]]
        else:
            k1 = rng.randint(y + 1, y + h - 2)
            k2 = rng.randint(k1 + 1, y + h - 1)
            pieces += [[a, y, b, k2], [a, k1, b, y + h]]
        y += h + rng.randint(0, 1)
    rng.shuffle(pieces)
    return pieces, tiles


# ------------------------------------------------------------------------------------------------ hidden tests
def hidden_tests():
    tests = []

    # "rects" is the input; "expected" is the smallest c that works and "last" the largest (they differ when the half
    # falls in a gap); "twice" (follow-up only) is the answer with overlaps counted twice, for check()'s diagnostics.
    # "timeout" and "cpp_timeout" are the runners' time limits in seconds.
    def add(label, rects, scope="base", cpp_timeout=2, known=None):
        lo, hi = known or split_exact(rects, overlap=scope == "followup")
        t = {"label": label, "scope": scope, "rects": rects, "expected": float(lo), "last": float(hi),
             "timeout": 10, "cpp_timeout": cpp_timeout}
        if scope == "followup":
            t["twice"] = float(split_exact(rects)[0])
        tests.append(t)

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], ns["rects"]

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example 1 from the statement", EXAMPLES[0])
    add("example 2 from the statement", EXAMPLES[1])
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        add(*case(cid))
    for label, rects in [
            ("one building", [[0, 0, 4, 3]]),
            ("one building with negative corners", [[-7, -3, -2, 5]]),
            ("two equal squares touching", [[0, 0, 2, 2], [2, 0, 4, 2]]),
            ("the half falls exactly where two buildings touch", [[0, 0, 3, 2], [3, 0, 4, 1], [4, 0, 9, 1]]),
            ("a gap after three buildings", [[0, 0, 1, 1], [1, 1, 2, 2], [2, 0, 3, 1], [7, 0, 8, 3]]),
            ("a gap, then a bigger building", [[0, 0, 1, 1], [5, 0, 6, 3], [9, 0, 10, 2]]),
            ("a tall thin building next to a wide flat one", [[0, 0, 1, 100], [1, 0, 101, 1]]),
            ("three buildings stacked in one column", [[0, 0, 3, 1], [0, 1, 3, 2], [0, 2, 3, 7]]),
            ("a narrow building on top of a wide one", [[0, 0, 10, 1], [4, 1, 5, 9]]),
            ("given right to left, touching at corners", [[4, 4, 6, 6], [2, 2, 4, 4], [0, 0, 2, 2]]),
            ("near the right end of the map", [[999999990, 0, 1000000000, 7]]),
            ("near the left end of the map, 2 x 10^9 tall", [[-1000000000, -1000000000, -999999999, 1000000000]]),
            ("one building 2 x 10^9 wide", [[-1000000000, 0, 1000000000, 1]]),
            ("total area 10^10 (the limit) in one building", [[-50000, -50000, 50000, 50000]]),
            ("two buildings with areas 5 x 10^9 and 3 x 10^9", [[-50000, -50000, 0, 50000], [0, -50000, 30000, 50000]]),
            ("a 1 x 1 building far from one of area 9.9999 x 10^9",
             [[-1000000000, 0, -999999999, 1], [0, 0, 99999, 100000]])]:
        add(label, rects)
    rng = random.Random(6826135)
    for i in range(150):
        rects = random_base(rng, i)
        add(f"random n={len(rects)} #{i + 1}", rects)

    add("follow-up: example", FOLLOWUP_EXAMPLE, "followup")
    for cid in ("F2", "F3", "F4"):
        add(*case(cid), scope="followup")
    for label, rects in [
            ("no overlaps: example 1 of the base problem", EXAMPLES[0]),
            ("no overlaps: example 2 of the base problem (a gap)", EXAMPLES[1]),
            ("one building", [[0, 0, 4, 3]]),
            ("two identical buildings", [[1, 1, 3, 3], [1, 1, 3, 3]]),
            ("a symmetric cross", [[0, 2, 6, 4], [2, 0, 4, 6]]),
            ("a cross with a long arm", [[0, 2, 9, 4], [2, 0, 4, 6]]),
            ("overlaps left of a gap", [[0, 0, 2, 2], [1, 1, 3, 3], [10, 0, 11, 7]]),
            ("nested buildings, negative coordinates", [[-10, -10, -2, -2], [-8, -8, -4, -4]]),
            ("touching, no overlap", [[0, 0, 2, 2], [2, 0, 4, 1], [0, 2, 1, 5]]),
            ("a chain of overlaps across strips", [[0, 0, 3, 3], [2, 2, 5, 5], [4, 4, 7, 7], [6, 0, 8, 1]]),
            ("one interval inside another in every strip", [[0, 0, 6, 10], [1, 4, 2, 5], [3, 1, 5, 9], [7, 0, 8, 2]]),
            ("areas past 32 bits", [[-1000000000, 0, -999990000, 100000],
                                    [-999995000, 50000, -999980000, 150000]])]:
        add("follow-up: " + label, rects, "followup")
    pile = []
    for _ in range(300):
        x1, y1 = rng.randint(-300, 299), rng.randint(-300, 299)
        pile.append([x1, y1, min(300, x1 + rng.randint(1, 150)), min(300, y1 + rng.randint(1, 150))])
    add("follow-up: random n=300 (a pile of overlapping rectangles)", pile, "followup")
    for i in range(40):
        rects = random_overlap(rng, i)
        add(f"follow-up: random n={len(rects)} #{i + 1}", rects, "followup")

    # 200,000 buildings: reading them takes the C++ driver about 0.8 s; 100-step binary search and the sweep add little,
    # while evaluating every edge from scratch (O(n^2)) takes 11 to 25 s on each (measured on this Mac).
    n = 200000
    add("large: 200,000 unit-wide columns of heights 1 to 1,000 (the T7 case)", case("T7")[1], cpp_timeout=3)
    add("large: 200,000 buildings scattered over the whole map", scattered(rng, n), cpp_timeout=3)
    add("large: 200,000 stacked bands, about 2,000 crossing any line near the middle", bands(rng, n), cpp_timeout=3)
    half = scattered(rng, n // 2, -SPAN, -10 ** 6, cols=250)
    both = half + mirror(half, 0)
    rng.shuffle(both)
    add("large: 100,000 buildings and their mirror image, a gap between them", both, cpp_timeout=3)
    big = [[-20000, -25000, 80000, 25000]] + scattered(rng, 120000, -SPAN, -10 ** 6, 250, 1000, 40) + \
        scattered(rng, n - 120001, 10 ** 6, SPAN, 250, 1000, 40)
    rng.shuffle(big)
    add("large: one building of area 5 x 10^9 among 199,999 small ones", big, cpp_timeout=3)

    once = scattered(rng, 100000)
    twice = once + [list(r) for r in once[:60000]]
    rng.shuffle(twice)
    add("follow-up large: a 100,000-building map with 60,000 of them listed twice", twice, "followup",
        cpp_timeout=3, known=split_exact(once))
    pieces, tiles = band_pieces(rng, 100000)
    add("follow-up large: 100,000 bands across x = 0, each drawn as 2 overlapping rectangles", pieces, "followup",
        cpp_timeout=3, known=split_exact(tiles))
    nested = [[-i, 0, 2 * i, 1] for i in range(1, 80001)]
    rng.shuffle(nested)
    add("follow-up large: 80,000 nested strips [-i, 0, 2i, 1]", nested, "followup", cpp_timeout=3,
        known=(Fraction(40000), Fraction(40000)))
    return tests

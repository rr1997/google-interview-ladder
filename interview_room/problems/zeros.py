"""Zero stretches. Day 1 (Foundations) of the 30-day interview sheet: LeetCode 2348 "Number of Zero-Filled Subarrays",
reported in Google interview posts. The 2D follow-up is LeetCode 1504 ("Count Submatrices With All Ones") with zeros."""
import random

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "zeros"
TITLE = "Zero stretches"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = "30-day interview sheet, Day 1 (LeetCode 2348, reported in Google L4 posts); follow-up LeetCode 1504"

STATEMENT = """Problem: Zero stretches

You are given an array of integers.
Count how many contiguous, non-empty subarrays contain only zeros.

Example: nums = [1, 3, 0, 0, 2, 0, 0, 4]
Output: 6
(four single [0] subarrays and two [0, 0] subarrays)

Implement: count_zero_subarrays(nums) -> number"""

EXAMPLE = [1, 3, 0, 0, 2, 0, 0, 4]

FOLLOWUP_DOC = """FOLLOW-UP: the input is now a 2D grid of integers (m rows, n columns).
Count the non-empty rectangular submatrices (contiguous rows and contiguous columns) that contain only zeros.

Example: grid = [[0, 0],
                 [0, 1]]
Output: 5   (three single cells, [0, 0] in the top row, and the left column [0, 0])

Implement: count_zero_submatrices(grid) -> number"""


def reference(nums):
    ans = run = 0
    for x in nums:
        run = run + 1 if x == 0 else 0
        ans += run
    return ans


def brute(nums):
    n, ans = len(nums), 0
    for i in range(n):
        for j in range(i, n):
            if all(x == 0 for x in nums[i:j + 1]):
                ans += 1
    return ans


def reference2d(grid):
    if not grid or not grid[0]:
        return 0
    n, ans = len(grid[0]), 0
    h = [0] * n
    for row in grid:
        for j in range(n):
            h[j] = h[j] + 1 if row[j] == 0 else 0
        stack, cnt = [], [0] * n
        for j in range(n):
            while stack and h[stack[-1]] >= h[j]:
                stack.pop()
            if stack:
                p = stack[-1]
                cnt[j] = cnt[p] + h[j] * (j - p)
            else:
                cnt[j] = h[j] * (j + 1)
            stack.append(j)
            ans += cnt[j]
    return ans


def brute2d(grid):
    m, n, ans = len(grid), len(grid[0]) if grid else 0, 0
    for r1 in range(m):
        for c1 in range(n):
            for r2 in range(r1, m):
                for c2 in range(c1, n):
                    if all(grid[r][c] == 0 for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)):
                        ans += 1
    return ans


def _fmt(nums):
    return "nums = [" + ", ".join(map(str, nums)) + "]"


def _case(cid, label, nums, catches):
    return {"id": cid, "label": label, "expected": str(reference(nums)), "catches": catches, "doc": _fmt(nums)}


CASES = [
    _case("Z1", "zeros at the end", [1, 0, 0, 0], "a run-length count that only adds a run when it meets a non-zero, "
          "so the final run is never counted (correct: 6)"),
    _case("Z2", "single zero", [0], "off-by-one in the run formula; n = 1"),
    _case("Z3", "no zeros", [5, -3, 7], "returning 1 or a negative number; empty result handling"),
    _case("Z4", "negatives next to zeros", [-1, 0, 0, -2, 0], "treating 'x < 1', 'x <= 0' or a falsy test as zero "
          "(negatives are not zeros; correct: 4)"),
    _case("Z5", "two runs", [0, 0, 0, 2, 0, 0], "not resetting the run after a non-zero (correct: 3+2+1 + 2+1 = 9)"),
    {"id": "Z6", "label": "100,000 zeros", "expected": "5000050000",
     "catches": "32-bit overflow in C++/Java: the answer n(n+1)/2 = 5,000,050,000 exceeds 2^31 - 1; also L*(L+1)/2 "
                "computed in int overflows before it is widened; an O(n^2) scan is 5 * 10^9 steps",
     "doc": "nums = [0, 0, 0, ..., 0]   (100,000 zeros)"},
    {"id": "F1", "label": "the 2D follow-up statement", "expected": "5 for the example",
     "catches": "use this to give the follow-up: it pastes the 2D problem into the doc", "doc": FOLLOWUP_DOC},
    {"id": "F2", "label": "2D: a zero ring around a non-zero", "expected": str(reference2d([[0, 0, 0], [0, 1, 0], [0, 0, 0]])),
     "catches": "counting only full rows or columns, or assuming zeros form one rectangle",
     "doc": "grid = [[0, 0, 0],\n        [0, 1, 0],\n        [0, 0, 0]]"},
    {"id": "F3", "label": "2D: 500 x 500 all zeros", "expected": str(reference2d([[0] * 500] * 500)),
     "catches": "overflow ((500*501/2)^2 = 15,687,562,500 > 2^31) and O(m^2 n^2) enumeration (6 * 10^10 rectangles)",
     "doc": "grid = 500 rows x 500 columns, every cell 0"},
]

SPEC = """Clarifications (reveal only when asked):
- The array is non-empty; length up to 10^5. Values are any 32-bit integers, negatives included (only exactly 0 counts).
- Return the count as a number. Subarrays are contiguous; [0, 0] at positions 2-3 and at 5-6 count separately.
Key insight: a run of L consecutive zeros contains L*(L+1)/2 all-zero subarrays; equivalently, keep the length of the
current zero run and add it at every index (each zero ends `run` new all-zero subarrays).
Reference: one pass, run = (x == 0) ? run + 1 : 0; ans += run. O(n) time, O(1) space.
Bugs and weak spots to grill:
- Z1 [1, 0, 0, 0]: run-length versions that add L*(L+1)/2 only when they hit a non-zero forget the final run.
- Z4: negatives are not zeros; "x < 1" or "x <= 0" is wrong.
- Overflow (C++/Java): the answer can reach 10^5 * (10^5 + 1) / 2 = 5,000,050,000 > 2^31 - 1, so it needs a 64-bit type
  (long long / long). Even with a long long answer, L * (L + 1) / 2 evaluated in int overflows first (L * (L + 1) ~ 10^10).
  Ask "what is the largest answer possible?" and "what type holds it?" if they do not bring it up. Z6 is the case.
- O(n^2) (extend from every start) is 5 * 10^9 steps at n = 10^5: ask for the complexity and push for O(n).
Hint ladder (1D): 1. "For a run of three zeros, how many subarrays are there?" 2. "How many new all-zero subarrays end at
this index?" 3. "Keep the length of the current run of zeros."
Plan: the 1D problem is the warm-up. Expect clarifications, approach, code and a dry run by about minute 15-18, then
grill it (Z1, Z4, overflow/Z6, complexity). Then give the follow-up: call paste_test_case("F1"), which pastes the 2D
problem into the doc; let him think, discuss, and code it. Use F2 and F3 to grill the 2D solution.
Follow-up F1 (the real L4 signal): count all-zero submatrices in an m x n grid (m, n up to 1000 if asked).
- Brute force: every rectangle O(m^2 n^2) rectangles, each checked: far too slow. With prefix sums it is O(m^2 n^2).
- Good (L4 Hire): for every row compute h[j] = number of consecutive zeros ending at this row in column j (histogram).
  For each cell (i, j) as the bottom-right corner, walk left k = j, j-1, ... keeping width_min = min(h[k]); add width_min;
  stop at h[k] == 0. O(m * n^2) time, O(n) space.
- Optimal (Strong Hire): monotonic stack per row: cnt[j] = cnt[p] + h[j] * (j - p), where p is the nearest column to
  the left with h[p] < h[j] (cnt[j] = h[j] * (j + 1) if none). Sum of cnt. O(m * n) time, O(n) space.
- The 2D count overflows 32 bits too (F3: 500 x 500 zeros gives 15,687,562,500).
2D hints: 1. "Can you reuse the 1D idea one row at a time?" 2. "For each column, how many zeros stack up above this cell?"
3. "Fix the bottom-right corner and walk left: what limits the height?"
Other follow-ups if time remains: (a) the numbers arrive as a stream: report the count after each element (O(1) memory,
same running counter). (b) L5 stretch: point updates (set nums[i] = v) and "count in the whole array" queries: segment
tree storing (length, prefix zeros, suffix zeros, count) per node; merge adds suffix(left) * prefix(right).
Calibration (L4): Strong Hire = 1D optimal in about 10 minutes with overflow raised unprompted, then 2D with the O(m*n)
stack or a clean O(m*n^2) plus the stack idea, careful tests. Hire = 1D clean (overflow found by himself or after one
question), 2D O(m*n^2) working with heights. Leaning Hire = 1D fine, 2D only partly coded or needed several hints.
Leaning No Hire = 1D needed hints or has bugs (Z1, overflow) he could not fix, no real 2D progress. No Hire or worse =
cannot produce a working 1D solution."""


CPP = {"base": {"params": ["vec"], "returns": "int",
                "names": ["count_zero_subarrays", "countZeroSubarrays", "zeroFilledSubarrays", "zeroFilledSubarray",
                          "zero_filled_subarrays", "countSubarrays", "count_subarrays", "solve"]},
       "followup": {"params": ["grid"], "returns": "int",
                    "names": ["count_zero_submatrices", "countZeroSubmatrices", "countSubmatrices",
                              "count_submatrices", "numSubmat", "num_submat"]}}


def cpp_args(t):
    return [t["grid"]] if "grid" in t else [t["nums"]]

TWO_D = ("matri", "submat", "grid", "rect", "2d", "twod", "board", "square")


def _pick(ns, want_2d, names):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 1)]
    is_2d = [any(k in _norm(label) for k in TWO_D) for label, _ in cands]
    wanted = {_norm(n) for n in names}
    for (label, fn), d in zip(cands, is_2d):
        if _norm(label) in wanted and d == want_2d:
            return fn, label
    pool = [c for c, d in zip(cands, is_2d) if d == want_2d]
    if pool:
        return pool[-1][1], pool[-1][0]
    if not want_2d and cands:
        return cands[-1][1], cands[-1][0]
    raise EntryNotFound("no " + ("2D follow-up function" if want_2d else "function taking the array") + " found")


def entry(ns):
    fn, label = _pick(ns, False, ["count_zero_subarrays", "countZeroSubarrays", "zero_filled_subarrays",
                                  "zeroFilledSubarrays", "count_subarrays", "count_zeros", "solve"])

    def run(t):
        if "grid" in t:
            fn2, _ = _pick(ns, True, ["count_zero_submatrices", "countZeroSubmatrices", "count_submatrices",
                                      "countSubmatrices", "num_submat", "numSubmat"])
            return fn2([row[:] for row in t["grid"]])
        return fn(list(t["nums"]))
    run.label = label
    return run


def check(got, t):
    exp = t["expected"]
    if isinstance(got, bool) or not isinstance(got, (int, float)) or got != int(got):
        return False, f"returned {short(got)}; expected the number {exp}"
    if int(got) == exp:
        return True, f"{exp}"
    return False, f"returned {int(got)}, expected {exp}"


def hidden_tests():
    tests = []

    def add(label, nums, timeout=10):
        tests.append({"label": label, "scope": "base", "nums": nums, "expected": reference(nums), "timeout": timeout})

    def add2(label, grid, timeout=20):
        tests.append({"label": label, "scope": "followup", "grid": grid, "expected": reference2d(grid), "timeout": timeout,
                      "cpp_timeout": 6 if "large" in label else 2})

    add("example from the statement", EXAMPLE)
    add("two runs", [0, 0, 0, 2, 0, 0])
    add("no zeros", [2, 10, 2019])
    add("single zero", [0])
    add("single non-zero", [5])
    add("zeros at the end", [1, 0, 0, 0])
    add("zeros at the start", [0, 0, 0, 1])
    add("negatives next to zeros", [-1, 0, 0, -2, 0])
    add("alternating", [0, 1, 0, 1, 0])
    add("extreme values", [-2 ** 31, 0, 2 ** 31 - 1, 0, 0])
    rng = random.Random(2348)
    for i in range(150):
        n = rng.randint(1, 14)
        add(f"random n={n} #{i + 1}", [rng.choice([0, 0, 0, 1, -1, 7]) for _ in range(n)])
    add("large: 100,000 zeros (answer above 2^31)", [0] * 100000)
    add("large: 100,000 alternating", [i % 2 for i in range(100000)])
    add("large: 100,000 with long zero runs", [0 if rng.random() < 0.97 else rng.randint(1, 9) for _ in range(100000)])

    add2("2D: example", [[0, 0], [0, 1]])
    add2("2D: single zero", [[0]])
    add2("2D: single non-zero", [[3]])
    add2("2D: one row", [[0, 0, 1, 0, 0, 0]])
    add2("2D: one column", [[0], [0], [5], [0]])
    add2("2D: zero ring", [[0, 0, 0], [0, 1, 0], [0, 0, 0]])
    for i in range(40):
        m, n = rng.randint(1, 6), rng.randint(1, 6)
        add2(f"2D: random {m}x{n} #{i + 1}", [[rng.choice([0, 0, 0, 1]) for _ in range(n)] for _ in range(m)])
    add2("2D large: 500 x 500 zeros (answer above 2^31)", [[0] * 500 for _ in range(500)], timeout=30)
    add2("2D large: 1000 x 1000 mostly zeros",
         [[0 if rng.random() < 0.98 else 1 for _ in range(1000)] for _ in range(1000)], timeout=40)
    return tests

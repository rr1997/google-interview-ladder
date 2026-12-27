"""Lakes of an island. Real Google L4 onsite question (Bengaluru, May 2026; leetcode.com/discuss/post/8276966)."""
import random
import re

from .common import find_function, is_int, short

ID = "lakes"
TITLE = "Lakes of an island"
LEVELS = ["L4", "L5"]
TOPIC = "Graphs: BFS/DFS on grids"
SOURCE = "Google L4 onsite, Bengaluru, May 2026 (leetcode.com/discuss/post/8276966)"

STATEMENT = """Problem: Lakes of an island

You are given a map as a 2D grid of 0s and 1s, where 1 is land and 0 is water.
Cells are connected horizontally and vertically (not diagonally).
You are also given the row and column of one land cell.

Return the number of lakes in the island that contains that cell.
A lake is a connected body of water that is completely enclosed by that island.

Example (start = row 1, column 1; rows and columns are 0-indexed):

    0 0 0 0 0 0 0 0 0
    0 1 1 1 1 1 1 1 0
    0 1 0 0 1 0 1 1 0
    0 1 0 0 1 0 0 1 0
    0 1 1 1 1 1 0 1 0
    0 0 0 0 0 1 0 1 0
    0 1 1 1 0 0 0 0 0
    0 1 0 1 0 0 0 0 0
    0 1 1 1 0 0 0 0 0

Output: 1

Implement: count_lakes(grid, row, col) -> int
C++: int count_lakes(vector<vector<int>>& grid, int row, int col)"""


def _g(text):
    return [[int(v) for v in line.split()] for line in text.strip().splitlines()]


def _show(grid):
    return "\n".join(" ".join(map(str, r)) for r in grid)


EXAMPLE = _g("""
0 0 0 0 0 0 0 0 0
0 1 1 1 1 1 1 1 0
0 1 0 0 1 0 1 1 0
0 1 0 0 1 0 0 1 0
0 1 1 1 1 1 0 1 0
0 0 0 0 0 1 0 1 0
0 1 1 1 0 0 0 0 0
0 1 0 1 0 0 0 0 0
0 1 1 1 0 0 0 0 0""")


def _flood(stack, mark, val, passable, C, N):
    while stack:
        k = stack.pop()
        c = k % C
        j = k - C
        if j >= 0 and passable[j] and not mark[j]:
            mark[j] = val
            stack.append(j)
        j = k + C
        if j < N and passable[j] and not mark[j]:
            mark[j] = val
            stack.append(j)
        if c:
            j = k - 1
            if passable[j] and not mark[j]:
                mark[j] = val
                stack.append(j)
        if c + 1 < C:
            j = k + 1
            if passable[j] and not mark[j]:
                mark[j] = val
                stack.append(j)


def analyze(grid, row, col):
    """Return (lakes, holes_contain_land). Lakes = holes of the island: components of non-island cells
    that cannot reach the border without crossing the island (equals the base definition when no hole has land)."""
    R, C = len(grid), len(grid[0])
    N = R * C
    land = bytearray(N)
    for r in range(R):
        base, line = r * C, grid[r]
        for c in range(C):
            if line[c] == 1:
                land[base + c] = 1
    mark = bytearray(N)  # 1 island, 2 outside, 3 hole
    s = row * C + col
    mark[s] = 1
    _flood([s], mark, 1, land, C, N)
    anything = bytearray(b"\x01") * N
    border = set(range(C)) | set(range(N - C, N)) | set(range(0, N, C)) | set(range(C - 1, N, C))
    stack = [k for k in border if not mark[k]]
    for k in stack:
        mark[k] = 2
    _flood(stack, mark, 2, anything, C, N)
    lakes, land_inside = 0, False
    for k in range(N):
        if not mark[k]:
            lakes += 1
            mark[k] = 3
            _flood([k], mark, 3, anything, C, N)
    if lakes:
        land_inside = any(land[k] and mark[k] == 3 for k in range(N))
    return lakes, land_inside


def reference(grid, row, col):
    return analyze(grid, row, col)[0]


def brute(grid, row, col):
    """Independent check of the base definition: water components that avoid the border and touch only this island."""
    R, C = len(grid), len(grid[0])
    nb = lambda x, y: [(a, b) for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if 0 <= a < R and 0 <= b < C]
    island, todo = {(row, col)}, [(row, col)]
    while todo:
        for p in nb(*todo.pop()):
            if grid[p[0]][p[1]] == 1 and p not in island:
                island.add(p)
                todo.append(p)
    seen, lakes = set(), 0
    for r in range(R):
        for c in range(C):
            if grid[r][c] or (r, c) in seen:
                continue
            seen.add((r, c))
            todo, edge, ok = [(r, c)], False, True
            while todo:
                x, y = todo.pop()
                edge |= x in (0, R - 1) or y in (0, C - 1)
                for p in nb(x, y):
                    if grid[p[0]][p[1]] == 0:
                        if p not in seen:
                            seen.add(p)
                            todo.append(p)
                    elif p not in island:
                        ok = False
            lakes += (not edge) and ok
    return lakes


T2 = _g("1 1 1 1\n1 0 0 1\n1 1 0 1\n1 1 0 1")
T3 = _g("1 1 1 1 1 1\n1 0 1 0 0 1\n1 0 1 1 0 1\n1 1 1 1 1 1")
T4 = _g("0 0 0 0 0 0\n0 1 1 1 0 0\n0 1 0 0 1 0\n0 1 1 1 0 0\n0 0 0 0 0 0")
T5 = _g("1 1 1 0 1 1 1\n1 0 1 0 1 0 1\n1 1 1 0 1 1 1")
T6 = _g("1 1 1 1\n1 0 1 1\n1 1 0 1\n1 1 1 1")
T9 = _g("""
1 1 1 1 1 1 1
1 0 0 0 0 0 1
1 0 1 1 1 0 1
1 0 1 0 1 0 1
1 0 1 1 1 0 1
1 0 0 0 0 0 1
1 1 1 1 1 1 1""")


def _case(cid, label, grid, start, catches, expected=None, doc=None):
    exp = reference(grid, *start) if expected is None else expected
    return {"id": cid, "label": label, "expected": str(exp), "catches": catches,
            "doc": doc or f"grid =\n{_show(grid)}\nstart = {start}"}


CASES = [
    _case("T1", "single cell", [[1]], (0, 0), "bounds checks; trivial input"),
    _case("T2", "water that reaches the border", T2, (0, 0),
          "treating any water surrounded on three sides as a lake; water touching the edge is open water"),
    _case("T3", "two lakes, irregular shapes", T3, (0, 0), "counting cells instead of lakes; L-shaped lake counted once"),
    _case("T4", "water closed off by two different islands", T4, (1, 1),
          "counting every water region that avoids the border; the cell at row 2, col 4 is a separate island"),
    _case("T5", "the lake of a different island", T5, (0, 0), "counting other islands' lakes"),
    _case("T6", "two water cells touching only diagonally", T6, (0, 0), "8-directional water movement (expected 2)"),
    _case("T7", "single row", [[1, 0, 1, 0, 1]], (0, 0), "R == 1 / C == 1 edge handling"),
    _case("T8", "1000 x 1000, every cell is land", None, (0, 0),
          "recursive DFS hits Python's recursion limit and overflows the C++ stack (depth ~10^6); also time and memory",
          expected=0,
          doc="grid = 1000 x 1000, every cell is 1 (land)\nstart = (0, 0)"),
    _case("T9", "follow-up only: an islet with its own lake inside the lake", T9, (0, 0),
          "follow-up (a): count holes of the island, not every enclosed water region (start (0,0) -> 1; start (2,2) -> 1)"),
]

SPEC = """Clarifications (reveal only when asked; if not asked, let them assume and note whether they state assumptions):
- Grid up to 1000 x 1000, can be non-square, as small as 1 x 1. Values are only 0 and 1.
- The start cell is always land and inside the grid.
- Connectivity is 4-directional, for both land and water. No diagonals.
- Water on the border, or connected to it through water, is open water, not a lake.
- In this version lakes contain no land (no islands inside lakes). Follow-up (a) changes this.
- If asked about water closed off partly by this island and partly by another island: it is NOT a lake of this island.
- Return only the count. Modifying the grid is allowed if they say so (restoring it is a nice touch).
Reference solution: (1) BFS/DFS from the start to mark the island. (2) From every border cell that is not part of the island,
flood fill through every cell that is not part of the island (water or other islands' land); that is "outside".
(3) Every remaining non-island cell is enclosed by the island; the number of 4-connected components of those cells is the
answer. O(R*C) time and space. Alternative: for each water component, it is a lake iff it never touches the border and every
land cell next to it belongs to the island.
Wrong or weak approaches to catch: counting every water region that avoids the border (fails T4, T5); flooding only water from
the border; 8-directional moves (T6); recursive DFS on a 1000 x 1000 grid (Python's default recursion limit is 1000, so T8
crashes unless they use an explicit stack or BFS; in C++ the ~10^6 nested calls overflow the 8 MB stack: a segmentation
fault); a visited set of tuples (~100+ MB for 10^6 cells: ask about memory); list.pop(0) as a queue (O(n) per pop);
marking visited on pop instead of push (duplicate work).
Hint ladder (only when stuck for a few minutes, one level at a time): 1. "How would you find all the cells of that island?"
2. "What makes a body of water NOT a lake?" 3. "Think outside-in: what can the ocean reach?"
Follow-ups:
- (a) L4 and L5: "Lakes can now contain smaller islands, and those can have their own lakes. Still count only the lakes of the
  given island." Answer: count connected components of non-island cells that can't reach the border (holes), moving through
  water AND other land. Counting enclosed water components over-counts (T9 gives 2 instead of 1).
- (b) L4 stretch / L5: "Millions of queries for different start cells on the same map." Label every land and water component
  once; for each hole find its enclosing island; store lakes per island; O(1) per query after O(R*C) preprocessing.
- (c) L5: "The map is 10^6 x 10^6, stored row by row on disk." Process rows streaming with union-find over two rows, track
  components that touch the border, finalize components when they stop growing.
Calibration for this problem: Hire at L4 = correct O(R*C) solution without hints, clean BFS/DFS, catches T4/T5-type cases when
tracing, sensible discussion of (a). Strong Hire = all of that quickly, handles recursion depth/memory unprompted, codes (a).
Leaning No Hire = counts all enclosed water and can't fix it after a counterexample, or needs hint 2+."""


def entry(ns):
    fn, label = find_function(ns, ["count_lakes", "countLakes", "num_lakes", "numLakes", "lakes", "solve"], 3, ("lake",))

    def run(t):
        return fn([r[:] for r in t["grid"]], *t["start"])
    run.label = label
    return run


# C++: his count_lakes taking (vector<vector<int>>, int, int), a free function or a class method. The Python path runs
# every hidden test, the follow-up ones too, on the one function it finds (the follow-up changes the map, not the
# signature), so both C++ scopes take that same function: each has a "chooser" (cpp_runner._choose calls it instead
# of its own signature matching). It passes over void functions while another one fits, since a dfs(grid, r, c)
# helper has the same parameters but the answer is a count.
CPP_INT = (r"(?:int|long|long\s+long|long\s+int|short|int64_t|int32_t|unsigned|unsigned\s+int|unsigned\s+long\s+long|"
           r"size_t)")
CPP_GRID = re.compile(r"^(?:std::)?vector\s*<\s*(?:std::)?vector\s*<\s*" + CPP_INT + r"\s*>\s*>$")
CPP_NUM = re.compile(r"^" + CPP_INT + r"$")
CPP_NAMES = ["count_lakes", "num_lakes", "number_of_lakes", "lakes", "solve", "count_lake", "lake_count", "find_lakes",
             "get_lakes", "lakes_of_island", "count_island_lakes", "num_lakes_in_island"]


def _cpp_pick(funcs, sc, taken):
    """Parameters (grid, integer, integer), preferring a return type that is not void (when every such function is
    void, one is taken anyway, so that each test reports that nothing was returned); among several, by name as in
    Python (entry): a listed name, else the last one with "lake" in its name, else the last one."""
    fits = [f for f in funcs if len(f["types"]) == 3 and CPP_GRID.match(f["types"][0])
            and all(CPP_NUM.match(x) for x in f["types"][1:])]
    pool = [f for f in fits if not re.search(r"\bvoid\b", f["ret"])] or fits
    wanted = {n.lower().replace("_", "") for n in sc["names"]}
    named = [f for f in pool if f["name"].lower().replace("_", "") in wanted]
    keyed = [f for f in pool if "lake" in f["name"].lower()]
    return (named[:1] or keyed[-1:] or pool[-1:] or [None])[0]


CPP = {"base": {"params": ["grid", "int", "int"], "returns": "int", "names": CPP_NAMES, "chooser": _cpp_pick},
       "followup": {"params": ["grid", "int", "int"], "returns": "int", "names": CPP_NAMES, "chooser": _cpp_pick}}


def cpp_args(t):
    return [t["grid"], *t["start"]]


def _random_grid(rng):
    R, C = rng.randint(1, 10), rng.randint(1, 10)
    p = rng.uniform(0.35, 0.75)
    g = [[1 if rng.random() < p else 0 for _ in range(C)] for _ in range(R)]
    for _ in range(rng.randint(0, 3)):
        if R < 3 or C < 3:
            break
        r0, c0 = rng.randint(0, R - 3), rng.randint(0, C - 3)
        r1, c1 = rng.randint(r0 + 2, R - 1), rng.randint(c0 + 2, C - 1)
        for c in range(c0, c1 + 1):
            g[r0][c] = g[r1][c] = 1
        for r in range(r0, r1 + 1):
            g[r][c0] = g[r][c1] = 1
        for r in range(r0 + 1, r1):
            for c in range(c0 + 1, c1):
                if rng.random() < 0.7:
                    g[r][c] = 0
    return g


def hidden_tests():
    tests = []

    def add(label, grid, start, scope="base", timeout=10):
        lakes, land_inside = analyze(grid, *start)
        tests.append({"label": label, "scope": "followup" if land_inside else scope, "grid": grid, "start": start,
                      "expected": lakes, "timeout": timeout})

    add("example from the statement", EXAMPLE, (1, 1))
    add("example: start on the bottom-left island", EXAMPLE, (6, 1))
    add("single cell", [[1]], (0, 0))
    add("water that reaches the border", T2, (0, 0))
    add("two lakes, irregular shapes", T3, (0, 0))
    add("water closed off by two islands", T4, (1, 1))
    add("water closed off by two islands (start on the other island)", T4, (2, 4))
    add("lake of a different island", T5, (0, 0))
    add("diagonal water cells are separate lakes", T6, (0, 0))
    add("single row", [[1, 0, 1, 0, 1]], (0, 0))
    add("single column", [[1], [0], [1]], (2, 0))
    add("start island is one cell", _g("0 0 0\n0 1 0\n0 0 0"), (1, 1))
    add("ring island with a lake", _g("1 1 1\n1 0 1\n1 1 1"), (2, 2))
    add("islet with its own lake (follow-up)", T9, (0, 0))
    add("islet with its own lake, start on the islet (follow-up)", T9, (2, 2))
    rng = random.Random(20261128)
    n = 0
    while n < 150:
        g = _random_grid(rng)
        land = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v]
        if not land:
            continue
        start = rng.choice(land)
        if analyze(g, *start)[1]:
            continue
        add(f"random {len(g)}x{len(g[0])} #{n + 1}", g, start)
        n += 1
    big = 1000
    add("large: 1000 x 1000 all land (recursion depth)", [[1] * big for _ in range(big)], (0, 0), timeout=20)
    lattice = [[0 if (r % 2 and c % 2 and r < 998 and c < 998) else 1 for c in range(999)] for r in range(999)]
    add("large: 999 x 999 lattice of 249001 one-cell lakes", lattice, (0, 0), timeout=20)
    snake = []
    for r in range(big):
        if r % 2 == 0:
            snake.append([1] * big)
        else:
            line = [0] * big
            line[big - 1 if r % 4 == 1 else 0] = 1
            snake.append(line)
    add("large: 1000 x 1000 serpentine island (deep DFS)", snake, (0, 0), timeout=20)
    return tests


def check(got, t):
    """Python results are what his function returned; C++ results arrive as an int (the number it returned)."""
    if not is_int(got):
        return False, f"returned {short(got)} (expected the integer {t['expected']})"
    return got == t["expected"], f"returned {got}, expected {t['expected']}"

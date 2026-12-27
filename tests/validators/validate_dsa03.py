"""Validate problems/dsa03.py (Crossword assistant): the reference against an independent brute force, the cases and
the wrong answers their texts quote, the hidden tests, the entry points, the prompt renderers, and sample solutions
(correct and buggy, C++ and Python) through the real graders: cpp_runner, and harness.py in a subprocess.

The module is not in problems.IDS yet (it is registered by hand after review), so the id is added in memory only, here
and inside the harness subprocess. Compiler and harness scratch files go to a folder next to this script, not /tmp.

    python3 validate_dsa03.py [name filter ...]
"""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "interview_room"
SCRATCH = Path(__file__).resolve().parent / "dsa03_scratch"
SCRATCH.mkdir(exist_ok=True)
os.environ["TMPDIR"] = str(SCRATCH)
tempfile.tempdir = None
sys.path.insert(0, str(ROOT))
import problems  # noqa: E402

if "dsa03" not in problems.IDS:
    problems.IDS.append("dsa03")
import cpp_runner  # noqa: E402
import evaluator  # noqa: E402
import server  # noqa: E402
from problems import cases_for_prompt, get, statement_with_marker  # noqa: E402
from problems import dsa03 as m  # noqa: E402
from problems.common import EntryNotFound  # noqa: E402

PROBLEMS = []
ONLY = sys.argv[1:]


# ---------------------------------------------------------------- independent helpers and bug models
def runs_of(line):
    """(start, text) of every maximal run of non-'#' cells in line."""
    out, c = [], 0
    while c < len(line):
        if line[c] == "#":
            c += 1
            continue
        e = c
        while e < len(line) and line[e] != "#":
            e += 1
        out.append((c, line[c:e]))
        c = e
    return out


def takes(slot, w):
    return len(slot) == len(w) and all(a == "." or a == b for a, b in zip(slot, w))


def candidate_slots(board, *, rows_only=False, letters_block=False, edge=False, square=False):
    """The slots a solution sees. rows_only: no columns. letters_block: letters act like '#'. edge: slots that end at
    the last column or row are skipped (c + L < C). square: n = number of rows used for the columns too."""
    R = len(board)
    rows = [row[:R] for row in board] if square else list(board)
    cols = ["".join(col) for col in zip(*board)]
    if square:
        cols = cols[:R]
    out = []
    for line in rows + ([] if rows_only else cols):
        if letters_block:
            line = "".join(ch if ch in ".#" else "#" for ch in line)
        out += [text for start, text in runs_of(line) if not (edge and start + len(text) == len(line))]
    return out


def closed_both(board, w):
    """A one-letter word on a cell closed left, right, above and below."""
    R, C = len(board), len(board[0])

    def wall(r, c):
        return not (0 <= r < R and 0 <= c < C) or board[r][c] == "#"
    return any(board[r][c] in (".", w) and wall(r, c - 1) and wall(r, c + 1) and wall(r - 1, c) and wall(r + 1, c)
               for r in range(R) for c in range(C))


def model(board, words, *, fwd_only=False, partial=False, single="ok", exact=None, dedupe=False, **slot_kw):
    """What a solution with the given bug returns. single: "any" (any empty or matching cell), "none" (one-cell slots
    skipped), "both" (the cell must be closed both ways). exact: "both" or "fwd" (a hash set of the slot strings)."""
    cand = candidate_slots(board, **slot_kw)
    by_len, every = {}, set(cand)
    for s in cand:
        by_len.setdefault(len(s), set()).add(s)
    cells = {ch for row in board for ch in row}
    memo = {}

    def ok(w):
        n, r = len(w), w[::-1]
        if n == 1 and single != "ok":
            return {"any": "." in cells or w in cells, "none": False, "both": closed_both(board, w)}[single]
        if exact:
            return w in every or (exact == "both" and r in every)
        pats = by_len.get(n, ()) if not partial else \
            [s[i:i + n] for L, ps in by_len.items() if L >= n for s in ps for i in range(L - n + 1)]
        return any(takes(p, w) or (not fwd_only and takes(p, r)) for p in pats)
    res = []
    for w in words:
        if w not in memo:
            memo[w] = ok(w)
        if memo[w] and not (dedupe and w in res):
            res.append(w)
    return res


def ends_not_empty(board, words):
    """Placements whose end cells only have to be non-empty (a letter there is let through)."""
    R, C = len(board), len(board[0])

    def cell(r, c):
        return board[r][c] if 0 <= r < R and 0 <= c < C else "#"

    def fits(w):
        n = len(w)
        for r in range(R):
            for c in range(C):
                for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    if cell(r - dr, c - dc) == "." or cell(r + dr * n, c + dc * n) == ".":
                        continue
                    if all(cell(r + dr * k, c + dc * k) in (".", ch) for k, ch in enumerate(w)):
                        return True
        return False
    return [w for w in words if fits(w)]


# ---------------------------------------------------------------- (a) reference vs brute force
def rand_board(rng, R, C):
    block, filled = rng.choice((0.0, 0.1, 0.25, 0.5, 0.8)), rng.choice((0.0, 0.2, 0.5, 0.9, 1.0))
    alpha = rng.choice(("a", "ab", "abc"))
    return ["".join("#" if rng.random() < block else rng.choice(alpha) if rng.random() < filled else "."
                    for _ in range(C)) for _ in range(R)], alpha


def rand_words(rng, board, k, alpha):
    top = max(len(board), len(board[0]))
    lines = list(board) + ["".join(col) for col in zip(*board)]
    runs = [text for line in lines for _, text in runs_of(line)]
    out = []
    for _ in range(k):
        if runs and rng.random() < 0.4:  # copy a run, its empty cells filled, maybe reversed, maybe cut
            w = "".join(ch if ch != "." else rng.choice(alpha) for ch in rng.choice(runs))
            w = w[::-1] if rng.random() < 0.5 else w
            if rng.random() < 0.2 and len(w) > 1:
                w = w[1:] if rng.random() < 0.5 else w[:-1]
            out.append(w)
        elif out and rng.random() < 0.2:
            out.append(rng.choice(out))
        else:
            out.append("".join(rng.choice(alpha) for _ in range(rng.randint(1, top))))
    return out


t0 = time.time()
rng = random.Random(20182018)
n_base = n_fu = 0
for it in range(24000):
    shape = it % 6
    if shape == 4:
        R, C = (1, rng.randint(1, 12)) if rng.random() < 0.5 else (rng.randint(1, 12), 1)
    else:
        R, C = rng.randint(1, 6), rng.randint(1, 6)
    board, alpha = rand_board(rng, R, C)
    followup = shape == 5
    words = rand_words(rng, board, rng.randint(0, 14) if followup else rng.randint(1, 4), alpha)
    exp = m.brute(board, words)
    assert m.reference(board, words) == exp == model(board, words), (board, words, exp)
    for w in set(words):
        assert (m.placement(board, w) is not None) == (w in exp), (board, w)
    n_fu += followup
    n_base += not followup
print(f"(a) reference == brute force == slot model on {n_base} base-like and {n_fu} follow-up-like random inputs "
      f"(1 x n and n x 1 boards, all-black, all-letter, repeats, empty word lists); placement() agrees "
      f"({time.time() - t0:.1f}s)")

# ---------------------------------------------------------------- (b) cases, quoted wrong answers, statement
exp = {c["id"]: c["expected"] for c in m.CASES}
assert [c["id"] for c in m.CASES] == ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "F1", "F2", "F3"]
docs = {}
for c in m.CASES:
    if c["id"] in ("F1", "F3"):
        continue
    ns = {}
    exec(c["doc"], {}, ns)
    assert list(ns) == ["board", "words"], c["id"]
    b, ws = ns["board"], ns["words"]
    assert len({len(r) for r in b}) == 1 and all(set(r) <= set("#." + m.LETTERS) for r in b), c["id"]
    assert all(1 <= len(w) <= max(len(b), len(b[0])) and set(w) <= set(m.LETTERS) for w in ws), c["id"]
    docs[c["id"]] = (b, ws)
    if c["id"] == "T7":
        continue
    assert c["expected"] == m._fmt_words(m.reference(b, ws)) == m._fmt_words(m.brute(b, ws)), c["id"]
    assert ("Correct: " + c["expected"]) in c["catches"], c["id"]
assert exp["F1"].startswith(m._fmt_words(m.reference(*m.FOLLOWUP_EXAMPLE))) and m.CASES[7]["doc"] == m.FOLLOWUP_DOC
b7, w7 = docs["T7"]
assert len(b7) == 1 and len(b7[0]) == 10 ** 6 and m.reference(b7, w7) == w7[:2] and w7[1][::-1] == w7[0]
assert abs(sum(499999 - c for c in range(499999)) - 1.25e11) < 0.01e11  # T7's "about 1.25 x 10^11 steps"
M = lambda cid, **kw: model(*docs[cid], **kw)  # noqa: E731
assert M("T1", fwd_only=True) == [] and M("T1", rows_only=True) == ["cat"]
assert M("T2", partial=True) == ["at", "cat", "act"] == ends_not_empty(*docs["T2"])
assert M("T2", letters_block=True) == ["at"]
assert M("T3", letters_block=True) == [] and M("T3", fwd_only=True) == ["bat"]
assert M("T4", single="any") == ["a", "b", "z"] and M("T4", single="both") == [] == M("T4", single="none")
assert M("T4", rows_only=True) == ["b"]
assert M("T5", edge=True) == []
assert M("T6", square=True) == ["ab"] and M("T6", rows_only=True) == []
assert M("F2", exact="both") == ["pit", "tip"] and M("F2", exact="fwd") == ["tip"]
assert M("F2", dedupe=True) == ["tank", "pit", "go", "tip"]
for (b, ws), out in zip(m.EXAMPLES, (["abc", "cab"], ["aca", "aba"])):
    assert m.reference(b, ws) == out and f"Output: {m._fmt_words(out)}" in m.STATEMENT
assert model(*m.EXAMPLES[0], fwd_only=True) == ["abc"] and model(*m.EXAMPLES[1], partial=True) == ["ac", "aca", "aba"]
assert m.reference(*m.FOLLOWUP_EXAMPLE) == ["cab", "ab", "cab", "c"] and 'Output: ["cab", "ab", "cab", "c"]' in \
    m.FOLLOWUP_DOC
for text in (m.STATEMENT, m.FOLLOWUP_DOC):
    assert max(map(len, text.splitlines())) <= 92 and "\t" not in text
    for line in text.splitlines():  # the boards in the docs are the examples
        assert line.count('"') % 2 == 0, line
assert "vector<string> words_that_fit(vector<string>& board, vector<string>& words)" in m.STATEMENT
assert "vector<string> words_that_fit_dictionary(vector<string>& board, vector<string>& words)" in m.FOLLOWUP_DOC
assert statement_with_marker(m).rstrip().endswith(problems.MARKER)
rendered = cases_for_prompt(m)
assert all(f"- {c['id']} ({c['label']})" in rendered for c in m.CASES)
print("(b) case answers:", {k: v[:44] for k, v in exp.items() if k not in ("F1", "F3")})
print("    quoted wrong answers verified (T1 no reverse / rows only, T2 inside a longer slot / letter ends / letters as "
      "walls, T3, T4 any cell / both ways / no one-cell slots / rows only, T5 c + L < C, T6 n = rows, F2 hash set "
      "both ways / forwards / a set of words); examples in both docs; cases_for_prompt renders",
      len(rendered.splitlines()), "lines")

# ---------------------------------------------------------------- (c) hidden tests
t0 = time.time()
tests = m.hidden_tests()
build = time.time() - t0
labels = [t["label"] for t in tests]
assert len(set(labels)) == len(labels)
kinds = [("large " if "large" in t["label"] else "small ") + t["scope"] for t in tests]
order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
assert order == ["small base", "small followup", "large base", "large followup"], order
B = [t for t in tests if t["scope"] == "base"]
F = [t for t in tests if t["scope"] == "followup"]
LB = [t["label"] for t in B if t["label"].startswith("large")]
LF = [t["label"] for t in F if t["label"].startswith("follow-up large")]
for t in tests:
    lab, b, ws = t["label"], t["board"], t["words"]
    assert set(t) == {"label", "scope", "board", "words", "expected", "timeout", "cpp_timeout"}, lab
    assert t["timeout"] == 10 and t["cpp_timeout"] == (3 if "large" in lab else 2), lab
    if t["scope"] == "base":  # evaluator.summarize groups base results by the "random" and "large" prefixes
        assert ("large" in lab) == lab.startswith("large") and ("random" in lab) == lab.startswith("random"), lab
        assert 1 <= len(ws) <= 10, lab
    else:
        assert lab.startswith("follow-up") and ("large" in lab) == lab.startswith("follow-up large"), lab
        assert ("random" in lab) == lab.startswith("follow-up: random"), lab
        assert len(ws) <= 10 ** 5 and sum(map(len, ws)) <= 10 ** 6, lab
    R, C = len(b), len(b[0])
    assert 1 <= R * C <= 10 ** 6 and all(len(r) == C for r in b), lab
    assert all(set(r) <= set("#." + m.LETTERS) for r in b), lab
    assert all(1 <= len(w) <= max(R, C) and set(w) <= set(m.LETTERS) for w in ws), lab
    assert m.check(t["expected"], t)[0], lab
assert sum(x.startswith("random") for x in labels) == 150 and sum(x.startswith("follow-up: random") for x in labels) == 40
assert len(LB) == 4 and len(LF) == 3
for t in tests:
    if "large" not in t["label"]:
        assert t["expected"] == m.brute(t["board"], t["words"]), t["label"]
    else:  # independent of the reference: the slot model (its own run cutting, a set per length)
        assert t["expected"] == model(t["board"], t["words"]), t["label"]
again = m.hidden_tests()  # deterministic: the same tests and answers every time
assert [(t["label"], t["expected"]) for t in again] == [(t["label"], t["expected"]) for t in tests]
del again
fits_share = {t["label"]: len(t["expected"]) / len(t["words"]) for t in F if t["label"] in LF}
assert all(0.4 < v < 0.6 for v in fits_share.values()), fits_share
big = {t["label"]: t for t in tests if "large" in t["label"]}
lf1 = big[LF[0]]  # what F3 says about it
assert {len(s) for s in m.slots(lf1["board"])} == {3, 4, 5, 6, 7, 8} and abs(fits_share[LF[0]] - 0.46) < 0.01
assert sum(1 for s in m.slots(lf1["board"][-99:]) if len(s) == 8) > 0 and "." not in "".join(lf1["board"][-99:])
assert [len(big[x]["expected"]) for x in LB] == [2, 2, 3, 2]
assert big[LB[2]]["expected"][:2] == big[LB[2]]["words"][:2] and big[LB[2]]["expected"][2] == "abc"
print(f"(c) {len(B)} base + {len(F)} follow-up tests (150 random base, 40 random follow-up, {len(LB)} + {len(LF)} large) "
      f"built in {build:.2f}s; small answers == brute force, large answers == slot model; follow-up large fit shares "
      f"{[round(v, 2) for v in fits_share.values()]}")
t = next(t for t in tests if t["label"] == "reversed directions")
assert m.check(("cat", "dog"), t)[0] and m.check(iter(["cat", "dog"]), t)[0]
assert "wrong order" in m.check(["dog", "cat"], t)[1]
assert "missing 'dog', which fits (column 1, rows 0-2, bottom to top)" in m.check(["cat"], t)[1]
assert "'act' does not fit" in m.check(["cat", "dog", "act"], t)[1]
assert "returned a set" in m.check({"cat", "dog"}, t)[1] and "expected the list" in m.check(None, t)[1]
assert "expected a list of words" in m.check([True, "dog"], t)[1] and "expected the list" in m.check("catdog", t)[1]
assert "'q' is not one of the words" in m.check(["cat", "dog", "q"], t)[1]
t = next(t for t in tests if t["label"] == "the same word twice")
assert "'hi' appears 1 time(s), expected 2 (it is listed 2 times)" in m.check(["hi", "no"], t)[1]
assert "'hi' appears 3 times, expected 2" in m.check(["hi", "no", "hi", "hi"], t)[1]
t = big[LB[0]]
assert "(500,000 letters), which fits (row 0, columns 500000-999999, right to left)" in m.check(t["expected"][:1], t)[1]
t = next(t for t in tests if t["label"] == "one-letter words")
assert "which fits (column 0, row 0, alone down)" in m.check(["b"], t)[1]
print("    check(): tuples and iterators accepted; order, missing (with where it fits), extra, repeats, sets, None and "
      "non-strings reported")

# ---------------------------------------------------------------- (d) entry points
def ns_of(code):
    ns = {"__name__": "candidate"}
    exec(compile(code, "candidate.py", "exec"), ns)
    return ns


PICKS = [
    ("def can_place(board, word):\n    return True\ndef words_that_fit(board, words):\n    return 1\n"
     "def words_that_fit_dictionary(board, words):\n    return 2\n", "words_that_fit", "words_that_fit_dictionary"),
    ("class Solution:\n    def placeWordInCrossword(self, board, word):\n        return True\n"
     "    def wordsThatFit(self, board, words):\n        return 1\n"
     "    def wordsThatFitDictionary(self, board, words):\n        return 2\n",
     "Solution.wordsThatFit", "Solution.wordsThatFitDictionary"),
    ("def can_place(board, word):\n    return word == 'ok'\n", "can_place (called once per word)", None),
    ("def fits(slot, w):\n    return True\ndef solve(board, words):\n    return 1\n"
     "def solve2(board, words):\n    return 2\n", "solve", "solve2"),
    ("def get_slots(board):\n    return []\ndef filter_words(grid, dictionary):\n    return 1\n"
     "def filter_words_fast(grid, dictionary):\n    return 2\n", "filter_words", "filter_words_fast"),
    ("def collect_slots(board, out):\n    return None\ndef words_that_fit(board, words):\n    return 1\n",
     "words_that_fit", None),
    ("def words_that_fit(board, words):\n    return 1\ndef words_that_fit_dict(board, words):\n    return 2\n",
     "words_that_fit", "words_that_fit_dict"),
    ("def matches(s, w):\n    return True\ndef place(board, words):\n    return 1\n", "place", None),
    ("def crossword(b, ws):\n    return 1\n", "crossword", None),
    ("def check(board, word):\n    return True\ndef check_all(board, words):\n    return 1\n", "check_all", None),
]
for code, base, fu in PICKS:
    ns = ns_of(code)
    assert m._pick(ns, False)[1] == base, (code, m._pick(ns, False)[1])
    try:
        got = m._pick(ns, True)[1]
    except EntryNotFound:
        got = None
    assert got == fu, (code, got)
run = m.entry(ns_of(PICKS[2][0]))
assert run({"scope": "base", "board": ["."], "words": ["ok", "no", "ok"]}) == ["ok", "ok"]
CPP_LAYOUTS = [
    (r'''
bool canPlace(const vector<string>& b, const string& w) { return true; }
vector<string> wordsThatFit(vector<string>& board, vector<string>& words) { return {}; }
vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) { return {}; }
''', "wordsThatFit", "wordsThatFitDictionary"),
    (r'''
void collectSlots(const vector<string>& board, vector<string>& out) {}
vector<string> solve(vector<string>& b, vector<string>& w) { return {}; }
vector<string> solveFast(vector<string>& b, vector<string>& w) { return {}; }
''', "solve", "solveFast"),
    (r'''
vector<string> filter(vector<string> board, vector<string> words) { return {}; }
vector<string> filter2(vector<string> board, vector<string> words) { return {}; }
''', "filter", "filter2"),
    (r'''
class Solution {
public:
    bool placeWordInCrossword(vector<string>& board, string word) { return true; }
    vector<string> wordsThatFit(vector<string>& board, vector<string>& words) { return {}; }
    vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) { return {}; }
};''', "Solution().wordsThatFit", "Solution().wordsThatFitDictionary"),
    (r'''
vector<string> getSlots(const vector<string>& b) { return {}; }
vector<string> transpose(const vector<string>& b, vector<string>& out) { return {}; }
vector<string> wordsThatFit(const vector<string>& board, const vector<string>& words) { return {}; }
vector<string> wordsThatFitDict(const vector<string>& board, const vector<string>& words) { return {}; }
''', "wordsThatFit", "wordsThatFitDict"),
]
for src, base, fu in CPP_LAYOUTS:
    funcs = cpp_runner.find_functions(src)
    cb = cpp_runner._choose(funcs, m.CPP["base"], [])
    cf = cpp_runner._choose(funcs, m.CPP["followup"], [cb])
    assert (cpp_runner._call(cb), cpp_runner._call(cf)) == (base, fu), (cpp_runner._call(cb), cf and cpp_runner._call(cf))
print(f"(d) entry points: Python picks {len(PICKS)} layouts right (one-word helpers, a LeetCode class, solve2, a lone "
      f"can_place wrapped per word, slot helpers); the C++ chooser {len(CPP_LAYOUTS)} layouts (helpers, solve/solveFast, "
      f"filter/filter2, a class)")

# ---------------------------------------------------------------- (e) sample solutions through the real graders
CPP_BASE = r'''
// Checks the run starting at (r, c) in direction (dr, dc) against w, forwards and backwards.
bool matchRun(const vector<string>& b, int r, int c, int dr, int dc, const string& w) {
    int L = w.size();
    bool fwd = true, bwd = true;
    for (int k = 0; k < L; k++) {
        char ch = b[r + dr * k][c + dc * k];
        if (ch != '.' && ch != w[k]) fwd = false;
        if (ch != '.' && ch != w[L - 1 - k]) bwd = false;
        if (!fwd && !bwd) return false;
    }
    return true;
}

bool canPlace(const vector<string>& b, const string& w) {
    int R = b.size(), C = b[0].size(), L = w.size();
    for (int r = 0; r < R; r++) {
        int i = 0;
        while (i < C) {
            if (b[r][i] == '#') { i++; continue; }
            int j = i;
            while (j < C && b[r][j] != '#') j++;
            if (j - i == L && matchRun(b, r, i, 0, 1, w)) return true;
            i = j;
        }
    }
    for (int c = 0; c < C; c++) {
        int i = 0;
        while (i < R) {
            if (b[i][c] == '#') { i++; continue; }
            int j = i;
            while (j < R && b[j][c] != '#') j++;
            if (j - i == L && matchRun(b, i, c, 1, 0, w)) return true;
            i = j;
        }
    }
    return false;
}

vector<string> wordsThatFit(vector<string>& board, vector<string>& words) {
    vector<string> res;
    for (auto& w : words)
        if (canPlace(board, w)) res.push_back(w);
    return res;
}
'''
CUT_SLOTS = r'''
    int R = board.size(), C = board[0].size();
    vector<string> slots;
    for (int r = 0; r < R; r++) {
        string cur;
        for (int c = 0; c <= C; c++) {
            if (c == C || board[r][c] == '#') { if (!cur.empty()) slots.push_back(cur); cur = ""; }
            else cur += board[r][c];
        }
    }
    for (int c = 0; c < C; c++) {
        string cur;
        for (int r = 0; r <= R; r++) {
            if (r == R || board[r][c] == '#') { if (!cur.empty()) slots.push_back(cur); cur = ""; }
            else cur += board[r][c];
        }
    }
'''
GET_SLOTS = r'''
vector<string> getSlots(const vector<string>& board) {''' + CUT_SLOTS + r'''    return slots;
}
'''
CPP = {
    "cpp slots with two pointers; follow-up: a map from length to slots (correct)": CPP_BASE + r'''
// Follow-up: cut the slots once and group them by length.
vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {
    int R = board.size(), C = board[0].size();
    unordered_map<int, vector<string>> byLen;
    for (int r = 0; r < R; r++) {
        int i = 0;
        while (i < C) {
            if (board[r][i] == '#') { i++; continue; }
            int j = i;
            while (j < C && board[r][j] != '#') j++;
            byLen[j - i].push_back(board[r].substr(i, j - i));
            i = j;
        }
    }
    for (int c = 0; c < C; c++) {
        int i = 0;
        while (i < R) {
            if (board[i][c] == '#') { i++; continue; }
            string s;
            int j = i;
            while (j < R && board[j][c] != '#') s += board[j++][c];
            byLen[j - i].push_back(s);
            i = j;
        }
    }
    vector<string> res;
    for (auto& w : words) {
        auto it = byLen.find(w.size());
        if (it == byLen.end()) continue;
        int L = w.size();
        for (auto& s : it->second) {
            bool fwd = true, bwd = true;
            for (int k = 0; k < L && (fwd || bwd); k++) {
                if (s[k] != '.' && s[k] != w[k]) fwd = false;
                if (s[k] != '.' && s[k] != w[L - 1 - k]) bwd = false;
            }
            if (fwd || bwd) { res.push_back(w); break; }
        }
    }
    return res;
}
''',
    "cpp LeetCode class, ends first; follow-up: deduped length map + memo, as in SPEC (correct)": r'''
class Solution {
    bool blocked(const vector<string>& b, int r, int c) {
        return r < 0 || c < 0 || r >= (int)b.size() || c >= (int)b[0].size() || b[r][c] == '#';
    }
    bool fits(const string& slot, const string& w) {
        int L = w.size();
        bool fwd = true, bwd = true;
        for (int k = 0; k < L; k++) {
            if (slot[k] != '.' && slot[k] != w[k]) fwd = false;
            if (slot[k] != '.' && slot[k] != w[L - 1 - k]) bwd = false;
        }
        return fwd || bwd;
    }
    vector<string> slotsOf(const vector<string>& b) {
        int R = b.size(), C = b[0].size();
        vector<string> out;
        string cur;
        auto cut = [&]() { if (!cur.empty()) out.push_back(cur); cur.clear(); };
        for (int r = 0; r < R; r++) {
            for (int c = 0; c < C; c++) { if (b[r][c] == '#') cut(); else cur += b[r][c]; }
            cut();
        }
        for (int c = 0; c < C; c++) {
            for (int r = 0; r < R; r++) { if (b[r][c] == '#') cut(); else cur += b[r][c]; }
            cut();
        }
        return out;
    }
public:
    bool placeWordInCrossword(vector<string>& b, string word) {
        int R = b.size(), C = b[0].size(), L = word.size();
        int dr[4] = {0, 0, 1, -1}, dc[4] = {1, -1, 0, 0};
        for (int r = 0; r < R; r++)
            for (int c = 0; c < C; c++)
                for (int d = 0; d < 4; d++) {
                    if (!blocked(b, r - dr[d], c - dc[d])) continue;
                    int er = r + dr[d] * L, ec = c + dc[d] * L;
                    if (er < -1 || ec < -1 || er > R || ec > C || !blocked(b, er, ec)) continue;
                    bool ok = true;
                    for (int k = 0; k < L && ok; k++) {
                        char ch = b[r + dr[d] * k][c + dc[d] * k];
                        ok = ch == '.' || ch == word[k];
                    }
                    if (ok) return true;
                }
        return false;
    }
    vector<string> wordsThatFit(vector<string>& board, vector<string>& words) {
        vector<string> res;
        for (auto& w : words)
            if (placeWordInCrossword(board, w)) res.push_back(w);
        return res;
    }
    vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {
        unordered_map<int, unordered_set<string>> byLen;
        for (auto& s : slotsOf(board)) byLen[s.size()].insert(s);
        unordered_map<string, bool> seen;
        vector<string> res;
        for (auto& w : words) {
            auto it = seen.find(w);
            if (it == seen.end()) {
                bool ok = false;
                auto b = byLen.find(w.size());
                if (b != byLen.end())
                    for (auto& s : b->second) if (fits(s, w)) { ok = true; break; }
                it = seen.emplace(w, ok).first;
            }
            if (it->second) res.push_back(w);
        }
        return res;
    }
};
''',
    "cpp BUG off-by-one: c + L < C skips the slots at the right and bottom edges; no follow-up": r'''
bool matchAt(const vector<string>& b, int r, int c, int dr, int dc, const string& w) {
    for (int k = 0; k < (int)w.size(); k++) {
        char ch = b[r + dr * k][c + dc * k];
        if (ch != '.' && ch != w[k]) return false;
    }
    return true;
}

bool canPlace(const vector<string>& b, const string& w) {
    int R = b.size(), C = b[0].size(), L = w.size();
    string rw(w.rbegin(), w.rend());
    for (int r = 0; r < R; r++)
        for (int c = 0; c + L < C; c++) {                 // the cell after the word must be '#'
            if (c > 0 && b[r][c - 1] != '#') continue;
            if (b[r][c + L] != '#') continue;
            if (matchAt(b, r, c, 0, 1, w) || matchAt(b, r, c, 0, 1, rw)) return true;
        }
    for (int c = 0; c < C; c++)
        for (int r = 0; r + L < R; r++) {
            if (r > 0 && b[r - 1][c] != '#') continue;
            if (b[r + L][c] != '#') continue;
            if (matchAt(b, r, c, 1, 0, w) || matchAt(b, r, c, 1, 0, rw)) return true;
        }
    return false;
}

vector<string> wordsThatFit(vector<string>& board, vector<string>& words) {
    vector<string> res;
    for (auto& w : words)
        if (canPlace(board, w)) res.push_back(w);
    return res;
}
''',
    "cpp BUG never right to left or bottom to top, in both functions": GET_SLOTS + r'''
bool matches(const string& s, const string& w) {
    if (s.size() != w.size()) return false;
    for (int i = 0; i < (int)w.size(); i++)
        if (s[i] != '.' && s[i] != w[i]) return false;
    return true;
}

vector<string> wordsThatFit(vector<string>& board, vector<string>& words) {
    vector<string> all = getSlots(board), res;
    for (auto& w : words)
        for (auto& s : all)
            if (matches(s, w)) { res.push_back(w); break; }
    return res;
}

vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {
    unordered_map<int, vector<string>> byLen;
    for (auto& s : getSlots(board)) byLen[s.size()].push_back(s);
    vector<string> res;
    for (auto& w : words) {
        auto it = byLen.find(w.size());
        if (it == byLen.end()) continue;
        for (auto& s : it->second)
            if (matches(s, w)) { res.push_back(w); break; }
    }
    return res;
}
''',
    "cpp BUG a one-letter word fits any empty or matching cell, in both functions": GET_SLOTS + r'''
bool fits(const string& s, const string& w) {
    int L = w.size();
    bool fwd = true, bwd = true;
    for (int i = 0; i < L; i++) {
        if (s[i] != '.' && s[i] != w[i]) fwd = false;
        if (s[i] != '.' && s[i] != w[L - 1 - i]) bwd = false;
    }
    return fwd || bwd;
}

// a one-letter word just needs a free or matching cell
bool oneLetter(const vector<string>& b, char ch) {
    for (auto& row : b)
        for (char x : row)
            if (x == '.' || x == ch) return true;
    return false;
}

vector<string> wordsThatFit(vector<string>& board, vector<string>& words) {
    vector<string> all = getSlots(board), res;
    for (auto& w : words) {
        if (w.size() == 1) { if (oneLetter(board, w[0])) res.push_back(w); continue; }
        for (auto& s : all)
            if (s.size() == w.size() && fits(s, w)) { res.push_back(w); break; }
    }
    return res;
}

vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {
    unordered_map<int, vector<string>> byLen;
    for (auto& s : getSlots(board)) byLen[s.size()].push_back(s);
    bool seen[26] = {}, anyEmpty = false;
    for (auto& row : board)
        for (char x : row) { if (x == '.') anyEmpty = true; else if (x != '#') seen[x - 'a'] = true; }
    vector<string> res;
    for (auto& w : words) {
        if (w.size() == 1) { if (anyEmpty || seen[w[0] - 'a']) res.push_back(w); continue; }
        auto it = byLen.find(w.size());
        if (it == byLen.end()) continue;
        for (auto& s : it->second)
            if (fits(s, w)) { res.push_back(w); break; }
    }
    return res;
}
''',
    "cpp BUG O(R x C x L): match from every cell, check the ends afterwards; follow-up loops it": r'''
bool canPlace(const vector<string>& b, const string& w) {
    int R = b.size(), C = b[0].size(), L = w.size();
    int dr[4] = {0, 0, 1, -1}, dc[4] = {1, -1, 0, 0};
    for (int r = 0; r < R; r++)
        for (int c = 0; c < C; c++)
            for (int d = 0; d < 4; d++) {
                int lr = r + dr[d] * (L - 1), lc = c + dc[d] * (L - 1);
                if (lr < 0 || lr >= R || lc < 0 || lc >= C) continue;
                bool ok = true;
                for (int k = 0; k < L && ok; k++) {
                    char ch = b[r + dr[d] * k][c + dc[d] * k];
                    if (ch == '#' || (ch != '.' && ch != w[k])) ok = false;
                }
                if (!ok) continue;
                int pr = r - dr[d], pc = c - dc[d], nr = lr + dr[d], nc = lc + dc[d];
                bool before = pr < 0 || pr >= R || pc < 0 || pc >= C || b[pr][pc] == '#';
                bool after = nr < 0 || nr >= R || nc < 0 || nc >= C || b[nr][nc] == '#';
                if (before && after) return true;
            }
    return false;
}

vector<string> wordsThatFit(vector<string>& board, vector<string>& words) {
    vector<string> res;
    for (auto& w : words)
        if (canPlace(board, w)) res.push_back(w);
    return res;
}

vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {
    return wordsThatFit(board, words);
}
''',
    "cpp BUG follow-up: a hash set of the slots both ways (exact matches only)": CPP_BASE + r'''
vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {''' + CUT_SLOTS + r'''
    unordered_set<string> known;
    for (auto& s : slots) { known.insert(s); known.insert(string(s.rbegin(), s.rend())); }
    vector<string> res;
    for (auto& w : words)
        if (known.count(w)) res.push_back(w);
    return res;
}
''',
    "cpp BUG follow-up: the one-word check for every word (rescans the board)": CPP_BASE + r'''
vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {
    vector<string> res;
    for (auto& w : words)
        if (canPlace(board, w)) res.push_back(w);
    return res;
}
''',
    "cpp BUG follow-up: all the slots in one list, scanned for every word": CPP_BASE + r'''
vector<string> wordsThatFitDictionary(vector<string>& board, vector<string>& words) {''' + CUT_SLOTS + r'''
    vector<string> res;
    for (auto& w : words) {
        int L = w.size();
        for (auto& s : slots) {
            if ((int)s.size() != L) continue;
            bool fwd = true, bwd = true;
            for (int k = 0; k < L; k++) {
                if (s[k] != '.' && s[k] != w[k]) fwd = false;
                if (s[k] != '.' && s[k] != w[L - 1 - k]) bwd = false;
            }
            if (fwd || bwd) { res.push_back(w); break; }
        }
    }
    return res;
}
''',
}

PY = {
    "py slots + length map (correct)": '''
from collections import defaultdict


def get_slots(board):
    out = []
    for row in board:
        out += [s for s in row.split("#") if s]
    for col in zip(*board):
        out += [s for s in "".join(col).split("#") if s]
    return out


def fits(slot, w):
    fwd = all(c == "." or c == x for c, x in zip(slot, w))
    return fwd or all(c == "." or c == x for c, x in zip(slot, reversed(w)))


def words_that_fit(board, words):
    slots = get_slots(board)
    return [w for w in words if any(len(s) == len(w) and fits(s, w) for s in slots)]


def words_that_fit_dictionary(board, words):
    by_len = defaultdict(set)
    for s in get_slots(board):
        by_len[len(s)].add(s)
    memo = {}
    out = []
    for w in words:
        if w not in memo:
            memo[w] = any(fits(s, w) for s in by_len.get(len(w), ()))
        if memo[w]:
            out.append(w)
    return out
''',
    "py BUG LeetCode class without the reverse check": '''
class Solution:
    def slots(self, board):
        out = []
        for row in board:
            out += [s for s in row.split("#") if s]
        for col in zip(*board):
            out += [s for s in "".join(col).split("#") if s]
        return out

    def placeWordInCrossword(self, board, word):
        for s in self.slots(board):
            if len(s) == len(word) and all(c == "." or c == x for c, x in zip(s, word)):
                return True
        return False

    def wordsThatFit(self, board, words):
        return [w for w in words if self.placeWordInCrossword(board, w)]

    def wordsThatFitDictionary(self, board, words):
        by_len = {}
        for s in self.slots(board):
            by_len.setdefault(len(s), set()).add(s)
        return [w for w in words if any(all(c == "." or c == x for c, x in zip(s, w)) for s in by_len.get(len(w), ()))]
''',
    "py only a one-word can_place, cell by cell with the ends first (wrapped per word); no follow-up": '''
def can_place(board, word):
    R, C, L = len(board), len(board[0]), len(word)

    def cell(r, c):
        return board[r][c] if 0 <= r < R and 0 <= c < C else "#"
    for r in range(R):
        for c in range(C):
            for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                if cell(r - dr, c - dc) != "#" or cell(r + dr * L, c + dc * L) != "#":
                    continue
                if all(cell(r + dr * k, c + dc * k) in (".", ch) for k, ch in enumerate(word)):
                    return True
    return False
''',
}

t0 = time.time()
FU = {t["label"] for t in F}
TL = {c["id"]: c["label"] for c in m.CASES}


def model_fails(ts, **kw):
    return {t["label"] for t in ts if model(t["board"], t["words"], **kw) != t["expected"]}


EDGE = model_fails(B, edge=True)
NOREV_B, NOREV_F = model_fails(B, fwd_only=True), model_fails(F, fwd_only=True)
ANY_B, ANY_F = model_fails(B, single="any"), model_fails(F, single="any")
EXACT_F = model_fails(F, exact="both")
# the models hit what each trap is meant to catch
assert {TL["T5"], LB[0], LB[1], LB[3]} <= EDGE and LB[2] not in EDGE
assert {TL["T1"], TL["T3"], LB[0], LB[1], LB[2]} <= NOREV_B and set(LF) <= NOREV_F and LB[3] not in NOREV_B
assert TL["T4"] in ANY_B and LB[3] in ANY_B and "follow-up: one-letter words" in ANY_F
assert LF[0] in ANY_F and not {LF[1], LF[2]} & ANY_F  # the puzzle has no one-cell slot; the lines have empty cells
assert {TL["F2"], *LF} <= EXACT_F and "follow-up: only full slots" not in EXACT_F
print(f"(e) bug models: edge {len(EDGE)} | no reverse {len(NOREV_B)} + {len(NOREV_F)} | one-letter "
      f"{len(ANY_B)} + {len(ANY_F)} | exact set {len(EXACT_F)} ({time.time() - t0:.1f}s)")
LARGE_MS = 1500  # "within time": the correct solutions take at most half the 3 s limit on every large test
EXPECT = {
    "cpp slots with two pointers; follow-up: a map from length to slots (correct)": {"all_pass": True},
    "cpp LeetCode class, ends first; follow-up: deduped length map + memo, as in SPEC (correct)": {"all_pass": True},
    "cpp BUG off-by-one: c + L < C skips the slots at the right and bottom edges; no follow-up": {
        "only_base": EDGE, "only_fu": FU, "detail": {"follow-up: example": "no follow-up function"}},
    "cpp BUG never right to left or bottom to top, in both functions": {"only_base": NOREV_B, "only_fu": NOREV_F},
    "cpp BUG a one-letter word fits any empty or matching cell, in both functions": {
        "only_base": ANY_B, "only_fu": ANY_F, "detail": {TL["T4"]: "'z' does not fit"}},
    "cpp BUG O(R x C x L): match from every cell, check the ends afterwards; follow-up loops it": {
        "only_base": set(LB[:2]), "only_fu": set(LF), "min_timeouts": 3,
        "detail": {LB[0]: "timed out", LF[0]: "timed out", LF[2]: "not run"}},
    "cpp BUG follow-up: a hash set of the slots both ways (exact matches only)": {"only_base": set(),
                                                                                  "only_fu": EXACT_F},
    "cpp BUG follow-up: the one-word check for every word (rescans the board)": {
        "only_base": set(), "only_fu": set(LF), "min_timeouts": 3},
    "cpp BUG follow-up: all the slots in one list, scanned for every word": {  # ~4 s on the puzzle, ~20 s on the lines
        "only_base": set(), "only_fu": (set(LF[1:]), set(LF)), "min_timeouts": 2},
    "py slots + length map (correct)": {"all_pass": True},
    "py BUG LeetCode class without the reverse check": {"only_base": NOREV_B, "only_fu": NOREV_F},
    "py only a one-word can_place, cell by cell with the ends first (wrapped per word); no follow-up": {
        "only_base": set(), "only_fu": FU, "entry": "can_place (called once per word)",
        "detail": {"follow-up: example": "no follow-up function (words_that_fit_dictionary)"}},
}


def run_python(src):
    """harness.py in a subprocess, as evaluator.run_hidden_tests does, with dsa03 added to problems.IDS first."""
    path = SCRATCH / "candidate.py"
    path.write_text(src)
    code = ("import sys; sys.path.insert(0, %r); import problems; problems.IDS.append('dsa03'); "
            "sys.argv = ['harness.py', 'dsa03', %r]; import harness; harness.main()") % (str(ROOT), str(path))
    p = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=900, cwd=str(ROOT))
    lines = [ln for ln in p.stdout.strip().splitlines() if ln.startswith("{")]
    if not lines:
        return {"error": "test runner crashed: " + (p.stderr.strip()[-400:] or "no output")}
    return json.loads(lines[-1])


def verify(name, raw):
    want = EXPECT[name]
    res = raw.get("results") or []
    if not res:
        return [f"no results ({raw.get('error')})"]
    fails = {r["label"] for r in res if not r["passed"]}
    fb = {r["label"] for r in res if not r["passed"] and r["scope"] == "base"}
    ff = fails - fb
    det = {r["label"]: r.get("detail", "") for r in res}
    out = []
    if len(res) != len(tests):
        out.append(f"{len(res)} results for {len(tests)} tests")
    if want.get("all_pass") and fails:
        out.append(f"{len(fails)} failures, e.g. {[(x, det[x][:70]) for x in sorted(fails)[:3]]}")
    if want.get("all_pass"):
        slow = [(r["label"][:40], r["ms"]) for r in res if "large" in r["label"] and r["ms"] > LARGE_MS]
        risky = [(x, ms) for x, ms in slow if ms > 2400]  # above 80% of the 3 s limit grading could time out
        if risky:
            out.append(f"large tests too close to the 3 s limit: {risky}")
        elif slow:  # wall-clock times swing with machine load: only a warning
            print(f"      warning (busy machine?): large tests over {LARGE_MS} ms: {slow}")
    for key, got in (("only_base", fb), ("only_fu", ff)):
        if key in want:
            lo, hi = want[key] if isinstance(want[key], tuple) else (want[key], want[key])
            extra, missing = got - hi, lo - got
            if extra:
                out.append(f"{key}: unexpected failures {[(x, det[x][:60]) for x in sorted(extra)[:4]]}")
            if missing:
                out.append(f"{key}: should fail {sorted(missing)[:4]}")
    out += [f"{x}: detail {det.get(x)!r} lacks {w!r}" for x, w in want.get("detail", {}).items()
            if w not in det.get(x, "")]
    n_to = sum("timed out" in d for d in det.values())
    if n_to < want.get("min_timeouts", 0):
        out.append(f"{n_to} timeouts, expected at least {want['min_timeouts']}")
    if "entry" in want and raw.get("entry") != want["entry"]:
        out.append(f"entry {raw.get('entry')!r}, expected {want['entry']!r}")
    return out


def show(name, raw):
    s = evaluator.summarize(raw)
    print(f"  {name}\n    entry={s.get('entry')} base {s.get('base_passed')}/{s.get('base_total')}, follow-up "
          f"{s.get('followup_passed')}/{s.get('followup_total')}, random fails {s.get('failed_random_count')}"
          + (f", error={s['error']}" if s.get("error") else ""))
    for r in s.get("failed_named", [])[:3]:
        print(f"    FAIL {r['label'][:44]}: {r.get('detail', '')[:100]}")
    for r in [r for r in s.get("followup_results", []) if not r["passed"] and "large" not in r["label"]][:2]:
        print(f"    FOLLOW-UP FAIL {r['label'][:40]}: {r.get('detail', '')[:90]}")
    for r in s.get("large", []) + [r for r in s.get("followup_results", []) if "large" in r["label"]]:
        print(f"    {'ok  ' if r['passed'] else 'FAIL'} {r.get('ms'):5} ms {r['label'][:58]}: {r.get('detail', '')[:44]}")


RESULTS = {}
for name, src in list(CPP.items()) + list(PY.items()):
    if ONLY and not any(o in name for o in ONLY):
        continue
    t0 = time.time()
    if name.startswith("cpp"):
        raw = cpp_runner.run("dsa03", src)
        if not raw.get("compiled"):
            print(name, "DID NOT COMPILE:", raw.get("error"))
            PROBLEMS.append((name, ["did not compile"]))
            continue
    else:
        raw = run_python(src)
    RESULTS[name] = raw
    show(name, raw)
    bad = verify(name, raw)
    print(f"    => {'as expected' if not bad else 'PROBLEM: ' + '; '.join(bad)} ({time.time() - t0:.1f}s)")
    if bad:
        PROBLEMS.append((name, bad))

# ---------------------------------------------------------------- (f) end to end, (g) prompt renderers
if not ONLY:
    def doc_with(code):
        text = statement_with_marker(m)
        cut = text.index(evaluator.MARKER)
        blocks = "".join(f">>> Test case {c['id']} (from interviewer) >>>\n{c['doc']}\n<<< end of test case <<<\n"
                         for c in m.CASES if c["id"] in ("T4", "F1"))
        return text[:cut] + blocks + text[cut:] + code
    saved = evaluator.run_hidden_tests
    evaluator.run_hidden_tests = lambda pid, src: run_python(src)  # the harness subprocess needs the id too
    try:
        for lang, src in (("C++", CPP["cpp slots with two pointers; follow-up: a map from length to slots (correct)"]),
                          ("Python", PY["py slots + length map (correct)"])):
            info = evaluator.run_tests_for({"problem": "dsa03"}, doc_with(src))
            ok = (info["language"] == lang and info.get("executed") and info["base_passed"] == info["base_total"]
                  and info["followup_passed"] == info["followup_total"] == len(F) and len(info["large"]) == len(LB))
            meta = {"problem": "dsa03", "level": "L4", "persona": server.PERSONAS[0], "session_id": "validate"}
            grading = evaluator.build_prompt(meta, {"transcript": [], "events": [], "snapshots": []}, info)
            ok = ok and m.SPEC in grading and "Large test 'large: one row of 1,000,000 cells" in grading
            print(f"(f) end to end ({lang}): language={info['language']} entry={info.get('entry')} base "
                  f"{info.get('base_passed')}/{info.get('base_total')} follow-up {info.get('followup_passed')}/"
                  f"{info.get('followup_total')}; grading prompt {len(grading):,} chars =>",
                  "as expected" if ok else "PROBLEM")
            if not ok:
                PROBLEMS.append((f"end to end {lang}", [str(info.get("reason") or info.get("error"))]))
    finally:
        evaluator.run_hidden_tests = saved

    meta = {"session_id": "validate-dsa03", "level": "L4", "problem": "dsa03", "persona": server.PERSONAS[0],
            "kind": "coding"}
    text = server.build_prompt(meta)
    claude, agent, setup = server.build_claude_prompt(meta), server.agent_prompt(meta), server.setup_message(meta)
    sys_text = setup["systemInstruction"]["parts"][0]["text"]
    checks = {"no {{placeholders}} left": "{{" not in text and "}}" not in text,
              "statement, SPEC and cases in the prompt": all(x in text for x in (m.STATEMENT, m.SPEC, rendered)),
              "title in the prompt": m.TITLE in text, "Claude and agent prompts": m.SPEC in claude and m.SPEC in agent,
              "Gemini setup message": sys_text == text, "catalog entry": any(c["id"] == "dsa03" and
                                                                            c["title"] == m.TITLE and c["kind"] ==
                                                                            "coding" for c in problems.catalog())}
    bad = [k for k, v in checks.items() if not v]
    print(f"(g) server.build_prompt {len(text):,} chars, build_claude_prompt {len(claude):,}, agent_prompt "
          f"{len(agent):,}, setup_message ok; statement_with_marker {len(statement_with_marker(get('dsa03'))):,} chars "
          "=>", "as expected" if not bad else f"PROBLEM: {bad}")
    if bad:
        PROBLEMS.append(("prompts", bad))

shutil.rmtree(SCRATCH, ignore_errors=True)
print("\nSUMMARY:", "all checks passed" if not PROBLEMS else f"{len(PROBLEMS)} problem(s): {PROBLEMS}")
sys.exit(1 if PROBLEMS else 0)

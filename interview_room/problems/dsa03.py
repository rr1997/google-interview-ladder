"""Crossword assistant. Day 3 (Strings, Matrix & Simulation) of the 30-day interview sheet: LeetCode 2018 "Check if
Word Can Be Placed In Crossword", reported in two Google L4 loops in 2024. An L4 onsite, round 1
(leetcode.com/discuss/post/5387760, posted June 2024; Hire, then an offer): "Question: check-if-word-can-be-placed-in-
crossword. Solved this using 2 pointer approach. We had some discussions around the time complexity, the interviewer
seemed satisfied by my answers. Follow-up: If there was a list of strings in the input and you had to filter out the
strings that can be placed. I used streams to utilise the already created method to filter words from the input
list." A SWE III (L4) virtual onsite in July 2024 (leetcode.com/discuss/post/5776588): "Crossword Puzzle (LC 2018),
was not able to come up with optimal solution and not all edge cases were covered - No Hire (It led to my
rejection)". The same question was a Google phone screen in 2021 (leetcode.com/discuss/post/1349302, "Crossword
search": only left to right and top to bottom; "a" fits nowhere on an empty 2 x 2 board; the candidate's brute force
from every cell turned out to be O(r * c)) and again in an EU phone screen in Oct 2024 (post 5983263, "asked exactly
this question", through a grid interface). This room's version writes an empty cell as '.' (LeetCode uses ' ') and asks
for the list of words from the start: the hidden C++ tests can pass strings only as a vector<string>, so the real
round's follow-up is part of the base here. The app story, the dictionary-sized follow-up, the traps and the rest are
this room's."""
import inspect
import random
from collections import Counter

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "dsa03"
TITLE = "Crossword assistant"
LEVELS = ["L4"]
TOPIC = "Strings and matrix"
SOURCE = ("30-day interview sheet, Day 3: LeetCode 2018, Google L4 onsite (leetcode.com/discuss/post/5387760, posted "
          "June 2024: Hire, offer; follow-up: filter a list of words) and Google SWE III onsite, July 2024 "
          "(leetcode.com/discuss/post/5776588: No Hire); the same question in Google phone screens "
          "(leetcode.com/discuss/post/1349302, 2021; leetcode.com/discuss/post/5983263, Oct 2024)")

STATEMENT = """Problem: Crossword assistant

A crossword app keeps the puzzle as a grid of rows, all of the same length. Each cell is
'#' (a black cell), '.' (an empty cell) or a lowercase letter the player has filled in.
The player types a few candidate answers; the app shows the ones that can be placed.

A word can be placed horizontally (left to right or right to left) or vertically (top to
bottom or bottom to top) if:
- none of its letters is on a '#' cell,
- each letter is on an empty cell or on a cell that already holds that same letter,
- the cell just before its first letter and the cell just after its last letter (in its
  direction) are '#' or outside the grid: no empty cell or letter may touch either end.

Return the words that can be placed, in their original order (a word listed twice that
fits is returned twice). Each word is checked on its own; the board does not change.

Example 1: board = ["#.#",
                    "..#",
                    "#c."]
           words = ["abc", "cab", "abd"]
Output: ["abc", "cab"]   ("abc" top to bottom in the middle column, "cab" bottom to top
                          in it; "abd" would need a "c" at one end)

Example 2: board = [".#a",
                    ".#c",
                    ".#a"]
           words = ["ac", "aca", "aba"]
Output: ["aca", "aba"]   ("ac" fits nowhere: it would always touch a cell above or below)

Constraints: 1 <= rows * cols <= 10^6; 1 to 10 words; each word has 1 to
max(rows, cols) lowercase letters.

Implement: words_that_fit(board, words) -> list of words
C++: vector<string> words_that_fit(vector<string>& board, vector<string>& words)"""

EXAMPLES = [(["#.#", "..#", "#c."], ["abc", "cab", "abd"]), ([".#a", ".#c", ".#a"], ["ac", "aca", "aba"])]

FOLLOWUP_DOC = """FOLLOW-UP: the assistant now suggests answers from a whole dictionary: words has up to
10^5 words with up to 10^6 letters in total (the board is still up to 10^6 cells), so
checking every word against the whole board would take about 10^11 steps. Return the
words that can be placed, in their original order (repeats included).

Example: board = ["#.#",
                  "..#",
                  "#c."]
         words = ["cab", "ab", "abd", "cab", "c"]
Output: ["cab", "ab", "cab", "c"]

Write it as a new function: words_that_fit_dictionary(board, words) -> list of words
C++: vector<string> words_that_fit_dictionary(vector<string>& board, vector<string>& words)"""

FOLLOWUP_EXAMPLE = (["#.#", "..#", "#c."], ["cab", "ab", "abd", "cab", "c"])
LETTERS = "abcdefghijklmnopqrstuvwxyz"
FOLLOW_KEYS = ("dict", "lexicon", "vocab", "fast", "many", "bulk", "batch", "large", "big", "follow", "index",
               "quick", "scale")
MAIN_KEYS = ("word", "fit", "place", "filter", "cross", "solve", "check", "valid")
HELPER_KEYS = ("slot", "collect", "extract", "transpose", "column", "split", "print", "show", "debug", "dump")
BASE_NAMES = {"wordsthatfit", "fittingwords", "filterwords", "placeablewords", "canplacewords", "wordsthatcanbeplaced",
              "fitwords", "placewords", "checkwords", "filter", "solve", "solution"}
FOLLOWUP_NAMES = {"wordsthatfitdictionary", "dictionarywordsthatfit", "fitdictionary", "filterdictionary",
                  "wordsthatfitfast", "wordsthatfitmany", "dictionarywords", "wordsthatfitdict"}
# Second parameter names that mean "one word" (a helper like can_place(board, word)) or "a list of words".
SINGLE_PARAMS = {"w", "s", "word", "target", "candidate", "cand", "answer", "guess", "string", "str", "x", "t", "q",
                 "query", "pattern", "p", "key", "needle", "text"}
LIST_PARAMS = {"words", "wordlist", "word_list", "lst", "arr", "array", "dictionary", "dict_words", "candidates",
               "answers", "guesses", "queries", "vocab", "lexicon", "ws", "strings", "strs", "items", "l", "d"}


def slots(board):
    """Every slot: a maximal run of non-'#' cells, along each row (left to right) and down each column."""
    out = [s for row in board for s in row.split("#") if s]
    out += [s for col in zip(*board) for s in "".join(col).split("#") if s]
    return out


def _takes(slot, word):
    """slot (same length as word) takes word as written: each cell is '.' or holds that letter."""
    return all(c == "." or c == w for c, w in zip(slot, word))


def reference(board, words):
    """Cut the slots once and group them by length (distinct patterns only). A word can be placed if a slot of its
    length takes it forwards or backwards: an empty slot takes every word of its length, a full slot only its own
    letters (either way), and the partly filled ones are compared cell by cell. Repeated words are checked once."""
    by_len = {}
    for s in slots(board):
        by_len.setdefault(len(s), set()).add(s)
    blank = {n for n, pats in by_len.items() if "." * n in pats}
    full = {p for pats in by_len.values() for p in pats if "." not in p}
    part = {n: [p for p in pats if "." in p] for n, pats in by_len.items() if n not in blank}
    seen = {}
    for w in words:
        if w not in seen:
            r = w[::-1]
            seen[w] = (len(w) in blank or w in full or r in full
                       or any(_takes(p, w) or _takes(p, r) for p in part.get(len(w), ())))
    return [w for w in words if seen[w]]


def brute(board, words):
    """Independent check for small boards: every cell as the first letter, in all four directions, cell by cell."""
    R, C = len(board), len(board[0])

    def cell(r, c):
        return board[r][c] if 0 <= r < R and 0 <= c < C else "#"

    def fits(w):
        n = len(w)
        for r in range(R):
            for c in range(C):
                for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    if cell(r - dr, c - dc) != "#" or cell(r + dr * n, c + dc * n) != "#":
                        continue
                    if all(cell(r + dr * k, c + dc * k) in (".", ch) for k, ch in enumerate(w)):
                        return True
        return False
    return [w for w in words if fits(w)]


def placement(board, word):
    """One place where word can be placed, as text (for check() messages), or None."""
    n, rev = len(word), word[::-1]
    for kind, lines in (("row", board), ("column", ("".join(col) for col in zip(*board)))):
        for idx, line in enumerate(lines):
            i = 0
            for seg in line.split("#"):
                if len(seg) == n and (_takes(seg, word) or _takes(seg, rev)):
                    fwd = _takes(seg, word)
                    if n == 1:
                        return f"{kind} {idx}, {'column' if kind == 'row' else 'row'} {i}, alone " \
                               f"{'across' if kind == 'row' else 'down'}"
                    way = ("left to right" if fwd else "right to left") if kind == "row" else \
                        ("top to bottom" if fwd else "bottom to top")
                    return f"{kind} {idx}, {'columns' if kind == 'row' else 'rows'} {i}-{i + n - 1}, {way}"
                i += len(seg) + 1
    return None


def _w(w):
    return repr(w) if len(w) <= 16 else f"'{w[:6]}...{w[-3:]}' ({len(w):,} letters)"


def _show(ws, limit=8):
    return "[" + ", ".join(map(_w, ws[:limit])) + (f", ... ({len(ws)} words)" if len(ws) > limit else "") + "]"


def _fmt_board(board):
    return "board = [" + (",\n" + " " * 9).join(f'"{row}"' for row in board) + "]"


def _fmt_words(words):
    return "[" + ", ".join(f'"{w}"' for w in words) + "]"


def _case(cid, label, board, words, catches):
    return {"id": cid, "label": label, "expected": _fmt_words(reference(board, words)), "catches": catches,
            "doc": f"{_fmt_board(board)}\nwords = {_fmt_words(words)}"}


CASES = [
    _case("T1", "reversed directions", ["t.c", "#.#", "#d#"], ["cat", "dog", "act"],
          'trying only left to right and top to bottom: "cat" fits only right to left in row 0 and "dog" only '
          'bottom to top in column 1 (gives []); checking only the rows gives ["cat"]. "act" fits neither way. '
          'Correct: ["cat", "dog"]'),
    _case("T2", "the word must fill its slot", ["#..t#"], ["at", "cat", "act"],
          'placing a word inside a longer slot: "at" fits two of the three cells, but then an empty cell or the '
          '"t" touches one of its ends. Not checking the cells around the word (or checking only that they are '
          'not empty, so a letter is allowed) gives ["at", "cat", "act"]; treating letters as walls splits the '
          'slot and gives ["at"]. Correct: ["cat", "act"]'),
    _case("T3", "letters inside a slot", ["b.t"], ["bat", "bad", "tub"],
          'treating the filled cells as walls (only runs of empty cells as slots) gives []; letters must match, '
          'so "bad" does not fit; "tub" fits right to left (gives ["bat"] without the reverse check). Correct: '
          '["bat", "tub"]'),
    _case("T4", "one-letter words", ["a.", "#b"], ["a", "b", "z"],
          'a one-letter word still needs "#" or the border on both sides in one direction: "a" fits only down '
          '(column 0), "b" only across (row 1), and "z" fits nowhere although (0, 1) is empty. Accepting any '
          'empty or matching cell gives ["a", "b", "z"]; requiring both directions closed, or skipping slots of '
          'one cell, gives []; checking only the rows gives ["b"]. Correct: ["a", "b"]'),
    _case("T5", "slots at the right and bottom edges", ["##.t", "#a##", "#.##"], ["it", "an", "ox"],
          'an off-by-one bound such as c + L < C (or r + L < R) skips every slot that ends at the last column or '
          'row: "it" fits only in row 0 at the right edge and "an" only in column 1 at the bottom (gives []). '
          'C++: reading board[r][c + L] with no bounds check reads the \'\\0\' after the last column (not "#", '
          'so the slot is rejected the same way), and board[r + L] past the last row is undefined behaviour. '
          'Correct: ["it", "an"]'),
    _case("T6", "a board wider than tall", ["#a#ox.", "#b#.#y"], ["my", "on", "ab", "boy"],
          'using the number of rows for both sizes (n = board.size() for the columns too) stops at column 1: '
          '"my" (column 5, top to bottom) and "on" (column 3) are lost (gives ["ab"]); checking only the rows '
          'gives []. "boy" would need the "o" of row 0. Correct: ["my", "on", "ab"]'),
    {"id": "T7", "label": "a row of a million cells",
     "expected": 'the first two words ("z" + "a" * 499999 fits right to left)',
     "catches": 'matching letters from every cell before checking the ends of the slot: from each of the first '
                '500,000 cells the match runs over up to 500,000 empty cells before it reaches the "#", about '
                '1.25 x 10^11 steps per word (O(R x C x L)); cutting a substring at every cell is just as slow. '
                'Scanning whole slots is O(R x C) per word',
     "doc": 'board = ["." * 499999 + "#" + "." * 499999 + "z"]\n'
            'words = ["a" * 499999 + "z", "z" + "a" * 499999, "a" * 500000, "b" * 499998]'},
    {"id": "F1", "label": "the follow-up statement", "expected": '["cab", "ab", "cab", "c"] for the example',
     "catches": "use this to give the follow-up: it pastes the dictionary version into the doc", "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: empty cells match any letter", ["tan.", "i###", "p#.."],
          ["tank", "pit", "tan", "go", "tank", "tip"],
          'putting the slots in a hash set and looking each word (and its reverse) up only works for full slots: '
          'it finds "pit" (column 0 read bottom to top) and "tip" but misses "tank" (row 0 ends in an empty cell) '
          'and "go" (the empty slot in row 2) (gives ["pit", "tip"]; without the reverse lookup ["tip"]). A set '
          'of words drops the second "tank". "tan" fits nowhere: the only 3-cell slot holds "tip". Correct: '
          '["tank", "pit", "go", "tank", "tip"]'),
    {"id": "F3", "label": "follow-up: 100,000 words",
     "expected": "about 46% of them: every word of 3 to 7 letters (empty slots of those lengths), and the 8-letter "
                 "words that match a complete slot; nothing has 1, 2 or 9 to 12 cells",
     "catches": "reusing the one-word check for each word rescans the board every time: 10^5 words x 10^6 cells = "
                "10^11 steps; keeping all the slots in one list and scanning it for every word is 10^5 words x "
                "2.5 x 10^5 slots. Cut the slots once (O(R x C)) and group them by length: a word looks only at "
                "slots of its own length (none for most of the words that do not fit), and an empty slot of that "
                "length takes it at once",
     "doc": "board = a 1,000 x 1,000 puzzle in progress: empty blocks of 3 to 7 cells between black lines, and 20 "
            "complete blocks with a side of 8 letters\nwords = 100,000 dictionary words of 1 to 12 letters"},
]

SPEC = """Clarifications (reveal only when asked):
- board has R rows of C cells, all rows the same length, 1 <= R x C <= 10^6 (R or C can be 1: a single row of
  10^6 cells is allowed). Each cell is '#', '.' (empty) or a lowercase letter. LeetCode 2018 writes an empty cell
  as ' '; this room uses '.' so that boards paste cleanly.
- words has 1 to 10 words (follow-up: up to 10^5 words with 10^6 letters in total). Each word has 1 to max(R, C)
  lowercase letters. Words can repeat.
- Only the four straight directions: left to right, right to left, top to bottom, bottom to top. No diagonals, no
  turns. (The 2021 phone-screen version allowed only left to right and top to bottom; here all four, as LeetCode.)
- The word must fill a whole run of non-'#' cells: the cell before its first letter and the cell after its last
  letter (in its direction) must be '#' or outside the board. A letter there blocks it too, not only an empty cell.
- Letters on the board stay: the word may use a cell with a letter only if it has that same letter there. A slot that
  is already full takes exactly the word written in it (either way round).
- A one-letter word needs one cell with '#' or the border on both sides in one direction (left and right, or above
  and below).
- Return the words that can be placed, in input order, repeats included. The board does not change between words:
  do not write into it (or restore it). Returning a new list is expected.
Key insight: a placement starts right after '#' or the border, ends right before '#' or the border, and contains no
'#', so it covers exactly one SLOT: a maximal run of non-'#' cells along a row or a column. Cut every row and every
column at its '#' cells; a word can be placed iff some slot has exactly its length and takes it forwards or
backwards ('.' takes any letter, a letter only itself). Each cell is in one horizontal and one vertical slot, so all
the slots together have at most 2RC cells: O(R x C) time per word, O(1) extra space when scanning in place (O(R x C)
when the slots are copied into strings). With at most 10 words that is at most 2 x 10^7 cell visits.
Reference approaches:
- Two pointers along each row (the real candidate's "2 pointer approach"): i at a non-'#' cell, j at the next '#' or
  the end; if j - i == L, compare forwards and backwards in one loop; then i = j. Same down each column (or
  transpose the board once). O(R x C) per word.
- Cell by cell with the ends FIRST: for each cell and each of the 4 directions, require '#'/border just before it
  and '#'/border L cells on, then compare the L letters. Only slot ends pass the first test, so it is also O(R x C)
  per word. Fine.
- Brute force, matching first: from every cell and direction compare the L letters, and check the two end cells
  only afterwards (or cut a substring at every cell). Correct but O(R x C x L): a 10^6-cell row with a
  500,000-letter word is about 10^11 steps (T7; the hidden tests time it out). Fine as a first idea; then ask where
  a placement can start.
C++ reference (the base; fits() and slotsOf() are reused in the follow-up):
  bool fits(const string& slot, const string& w) {          // same length; '.' takes any letter
      int L = w.size();
      bool fwd = true, bwd = true;
      for (int k = 0; k < L; k++) {
          if (slot[k] != '.' && slot[k] != w[k]) fwd = false;
          if (slot[k] != '.' && slot[k] != w[L - 1 - k]) bwd = false;
      }
      return fwd || bwd;
  }
  vector<string> slotsOf(const vector<string>& b) {          // every maximal run of non-'#' cells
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
  vector<string> words_that_fit(vector<string>& board, vector<string>& words) {
      vector<string> all = slotsOf(board), res;
      for (auto& w : words)
          for (auto& s : all)
              if (s.size() == w.size() && fits(s, w)) { res.push_back(w); break; }
      return res;
  }
  O(R x C) to cut the slots, then O(number of slots + cells of the slots of length L) per word.
Worked dry run (example 1, board ["#.#", "..#", "#c."]): row slots "." (row 0, column 1), ".." (row 1, columns 0-1),
"c." (row 2, columns 1-2); column slots "." (column 0, row 1), "..c" (column 1, rows 0-2), "." (column 2, row 2).
"abc": the only slot of length 3 is "..c"; forwards a/. b/. c/c all match: placed top to bottom. "cab": forwards c/.
a/. b/c fails; backwards (the word read from its end: b, a, c) b/. a/. c/c matches: placed bottom to top, its "c" on
the "c". "abd": forwards d/c fails, backwards a/c fails, no other slot of length 3: not placed. Output ["abc", "cab"].
Traps to grill (paste the cases with --case):
- T1 reversed directions: no reverse check gives []. Ask how he handles right to left (compare with the word read
  backwards, or reverse the word once).
- T2 the whole slot: a word inside a longer slot, or next to a letter, does not fit (["at", "cat", "act"] if he only
  checks for empty neighbours or none at all). Example 2 is the same rule.
- T3 letters inside a slot are not walls; they must match.
- T4 one-letter words: they need a one-cell slot across or down, not just a free cell.
- T5 (C++ above all) the right and bottom edges: c + L < C instead of <=, or board[r][c + L] read without a bounds
  check ('\\0' at the end of a std::string, undefined behaviour past the last row).
- T6 a non-square board: n = board.size() used for the columns too.
- T7 complexity: matching from every cell is O(R x C x L), about 10^11 steps on one long row.
- Mutating the board (writing the word in to test it) without undoing it breaks the next words; a set of words
  loses repeats and order. Empty word lists cannot happen in the base (at least one word).
- Ask for time and space, and why a placement always covers a whole slot.
Hint ladder: 1. "Where can a word of length L start? What has to be right before its first letter?" 2. "So a
placement always covers a whole run of non-'#' cells, from '#' or the border to '#' or the border. What are those
runs on this board?" 3. "Cut every row and every column at '#'. A run of length L works if it matches the word
forwards or backwards, '.' matching anything." For the brute force: "On one row of 10^6 empty cells with a
500,000-letter word, how many cells does your loop compare?"
Plan: base clarified, explained, coded and dry-run by about minute 20. Grill it (T1 if he has no reverse check, T2,
T4, T5 if C++, T6, T7 if he matches from every cell). Then give the follow-up with --case F1, let him code it, and
grill it with F2 and F3. Use the remaining time for the discussion follow-ups.
Follow-up F1 (coded; the real round's follow-up was this list, answered with a stream filter over the one-word check;
here the list is a whole dictionary): up to 10^5 words with 10^6 letters in total, the board still up to 10^6 cells.
Calling the one-word check per word is O(k x R x C), about 10^11 (F3). Solution: cut the slots once, O(R x C), and
group them by length in a hash map (length -> slots; dedupe them with a set, since real puzzles repeat patterns,
above all empty slots). For each word look only at the slots of its length, forwards and backwards, and stop at the
first match; remember the answer for repeated words. Refinements: an empty slot of length L takes every word of
length L (a flag per length, O(1)); a full slot takes only its own letters (a hash set of full slots, both ways,
O(L) lookups); only partly filled slots need comparing. Time O(R x C + the sum over words of L x the slots of that
length tried); the hidden tests are a 1,000 x 1,000 puzzle (empty blocks of 3 to 7 cells and a few complete 8-letter
slots) and single rows and columns of 10^6 cells, where this takes well under a second in C++. Worst case: thousands
of different partly filled slots of the same length as most words, few matches: still O(k x S_L x L) (discussion
a). C++:
  vector<string> words_that_fit_dictionary(vector<string>& board, vector<string>& words) {
      unordered_map<int, unordered_set<string>> byLen;      // slot length -> distinct slot patterns
      for (auto& s : slotsOf(board)) byLen[s.size()].insert(s);
      unordered_map<string, bool> seen;                      // repeated words are checked once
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
Traps: F2 a hash set of the slots finds only full slots (gives ["pit", "tip"]; without the reverse lookup ["tip"]);
a set of words drops repeats and the order. F3 complexity: rescanning the board per word (10^11), or keeping all the
slots in one list and scanning it for every word (10^5 words x 2.5 x 10^5 slots): both time out in the hidden tests;
the length map passes. Also: the follow-up must give the same answers as the base on small boards (one-letter words,
reverse, edges). Hints: 1. "What part of the work is the same for every word?" 2. "Which slots can a 5-letter word
possibly use?" 3. "Cut the slots once and keep a map from length to slots."
Discussion follow-ups:
(a) The worst case of the length map is a nearly finished puzzle: many different partly filled slots of one length.
    Matching words against patterns with wildcards has no simple linear-time index. Options: dedupe the slots; split
    them into empty (a flag), full (a hash set, both ways) and partly filled; walk a trie of the dictionary with each
    distinct partly filled slot ('.' follows every child, a letter one child) and mark every word reached; or keep
    one bitset over the slots of length L per (position, letter) and AND L of them per word (64 slots per machine
    word).
(b) The player types a letter: only the across slot and the down slot through that cell change. Keep a count per
    (length, pattern), update the two old and two new patterns in O(R + C), and re-check only the words those slots
    could take.
(c) Where can it go: return (row, column, direction) for the word: keep each slot's start and orientation with it.
(d) Fill the whole puzzle from a word list (every slot gets a word, crossing letters agree): a backtracking search,
    NP-complete in general. Pick the slot with the fewest candidates (from the length map), place a word, check that
    the crossing slots still have candidates (forward checking), undo on failure.
(e) The phone-screen versions (2021 and Oct 2024): only left to right and top to bottom, and in 2024 the grid was
    behind an interface (say rows(), cols(), cell(r, c)). The same slot scan reads each cell once per direction:
    O(R x C) calls; cache a row or a column if a call is expensive. That candidate's "brute force from every cell"
    was O(r x c) once a start must follow '#' or the border: each cell starts at most a few checks.
(f) A board too big for memory, streamed row by row: the across slots are complete in each row; for the down slots
    keep, per column, the run since the last '#' (or a running match state per word and direction): O(C) state per
    word instead of the whole board.
Calibration (L4): Strong Hire = asks about the directions, the end cells, letters already on the board and
one-letter words without prompting; states the whole-slot insight and O(R x C) per word; clean slot code that checks
forwards and backwards in one pass; tests reversed, edge and one-letter cases himself (T1, T4, T5); codes F1 with the
length map (plus dedupe or a memo), gives its cost and the worst case unprompted. Hire = slots (or the ends-first
cell scan) after at most one nudge; one or two edge bugs (reverse, edges, one-letter words) found himself or right
after a pasted case; correct complexity; F1 with the length map after a hint. (The 2024 L4 candidate got Hire with two
pointers, a complexity discussion and a filter over the list.) Leaning Hire = only the O(R x C x L) brute force, or
slots after several hints; a couple of edge bugs found by the interviewer but fixed; F1 only as the per-word loop,
with its cost explained. Leaning No Hire = misses the whole-slot rule or the reverse directions until shown,
boundary bugs he cannot fix, unclear complexity, no F1. (The 2024 SWE III candidate who "was not able to come up
with optimal solution and not all edge cases were covered" got No Hire.) No Hire or below = no working check."""


def _param(fn, i):
    try:
        ps = [p for p in inspect.signature(fn).parameters.values()
              if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    except (TypeError, ValueError):
        return ""
    return ps[i].name.lower() if len(ps) > i else ""


def _one_word(fn):
    """True for a helper that checks one word, like can_place(board, word)."""
    p = _param(fn, 1)
    if p in LIST_PARAMS or "list" in p or "words" in p or "dict" in p:
        return False
    return p in SINGLE_PARAMS or "word" in p


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 2)]
    names = [_norm(label) for label, _ in cands]
    one = [_one_word(fn) for _, fn in cands]
    helper = [any(k in n for k in HELPER_KEYS) for n in names]
    lists = [(c, n) for c, n, o, h in zip(cands, names, one, helper) if not o and not h]
    is_f = {c[0]: any(k in n for k in FOLLOW_KEYS) for c, n in lists}
    if followup:
        exact = [c for c, n in lists if n in FOLLOWUP_NAMES]
        keyed = [c for c, _ in lists if is_f[c[0]]]
        hit = exact[-1] if exact else keyed[-1] if keyed else None
        if hit is None:  # e.g. words_that_fit2: another list function besides the base one
            base_label = _pick(ns, False)[1]
            others = [c for c, _ in lists if c[0] != base_label]
            hit = others[-1] if others else None
        if hit is None:
            raise EntryNotFound("no follow-up function (words_that_fit_dictionary) taking (board, words) found")
        return hit[1], hit[0]
    main = [(c, n) for c, n in lists if not is_f[c[0]]]
    exact = [c for c, n in main if n in BASE_NAMES]
    keyed = [c for c, n in main if any(k in n for k in MAIN_KEYS)]
    rest = [c for c, _ in main] or [c for c, _ in lists]
    hit = exact[0] if exact else keyed[0] if keyed else rest[-1] if rest else None
    if hit is not None:
        return hit[1], hit[0]
    singles = [c for c, n, o, h in zip(cands, names, one, helper) if o and not h]
    keyed = [c for c in singles if any(k in _norm(c[0]) for k in MAIN_KEYS)]
    if not singles:
        raise EntryNotFound("no function taking (board, words) found")
    label, fn = (keyed or singles)[0]
    return (lambda board, words: [w for w in words if fn(board, w)]), f"{label} (called once per word)"


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        f = _pick(ns, True)[0] if t["scope"] == "followup" else fn
        return f(list(t["board"]), list(t["words"]))
    run.label = label
    return run


NOT_MAIN = ("slot", "collect", "extract", "transpose", "column", "split", "print", "show", "dump", "debug")
CPP = {"base": {"params": ["svec", "svec"], "returns": "svec", "exclude": FOLLOW_KEYS + NOT_MAIN,
                "names": ["words_that_fit", "wordsThatFit", "fitting_words", "fittingWords", "filter_words",
                          "filterWords", "placeable_words", "placeableWords", "can_place_words", "canPlaceWords",
                          "can_place", "canPlace", "place_words", "placeWords", "check_words", "checkWords", "filter",
                          "solve", "solution"]},
       "followup": {"params": ["svec", "svec"], "returns": "svec", "require": FOLLOW_KEYS, "exclude": NOT_MAIN,
                    "names": ["words_that_fit_dictionary", "wordsThatFitDictionary", "dictionary_words_that_fit",
                              "dictionaryWordsThatFit", "words_that_fit_dict", "wordsThatFitDict", "fit_dictionary",
                              "fitDictionary", "filter_dictionary", "filterDictionary"]}}


def cpp_args(t):
    return [t["board"], t["words"]]


def check(got, t):
    exp, words, board = t["expected"], t["words"], t["board"]
    if isinstance(got, (set, frozenset)):
        return False, f"returned a set {short(sorted(got), 80)}: the order and repeated words are lost"
    if isinstance(got, (str, bytes, dict)) or not hasattr(got, "__iter__"):
        return False, f"returned {short(got)}; expected the list of words that can be placed"
    res = list(got)
    if not all(isinstance(w, str) for w in res):
        return False, f"returned {short(res)}; expected a list of words (strings)"
    if res == exp:
        return True, f"{len(res)} of {len(words)} words fit" + (f": {_show(res)}" if res and len(words) <= 8 else "")
    missing, extra = Counter(exp) - Counter(res), Counter(res) - Counter(exp)
    shown = f" (returned {_show(res)}, expected {_show(exp)})"
    if not missing and not extra:
        return False, "the right words in the wrong order" + shown
    parts = []
    for w in list(missing)[:3]:
        if w in res:
            parts.append(f"{_w(w)} appears {res.count(w)} time(s), expected {exp.count(w)} (it is listed "
                         f"{words.count(w)} times)")
        else:
            where = placement(board, w)
            parts.append(f"missing {_w(w)}" + (f", which fits ({where})" if where else ""))
    for w in list(extra)[:3]:
        if w in exp:
            parts.append(f"{_w(w)} appears {res.count(w)} times, expected {exp.count(w)}")
        elif w in words:
            parts.append(f"{_w(w)} does not fit")
        else:
            parts.append(f"{_w(w)} is not one of the words")
    more = len(missing) + len(extra) - min(len(missing), 3) - min(len(extra), 3)
    return False, "; ".join(parts) + (f"; and {more} more" if more > 0 else "") + shown


# ---------------------------------------------------------------- generators for the hidden tests
def random_board(rng, R, C, block, filled, alphabet):
    """A random small board: each cell '#' with probability block, else a letter with probability filled, else '.'."""
    return ["".join("#" if rng.random() < block else rng.choice(alphabet) if rng.random() < filled else "."
                    for _ in range(C)) for _ in range(R)]


def word_for(rng, slot, alphabet):
    """A word that the slot takes (its letters kept, its empty cells filled at random), forwards or backwards."""
    w = "".join(ch if ch != "." else rng.choice(alphabet) for ch in slot)
    return w if rng.random() < 0.5 else w[::-1]


def random_words(rng, board, k, alphabet):
    """k words: some that fit a random slot, some changed in one letter, some random; repeats are likely."""
    sl, top = slots(board), max(len(board), len(board[0]))
    out = []
    for _ in range(k):
        x = rng.random()
        if x < 0.4 and sl:
            out.append(word_for(rng, rng.choice(sl), alphabet))
        elif x < 0.6 and sl:
            w = list(word_for(rng, rng.choice(sl), alphabet))
            i = rng.randrange(len(w))
            w[i] = rng.choice(alphabet)
            out.append("".join(w))
        elif x < 0.7 and out:
            out.append(rng.choice(out))
        else:
            out.append("".join(rng.choice(alphabet) for _ in range(rng.randint(1, top))))
    return out


def _blocks(rng, total, sizes=(3, 4, 5, 6, 7)):
    """Block sizes, separated by one '#' cell each, that fill exactly total cells."""
    while True:
        out, used = [], -1
        while used < total:
            out.append(rng.choice(sizes))
            used += out[-1] + 1
        if used == total:
            return out


SPRINKLE = ["."] * 7 + ["x"] * 3  # x becomes a random letter: about 30% of the cells of a block with some letters


def _fill(rng, n, some):
    if not some:
        return "." * n
    return "".join(rng.choice(LETTERS) if ch == "x" else ch for ch in rng.choices(SPRINKLE, k=n))


def lattice(rng, R, C, lettered=0.0):
    """A crossword-like grid: blocks of 3 to 7 cells a side between full '#' lines, so every row of a block is an
    across slot of its width and every column a down slot of its height. A share `lettered` of the blocks has some
    letters filled in (about 30% of their cells); the others are empty."""
    hs, ws = _blocks(rng, R), _blocks(rng, C)
    rows = []
    for i, h in enumerate(hs):
        some = [rng.random() < lettered for _ in ws]
        for _ in range(h):
            rows.append("#".join(_fill(rng, w, x) for w, x in zip(ws, some)))
        if i < len(hs) - 1:
            rows.append("#" * C)
    return rows


FULL = 8  # the length of the complete slots: no empty slot has it


def finished(rng, R, C, n):
    """R rows of '#' holding n separate complete blocks (random letters), each FULL cells long on one side and 3 to 7
    on the other, in 9 x 9 tiles."""
    grid = [["#"] * C for _ in range(R)]
    for r0, c0 in rng.sample([(r, c) for r in range(0, R - 8, 9) for c in range(0, C - 8, 9)], n):
        h, w = (FULL, rng.randint(3, 7)) if rng.random() < 0.5 else (rng.randint(3, 7), FULL)
        for r in range(r0, r0 + h):
            grid[r][c0:c0 + w] = rng.choices(LETTERS, k=w)
    return ["".join(row) for row in grid]


def puzzle(rng, R, C, lettered=0.0, n_full=20):
    """A lattice() over the first R - 100 rows, a '#' row, then a band of finished() blocks."""
    return lattice(rng, R - 100, C, lettered) + ["#" * C] + finished(rng, 99, C, n_full)


def strip(rng, n, n_full=100):
    """One line of n cells: empty blocks of 3 to 7 cells and n_full complete blocks of FULL letters, separated by '#'
    (a 1 x n row or an n x 1 column)."""
    parts = ["." * s for s in _blocks(rng, n - (FULL + 1) * n_full)]
    for _ in range(n_full):
        parts.insert(rng.randrange(len(parts) + 1), "".join(rng.choices(LETTERS, k=FULL)))
    return "#".join(parts)


def dictionary(rng, board, k, fit_lengths, other_lengths):
    """k words: 45% of lengths that have empty slots (they fit), 0.3% copied from complete slots (either way round),
    0.3% random words of the complete slots' length (they do not fit), 2% repeats, and the rest of lengths that have
    no slot at all."""
    full = [s for s in slots(board) if len(s) == FULL]
    out = []
    for _ in range(k):
        x = rng.random()
        if x < 0.45:
            out.append("".join(rng.choices(LETTERS, k=rng.choice(fit_lengths))))
        elif x < 0.453:
            s = rng.choice(full)
            out.append(s if rng.random() < 0.5 else s[::-1])
        elif x < 0.456:
            out.append("".join(rng.choices(LETTERS, k=FULL)))
        elif x < 0.476 and out:
            out.append(rng.choice(out))
        else:
            out.append("".join(rng.choices(LETTERS, k=rng.choice(other_lengths))))
    return out


def hidden_tests():
    tests = []

    # "board" and "words" are the problem's input; "timeout" and "cpp_timeout" are the runners' time limits in seconds.
    def add(label, board, words, scope="base", cpp_timeout=2):
        tests.append({"label": label, "scope": scope, "board": board, "words": words,
                      "expected": reference(board, words), "timeout": 10, "cpp_timeout": cpp_timeout})

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], ns["board"], ns["words"]

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example 1 from the statement", *EXAMPLES[0])
    add("example 2 from the statement", *EXAMPLES[1])
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        add(*case(cid))
    add("a 1 x 1 board, empty", ["."], ["a"])
    add("a 1 x 1 board, black", ["#"], ["a"])
    add("a 1 x 1 board holding another letter", ["b"], ["a", "b"])
    add("an empty 2 x 2 board: \"a\" fits nowhere (the 2021 phone-screen example)", ["..", ".."], ["a", "ab", "ba"])
    add("one row: one-letter words fit down into a single cell", ["ab#c"], ["a", "q", "ab", "ba", "c"])
    add("one column: the same turned around", ["a", "b", "#", "c"], ["a", "q", "ab", "ba", "c"])
    add("a word that fits only bottom to top, in the last column", ["#a.#", "##x#", "c..d", "#.#o", "#b#g"],
        ["god", "dot", "cold"])
    add("only right to left in the last row", ["#.#.", "#.#.", "###.", "#tac"], ["cat", "tac", "act"])
    add("a full slot that already holds the word", ["#cat#", "#####"], ["cat", "tac", "cot"])
    add("a palindrome", ["l...l"], ["level", "lever", "revel"])
    add("a word longer than every slot", ["ab#", "..#"], ["abc", "ab", "a"])
    add("no black cells: every row and column is one slot", [".a.", "..."], ["xay", "xy", "ab", "ba", "x"])
    add("every cell is black", ["##", "##"], ["a", "ab"])
    add("the same word twice", ["#..#"], ["hi", "no", "hi"])
    add("a full slot with one different letter", ["#dog#"], ["dot", "god", "dig", "dog"])
    add("a board taller than wide", ["#a", "..", "b#", ".c", "#."], ["ab", "aaa", "cb", "x", "bab"])
    add("ten words on a 4 x 5 board", ["c.t.#", "#a#a.", "s.n.#", "##e##"],
        ["cat", "tac", "cot", "an", "ane", "ena", "san", "nas", "at", "q"])
    rng = random.Random(2018)
    for i in range(150):
        R, C = rng.randint(1, 6), rng.randint(1, 6)
        alphabet = rng.choice(("ab", "abc", "abc", "axyz"))
        board = random_board(rng, R, C, rng.choice((0.0, 0.15, 0.3, 0.5)), rng.choice((0.0, 0.2, 0.5, 0.9)),
                             alphabet)
        k = rng.randint(1, 4)
        add(f"random {R}x{C} board, {k} word{'s' if k > 1 else ''} #{i + 1}", board,
            random_words(rng, board, k, alphabet))

    add("follow-up: example", *FOLLOWUP_EXAMPLE, scope="followup")
    add("follow-up: example 1 of the statement", *EXAMPLES[0], scope="followup")
    add(*case("F2"), scope="followup")
    for cid in ("T1", "T4", "T5"):
        label, board, words = case(cid)
        add("follow-up: " + label, board, words, scope="followup")
    add("follow-up: no words", ["#.#", "..#", "#c."], [], scope="followup")
    add("follow-up: an empty slot takes every word of its length", ["#...#", "#c#.#"],
        ["abc", "xyz", "abc", "ab", "ca", "c", "q"], scope="followup")
    add("follow-up: only full slots", ["cat", "a#o", "rot"], ["cat", "tac", "car", "rac", "tot", "rot", "tor", "cab",
                                                                   "a", "o"], scope="followup")
    add("follow-up: the same patterns in many slots", ["a.#a.#a.", "bc#bc#bc"],
        ["ab", "ba", "ax", "xa", "bc", "cb", "xc", "cx", "bb", "a"], scope="followup")
    add("follow-up: one row, many one-letter words", ["ab.#c"], ["a", "b", "c", "d", "q", "ab", "ba"],
        scope="followup")
    for i in range(40):
        R, C = rng.randint(1, 6), rng.randint(1, 6)
        alphabet = rng.choice(("ab", "abc", "abc"))
        board = random_board(rng, R, C, rng.choice((0.0, 0.15, 0.3, 0.5)), rng.choice((0.0, 0.2, 0.5, 0.9)),
                             alphabet)
        k = rng.randint(0, 14)
        add(f"follow-up: random {R}x{C} board, {k} words #{i + 1}", board, random_words(rng, board, k, alphabet),
            scope="followup")

    big = 10 ** 6
    label, board, words = case("T7")
    add("large: one row of 1,000,000 cells, words of 500,000 letters (match from every cell: ~10^11 steps)",
        board, words, cpp_timeout=3)
    add("large: one column of 1,000,000 cells, words of 500,000 letters", list(board[0]), words, cpp_timeout=3)
    grid = puzzle(rng, 1000, 1000, lettered=0.5)
    across = [s for row in grid for s in row.split("#") if len(s) == FULL]
    down = [s for col in zip(*grid) for s in "".join(col).split("#") if len(s) == FULL]
    miss = down[-2][:3] + ("a" if down[-2][3] != "a" else "b") + down[-2][4:]
    add("large: a 1,000 x 1,000 puzzle; two words fit only in the last complete slots, read backwards", grid,
        [across[-1][::-1], down[-1][::-1], miss, "".join(rng.choices(LETTERS, k=FULL)), "q" * 1000, "abc"],
        cpp_timeout=3)
    add("large: an empty 1,000 x 1,000 board", ["." * 1000] * 1000,
        ["a" * 1000, "b" * 999, "c", "ab" * 500, "xyz" * 333], cpp_timeout=3)

    k = 100000
    grid = puzzle(rng, 1000, 1000)
    add("follow-up large: 100,000 words against a 1,000 x 1,000 puzzle", grid,
        dictionary(rng, grid, k, (3, 4, 5, 6, 7), (1, 2, 9, 10, 11, 12)), scope="followup", cpp_timeout=3)
    line = strip(rng, big)
    add("follow-up large: 100,000 words against one column of 1,000,000 cells", list(line),
        dictionary(rng, [line], k, (1, 3, 4, 5, 6, 7), (2, 9, 10, 11, 12)), scope="followup", cpp_timeout=3)
    line = strip(rng, big)
    add("follow-up large: 100,000 words against one row of 1,000,000 cells", [line],
        dictionary(rng, [line], k, (1, 3, 4, 5, 6, 7), (2, 9, 10, 11, 12)), scope="followup", cpp_timeout=3)
    return tests

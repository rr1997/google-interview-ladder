"""Valid words first. Day 1 (Foundations), item 9 of the 30-day interview sheet: a Google L4 phone screen from March
2026 (leetcode.com/discuss/post/7685567; the candidate passed after a hint toward two pointers, his first idea was an
extra array): "You are given an array of strings ["ad", "awe", "cat", "apple", "dog", ...] and an API
bool isValid(string s), which internally contains a constant string P and returns true if P is a prefix of s.
Rearrange the array so that all valid strings appear at the beginning, while minimizing the number of movements
in-memory where the array is stored. The relative order of valid strings does not necessarily need to be preserved.
Also, tell the time and space complexity accounting for the API call as well." The sheet pairs it with LeetCode 905
"Sort Array By Parity". The post lists no follow-ups; the autocomplete story, the keep-the-order follow-up, the traps
and the rest are this room's version."""
import inspect
import itertools
import random
from collections import Counter

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "validfirst"
TITLE = "Valid words first"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = ("30-day interview sheet, Day 1 item 9: Google phone screen, Mar 2026 (leetcode.com/discuss/post/7685567); "
          "practice: LeetCode 905")

STATEMENT = """Problem: Valid words first

An autocomplete server keeps the words it can suggest in an array, for example
["ad", "awe", "cat", "apple", "dog"]. You are also given an API, bool isValid(string s).
It internally holds a constant string P, which you cannot see, and returns true if P is
a prefix of s. For example, with P = "a":
isValid("ad") -> true, isValid("awe") -> true, isValid("apple") -> true,
isValid("cat") -> false, isValid("dog") -> false.

Rearrange the array so that all valid words appear at the beginning, while minimizing
the number of moves in the memory where the array is stored. The relative order of the
valid words does not need to be preserved. Also give the time and space complexity,
accounting for the calls to isValid.

Example: words = ["ad", "awe", "cat", "apple", "dog"] with P = "a"
One correct result: ["ad", "awe", "apple", "cat", "dog"]

Implement: move_valid_first(words)"""

EXAMPLE = ("a", ["ad", "awe", "cat", "apple", "dog"])

FOLLOWUP_DOC = """FOLLOW-UP: now the valid words must keep their original relative order (the other
words can still end up in any order). Rearrange the array so that as few slots as
possible end up holding a different word, and say what keeping the order costs.

Example: words = ["cat", "ad", "awe", "apple"] with P = "a"
Output: ["ad", "awe", "apple", "cat"]   (["apple", "ad", "awe", "cat"] is no longer allowed)

Write it as a new function: move_valid_first_in_order(words)"""

FOLLOWUP_EXAMPLE = ("a", ["cat", "ad", "awe", "apple"])
P_POOL = ["a", "a", "b", "ab", "ba", "aa", "abc", "", "c"]
API_NAMES = ("isValid", "is_valid")
API_NORMS = {"isvalid", "valid", "isprefix", "hasprefix", "startswith", "checkprefix", "api"}
FOLLOW_KEYS = ("inorder", "keeporder", "keepingorder", "ordered", "stable", "preserv", "relative", "follow")
STRONG_KEYS = ("first", "move", "arrange", "partition", "front", "segregate")
WEAK_KEYS = ("valid", "group", "split", "order", "sort", "swap")
BASE_NAMES = {"movevalidfirst", "validfirst", "movevalid", "movevalidtofront", "rearrange", "rearrangewords",
              "rearrangearray", "partition", "partitionwords", "segregate", "solve"}
FOLLOWUP_NAMES = {"movevalidfirstinorder", "movevalidfirststable", "movevalidfirstkeeporder", "movevalidfirstordered",
                  "movevalidfirstpreserveorder", "movevalidinorder", "stablepartition"}


def partition(items, ok):
    """Two pointers from both ends: i skips items that pass, j skips items that fail, then swap. Each item is tested at
    most once, and every swap puts two misplaced items into their final group."""
    a = list(items)
    i, j = 0, len(a) - 1
    while True:
        while i < j and ok(a[i]):
            i += 1
        while i < j and not ok(a[j]):
            j -= 1
        if i >= j:
            return a
        a[i], a[j] = a[j], a[i]
        i, j = i + 1, j - 1


def partition_in_order(items, ok):
    """One write pointer: swap each passing item into the next front slot, so the passing items keep their order."""
    a = list(items)
    k = 0
    for i in range(len(a)):
        if ok(a[i]):
            a[k], a[i] = a[i], a[k]
            k += 1
    return a


def reference(P, words):
    return partition(words, lambda w: w.startswith(P))


def reference_in_order(P, words):
    return partition_in_order(words, lambda w: w.startswith(P))


def min_moves(P, words, in_order=False):
    """The fewest slots whose word must change. V = number of valid words; m = invalid words among the first V slots
    (as many as valid words after them); f = index of the first invalid word. Base: 2m. Keeping the valid words in
    order: every slot from f to V - 1 changes too, so (V - f) + m."""
    ok = [w.startswith(P) for w in words]
    V = sum(ok)
    m = V - sum(ok[:V])
    if not in_order:
        return 2 * m
    f = ok.index(False) if False in ok else len(ok)
    return max(V - f, 0) + m


def brute_min_moves(P, words, in_order=False):
    """Independent check for tiny inputs: try every arrangement of the positions (so equal words stay distinct) and
    count the slots that receive a different word."""
    ok = [w[:len(P)] == P for w in words]
    best = None
    for perm in itertools.permutations(range(len(words))):
        flags = [ok[i] for i in perm]
        if flags != sorted(flags, reverse=True):
            continue
        if in_order and [i for i in perm if ok[i]] != sorted(i for i in perm if ok[i]):
            continue
        moved = sum(p != i for i, p in enumerate(perm))
        best = moved if best is None else min(best, moved)
    return best


def code26(k, width=4):
    """k written with the letters a..z, so that large tests can use distinct lowercase words."""
    s = ""
    for _ in range(width):
        k, r = divmod(k, 26)
        s = chr(97 + r) + s
    return s


def _letters(rng, lo, hi):
    return "".join(rng.choice("abc") for _ in range(rng.randint(lo, hi)))


def random_words(rng, P, n):
    """n short words over a, b, c (so words repeat); a random share of them start with P."""
    share = rng.choice([0.0, 0.25, 0.4, 0.5, 0.6, 0.75, rng.random()])
    return [P + _letters(rng, 0 if P else 1, 3) if rng.random() < share else _letters(rng, 1, 4) for _ in range(n)]


def _fmt(words):
    return "[" + ", ".join(f'"{w}"' for w in words) + "]"


def _case(cid, label, P, words, catches, in_order=False, note=""):
    res = reference_in_order(P, words) if in_order else reference(P, words)
    k = min_moves(P, words, in_order)
    return {"id": cid, "label": label, "catches": catches, "doc": f'P = "{P}"\nwords = {_fmt(words)}',
            "expected": f"{_fmt(res)}: " + (f"{k} moves" if k else "0 moves, nothing changes") + note}


CASES = [
    _case("T1", "one swap is enough", "a", ["cat", "ad", "awe", "apple"],
          "a stable rearrangement (an extra array of the valid words then the others, std::stable_partition, sorting "
          "by validity, erase-and-append) or a single write pointer that swaps every valid word forward gives "
          '["ad", "awe", "apple", "cat"], changing all 4 slots; the minimum is one swap of "cat" and "apple". '
          'Correct: ["apple", "ad", "awe", "cat"] (2 moves)', note=" (one swap)"),
    _case("T2", "every word is valid", "a", ["ab", "a", "abc"],
          "a left pointer with no bound of its own (while isValid(words[i]) i++) runs past the end: IndexError in "
          'Python, an out-of-bounds read in C++. "a" equals P, so it is valid. Correct: unchanged, 0 moves'),
    _case("T3", "no word is valid", "dog", ["do", "cat", "god"],
          "a right pointer with no bound of its own runs below 0: in Python words[-1] silently wraps to the last "
          "word, in C++ it reads out of bounds (and a size_t j wraps to 2^64 - 1). \"do\" is shorter than P, so it is "
          "not valid. Correct: unchanged, 0 moves"),
    _case("T4", "an empty array", "a", [],
          "C++: size_t j = words.size() - 1 wraps to 2^64 - 1, so the loop reads words[0] of an empty vector "
          "(crash); reading words[0] or words.back() before the loop does the same. Correct: [] (nothing to do)"),
    _case("T5", "the pointers cross", "a", ["bee", "cow", "ant", "dog"],
          "no i < j check before the swap: after the first swap the next scan stops with i on \"cow\" and j on "
          "\"ant\", already crossed, and the unchecked swap puts \"cow\" first again (gives "
          '["cow", "ant", "bee", "dog"]); moving both pointers on every step skips the pair (gives '
          '["bee", "ant", "cow", "dog"]). Correct: ["ant", "cow", "bee", "dog"] (2 moves)', note=" (one swap)"),
    _case("T6", "repeated words and a word shorter than P", "app", ["ap", "apple", "app", "cat", "app", "apply"],
          "building the answer from a set of words loses the second \"app\" (5 words come back instead of 6); "
          "\"ap\" is shorter than P, so it is not valid. Correct: the four words that start with \"app\" first, then "
          "\"cat\" and \"ap\", with \"apple\" and the first \"app\" left where they are (4 moves)",
          note=" (only slots 0, 3, 4 and 5 change; they may pair up either way)"),
    {"id": "T7", "label": "200,000 words, the invalid half first",
     "expected": 'the 100,000 "a" words first (any order), then the 100,000 "b" words: 100,000 swaps, all 200,000 '
                 "slots change",
     "catches": "erase-and-insert (or pop and append) for each misplaced word shifts up to 200,000 words every time: "
                "about 10^10 word moves; restarting the right pointer from the end for every swap re-checks the words "
                "it already swapped: about 5 x 10^9 calls of isValid. Two pointers: at most 200,000 calls and "
                "100,000 swaps, O(n * |P|)",
     "doc": 'P = "a"\nwords = 200,000 different words: first 100,000 that start with "b", then 100,000 that start '
            'with "a"'},
    {"id": "F1", "label": "the follow-up statement",
     "expected": '["ad", "awe", "apple", "cat"] for the example (4 moves)',
     "catches": "use this to give the follow-up: it pastes the keep-the-order version into the doc",
     "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: the valid words keep their order", "a", ["bob", "ann", "cid", "amy", "al"],
          'reusing the two-pointer swap moves "al" ahead of "ann" and "amy" (gives ["al", "ann", "amy", "cid", '
          '"bob"]). Correct: the valid words in their original order, "ann", "amy", "al", then "bob" and "cid" '
          "(5 moves: every slot changes)", in_order=True, note=' ("bob" and "cid" may be in either order)'),
    _case("F3", "follow-up: words that can stay", "a", ["bob", "ann", "cid", "dan", "amy"],
          "a stable rearrangement of both groups (an extra array, std::stable_partition, erase-and-insert, sorting "
          'by validity) also shifts "cid" and "dan", which can stay: gives ["ann", "amy", "bob", "cid", "dan"], '
          '5 moves. Correct: ["ann", "amy", "cid", "dan", "bob"] (3 moves)', in_order=True),
    {"id": "F4", "label": "follow-up: 200,000 words, alternating",
     "expected": 'the 100,000 "a" words first in their original order, then the "b" words: 150,000 moves',
     "catches": "erase-and-insert (or std::rotate, or pop and insert) to bring each valid word forward is O(n) per "
                "word, about 10^10 word moves; a stable rearrangement of both groups changes all 200,000 slots, "
                "50,000 more than needed. The write pointer is O(n * |P|)",
     "doc": 'P = "a"\nwords = 200,000 different words, alternating: one that starts with "b", then one that starts '
            'with "a", and so on'},
]

SPEC = """Clarifications (reveal only when asked):
- words has 0 to 2 x 10^5 strings, each 1 to 100 lowercase letters. Words can repeat. For an empty array there is
  nothing to do.
- isValid is given: he calls it, he does not implement it, and he cannot read P. P is fixed for the whole run and has
  0 to 100 lowercase letters. isValid(s) is false when P is longer than s; when P is empty, every word is valid.
- One call costs O(|P|): it compares at most |P| characters. It has no side effects, so asking again about the same
  word gives the same answer.
- Rearrange the array itself (in place) and return nothing; returning the array too is fine. The order inside each
  group does not matter.
- A move puts a word into a slot of the array: count the slots that end up holding a different word, so a swap of two
  words is two moves. Use O(1) extra memory if you can.
Key insight: let V be the number of valid words; at the end the first V slots hold them. A slot among the first V that
holds an invalid word must change, and so must a slot after them that holds a valid word; there are equally many of
each (call it m). So 2m moves is a lower bound, and m swaps reach it: pair each misplaced invalid word in front with a
misplaced valid word behind. Two pointers find the pairs without knowing V: i from the left skips valid words, j from
the right skips invalid words; while i < j, swap words[i] and words[j] and step both. Each word is checked at most once
(at most n calls), every swap fixes two misplaced words, and a word already in its group never moves.
Complexity including the API: at most n calls of O(|P|) each, so O(n * |P|) time, O(1) extra space; m <= n / 2 swaps,
each O(1) (std::swap and Python swap pointers, not characters). Taking s by value copies it, O(|s|) per call: a good
remark about the API's signature.
Reference approaches:
- Extra array (the real candidate's first idea): copy the valid words, then the others, back into the array. O(n * |P|)
  time but O(n) extra space, and it rewrites nearly every slot (it is stable, which was not asked). Ask: "can you do it
  in place, moving fewer words?"
- A single write pointer (k = 0; swap every valid word into slot k): in place and O(n * |P|), but not minimal: on T1 it
  makes 3 swaps and changes all 4 slots where one swap is enough. It keeps the valid words in order, which is exactly
  the follow-up F1.
- Count V first, then fix the first V slots with a second scan: minimal moves but 2n calls; if two passes are needed,
  keep the n answers (n bits) instead of calling isValid again.
- Sorting by validity (a comparator, Python sort(key=...)) or std::stable_partition: O(n log n) calls or far more moves
  than needed. Erase-and-insert (or pop and append) for each misplaced word: O(n) per word, O(n^2) overall.
- std::partition(words.begin(), words.end(), isValid) is this same two-pointer swap (libc++ and libstdc++ swap from
  both ends: at most n calls and m swaps). Fine if he says so; ask him to write it by hand anyway.
Traps to grill (paste the cases with --case):
- T1 the minimum: stable approaches and the single write pointer change all 4 slots; one swap is enough. Ask him to
  prove that his number of moves is the minimum.
- T2 every word valid and T3 no word valid: each inner pointer loop needs its own bound (i < j), or i runs past the end
  (IndexError in Python, an out-of-bounds read in C++) and j runs below 0 (Python silently wraps to words[-1]; a size_t
  j wraps to 2^64 - 1). T3 also has a word shorter than P.
- T4 the empty array: size_t j = words.size() - 1 wraps around in C++.
- T5 the pointers cross: without an i < j check before the swap, a crossed pair is swapped back; moving both pointers
  on every step skips pairs.
- T6 repeated words: building the answer from a set loses copies.
- T7 complexity: erase/insert per misplaced word is O(n^2) (about 10^10 word moves for 2 x 10^5 words); restarting
  the right pointer from the end for every swap is O(n^2) calls of isValid.
- Ask for time and space INCLUDING the API, the exact number of calls (n, not 2n), the number of swaps (m) and why it
  is the minimum. Calling isValid twice per word (a count pass plus a partition pass, or re-checking words[i] at every
  step of an if / else-if loop) is still O(n * |P|) but doubles the API cost: ask how to avoid it. (The Python hidden
  tests report the number of calls in their failure details.)
Hint ladder: 1. "In the example only "cat" and "apple" are in the wrong part. Does anything else need to move?"
2. "Which words are out of place? Can one swap fix two of them?" 3. "Put one pointer at each end: what should each
pointer skip, and when do you swap?"
Plan: base clarified, explained, coded and dry-run by about minute 15 (a phone-screen question; the code is short, so
spend the time on why it is minimal and on the API cost). Grill it (T1 on moves, T2 to T5 on the pointer bounds, T7 on
complexity). Then give the follow-up with --case F1, let him code it, and grill it with F2 to F4. Use the remaining
time for the discussion follow-ups.
Follow-up F1 (coded; this room's addition, from the statement's own remark that the order does not matter): keep the
valid words in their original relative order (the invalid words may end up in any order), again changing as few slots
as possible, and say what that costs. Solution: one write pointer k (the next slot for a valid word); for each i, if
words[i] is valid, swap it into slot k (nothing to do when i == k) and k++. Each word is checked once: O(n * |P|) time,
O(1) space. Why it is minimal: the words before the first invalid word (index f) stay; every slot from f to V - 1 must
receive a different word (the valid words there have to shift left), and every valid word after slot V - 1 must leave;
that is (V - f) + m slots, and the write pointer changes exactly those. Cost: up to about n moves even when the base
needs one swap (the F1 example: 4 instead of 2), and the write pointer may write a slot several times (the first
invalid word travels right one swap at a time). Traps: F2 reusing the two-pointer swap breaks the order; F3 a stable
rearrangement of both groups (extra array, std::stable_partition, erase-and-insert) also shifts invalid words that can
stay (5 moves instead of 3); F4 erase/insert (or rotate) per valid word is O(n^2). Hints: 1. "Which slots must change
now?" 2. "Walk left to right and keep the next free slot for a valid word."
Discussion follow-ups:
(a) isValid is a slow remote call (say 1 ms): the run time is now n round trips, so never ask twice about the same
    word: remember the answers (a bit per position, or a hash map per distinct word when words repeat), batch the calls
    (send a block of words, get back a bit mask) and run batches in parallel; then partition using the bits.
(b) The array is huge and lives on disk or flash, where writes are expensive (wear, write amplification): the two
    pointers write only 2m slots; each pointer reads sequentially (one forward, one backward), so buffer a block at
    each end. If the data can only be streamed, write the valid words to one output and the rest to another.
(c) Many prefixes queried on the same word list: sort the words once (or build a trie); the words with prefix P are
    then one contiguous range, found with two binary searches (lower_bound(P), then the first word that does not start
    with P), O(|P| log n) per query and no rearranging at all.
(d) Implement isValid: s.size() >= P.size() && s.compare(0, P.size(), P) == 0 (C++20 s.starts_with(P), Python
    s.startswith(P)); take s by const reference. O(|P|), independent of |s|.
(e) P grows as the user types ("a", then "ap", then "app"): the words valid for "app" are a subset of those valid for
    "ap", so only the current front block [0, V) needs partitioning again, O(V * |P|) per keystroke. If P can shrink
    too (backspace), keep the block boundaries of the earlier prefixes on a stack.
(f) Three groups (valid for P1 first, then valid only for P2, then the rest): the Dutch national flag partition, three
    pointers in one pass (LeetCode 75); making it minimal in moves needs more care (first swap the pairs of words that
    are in each other's zones, then rotate the remaining 3-cycles).
Calibration (L4): Strong Hire = asks about in place versus a new array, what counts as a move, repeated words and the
empty array without prompting; reaches the two pointers quickly, proves the 2m lower bound, states O(n * |P|) time and
O(1) space including the API without prompting, no pointer-bound bugs; codes F1 with the write pointer and explains its
(V - f) + m cost; strong answers on the slow API (ask once per word, batch, cache). Hire = two pointers after at most
one hint (the real candidate passed this round after one hint, having first proposed an extra array), correct code
after fixing a bound bug when shown, complexity with the API after a nudge, F1 working with little help. Leaning Hire =
needs two hints to leave the extra array or the single write pointer, cannot argue minimality, forgets the |P| factor,
F1 partly done. Leaning No Hire = only a stable or extra-array solution, bound bugs he does not fix, unclear
complexity. No Hire or below = no working rearrangement."""


class _Result(list):
    """The candidate's rearranged list, with the number of isValid calls he made (Python only)."""
    calls = None


def _is_api(name):
    return name in API_NORMS or name.startswith("isvalid")


def _is_follow(name):
    return any(k in name.replace("reorder", "") for k in FOLLOW_KEYS)


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 1) and not _is_api(_norm(label))]
    names = [_norm(label) for label, _ in cands]
    is_f = [_is_follow(n) for n in names]
    if followup:
        exact = [c for c, n in zip(cands, names) if n in FOLLOWUP_NAMES]
        keyed = [c for c, f in zip(cands, is_f) if f]
        hit = exact[-1] if exact else keyed[-1] if keyed else None
        if hit is None:  # e.g. move_valid_first2: another main-looking function besides the base one
            base_label = _pick(ns, False)[1]
            others = [c for c, n in zip(cands, names)
                      if any(k in n for k in STRONG_KEYS + WEAK_KEYS) and c[0] != base_label]
            hit = others[-1] if others else None
    else:
        main = [(c, n) for c, n, f in zip(cands, names, is_f) if not f]
        exact = [c for c, n in main if n in BASE_NAMES]
        strong = [c for c, n in main if any(k in n for k in STRONG_KEYS)]
        weak = [c for c, n in main if any(k in n for k in WEAK_KEYS)]
        rest = [c for c, _ in main] or cands  # a lone function named like the follow-up still answers the base
        hit = next((group[0] for group in (exact, strong, weak) if group), rest[-1] if rest else None)
    if hit is None:
        raise EntryNotFound("no " + ("follow-up function (move_valid_first_in_order)" if followup
                                     else "function taking (words)") + " found")
    return hit[1], hit[0]


def _api(P, calls):
    def isValid(s, *_, **__):  # the hidden API; extra arguments (say, his own P) are ignored
        calls[0] += 1
        return s.startswith(P)
    return isValid


def _install(ns, fn, api):
    """Point his code at the hidden API. His functions use ns as their globals, so this also replaces a stub isValid he
    wrote himself; a method of a LeetCode-style class may call self.isValid instead. Memoized helpers
    (functools.cache) are cleared, because every hidden test has its own P."""
    ns["isValid"] = api
    cur = ns.get("is_valid")
    if cur is None or (inspect.isfunction(cur) and _accepts(cur, 1)):
        ns["is_valid"] = api
    if inspect.ismethod(fn):
        for name in API_NAMES:
            if name == "isValid" or hasattr(type(fn.__self__), name):
                try:
                    setattr(fn.__self__, name, api)
                except (AttributeError, TypeError):
                    pass
    objs = list(ns.values())
    objs += [v for c in objs if inspect.isclass(c) and getattr(c, "__module__", None) == "candidate"
             for v in vars(c).values()]
    for obj in objs:
        if getattr(obj, "__module__", None) == "candidate" and callable(getattr(obj, "cache_clear", None)):
            try:
                obj.cache_clear()
            except Exception:  # noqa: BLE001 - never let his helper break the run
                pass


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        f = _pick(ns, True)[0] if t["scope"] == "followup" else fn
        calls = [0]
        _install(ns, f, _api(t["P"], calls))
        words = list(t["words"])
        got = f(words)
        res = _Result(got if isinstance(got, (list, tuple)) and len(got) == len(words) else words)
        res.calls = calls[0]
        return res
    run.label = label
    return run


CPP_FOLLOW = ("inorder", "in_order", "keeporder", "keep_order", "ordered", "stable", "preserv", "relative", "follow")
NOT_MAIN = ("print", "show", "dump", "debug", "display")
CPP = {"base": {"params": ["svec"], "returns": "svec", "void_param": 0, "scalar_as_void": True,
                "exclude": CPP_FOLLOW + NOT_MAIN,
                "names": ["move_valid_first", "moveValidFirst", "rearrange", "rearrangeWords", "partitionWords",
                          "segregate", "solve"]},
       "followup": {"params": ["svec"], "returns": "svec", "void_param": 0, "scalar_as_void": True,
                    "require": CPP_FOLLOW, "exclude": NOT_MAIN,
                    "names": ["move_valid_first_in_order", "moveValidFirstInOrder", "move_valid_first_stable",
                              "moveValidFirstStable", "moveValidFirstKeepOrder"]}}

# The hidden API in C++ (needs the runner's module hooks): the prelude defines isValid on a hidden P that every run
# reads from stdin before the words. P travels as "#" + P, so an empty P is still a token.
CPP_PRELUDE = """static std::string __P;
bool isValid(std::string s) { return s.compare(0, __P.size(), __P) == 0; }
"""
CPP_SETUP_READ = "{ std::string __p; std::cin >> __p; __P = __p.substr(1); }"
# His own declaration or stub of the API ("bool isValid(string s);", a dummy body, a class member) is removed before
# compiling, so his calls reach the hidden one. Only one-parameter string versions are removed.
CPP_STRIP = (r"(?:\b(?:static|inline|virtual|extern|constexpr|friend)\s+)*\bbool\s+(?:[A-Za-z_]\w*\s*::\s*)?isValid\s*"
             r"\(\s*(?:const\s+)?(?:std\s*::\s*)?(?:string|string_view|char)\b[^(),;{}]*\)\s*(?:const\b\s*)?"
             r"(?:noexcept\b\s*)?(?:override\b\s*)?")


def cpp_args(t):
    return [t["words"]]


def cpp_setup(t):
    return ["#" + t["P"]]


def check(got, t):
    words, P, V = t["words"], t["P"], t["valid_count"]
    if not isinstance(got, (list, tuple)) or not all(isinstance(x, str) for x in got):
        return False, f"returned {short(got)}; expected the rearranged list of words"
    res, n = list(got), len(words)
    calls = getattr(got, "calls", None)
    note = "" if calls is None else f"; isValid called {calls} times for {n} words"
    show = f": {short(res, 90)}" if n <= 12 else ""
    if Counter(res) != Counter(words):
        lost, extra = Counter(words) - Counter(res), Counter(res) - Counter(words)
        parts = ([f"missing {short(sorted(lost.elements()), 50)}"] if lost else []) + \
                ([f"extra {short(sorted(extra.elements()), 50)}"] if extra else [])
        return False, f"not a rearrangement of the input ({len(res)} words for {n}; {', '.join(parts)}){show}{note}"
    bad = next((i for i in range(V) if not res[i].startswith(P)), None)
    if bad is not None:
        late = next(i for i in range(V, n) if res[i].startswith(P))
        return False, f"the valid {res[late]!r} is at index {late}, after {res[bad]!r} (not valid) at index {bad}" \
                      f"{show}{note}"
    if t["scope"] == "followup":
        want = [w for w in words if w.startswith(P)]
        i = next((i for i in range(V) if res[i] != want[i]), None)
        if i is not None:
            return False, f"the valid words lost their order: index {i} holds {res[i]!r}, expected {want[i]!r}" \
                          f"{show}{note}"
    moved = sum(a != b for a, b in zip(res, words))
    if moved > t["min_moves"]:
        return False, f"right groups, but {moved} slots changed where {t['min_moves']} is the minimum{show}{note}"
    return True, f"{V} valid first, {moved} slots changed (minimum {t['min_moves']}){note}"


def hidden_tests():
    tests = []

    # "P" and "words" are the problem's input; "timeout" and "cpp_timeout" are the runners' time limits in seconds.
    def add(label, P, words, scope="base", cpp_timeout=2):
        in_order = scope == "followup"
        tests.append({"label": label, "scope": scope, "P": P, "words": words,
                      "expected": reference_in_order(P, words) if in_order else reference(P, words),
                      "valid_count": sum(w.startswith(P) for w in words), "min_moves": min_moves(P, words, in_order),
                      "timeout": 10, "cpp_timeout": cpp_timeout})

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], ns["P"], ns["words"]

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example from the statement", *EXAMPLE)
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        add(*case(cid))
    add("one word, valid", "a", ["ab"])
    add("one word, not valid", "a", ["ba"])
    add("two words in the wrong order", "a", ["b", "a"])
    add("already in place", "go", ["go", "gone", "goal", "stop", "no"])
    add("all the valid words at the end", "a", ["x", "y", "z", "ab", "ac", "ad"])
    add("P is empty: every word is valid", "", ["b", "a", "c"])
    add("P longer than every word", "abcdef", ["abc", "abcde", "b"])
    add("a word equal to P", "cat", ["dog", "cat", "cats", "ca"])
    add("the same two words, repeated", "a", ["b", "a", "b", "a", "b", "a"])
    rng = random.Random(7685567)
    for i in range(150):
        n, P = rng.randint(0, 12), rng.choice(P_POOL)
        add(f"random n={n} #{i + 1}", P, random_words(rng, P, n))

    add("follow-up: example", *FOLLOWUP_EXAMPLE, scope="followup")
    add("follow-up: the example from the statement", *EXAMPLE, scope="followup")
    for cid in ("F2", "F3"):
        add(*case(cid), scope="followup")
    add("follow-up: every word is valid", "a", ["ab", "a", "abc"], scope="followup")
    add("follow-up: no word is valid", "dog", ["do", "cat", "god"], scope="followup")
    add("follow-up: an empty array", "a", [], scope="followup")
    add("follow-up: one word, not valid", "x", ["y"], scope="followup")
    add("follow-up: P is empty", "", ["b", "a"], scope="followup")
    add("follow-up: repeated words", "a", ["b", "a", "b", "a"], scope="followup")
    for i in range(40):
        n, P = rng.randint(0, 12), rng.choice(P_POOL)
        add(f"follow-up: random n={n} #{i + 1}", P, random_words(rng, P, n), scope="followup")

    # Distinct words, so that every needless move shows. yes[k] starts with "a" (valid for P = "a"), no[k] with "b".
    half = 100000
    yes, no = ["a" + code26(k) for k in range(2 * half)], ["b" + code26(k) for k in range(2 * half)]
    alternating = [w for k in range(half) for w in (no[k], yes[k])]
    add("large: 200,000 words, the invalid half first (100,000 swaps)", "a", no[:half] + yes[:half], cpp_timeout=3)
    add("large: 200,000 words, one misplaced pair (one swap is enough)", "a", no[:1] + yes[1:], cpp_timeout=3)
    add("large: 200,000 words alternating invalid and valid", "a", alternating, cpp_timeout=3)
    add("large: 200,000 words, all valid (P = \"go\")", "go", ["go" + code26(k) for k in range(2 * half)],
        cpp_timeout=3)
    add("large: 200,000 words, all shorter than P (none valid)", "a" * 10,
        ["a" * 5 + code26(k) for k in range(2 * half)], cpp_timeout=3)

    add("follow-up large: 200,000 words alternating invalid and valid", "a", alternating, scope="followup",
        cpp_timeout=3)
    add("follow-up large: 200,000 words, the invalid half first", "a", no[:half] + yes[:half], scope="followup",
        cpp_timeout=3)
    add("follow-up large: an invalid word first and a valid word last, with 99,999 invalid words that can stay", "a",
        no[:1] + yes[1:half] + no[1:half] + yes[half:half + 1], scope="followup", cpp_timeout=3)
    return tests

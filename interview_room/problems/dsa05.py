"""Product type-ahead. Day 5 of the 30-day plan (Stack & Monotonic Stack, Binary Search): LeetCode 1268 "Search
Suggestions System", reported in two Google loops in 2022. A Google L5 onsite in New York (leetcode.com/discuss/post/
2020208, posted May 2022 and titled "[DOWNLEVELED]"), coding round 3: "https://leetcode.com/problems/
search-suggestions-system/solution/ except that input was sorted. I asked about Trie approach. Hint was given. Binary
search. I couldn't come up with binary search (pretty hard) so i went with Trie. Completed, correct time/space
complexity, worked through test cases. H / LH / LNH I'm not sure since I didn't solve with binary search." A Google L4
onsite in Bangalore (leetcode.com/discuss/post/2674559, posted Oct 2022, offer), round 4: "Questions Build a search
suggestion system, went on to further optimizing **Strong Hire**". The follow-up is the question of three other Google
rounds on a sorted array of strings, count the strings that start with a prefix: an L4 phone screen (post 5604226, Aug
2024: the interviewer hinted at binary searches for the left and the right end, the candidate "was missing an extra
condition" in the second one and was rejected), an L4 screen (post 5635549, Aug 2024: "Is there a solution possible
better than klogn", hint: a trie) and an L4 onsite (post 7693483, Mar 2026: "Binary Search(UB, LB) approach. Got
confused in implemenation of upper and lower bound (both were needed)"). The shop story, the sizes, the batch of
queries, the traps and the rest are this room's version.

C++ hidden tests: cpp_runner has no parameter kind for one string and no return kind for a list of lists of strings,
so each CPP scope carries its own "chooser" (cpp_runner._choose calls it), and CPP_PRELUDE adds a reader for the word
and a printer for the lists (see the C++ section below)."""
import inspect
import itertools
import random
import re
from bisect import bisect_left

from .common import EntryNotFound, _accepts, _candidates, _norm, is_int, short

ID = "dsa05"
TITLE = "Product type-ahead"
LEVELS = ["L4"]
TOPIC = "Strings"
SOURCE = ("30-day plan, Day 5: LeetCode 1268, Google L5 onsite, New York (leetcode.com/discuss/post/2020208, May "
          "2022: the input was sorted, hint: binary search) and Google L4 onsite, Bangalore "
          "(leetcode.com/discuss/post/2674559, Oct 2022: Strong Hire, \"went on to further optimizing\"); follow-up: "
          "counting the strings with a prefix in a sorted array, Google L4 rounds 2024-2026 (posts 5604226, 5635549, "
          "7693483)")

STATEMENT = """Problem: Product type-ahead

An online shop's search box suggests products while the user types. The catalog is
a list of distinct product names, sorted in lexicographic order. After each letter
the user types, suggest at most three product names that start with the text typed
so far; if more than three match, suggest the three that come first in lexicographic
order. Return one list of suggestions per typed letter.

Example 1: products = ["mobile", "moneypot", "monitor", "mouse", "mousepad"], word = "mouse"
Output: [["mobile", "moneypot", "monitor"], ["mobile", "moneypot", "monitor"],
         ["mouse", "mousepad"], ["mouse", "mousepad"], ["mouse", "mousepad"]]
(after "m" and "mo" all five names match; after "mou", "mous" and "mouse" two do)

Example 2: products = ["baggage", "bags", "banner", "box", "cloths"], word = "bags"
Output: [["baggage", "bags", "banner"], ["baggage", "bags", "banner"],
         ["baggage", "bags"], ["bags"]]

Constraints: 1 <= n <= 10^6 product names, at most 10^7 letters in all of them
together; each name has 1 to 3000 lowercase English letters. The word has 1 to
2 x 10^4 lowercase letters (users paste text into the box, so it can be long).

Implement: vector<vector<string>> suggest(const vector<string>& products, const string& word)
  (Python: suggest(products, word) -> list of lists of strings)"""

EX1 = ["mobile", "moneypot", "monitor", "mouse", "mousepad"]
EX2 = ["baggage", "bags", "banner", "box", "cloths"]
EXAMPLES = [(EX1, "mouse"), (EX2, "bags")]

FOLLOWUP_DOC = """FOLLOW-UP: the results page also shows how many products match. Many users search
the same catalog, so the server answers queries in batches: given the sorted products
and a list of queries, return for each query the number of products that start with
it. Up to 2 x 10^5 queries of 1 to 2 x 10^4 lowercase letters (at most 2 x 10^6
letters in all); the products are as before.

Example: products = ["mobile", "moneypot", "monitor", "mouse", "mousepad"],
         queries = ["mo", "mon", "mouse", "mousepads", "z"]
Output: [5, 2, 2, 0, 0]

Write it as a new function:
  vector<int> count_matches(const vector<string>& products, const vector<string>& queries)
  (Python: count_matches(products, queries) -> list of ints)"""

FOLLOWUP_EXAMPLE = (EX1, ["mo", "mon", "mouse", "mousepads", "z"])
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
DENSE = "abcdefghijklmnop"       # the short names of the large catalog use these 16 letters
STEM = "qwertyuiopasdfghjklz"    # 100,000 names of the large catalog are STEM + 5 letters: 25 letters, longer than any
                                 # short-string buffer (22 in libc++, 15 in libstdc++), so copying one allocates


def reference(products, word):
    """Binary search per prefix: the names that start with a prefix are one block of the sorted list, and the block
    starts at the first name >= the prefix (bisect_left). A longer prefix only narrows the block, so the search starts
    from the previous block's start, and once a prefix has no match no longer one has."""
    out, lo = [], 0
    for i in range(1, len(word) + 1):
        prefix = word[:i]
        lo = bisect_left(products, prefix, lo)
        top = [p for p in products[lo:lo + 3] if p.startswith(prefix)]
        out.append(top)
        if not top:
            out += [[] for _ in range(len(word) - i)]
            break
    return out


def brute(products, word):
    """Independent check: every name that starts with the prefix, sorted, the first three."""
    return [sorted(p for p in products if p.startswith(word[:i]))[:3] for i in range(1, len(word) + 1)]


def past(q):
    """A string above every name that starts with q and below every later name: q with its last letter raised by
    one ('z' becomes '{', which sorts after every letter, so no carry is needed)."""
    return q[:-1] + chr(ord(q[-1]) + 1)


def reference_counts(products, queries):
    """Two binary searches per query: the block of names that start with q is [bisect_left(q), bisect_left(past(q)))."""
    out = []
    for q in queries:
        lo = bisect_left(products, q)
        out.append(bisect_left(products, past(q), lo) - lo)
    return out


def brute_counts(products, queries):
    """Independent check: test every name."""
    return [sum(p.startswith(q) for p in products) for q in queries]


# ------------------------------------------------------------------------------------------------ test generation
def random_catalog(rng, n, letters, longest):
    """Up to n distinct random names of 1 to `longest` letters (fewer if the letters cannot make n), sorted."""
    names = set()
    for _ in range(40 * n):
        if len(names) >= n:
            break
        names.add("".join(rng.choice(letters) for _ in range(rng.randint(1, longest))))
    return sorted(names)


def random_word(rng, products, letters, longest):
    """A typed word: mostly a catalog name, cut short or run on, so it matches for a while and then may stop."""
    if rng.random() < 0.7:
        w = rng.choice(products)
        if rng.random() < 0.4:
            w = w[:rng.randint(1, len(w))]
        if rng.random() < 0.5:
            w += "".join(rng.choice(letters) for _ in range(rng.randint(1, 3)))
        return w
    return "".join(rng.choice(letters) for _ in range(rng.randint(1, longest + 2)))


def random_query(rng, products, letters, longest):
    """A follow-up query: a prefix of a name, a whole name, a name run on, a random string, or one ending in the
    alphabet's last letter (the carry trap)."""
    r = rng.random()
    if r < 0.45:
        w = rng.choice(products)
        return w[:rng.randint(1, len(w))]
    if r < 0.6:
        return rng.choice(products)
    if r < 0.7:
        return rng.choice(products) + rng.choice(letters)
    if r < 0.85:
        return "".join(rng.choice(letters) for _ in range(rng.randint(0, longest))) + max(letters)
    return "".join(rng.choice(letters) for _ in range(rng.randint(1, longest + 1)))


def big_catalog(rng):
    """About 995,000 distinct sorted names: a random 80% of the 1,118,480 names of 1 to 5 letters from a to p, then
    100,000 names of 25 letters (STEM + 5 random letters)."""
    short_names = sorted("".join(t) for k in range(1, 6) for t in itertools.product(DENSE, repeat=k))
    keep = [x for x in short_names if rng.random() < 0.8]
    tails = set()
    while len(tails) < 100000:
        tails.add("".join(rng.choices(ALPHABET, k=5)))
    return keep + sorted(STEM + t for t in tails)


# ------------------------------------------------------------------------------------------------ C++ reference
# Validated by the module's validator (through cpp_runner, every hidden test passes). SPEC quotes it.
CPP_BASE = r"""vector<vector<string>> suggest(const vector<string>& products, const string& word) {
    vector<vector<string>> result;
    string prefix;
    auto start = products.begin();                      // a longer prefix never starts its block further left
    for (char c : word) {
        prefix += c;
        start = lower_bound(start, products.end(), prefix);     // the first name >= prefix
        vector<string> top;
        for (auto it = start; it != products.end() && top.size() < 3; ++it) {
            if (it->compare(0, prefix.size(), prefix) != 0) break;  // the block of matches has ended
            top.push_back(*it);
        }
        result.push_back(top);
    }
    return result;
}
"""
CPP_COUNT = r"""vector<int> count_matches(const vector<string>& products, const vector<string>& queries) {
    vector<int> counts;
    for (const string& q : queries) {
        auto first = lower_bound(products.begin(), products.end(), q);     // the first name >= q
        string past = q;
        past.back()++;          // 'z' + 1 = '{' sorts after every letter: above all the names that start with q
        auto last = lower_bound(first, products.end(), past);
        counts.push_back(last - first);
    }
    return counts;
}
"""
CPP_REFERENCE = CPP_BASE + "\n" + CPP_COUNT


def _fmt(names):
    return "[" + ", ".join(f'"{x}"' for x in names) + "]"


def _fmt_lists(lists):
    return "[" + ", ".join(map(_fmt, lists)) + "]"


def _case(cid, label, products, catches, word=None, queries=None):
    if queries is None:
        exp, last = _fmt_lists(reference(products, word)), f'word = "{word}"'
    else:
        exp, last = "[" + ", ".join(map(str, reference_counts(products, queries))) + "]", f"queries = {_fmt(queries)}"
    return {"id": cid, "label": label, "expected": exp, "catches": catches,
            "doc": f"products = {_fmt(products)}\n{last}"}


CASES = [
    _case("T1", "a name equal to the typed text", ["mouse", "mousepad", "mousetrap", "movie"],
          'upper_bound(prefix), or a binary search that moves right while products[mid] <= prefix, skips the name '
          'equal to the typed text: after "mouse" it gives ["mousepad", "mousetrap"]. "m" and "mo" match four names: '
          'listing all four is wrong. Correct: ["mouse", "mousepad", "mousetrap"] after every letter', word="mouse"),
    _case("T2", "nothing matches after two letters", ["apple", "apply", "apron"],
          "one list per typed letter, even after the matches run out: breaking out of the loop (or a trie walk that "
          'stops at a missing child) gives only 2 lists. lower_bound("ape") lands on "apple": taking names without '
          'checking the prefix gives ["apple", "apply", "apron"] after "ape" and "apex" too. Correct: '
          '[["apple", "apply", "apron"], ["apple", "apply", "apron"], [], []]', word="apex"),
    _case("T3", "the typed text sorts after every name", ["ant", "bee", "cat"],
          "lower_bound returns end() (index 3): reading products[3] is out of bounds (C++: undefined behaviour, a "
          "crash or garbage; Python: IndexError). A hand-written binary search with hi = n - 1 stops on \"cat\" and, "
          'without the prefix check, gives [["cat"], ["cat"], ["cat"]]. Correct: [[], [], []]', word="dog"),
    _case("T4", "two matches, then a name that does not match", ["car", "card", "cat", "dog"],
          "taking the three names after lower_bound without checking that each starts with the prefix gives "
          '["car", "card", "cat"] after "car" and ["card", "cat", "dog"] after "card". Correct: '
          '[["car", "card", "cat"], ["car", "card", "cat"], ["car", "card"], ["card"]]', word="card"),
    _case("T5", "the last candidate stops matching", ["abc"],
          "the two narrowing pointers need lo <= hi: with while (lo < hi && ...) the last name is never dropped "
          '(gives [["abc"], ["abc"], ["abc"]]); lower_bound("abd") is the end (index 1), so products[1] is out of '
          'bounds. Correct: [["abc"], ["abc"], []]', word="abd"),
    _case("T6", "starts with, not contains", ["apple", "pineapple", "snapple", "zapper"],
          "a suggestion must START with the typed text: a check with find(prefix) != npos (contains) gives "
          '["apple", "pineapple", "snapple"] after every letter. Correct: [["apple"], ["apple"], ["apple"]]',
          word="app"),
    _case("T7", "names shorter than the typed text", ["a", "ab", "abc", "abd", "b"],
          'the two pointers read products[lo][1] past the end of "a" (Python: IndexError; C++: s[s.size()] is the '
          "terminating '\\0', but s.at(1) throws); a name that is a prefix of others comes first (\"a\" before "
          "\"ab\"), so a trie DFS must list a node's own name before its children's. Correct: "
          '[["a", "ab", "abc"], ["ab", "abc", "abd"], ["abc"], []]', word="abcd"),
    {"id": "T8", "label": "995,000 names, a 20,000-letter word",
     "expected": 'after "z": ["z", the 101-letter name, the 200-letter name]; after letters 2 to 100: the two long '
                 "names; after letters 101 to 200: only the 200-letter name; the 19,800 lists after that are empty",
     "catches": "scanning every name at every letter: 2 x 10^10 prefix checks, which times out even when most checks "
                "are just a length comparison (a scan that stops at the first letter without a match does only 200 "
                "scans here and passes: ask what happens when the word matches for 3,000 letters); a helper that "
                "takes the vector by value copies about 995,000 names at each of the 20,000 letters. Binary search: "
                "about 20 comparisons per letter",
     "doc": "products = about 995,000 names: a random 80% of all the names of 1 to 5 letters from a to p, 100,000 "
            'names of 25 letters that start with "qwertyuiopasdfghjklz", then "z", a 101-letter name and a '
            '200-letter name that start with "z" (the 101-letter one is the 200-letter one\'s first 100 letters plus '
            '"e")\nword = 20,000 letters: the 200-letter name, then 19,800 more letters'},
    {"id": "F1", "label": "the follow-up statement", "expected": "[5, 2, 2, 0, 0] for the example",
     "catches": "use this to give the follow-up: it pastes the batch-count version into the doc", "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: a query equal to a name", ["go", "goal", "goat", "gone", "good", "gopher", "gz"],
          "upper_bound(q) - lower_bound(q) counts only the names EQUAL to the query (gives [1, 0, 0, 0, 0]): the "
          "right end must be past every name that starts with q. Starting the block at upper_bound(q) (or "
          "bisect_right) leaves out a name equal to the query (gives [5, 2, 7, 1, 0]). Correct: [6, 2, 7, 1, 0]",
          queries=["go", "goa", "g", "gop", "gox"]),
    _case("F3", "follow-up: queries that end in z", ["az", "azure", "azz", "b", "ba", "bz", "z", "zz", "zzz"],
          'the end of the block when the query ends in z: lower_bound(q + "z") leaves out the names that continue '
          'with z (gives [2, 0, 1, 1, 1, 2]); raising the last letter with a carry (z becomes a and the letter '
          'before goes up) turns "az" into "ba" and also counts "b" (gives 4), and "z" and "zz" overflow. Raise the '
          "last letter without a carry ('z' + 1 = '{') or search for q + '{'. Correct: [3, 3, 2, 3, 1, 3]",
          queries=["az", "a", "zz", "z", "bz", "b"]),
    {"id": "F4", "label": "follow-up: 200,000 short queries, big blocks",
     "expected": "each count is a whole block: about 55,900 for a letter from a to p, about 3,500 for two letters, "
                 '100,000 for "q" and "qw"',
     "catches": "counting by walking from lower_bound to the end of the block (or from any match in both "
                "directions) is O(count) per query: billions of steps here. Two binary searches per query: about 40 "
                "comparisons",
     "doc": 'products = the T8 catalog without its "z" names (about 995,000 names)\nqueries = 200,000 random '
            'queries: half of them one letter from a to q (or "qw"), half two letters from a to p'},
]

SPEC = """Clarifications (reveal only when asked):
- products has 1 to 10^6 names, at most 10^7 letters in all; each name has 1 to 3000 letters a to z (no spaces,
  digits or capitals). The names are distinct and ALREADY sorted (the real round: "except that input was sorted"), in
  plain lexicographic order: the order of std::string's operator< and Python's <, where a name comes before every
  longer name that starts with it ("mouse" < "mousepad").
- word has 1 to 2 x 10^4 letters a to z (pasted text can be long). Return exactly len(word) lists: list i holds the
  suggestions after letters 0..i. Once nothing matches, the remaining lists are empty, but they are still there.
- A suggestion must START with the typed text (a common prefix, not a substring). A name equal to the typed text
  counts ("mouse" is suggested after "mouse").
- At most three names per list, the smallest in lexicographic order, smallest first (the catalog's order).
Key insight: the names that start with a prefix form one CONTIGUOUS block of the sorted list, and the block starts
at the first name >= the prefix (lower_bound): a name between two names that start with the prefix starts with it too.
So for each prefix, binary search for the block's start and take at most three names while they still start with the
prefix (if the block is empty, lower_bound lands on a name that does not match, or on the end). A longer prefix only
narrows the block, so its start never moves left (search from the previous start), and once a prefix has no match,
no longer prefix has one.
Reference approaches:
- Binary search per prefix (the real interviewer's hint; the validated C++ below): lower_bound(prefix), then up to
  three names while they start with the prefix. O(L log n) string comparisons for a word of L letters, each at most L
  letters (O(L^2 log n) letters in the worst case, far less in practice), plus the output; O(1) extra space.
- Two pointers that narrow the block: lo = 0, hi = n - 1; at letter i (character c), move lo right while lo <= hi and
  (products[lo] has at most i letters or products[lo][i] != c), and hi left in the same way; the block is [lo, hi],
  suggest products[lo .. min(lo + 2, hi)]. The pointers only move inward: O(n + L) plus the output, O(1) space.
  Correct and fine; ask why the matches stay contiguous.
- Trie (the 2022 L5 candidate's answer): insert the names in sorted order; each node keeps the first three names (or
  their indices) that pass through it; walk the word down and, once the walk leaves the trie, push empty lists. O(total
  letters) to build, O(L) to answer, but up to 10^7 nodes: with 26 child pointers a node takes over 200 bytes, about
  2 GB. Accept it, then push: "the list is already sorted: can you answer without building anything?"
- Brute force: for each prefix scan all n names. O(n * L) prefix checks, up to 2 x 10^10: too slow, and the large
  hidden tests time it out (a 20,000-letter word), even when most checks are only a length comparison. A scan that
  stops at the first letter without a match costs O(n * m), m the length of the deepest match (up to 3,000 letters:
  3 x 10^9 checks): the hidden tests cannot show that (their deep matches stay short), so judge it from the code and
  ask what happens when the word matches for 3,000 letters.
- Sorting again (std::sort, sorted) costs O(n log n) comparisons: harmless here but unneeded; ask why he sorts.
- A helper that takes the vector BY VALUE (int lowerBound(vector<string> products, string prefix)) copies the whole
  catalog at every letter: O(n * L) again. The large hidden tests time it out: point at the parameter.
C++ reference (base):
""" + CPP_BASE + """Traps to grill (paste the cases with --case):
- T1 a name equal to the typed text: upper_bound(prefix), or a binary search on products[mid] <= prefix, skips it.
  T1 also has four matches for "m": show three.
- T2 nothing matches after two letters: still one list per letter (breaking out of the loop, or a trie walk that
  stops at a missing child, returns too few lists); lower_bound("ape") lands on "apple", which must be checked.
- T3 the typed text sorts after every name: lower_bound is end(); products[n] is out of bounds.
- T4 fewer than three matches, then other names: take names only while they start with the prefix.
- T5 the last candidate stops matching: the two pointers need lo <= hi (with lo < hi it is never dropped).
- T6 starts with, not contains: find(prefix) != npos is wrong.
- T7 names shorter than the typed text and names that are prefixes of others: products[lo][i] past the end of a
  short name (Python IndexError, C++ at() throws); a trie DFS must list a node's own name before its children.
- T8 complexity: 995,000 names and a 20,000-letter word.
- Ask for the time and space, why the block is contiguous, and what changes if the list were not sorted.
Hint ladder: 1. "The list is sorted. Where in it are the names that start with "mo"?" 2. "They are next to each
other. How do you find the first of them fast?" 3. "Binary search for the first name >= the prefix (lower_bound):
the matches, if any, start there; take at most three while they still start with the prefix." For a trie answer:
"Your trie works. The list is already sorted, though: can you do it with no extra memory?"
Plan: base clarified, explained, coded and dry-run by about minute 20 (a trie or a scan first is fine; push for
binary search on the sorted list, the real round's hint). If he codes in C++, ask him to keep the signature from the
statement (vector<vector<string>> suggest(const vector<string>& products, const string& word)): the hidden tests look
for a function taking (vector<string>, string) that returns vector<vector<string>>. The room compiles C++17: if he
writes s.starts_with(p) (C++20), tell him to use s.compare(0, p.size(), p) == 0 or s.rfind(p, 0) == 0. Grill it (T1,
T2 and T3 on the block's ends, T6 if he checks with find, T5 if he uses two pointers, T8 on complexity). Then give the
follow-up with --case F1, let him code it, and grill it with F2 to F4. Use the remaining time for the discussion
follow-ups.
Follow-up F1 (coded; the question of three other Google rounds: posts 5604226, 5635549 and 7693483): for each query,
the number of names that start with it; up to 2 x 10^5 queries, at most 2 x 10^6 letters. The block of names that
start with q is [lower_bound(q), lower_bound(q2)) where q2 is q with its last letter raised by one ('z' + 1 = '{',
which sorts after every letter, so no carry is needed); or search for q + '{'; or upper_bound(q) with a comparator that
looks only at the first |q| letters: [](const string& key, const string& name) { return name.compare(0, key.size(),
key) > 0; }. The count is the difference: O(|q| log n) per query, O(1) extra space. In C++:
""" + CPP_COUNT + """Why the obvious right ends fail: upper_bound(q) is the end of the names EQUAL to q (counts 0 or 1;
F2: the 2024 phone-screen candidate was "missing an extra condition" there and was rejected); lower_bound(q + 'z')
leaves out the names that continue with z (F3); raising the last letter with a carry (z -> a, the letter before goes
up) also counts the names in between, like "b" for "az" (F3); walking from lower_bound to the end of the block (or from
any match in both directions, the 2024 candidate's first idea) is O(count) per query, up to 10^6, and times out (F4).
"Better than k log n?" (post 5635549's interviewer): a trie with a count per node answers in O(|q|) after O(total
letters) to build it (memory as above); with n = 10^6, log n is only 20. Traps: F2 (upper_bound(q) gives
[1, 0, 0, 0, 0]; upper_bound(q) as the left end gives [5, 2, 7, 1, 0]); F3 (q + "z" gives [2, 0, 1, 1, 1, 2]; the
carry counts 4 for "az"); F4 (O(count) walks time out). Hints: 1. "Where does the block of names that start with "go"
end?" 2. "What is the smallest string that comes after every name that starts with "go"?"
Discussion follow-ups:
(a) Backspace: the user can delete letters. Keep a STACK of the blocks [lo, hi) of the typed prefixes: a letter
    narrows the top block (two binary searches inside it) and pushes the new block; backspace pops. Each keystroke
    costs O(L log n) at most and the suggestions are the first three names of the top block (the day's stack pattern).
(b) Rank by popularity instead of lexicographic order (real search boxes; LeetCode 642 "Design Search Autocomplete
    System"): the block is the same, but its three most popular names need a range query: a segment tree or sparse
    table over the sorted list whose nodes keep their top three (O(log n) per query), or a trie whose nodes keep the
    top three of their subtree (an update fixes the nodes on one path).
(c) The catalog changes: inserting into a sorted vector is O(n); use a balanced tree (std::set, with lower_bound on
    it: O(log n) per update and query) or a trie; or batch the updates and rebuild.
(d) Scale: billions of names on many machines: shard by prefix range (the sorted order splits into ranges, a query
    goes to one shard), cache the suggestions of popular prefixes (most traffic is a few thousand short prefixes), or
    precompute the answers for all prefixes of up to a few letters.
(e) Unsorted input (LeetCode's version): sort once, O(n log n) comparisons, or build the trie. Typos ("did you mean"):
    a trie DFS that allows one edit.
(f) Trie or sorted array (the real interviewer's push): the sorted array needs no extra memory and no build, and it
    is already the index; the trie answers in O(L) without the log n factor, and handles updates, at a large memory
    cost.
Calibration (L4): Strong Hire = asks about the order, starts-with versus contains, a name equal to the typed text and
the lists after the matches run out without prompting; uses the sorted order on his own (lower_bound per prefix, or
the narrowing pointers) and explains why the matches are contiguous; clean code with every boundary right (the end of
the list, at most three, the prefix check, one list per letter); states O(L log n) comparisons (or O(n + L)) plus the
output; codes F1 with both ends right and knows why upper_bound(q) fails; good answers on the trie trade-off and the
backspace stack (the 2022 L4 candidate got Strong Hire after "further optimizing"). Hire = binary search or the
pointers after at most one hint (a trie or a scan first, then binary search when pushed), minor boundary bugs fixed
when shown, correct complexity, F1 working after a nudge on the right end. Leaning Hire = only the trie or the scan
(the 2022 L5 candidate "couldn't come up with binary search" after the hint and expected H, LH or LNH), or several
boundary bugs found by the interviewer; F1 with the right end wrong until shown. Leaning No Hire = no use of the
sorted order even with hints, or contains/starts-with or missing-list bugs he cannot fix; unclear complexity; no F1.
No Hire or below = no working solution.
Worked dry run (binary search) on example 1, products = [mobile, moneypot, monitor, mouse, mousepad] (indices 0 to 4),
word = "mouse": "m": lower_bound = 0 (mobile >= m); 0, 1 and 2 start with "m": [mobile, moneypot, monitor]. "mo": still
0, the same three. "mou": monitor < mou ('n' < 'u'), so lower_bound = 3; mouse and mousepad start with "mou", then the
end: [mouse, mousepad]. "mous" and "mouse": lower_bound = 3 ("mouse" >= "mouse": equal counts), the same two. The two
pointers on it: lo = 0, hi = 4; 'm' and 'o' keep everything; 'u' moves lo past mobile, moneypot and monitor (their
third letters are b, n and n) and keeps hi at mousepad: block [3, 4]; 's' and 'e' keep it. F1 on its example: "mo" ->
[lower_bound("mo") = 0, lower_bound("mp") = 5) = 5 names; "mon" -> [1, lower_bound("moo") = 3) = 2; "mouse" -> [3,
lower_bound("mousf") = 5) = 2; "mousepads" -> lower_bound = 5 (after mousepad), 0; "z" -> [5, 5) = 0."""

# ------------------------------------------------------------------------------------------------ entry points
# Names are compared lowercased and without underscores.
BASE_ORDER = ["suggest", "suggestions", "suggestedproducts", "getsuggestions", "searchsuggestions", "suggestproducts",
              "productsuggestions", "typeahead", "autocomplete", "autosuggest", "suggestionsystem", "solve"]
FOLLOWUP_ORDER = ["countmatches", "countmatch", "countprefixes", "countprefix", "countwithprefix", "prefixcounts",
                  "prefixcount", "countproducts", "matchcounts", "nummatches", "numberofmatches", "countqueries",
                  "countall", "batchcount", "counts", "count"]
FOLLOW_KEYS = ("count", "num", "howmany", "total", "batch", "queries", "follow")
MAIN_KEYS = ("suggest", "typeahead", "autocomplete", "complete", "search", "product")
HELPER_KEYS = ("lower", "upper", "bound", "bisect", "binary", "bsearch", "starts", "isprefix", "hasprefix", "helper",
               "find", "insert", "dfs", "collect", "check", "valid", "first", "index", "position", "print", "debug",
               "show")
SINGLE = {"q", "query", "prefix", "p", "pre", "word", "w", "s", "key", "target", "x", "text", "typed", "searchword",
          "term", "pattern", "t"}  # the second parameter of a one-query helper, like count(products, prefix)
LISTY = {"queries", "qs", "words", "prefixes", "terms", "batch", "searches", "requests", "keys", "patterns", "texts"}


def _rank(keys, followup, seconds=None):
    """Index of the entry point among the candidate's two-argument functions (keys: names lowercased without
    underscores; seconds: the names of their second parameters, Python only), or None. Base: a name from the
    statement, then names that look like the main function, then any non-helper, never a follow-up name or a function
    that takes a list of queries. Follow-up: a follow-up name whose second parameter is not a single query."""
    seconds = seconds or [""] * len(keys)
    follow = [any(k in key for k in FOLLOW_KEYS) for key in keys]
    helper = [any(k in key for k in HELPER_KEYS) for key in keys]
    idx = range(len(keys))
    if followup:
        ok = [i for i in idx if seconds[i] not in SINGLE]
        groups = (sorted((i for i in ok if keys[i] in FOLLOWUP_ORDER), key=lambda i: FOLLOWUP_ORDER.index(keys[i])),
                  [i for i in ok if follow[i] and not helper[i]][::-1],
                  [i for i in ok if follow[i]][::-1])
    else:
        main = [i for i in idx if not follow[i] and seconds[i] not in LISTY]
        groups = (sorted((i for i in main if keys[i] in BASE_ORDER), key=lambda i: BASE_ORDER.index(keys[i])),
                  [i for i in main if not helper[i] and any(k in keys[i] for k in MAIN_KEYS)][::-1],
                  [i for i in main if not helper[i]][::-1],
                  [i for i in main if any(k in keys[i] for k in MAIN_KEYS)][::-1],
                  main[::-1])
    return next((g[0] for g in groups if g), None)


def _second(fn):
    try:
        ps = [p for p in inspect.signature(fn).parameters.values()
              if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    except (TypeError, ValueError):
        return ""
    return ps[1].name.lower().replace("_", "") if len(ps) > 1 else ""


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 2)]
    i = _rank([_norm(label) for label, _ in cands], followup, [_second(fn) for _, fn in cands])
    if i is None:
        raise EntryNotFound("no " + ("follow-up function count_matches(products, queries)" if followup
                                     else "function taking (products, word)") + " found")
    return cands[i][1], cands[i][0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        if t["scope"] == "followup":
            return _pick(ns, True)[0](list(t["products"]), list(t["queries"]))
        return fn(list(t["products"]), t["word"])
    run.label = label
    return run


# ------------------------------------------------------------------------------------------------ C++
# cpp_runner passes integers, integer vectors, grids and space-free word lists, and prints integers, booleans, integer
# vectors and word lists. This question takes one word and returns lists of names, so each CPP scope carries a
# "chooser", which cpp_runner._choose calls instead of its own signature matching (only for scopes that have one, so
# every other problem is unaffected).
# - Base: the candidate's function taking (vector<string>, string) and returning vector<vector<string>> is presented to
#   the driver as taking two "svec" parameters, the second of type WORD_TYPE. The word travels as a list of one-letter
#   words (cpp_args), which the driver's "svec" loop reads letter by letter into the __Word (a std::string), so his
#   function gets a plain string (by value, by reference or as a string_view). The driver prints the result with
#   __psvec; CPP_PRELUDE adds an overload of it for vector<vector<string>> (a non-template, so it wins over the
#   driver's template) that prints the number of tokens, then "@k" before each list of k names and "#name" for each
#   name: _parse("svec") reads that as a word list and check() decodes it (_lists).
# - Follow-up: (vector<string>, vector<string>) returning a vector of integers fits the runner's own kinds; its chooser
#   checks the return type too, so a helper with the same parameters is not taken for it.
# If cpp_runner gets kinds for one string and for lists of lists, these hooks can go.
WORD_TYPE = "__Word"
CPP_PRELUDE = """struct __Word : std::string {  // the typed word, read letter by letter by the driver (see dsa05.py)
    explicit __Word(size_t n) : std::string(n, ' ') {}
};
static void __psvec(const std::vector<std::vector<std::string>>& lists) {  // "@k" per list, "#name" per name
    size_t tokens = lists.size();
    for (const auto& names : lists) tokens += names.size();
    std::cout << tokens;
    for (const auto& names : lists) {
        std::cout << " @" << names.size();
        for (std::string name : names) {
            for (char& c : name)
                if ((unsigned char)c <= ' ' || (unsigned char)c >= 127) c = '?';
            std::cout << " #" << name;
        }
    }
}
"""
CPP_LIST = re.compile(r"^(?:std::)?vector\s*<\s*(?:std::)?string\s*>$")
CPP_WORD = re.compile(r"^(?:std::)?(?:string|string_view|basic_string<char>)$")
RET_LISTS = re.compile(r"^(?:std::)?vector<(?:std::)?vector<(?:std::)?string>>$")
RET_COUNTS = re.compile(r"^(?:std::)?vector<(?!(?:std::)?(?:string|vector|basic_string)\b)[\w:]+>$")
NOT_ALIAS = {"int", "long", "longlong", "short", "unsigned", "bool", "char", "void", "double", "float", "size_t",
             "string", "std::string", "int64_t", "int32_t", "ll", "auto"}


def _ret(ret):
    """A return type without comments, access labels, specifiers, attributes and spaces ("" when it sits on the line
    above the function's name)."""
    t = re.sub(r"/\*.*?\*/|//[^\n]*|\b(?:public|private|protected)\s*:|\[\[[^\]]*\]\]", " ", ret, flags=re.DOTALL)
    t = re.sub(r"\b(?:static|inline|virtual|constexpr|friend|const|explicit)\b", " ", t)
    return re.sub(r"\s+", "", t)


def _cpp_choose(funcs, followup):
    """The candidate's function for a scope: two parameters (vector<string>, string) for the base, (vector<string>,
    vector<string>) for the follow-up, with the right return type; failing that, auto or a type on the line above, then
    a typedef name like vvs; among several, by name as in Python."""
    second, want = (CPP_LIST, RET_COUNTS) if followup else (CPP_WORD, RET_LISTS)
    fits = [f for f in funcs if len(f["types"]) == 2 and CPP_LIST.match(f["types"][0]) and second.match(f["types"][1])]
    rets = [_ret(f["ret"]) for f in fits]
    pool = ([f for f, r in zip(fits, rets) if want.match(r)] or [f for f, r in zip(fits, rets) if r in ("auto", "")]
            or [f for f, r in zip(fits, rets) if re.fullmatch(r"[A-Za-z_]\w*", r) and r not in NOT_ALIAS
                and not re.match(r"(?:unsigned|signed|long|short|int|u?int\d|size_t|char|bool|double|float)", r)])
    if not pool:
        return None
    i = _rank([_norm(f["name"]) for f in pool], followup)
    f = pool[len(pool) - 1 if i is None else i]
    return f if followup else dict(f, types=[f["types"][0], WORD_TYPE])


CPP = {"base": {"params": ["svec", "svec"], "returns": "svec",
                "chooser": lambda funcs, sc, taken: _cpp_choose(funcs, False),
                "names": ["suggest", "suggestedProducts", "suggestions", "getSuggestions", "typeahead",
                          "autocomplete"]},
       "followup": {"params": ["svec", "svec"], "returns": "vec",
                    "chooser": lambda funcs, sc, taken: _cpp_choose(funcs, True),
                    "names": ["count_matches", "countMatches", "count_prefixes", "countPrefixes", "prefixCounts"]}}


def cpp_args(t):
    if t["scope"] == "followup":
        return [t["products"], t["queries"]]
    return [t["products"], list(t["word"])]


# ------------------------------------------------------------------------------------------------ checking
def _decode(tokens):
    """The C++ printer's tokens ("@k" before each list of k names, "#name" for each name) as lists, or None."""
    out, i = [], 0
    while i < len(tokens):
        head = tokens[i]
        if not (head[:1] == "@" and head[1:].isdigit()):
            return None
        k = int(head[1:])
        names = tokens[i + 1:i + 1 + k]
        if len(names) != k or not all(x[:1] == "#" for x in names):
            return None
        out.append([x[1:] for x in names])
        i += 1 + k
    return out


def _lists(got):
    """The candidate's lists of names (C++ output decoded), or None if it is not a sequence of sequences of strings."""
    if isinstance(got, (list, tuple)) and all(isinstance(x, str) for x in got) and (not got or got[0][:1] == "@"):
        return _decode(got)
    if isinstance(got, (str, bytes, dict)) or not hasattr(got, "__iter__"):
        return None
    out = []
    for row in got:
        if isinstance(row, (str, bytes, dict)) or not hasattr(row, "__iter__"):
            return None
        row = list(row)
        if not all(isinstance(x, str) for x in row):
            return None
        out.append(row)
    return out


def _in_catalog(products, name):
    j = bisect_left(products, name)
    return j < len(products) and products[j] == name


def _why(row, exp, prefix, products):
    """Why one list of suggestions is wrong."""
    if len(row) > 3:
        return "more than three suggestions"
    bad = [x for x in row if not x.startswith(prefix)]
    if bad:
        x = short(bad[0], 40)
        if prefix in bad[0]:
            return f"{x} contains the typed text but does not start with it"
        if not _in_catalog(products, bad[0]):
            return f"{x} is not in the catalog"
        return f"{x} does not start with the typed text (taken without checking the prefix?)"
    if not all(_in_catalog(products, x) for x in row):
        return "a name that is not in the catalog"
    lo = bisect_left(products, prefix)
    block = [x for x in products[lo:lo + 4] if x.startswith(prefix)]
    if exp[:1] == [prefix] and row == [x for x in block if x != prefix][:3]:
        return "the name equal to the typed text is missing (upper_bound instead of lower_bound?)"
    if not row:
        return "no suggestions, but names start with it"
    if len(row) < len(exp) and row == exp[:len(row)]:
        return f"only {len(row)} of the {len(exp)} suggestions"
    return "not the first matches in lexicographic order"


def _ints(got):
    if isinstance(got, (str, bytes, dict, set, frozenset)) or not hasattr(got, "__iter__"):
        return None
    out = []
    for v in got:
        if is_int(v):
            out.append(v)
        elif isinstance(v, float) and v.is_integer():
            out.append(int(v))
        else:
            return None
    return out


def _carry(q):
    """q with its last letter raised the carrying way (a trailing z becomes a and the letter before it goes up); None
    when q is all z's."""
    s, i = list(q), len(q) - 1
    while i >= 0 and s[i] == "z":
        s[i], i = "a", i - 1
    if i < 0:
        return None
    s[i] = chr(ord(s[i]) + 1)
    return "".join(s)


def _why_count(v, q, products):
    """The common wrong right ends that give the count v for query q."""
    lo = bisect_left(products, q)
    hi = bisect_left(products, past(q), lo)
    equal = int(lo < len(products) and products[lo] == q)
    hits = []
    if v == equal:
        hits.append("only the names equal to the query (upper_bound(q) as the right end)")
    if equal and v == hi - lo - 1:
        hits.append("the name equal to the query is left out (upper_bound(q) as the left end)")
    if v == bisect_left(products, q + "z", lo) - lo:
        hits.append('the names that continue with z are left out (q + "z" as the right end)')
    c = _carry(q)
    if c is not None and v == bisect_left(products, c, lo) - lo:
        hits.append("what raising the last letter with a carry gives")
    if not hits and abs(v - (hi - lo)) == 1:
        hits.append("off by one")
    return "; ".join(hits)


def _check_counts(got, t):
    exp, queries = t["expected"], t["queries"]
    res = _ints(got)
    if res is None:
        return False, f"returned {short(got)}; expected a list of {len(exp)} integers, one per query"
    if res == exp:
        return True, f"{len(res)} counts" + (f": {short(res, 80)}" if len(res) <= 8 else "")
    if len(res) != len(exp):
        return False, f"returned {len(res)} counts for {len(exp)} queries"
    i = next(k for k in range(len(res)) if res[k] != exp[k])
    q = queries[i]
    why = _why_count(res[i], q, t["products"])
    shown = repr(q) if len(q) <= 30 else f"a query of {len(q)} letters"
    return False, f"query {i + 1} of {len(exp)}, {shown}: returned {res[i]}, expected {exp[i]}" + (f": {why}" if why
                                                                                                   else "")


def check(got, t):
    if t["scope"] == "followup":
        return _check_counts(got, t)
    exp, word = t["expected"], t["word"]
    res = _lists(got)
    if res is None:
        return False, f"returned {short(got)}; expected {len(exp)} lists of names, one per typed letter"
    shown = f" for {word!r}" if len(word) <= 30 else f" for a word of {len(word)} letters"
    if res == exp:
        if len(exp) <= 3 and sum(map(len, exp)) <= 6:
            return True, f"{short(res, 100)}{shown}"
        return True, f"{len(res)} lists, {sum(map(len, res))} suggestions{shown}"
    i = next((k for k in range(min(len(res), len(exp))) if res[k] != exp[k]), None)
    if i is None:
        if len(res) < len(exp):
            return False, (f"returned {len(res)} lists for a word of {len(exp)} letters; the first {len(res)} are "
                           f"right, but every letter needs a list (an empty one once nothing matches)")
        return False, f"returned {len(res)} lists for a word of {len(exp)} letters; the first {len(exp)} are right"
    prefix = word[:i + 1]
    where = repr(prefix) if len(prefix) <= 30 else f"the first {i + 1} letters"
    count = "" if len(res) == len(exp) else f" ({len(res)} lists for {len(exp)} letters)"
    why = _why(res[i], exp[i], prefix, t["products"])
    return False, (f"after {where}: returned {short(res[i], 90)}, expected {short(exp[i], 90)}{count}"
                   + (f": {why}" if why else ""))


# ------------------------------------------------------------------------------------------------ hidden tests
def hidden_tests():
    tests = []

    # "products" and "word" are the problem's input, "queries" the follow-up's; "timeout" and "cpp_timeout" are the
    # runners' time limits in seconds.
    def add(label, products, word, cpp_timeout=2):
        tests.append({"label": label, "scope": "base", "products": products, "word": word,
                      "expected": reference(products, word), "timeout": 10, "cpp_timeout": cpp_timeout})

    def add2(label, products, queries, cpp_timeout=2):
        tests.append({"label": label, "scope": "followup", "products": products, "queries": queries,
                      "expected": reference_counts(products, queries), "timeout": 10, "cpp_timeout": cpp_timeout})

    def case(cid):
        c = next(c for c in CASES if c["id"] == cid)
        ns = {}
        exec(c["doc"], {}, ns)
        return c["label"], ns

    # Small tests first, then large ones: both runners stop after three timeouts.
    add("example 1 from the statement", *EXAMPLES[0])
    add("example 2 from the statement", *EXAMPLES[1])
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6", "T7"):
        label, ns = case(cid)
        add(label, ns["products"], ns["word"])
    for label, products, word in [
            ("one name, typed in full (LeetCode's havana example)", ["havana"], "havana"),
            ("one name, and the word runs past it", ["a"], "aa"),
            ("one letter typed", EX1, "m"),
            ("no match from the first letter", ["b", "c"], "a"),
            ("the word sorts before every name", ["bb", "cc"], "ab"),
            ("exactly three matches, then another name", ["xa", "xb", "xc", "y"], "x"),
            ("the matches are the last two names", ["a", "zy", "zz"], "z"),
            ("the match is the last name", ["a", "b", "zz"], "zz"),
            ("names that are prefixes of each other", ["a", "aa", "aaa", "aaaa"], "aaaaa"),
            ("the word is a name plus one letter", ["bag", "bags", "bat"], "bagsy"),
            ("the second letter narrows to one name in the middle", ["ab", "bc", "bd", "be", "cf"], "bd"),
            ("z names at the end of the list", ["y", "z", "za", "zb", "zc", "zz"], "zz"),
            ("names of 300 letters", ["a" * 300, "a" * 299 + "b", "b"], "a" * 301),
            ("26 names, one per letter", list(ALPHABET), "q"),
            ("each letter starts a smaller block", ["ab", "abc", "abd", "ac", "b", "ba"], "abd")]:
        add(label, products, word)
    rng = random.Random(2020208)
    for i in range(150):
        letters = rng.choice(("ab", "abc", "az", "xyz", "mno", ALPHABET))
        longest = rng.randint(1, 6)
        products = random_catalog(rng, rng.randint(1, 12), letters, longest)
        word = random_word(rng, products, letters, longest)
        add(f"random n={len(products)} L={len(word)} #{i + 1}", products, word)

    add2("follow-up: example", *FOLLOWUP_EXAMPLE)
    for cid in ("F2", "F3"):
        label, ns = case(cid)
        add2(label, ns["products"], ns["queries"])
    for label, products, queries in [
            ("one name: the query equals it, cuts it short or runs past it", ["havana"],
             ["havana", "h", "havanas", "a", "i"]),
            ("every name matches", ["ka", "kb", "kc"], ["k"]),
            ("queries before, between and after the names", ["m", "n"], ["a", "z", "l", "o", "mm"]),
            ("queries longer than every name", ["ab", "abc"], ["abcd", "abcde", "abd"]),
            ("the last name, and queries past it", ["a", "b", "zz"], ["zz", "zzz", "z", "zy"]),
            ("repeated queries", EX1, ["mo", "mo", "mou", "mo"]),
            ("names that are prefixes of each other", ["a", "aa", "aaa", "aaaa"], ["a", "aa", "aaa", "aaaa", "aaaaa"]),
            ("example 2's catalog", EX2, ["b", "ba", "bag", "bags", "c", "box", "boxes", "bz"]),
            ("queries ending in z next to names with z", ["y", "yz", "yza", "z", "za", "zz"],
             ["yz", "y", "z", "zz", "yy"]),
            ("queries ending in z, then names one letter up", ["az", "azz", "b", "ba", "baa", "bz", "c"],
             ["az", "a", "azz", "bz", "b", "z"]),
            ("a query ending in zz before the next letter's names", ["mz", "mzz", "n", "na"], ["mz", "mzz", "m"]),
            ("a query ending in z right before z", ["yz", "z", "za", "zz"], ["yz", "zz", "z"])]:
        add2("follow-up: " + label, products, queries)
    for i in range(40):
        letters = rng.choice(("ab", "abc", "az", "xyz", "mno", ALPHABET))
        longest = rng.randint(1, 6)
        products = random_catalog(rng, rng.randint(1, 12), letters, longest)
        queries = [random_query(rng, products, letters, longest) for _ in range(rng.randint(1, 8))]
        add2(f"follow-up: random n={len(products)} queries={len(queries)} #{i + 1}", products, queries)

    # The catalog of the large tests has about 995,000 names. The 20,000-letter words make a scan of every name at
    # every letter take 8 s or more even when most checks are a length comparison, and a helper that takes the vector
    # by value copies the catalog 20,000 times; the reference takes about 0.5 s, mostly reading the input. The deep
    # matches stay at most 200 letters deep, so that a scan that stops at the first letter without a match passes
    # clearly (under 1.5 s) whatever its prefix check: SPEC says to judge it from the code. In the follow-up, O(n) or
    # O(count) work per query (200,000 queries, blocks of thousands of names) times out.
    catalog = big_catalog(rng)
    word = "z" + "".join(rng.choices(ALPHABET, k=19999))
    word = word[:100] + "n" + word[101:]
    add("large: 995,000 names, a 20,000-letter word that matches the last names for 200 letters (the T8 case)",
        catalog + ["z", word[:100] + "e", word[:200]], word, cpp_timeout=3)
    add("large: 995,000 names, a 20,000-letter word that leaves the catalog after 4 letters", catalog,
        "abcdq" + "".join(rng.choices(ALPHABET, k=19995)), cpp_timeout=3)
    stairs = sorted("".join(t) for k in range(1, 7) for t in itertools.product("abc", repeat=k))
    add("large: names z...zy of 2 to 1,001 letters, the word is 1,001 z's",
        stairs + ["z" * k + "y" for k in range(1, 1001)], "z" * 1001, cpp_timeout=3)

    letters = DENSE + "q"
    queries = []
    for _ in range(200000):
        r = rng.random()
        if r < 0.7:
            queries.append("".join(rng.choices(letters, k=rng.randint(1, 6))))
        elif r < 0.95:
            queries.append(STEM[:rng.randint(1, 20)] + "".join(rng.choices(ALPHABET, k=rng.choice((0, 0, 0, 1, 2)))))
        else:
            queries.append(rng.choice(catalog))
    add2("follow-up large: 200,000 mixed queries over 995,000 names", catalog, queries, cpp_timeout=3)
    singles, doubles = list(letters) + ["qw"], [a + b for a in DENSE for b in DENSE]
    add2("follow-up large: 200,000 one- and two-letter queries, each matching thousands of names (the F4 case)",
         catalog, [rng.choice(singles) if rng.random() < 0.5 else rng.choice(doubles) for _ in range(200000)],
         cpp_timeout=3)
    return tests

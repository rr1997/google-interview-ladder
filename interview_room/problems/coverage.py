"""Who is on shift? Real Google L3/L4 onsite question (Taipei, May 2025; leetcode.com/discuss/post/6806755)."""
import random
import re
from urllib.parse import unquote

from .common import find_function, short

ID = "coverage"
TITLE = "Who is on shift?"
LEVELS = ["L4", "L5"]
TOPIC = "Intervals and sweep line"
SOURCE = "Google L3/L4 virtual onsite, Taipei, May 2025 (leetcode.com/discuss/post/6806755)"

STATEMENT = """Problem: Who is on shift?

You get a list of shifts. Each row is (name, start, end): that person is on shift from start to end.

Return the timeline: a list of (start, end, names) segments in time order, where names are the
people on shift during that segment, sorted alphabetically. Leave out times when nobody is on shift.

Example input:
    ("Abby",   10,  50)
    ("Ben",    60, 100)
    ("Carla",  80, 120)
    ("Donna", 150, 300)

Output:
    (10,  50,  ["Abby"])
    (60,  80,  ["Ben"])
    (80,  100, ["Ben", "Carla"])
    (100, 120, ["Carla"])
    (150, 300, ["Donna"])

Implement: shift_timeline(shifts) -> list of (start, end, names)
C++: vector<Segment> shift_timeline(vector<Shift>& shifts), with these structs (already defined):
    struct Shift { string name; int start, end; };
    struct Segment { int start, end; vector<string> names; };"""

EXAMPLE = [("Abby", 10, 50), ("Ben", 60, 100), ("Carla", 80, 120), ("Donna", 150, 300)]


def reference(shifts):
    events = {}
    for name, s, e in shifts:
        if s < e:
            events.setdefault(s, []).append((name, 1))
            events.setdefault(e, []).append((name, -1))
    count, out, prev, active = {}, [], None, ()
    for t in sorted(events):
        if active:
            if out and out[-1][1] == prev and out[-1][2] == active:
                out[-1] = (out[-1][0], t, active)
            else:
                out.append((prev, t, active))
        for name, d in events[t]:
            v = count.get(name, 0) + d
            if v:
                count[name] = v
            else:
                count.pop(name, None)
        active = tuple(sorted(count))
        prev = t
    return [(s, e, list(n)) for s, e, n in out]


def brute(shifts):
    times = sorted({t for _, s, e in shifts for t in (s, e)})
    out = []
    for a, b in zip(times, times[1:]):
        names = tuple(sorted({n for n, s, e in shifts if s <= a < e}))
        if not names:
            continue
        if out and out[-1][1] == a and out[-1][2] == names:
            out[-1] = (out[-1][0], b, names)
        else:
            out.append((a, b, names))
    return [(s, e, list(n)) for s, e, n in out]


def _fmt(rows):
    return "shifts = [\n" + "".join(f"    ({n!r}, {s}, {e}),\n" for n, s, e in rows) + "]" if rows else "shifts = []"


def _out(segs):
    return "[" + ", ".join(f"({s}, {e}, {n})" for s, e, n in segs) + "]"


def _case(cid, label, rows, catches):
    return {"id": cid, "label": label, "expected": _out(reference(rows)), "catches": catches, "doc": _fmt(rows)}


CASES = [
    _case("C1", "shifts that touch", [("Abby", 10, 50), ("Ben", 50, 70)],
          "closed intervals or emitting a zero-length segment at 50"),
    _case("C2", "same start time (the original follow-up)", [("Abby", 10, 50), ("Apple", 10, 40), ("Ben", 60, 100)],
          "handling several events at the same time"),
    _case("C3", "identical shifts", [("Abby", 10, 50), ("Apple", 10, 50)], "duplicate boundaries; one segment with both names"),
    _case("C4", "a shift inside another", [("Ann", 10, 100), ("Bob", 20, 30)], "nested intervals: segment before, during, after"),
    _case("C5", "same person, overlapping shifts", [("Ann", 10, 50), ("Ann", 30, 70)],
          "using a set: Ann leaves at 50 but is still on shift; names must be unique (expected one segment)"),
    _case("C6", "same person, back-to-back shifts", [("Ann", 10, 30), ("Bob", 10, 20), ("Bob", 20, 30)],
          "segments must split only when the set of people changes: expected one segment 10-30"),
    _case("C7", "unsorted input with a gap", [("Donna", 150, 300), ("Abby", 10, 50)], "forgetting to sort; emitting the gap"),
    _case("C8", "empty input", [], "crashing on an empty list"),
    _case("C9", "10^5 shifts, times up to 10^9", [("(100000 rows)", 0, 10 ** 9)],
          "an array indexed by time (10^9 cells); O(N^2) scans"),
]
CASES[-1]["expected"] = "(performance discussion)"
CASES[-1]["doc"] = "100,000 shifts, times between 0 and 1,000,000,000"

SPEC = """Clarifications (reveal only when asked):
- A shift covers [start, end): end is exclusive, so shifts that touch don't overlap and no zero-length segment appears.
- start < end, both integers between 0 and 10^9. Up to 10^5 rows. Input is not sorted.
- The same person can appear in several rows; their shifts may overlap or touch. Each name appears once per segment.
- A new segment starts only when the set of people on shift changes (so back-to-back shifts of the same person merge).
- Return a list; tuples or lists are fine. Empty input returns an empty list.
- C++: Shift and Segment are predefined as in the statement (his own copies of them are dropped); he may also take
  vector<tuple<string, int, int>> or his own row struct and return vector<tuple<int, int, vector<string>>> or his own
  segment struct (the hidden tests take any of them, free function or Solution method).
Reference solution: sweep line. Build events (time, +1 name) and (time, -1 name), sort by time, process ALL events at the same
time together, keep a count per name, and between consecutive event times emit (prev, t, sorted active names) when not empty,
merging with the previous segment when it is contiguous and has the same names. O(N log N) plus output size.
Weak approaches to catch: an array indexed by time (10^9); for every pair of boundaries scanning all shifts (O(N^2));
a set instead of per-name counts (C5 breaks: Ann leaves at 50 but is still on shift); not grouping events at the same time
(C2, C6 produce zero-length or split segments); closed-interval thinking (C1).
Worst-case output size is O(N^2) (nested shifts): a strong candidate notices and can discuss returning changes instead.
Hint ladder: 1. "What changes the answer as time moves forward?" 2. "What if you only look at times where someone starts or
ends?" 3. "How would you know who is on shift right after a given time?"
Follow-ups:
- (a) L4: "Answer many queries: who is on shift at time t?" Precompute the timeline, binary search the segment.
- (b) L4: "Return only segments where at least K people are on shift." Small change to the sweep.
- (c) L5: "Shifts arrive one at a time and we need the timeline after each insert." Ordered map of boundaries / segment tree
  over compressed times; discuss cost per insert.
- (d) L5: "Billions of shifts that don't fit in memory." External sort of events, then one streaming pass; output deltas.
Calibration: Hire at L4 = correct sweep with per-name counts, same-time events grouped, correct merge, tested on touching and
duplicate cases, O(N log N). Strong Hire = gets the clarifications right up front, handles C5/C6 unprompted, clean code, a
follow-up coded. Leaning No Hire = time-indexed array or O(N^2) without improvement, or C5/C6 bugs not fixed after probing."""


def entry(ns):
    fn, label = find_function(ns, ["shift_timeline", "shiftTimeline", "timeline", "get_timeline", "solve"], 1,
                              ("timeline", "shift", "cover", "segment"))

    def run(t):
        return fn([tuple(r) for r in t["shifts"]])
    run.label = label
    return run


# ------------------------------------------------------------------------------------------------ C++
# His function takes the shifts as one vector (of the predefined Shift, a tuple<string, int, int> or a struct of his own)
# and returns a vector of segments (Segment, a tuple<int, int, vector<string>> or his own struct). cpp_runner has no
# parameter kind for rows that mix a string with integers, so the scope's "chooser" takes his one-vector function and
# presents its parameter to the driver as a "vec" of type __Rows<his type> (CPP_PRELUDE): its constructor reads the
# rows (name start end) from stdin and builds his row type, and it hides begin() and end(), so the driver's own read
# loop finds nothing to read (the dsa04 trick). A __psvec overload prints the segments he returns as tokens after the
# tag "#timeline": start end k name_1 ... name_k, each name as "=" + the name with '%' and whitespace %-escaped; check()
# decodes them. His own definitions of Shift and Segment (pasted from the statement) are dropped (CPP_STRIP), so the
# predefined ones are used.
CPP_TAG = "#timeline"
CPP_PRELUDE = r"""struct Shift {
    std::string name;
    int start = 0, end = 0;
    Shift() = default;
    Shift(std::string name, long long start, long long end) : name(std::move(name)), start(start), end(end) {}
};
struct Segment {
    int start = 0, end = 0;
    std::vector<std::string> names;
    Segment() = default;
    Segment(long long start, long long end, std::vector<std::string> names)
        : start(start), end(end), names(std::move(names)) {}
};
template <class T> static T __shift_row(const std::string& name, long long s, long long e) {
    if constexpr (std::is_constructible_v<T, const std::string&, long long, long long>) {
        return T(name, s, e);
    } else {  // a plain struct of his: the string member gets the name, the first number the start, the second the end
        T row{};
        auto& [a, b, c] = row;
        int k = 0;
        auto put = [&](auto& m) {
            using M = std::decay_t<decltype(m)>;
            if constexpr (std::is_arithmetic_v<M>) m = static_cast<M>(k++ == 0 ? s : e);
            else m = name;
        };
        put(a), put(b), put(c);
        return row;
    }
}
static bool __word(std::streambuf* in, std::string& w) {  // the next whitespace-separated token from stdin
    w.clear();
    int c = in->sbumpc();
    while (c != EOF && std::isspace(c)) c = in->sbumpc();
    for (; c != EOF && !std::isspace(c); c = in->sbumpc()) w += static_cast<char>(c);
    return !w.empty();
}
template <class V> struct __Rows : V {  // the shifts, read from stdin as "name start end" rows (see coverage.py)
    explicit __Rows(size_t n) {
        this->reserve(n);
        std::streambuf* in = std::cin.rdbuf();
        std::string name, s, e;
        for (size_t i = 0; i < n && __word(in, name) && __word(in, s) && __word(in, e); i++)
            this->push_back(__shift_row<typename V::value_type>(name, std::stoll(s), std::stoll(e)));
    }
    long long* begin() { return nullptr; }
    long long* end() { return nullptr; }
};
static void __put_name(std::string& out, std::string_view n) {  // " =name", '%' and whitespace %-escaped
    out += " =";
    for (char ch : n) {
        if (ch == '%' || std::isspace(static_cast<unsigned char>(ch))) {
            out += '%';
            out += "0123456789ABCDEF"[static_cast<unsigned char>(ch) >> 4];
            out += "0123456789ABCDEF"[ch & 15];
        } else {
            out += ch;
        }
    }
}
template <class S> static void __psvec(const std::vector<S>& v) {
    if constexpr (std::is_convertible_v<const S&, std::string_view>) {  // a vector of strings, printed as usual
        std::cout << v.size();
        for (const auto& x : v) std::cout << ' ' << x;
    } else {  // his segments, (start, end, names) in any member order, as tokens after the tag (see coverage.py)
        std::string out = " #timeline";
        size_t tokens = 1;
        std::vector<long long> times;
        std::vector<std::string_view> names;
        for (const auto& seg : v) {
            const auto& [a, b, c] = seg;
            times.clear();
            names.clear();
            auto take = [&](const auto& m) {
                using M = std::decay_t<decltype(m)>;
                if constexpr (std::is_arithmetic_v<M>) {
                    times.push_back(static_cast<long long>(m));
                } else if constexpr (std::is_convertible_v<const M&, std::string_view>) {  // "Ben, Carla"
                    std::string_view sv = m;
                    for (size_t i = 0, j; i < sv.size(); i = j + 1) {
                        j = std::min(sv.find_first_of(", \t\n", i), sv.size());
                        if (j > i) names.push_back(sv.substr(i, j - i));
                    }
                } else {
                    for (const auto& x : m) names.push_back(std::string_view(x));
                }
            };
            take(a), take(b), take(c);
            times.resize(2);
            for (long long x : {times[0], times[1], static_cast<long long>(names.size())}) {
                out += ' ';
                out += std::to_string(x);
            }
            for (std::string_view n : names) __put_name(out, n);
            tokens += 3 + names.size();
        }
        std::cout << tokens;
        std::cout.write(out.data(), static_cast<std::streamsize>(out.size()));
    }
}
"""
# His own Shift or Segment (copied from the statement, a forward declaration, or with a constructor) is removed. Only
# definitions that start a line or follow a ';' or '}' count, so a comment that mentions them is left alone.
CPP_STRIP = r"(?m)(?:^|(?<=[;}]))[ \t]*(?:struct|class)\s+(?:Shift|Segment)\b(?=\s*(?:final\s*)?[{;])(?:\s*final\b)?"
_CPP_VEC = re.compile(r"^(?:std::)?vector\s*<\s*(.+?)\s*>$")
_CPP_NOT_ROW = re.compile(r"^(?:(?:std::)?(?:string|string_view|vector|pair|array)\b|(?:unsigned\s+|signed\s+)?"
                          r"(?:int|long|short|char|bool|double|float|size_t|u?int\d+_t)\b)")
CPP_NAMES = ["shift_timeline", "shiftTimeline", "timeline", "get_timeline", "getTimeline", "build_timeline",
             "buildTimeline", "who_is_on_shift", "whoIsOnShift", "on_shift", "onShift", "coverage", "solve"]
CPP_REQUIRE = ("timeline", "shift", "cover", "segment", "schedule", "onduty", "roster")
CPP_EXCLUDE = ("sort", "merge", "print", "show", "dump", "debug", "display", "helper", "event", "build_events", "add",
               "emit", "flush", "push", "compare", "cmp", "less", "parse", "read", "test", "check")


def _cpp_row_type(typ):
    """The element type of a vector of rows (a struct or a tuple), or None for vectors of numbers, strings, pairs."""
    m = _CPP_VEC.match(typ)
    return m.group(1) if m and not _CPP_NOT_ROW.match(m.group(1)) else None


def _cpp_result(ret):
    """False for void and scalar return types (helpers); an empty type (on the line above) or auto is allowed."""
    t = re.sub(r"\b(?:public|private|protected)\s*:|\b(?:static|inline|virtual|constexpr|friend|const)\b", " ", ret)
    return not re.search(r"\bvoid\b|^\s*(?:int|long|long\s+long|bool|size_t|double)\s*$", t)


def _cpp_choose(funcs, sc, taken):
    def low(f):
        return f["name"].lower().replace("_", "")

    fits = [f for f in funcs if f not in taken and len(f["types"]) == 1 and _cpp_row_type(f["types"][0])
            and _cpp_result(f["ret"])]
    wanted = [n.lower().replace("_", "") for n in CPP_NAMES]
    named = sorted((f for f in fits if low(f) in wanted), key=lambda f: wanted.index(low(f)))
    if named:
        f = named[0]
    else:
        pool = [f for f in fits if any(k in low(f) for k in CPP_REQUIRE)] or fits
        pool = [f for f in pool if not any(k.replace("_", "") in low(f) for k in CPP_EXCLUDE)] or pool
        if not pool:
            return None
        f = pool[-1]
    return dict(f, types=[f"__Rows<{f['types'][0]}>"])


CPP = {"base": {"params": ["vec"], "returns": "svec", "chooser": _cpp_choose}}


def cpp_args(t):
    return [[f"{n} {s} {e}" for n, s, e in t["shifts"]]]


def _from_cpp(tokens):
    """The segments CPP_PRELUDE's __psvec printed (after the tag): [(start, end, [names])]."""
    segs, i = [], 1
    while i < len(tokens):
        s, e, k = int(tokens[i]), int(tokens[i + 1]), int(tokens[i + 2])
        names = tokens[i + 3:i + 3 + k]
        if k < 0 or len(names) != k or not all(x.startswith("=") for x in names):
            raise ValueError("cut short")
        segs.append((s, e, [unquote(x[1:]) for x in names]))
        i += 3 + k
    return segs


def _norm_names(n):
    if isinstance(n, str):
        return tuple(sorted(x for x in re.split(r"[,\s]+", n) if x))
    try:
        return tuple(sorted(n))
    except TypeError:
        return None


def normalize(got):
    if got is None or isinstance(got, (str, bytes)):
        return None
    try:
        items = list(got)
    except TypeError:
        return None
    out = []
    for seg in items:
        if isinstance(seg, dict):
            s = seg.get("start")
            e = seg.get("end")
            n = seg.get("names", seg.get("name", seg.get("people")))
        else:
            try:
                s, e, n = seg
            except (TypeError, ValueError):
                return None
        names = _norm_names(n)
        if names is None:
            return None
        out.append((s, e, names))
    return out


def check(got, t):
    exp = [(s, e, tuple(n)) for s, e, n in t["expected"]]
    if isinstance(got, list) and got[:1] == [CPP_TAG]:  # from the C++ runner: the segments as tokens
        try:
            got = _from_cpp(got)
        except (ValueError, IndexError):
            return False, f"the C++ result could not be read: {short(got)}"
    norm = normalize(got)
    if norm is None:
        return False, f"returned {short(got)}; expected a list of (start, end, names)"
    if norm == exp:
        return True, f"{len(exp)} segments match"
    for i, (a, b) in enumerate(zip(norm, exp)):
        if a != b:
            return False, f"segment {i}: got {short(a, 90)}, expected {short(b, 90)}"
    return False, f"got {len(norm)} segments, expected {len(exp)}"


def hidden_tests():
    tests = []

    def add(label, rows, timeout=10):
        tests.append({"label": label, "scope": "base", "shifts": rows, "expected": reference(rows), "timeout": timeout})

    add("example from the statement", EXAMPLE)
    add("same start time (original follow-up)", [("Abby", 10, 50), ("Apple", 10, 40), ("Ben", 60, 100),
                                                 ("Carla", 80, 120), ("Donna", 150, 300)])
    add("shifts that touch", [("Abby", 10, 50), ("Ben", 50, 70)])
    add("identical shifts", [("Abby", 10, 50), ("Apple", 10, 50)])
    add("nested shifts", [("Ann", 10, 100), ("Bob", 20, 30)])
    add("same person, overlapping shifts", [("Ann", 10, 50), ("Ann", 30, 70)])
    add("same person, back-to-back shifts", [("Ann", 10, 30), ("Bob", 10, 20), ("Bob", 20, 30)])
    add("same person, back-to-back, alone", [("Ann", 10, 20), ("Ann", 20, 30)])
    add("unsorted input with a gap", [("Donna", 150, 300), ("Abby", 10, 50)])
    add("empty input", [])
    add("single shift", [("Zed", 0, 1)])
    add("many shifts end at the same time", [(f"P{i}", i, 100) for i in range(10)])
    add("time zero and 10^9", [("Ann", 0, 10 ** 9), ("Bob", 5, 10 ** 9)])
    rng = random.Random(6806755)
    pool = ["Abby", "Ben", "Carla", "Donna", "Eli", "Fay", "Gus", "Hana"]
    for i in range(200):
        rows = []
        for _ in range(rng.randint(1, 9)):
            s = rng.randint(0, 30)
            rows.append((rng.choice(pool), s, s + rng.randint(1, 12)))
        add(f"random #{i + 1}", rows)
    big = []
    people = [f"P{i:04d}" for i in range(3000)]
    for _ in range(100000):
        s = rng.randrange(0, 10 ** 9 - 10 ** 6)
        big.append((rng.choice(people), s, s + rng.randint(1, 10 ** 5)))
    add("large: 10^5 shifts, times up to 10^9", big, timeout=15)
    return tests

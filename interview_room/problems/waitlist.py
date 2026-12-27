"""Restaurant waitlist. Real Google L4 screening question (July 2025; leetcode.com/discuss/post/6958796)."""
import bisect
import random
import re
from collections import OrderedDict
from urllib.parse import unquote

from .common import EntryNotFound, find_class, short

ID = "waitlist"
TITLE = "Restaurant waitlist"
LEVELS = ["L4", "L5"]
TOPIC = "Design: data structures (hash map + ordered queues)"
SOURCE = "Google L4 screening round, July 2025 (leetcode.com/discuss/post/6958796)"

STATEMENT = """Problem: Restaurant waitlist

Design a waitlist for a restaurant. Groups join the waitlist and may leave it at any time.
When a table becomes free, seat one group from the waitlist.

Implement a class Waitlist with:
- join(group_id, size): the group joins the end of the waitlist.
- leave(group_id): the group leaves the waitlist.
- allocate_table(table_size): seat the group that joined earliest among groups with exactly
  table_size people. If there is none, try table_size - 1, then table_size - 2, and so on.
  Remove the seated group from the waitlist and return its group_id, or None if no group fits.
C++: class Waitlist { public: void join(string group_id, int size); void leave(string group_id);
     string allocate_table(int table_size); };   allocate_table returns "" if no group fits.

Example:
    w = Waitlist()
    w.join("A", 4); w.join("B", 2); w.join("C", 4); w.join("D", 3)
    w.allocate_table(4)   -> "A"
    w.leave("C")
    w.allocate_table(4)   -> "D"     (no group of 4 is left, so a group of 3)
    w.allocate_table(1)   -> None
    w.allocate_table(2)   -> "B"
"""


class Reference:
    """Sorted list of non-empty sizes + an ordered queue per size: O(1) join/leave, O(log S) allocate."""

    def __init__(self):
        self.queues, self.size_of, self.sizes = {}, {}, []

    def join(self, gid, size):
        if gid in self.size_of:
            return
        self.size_of[gid] = size
        q = self.queues.get(size)
        if q is None:
            q = self.queues[size] = OrderedDict()
            bisect.insort(self.sizes, size)
        q[gid] = None

    def _drop_if_empty(self, size):
        if not self.queues[size]:
            del self.queues[size]
            self.sizes.pop(bisect.bisect_left(self.sizes, size))

    def leave(self, gid):
        size = self.size_of.pop(gid, None)
        if size is not None:
            del self.queues[size][gid]
            self._drop_if_empty(size)

    def allocate_table(self, table_size):
        i = bisect.bisect_right(self.sizes, table_size) - 1
        if i < 0:
            return None
        size = self.sizes[i]
        gid, _ = self.queues[size].popitem(last=False)
        del self.size_of[gid]
        self._drop_if_empty(size)
        return gid


class Brute:
    def __init__(self):
        self.line = []

    def join(self, gid, size):
        if all(g != gid for g, _ in self.line):
            self.line.append((gid, size))

    def leave(self, gid):
        self.line = [(g, s) for g, s in self.line if g != gid]

    def allocate_table(self, t):
        for s in range(t, 0, -1):
            for i, (g, gs) in enumerate(self.line):
                if gs == s:
                    del self.line[i]
                    return g
        return None


def simulate(cls, ops):
    w, out = cls(), []
    for op in ops:
        if op[0] == "join":
            w.join(op[1], op[2])
        elif op[0] == "leave":
            w.leave(op[1])
        else:
            out.append(w.allocate_table(op[1]))
    return out


EXAMPLE_OPS = [("join", "A", 4), ("join", "B", 2), ("join", "C", 4), ("join", "D", 3), ("allocate", 4),
               ("leave", "C"), ("allocate", 4), ("allocate", 1), ("allocate", 2)]


def _doc(ops):
    lines = ["w = Waitlist()"]
    for op in ops:
        if op[0] == "join":
            lines.append(f"w.join({op[1]!r}, {op[2]})")
        elif op[0] == "leave":
            lines.append(f"w.leave({op[1]!r})")
        else:
            lines.append(f"w.allocate_table({op[1]})   -> ?")
    return "\n".join(lines)


def _case(cid, label, ops, catches):
    return {"id": cid, "label": label, "expected": str(simulate(Reference, ops)), "catches": catches, "doc": _doc(ops)}


CASES = [
    _case("W1", "table frees up, nobody waiting", [("allocate", 4)], "crash on an empty waitlist"),
    _case("W2", "leaving after being seated", [("join", "A", 2), ("allocate", 2), ("leave", "A"), ("allocate", 2)],
          "KeyError/crash when leave() gets a group that is no longer waiting (expected: nothing happens)"),
    _case("W3", "leave, then join again", [("join", "A", 2), ("join", "B", 2), ("leave", "A"), ("join", "A", 2),
                                           ("allocate", 2), ("allocate", 2)],
          "lazy deletion: a stale queue entry seats A ahead of B (expected ['B', 'A'])"),
    _case("W4", "exact size wins over an earlier smaller group", [("join", "A", 2), ("join", "B", 4), ("allocate", 4)],
          "seating strictly by arrival order instead of exact size first"),
    _case("W5", "every group is bigger than the table", [("join", "A", 5), ("join", "B", 6), ("allocate", 3)],
          "seating a group that doesn't fit"),
    _case("W6", "big table, mixed groups", [("join", "A", 2), ("join", "B", 6), ("join", "C", 4), ("allocate", 10)],
          "should pick the largest size <= 10 (B), not the earliest group"),
    _case("W7", "table of size 0", [("join", "A", 1), ("allocate", 0)], "loop bounds; expected None"),
]
CASES.append({"id": "W8", "label": "follow-up only: sizes up to 10^9", "expected": "(complexity discussion)",
              "catches": "looping from table_size down to 1 is O(table_size) = 10^9 per call",
              "doc": "w.join('A', 3)\nw.allocate_table(1_000_000_000)   -> ?"})

SPEC = """Clarifications (reveal only when asked):
- group_id is a unique string while the group is waiting; join() is never called for a group that is already waiting.
- A group can join again after it left or was seated; it goes to the back.
- leave() for a group that isn't waiting (never joined, already left or seated): do nothing, no error.
- Sizes are integers from 1 to 100 in this version (follow-up (a) raises this). table_size can be 0 -> None.
- Up to 10^5 calls in total; aim for O(1) join and leave.
- C++: the class as in the statement; allocate_table may return string ("" for none) or optional<string> (nullopt).
  Method names may vary as in Python (add/enqueue/remove/cancel/seat/assign...); the class may have any name.
Reference design: map size -> ordered queue of group ids (OrderedDict / LinkedHashMap, or a doubly linked list + map to
nodes) and map group_id -> size. join O(1); leave O(1) (remove from its size's queue); allocate tries table_size down to 1
and pops the front of the first non-empty queue: O(max size) = O(100). Even better: keep a sorted list of non-empty sizes and
binary search the largest size <= table_size.
Weak designs to catch: one big list scanned on every call (O(n)); list.remove for leave (O(n)); a heap or deque with lazy
deletion that doesn't handle leave-then-rejoin (W3 returns A before B); KeyError on leave of an unknown group (W2);
seating the earliest group regardless of exact size (W4); loops that start above table_size or go to 0 (W7).
Hint ladder: 1. "What lookup does allocate_table need to be fast?" 2. "How would you keep the order of groups of the same
size?" 3. "How can leave remove a group from the middle in O(1)?"
Follow-ups:
- (a) L4: "Sizes can be up to 10^9." Looping down is too slow; keep the non-empty sizes in a sorted structure (TreeMap
  floorKey, or bisect on a sorted list) -> O(log S) allocate.
- (b) L4/L5: "Any group that fits (size <= table) can be seated; seat the one that has waited longest." Needs the minimum
  arrival time over sizes <= table: segment tree / Fenwick over sizes, or one queue in arrival order plus a structure to skip
  groups that don't fit; discuss O(log n).
- (c) L5: "Several hosts call these methods at the same time." Thread safety: one lock vs finer-grained locks, making
  allocate atomic, avoiding double seating.
- (d) L5: "Estimate the waiting time for a newly joined group." Open-ended: arrival/seating rates per size.
Calibration: Hire at L4 = clean class with the two maps, O(1) join/leave, correct fallback order, handles W2/W3 when probed,
explains complexity, discusses (a). Strong Hire = asks about rejoin/unknown leave up front, handles (a) in code and discusses
(b) well. Leaning No Hire = O(n) scans everywhere or lazy-deletion bug not fixed after W3."""


def entry(ns):
    cls, names = find_class(ns, {"join": ("join", "add", "enqueue", "arrive", "insert"),
                                 "leave": ("leave", "remove", "cancel", "exit", "delete"),
                                 "allocate": ("alloc", "seat", "assign", "table")})
    try:
        cls()
    except TypeError as e:
        raise EntryNotFound(f"class {cls.__name__} can't be created without arguments: {e}")

    def run(t):
        w, out = cls(), []
        for op in t["ops"]:
            if op[0] == "join":
                getattr(w, names["join"])(op[1], op[2])
            elif op[0] == "leave":
                getattr(w, names["leave"])(op[1])
            else:
                out.append(getattr(w, names["allocate"])(op[1]))
        return out
    run.label = f"{cls.__name__}.{names['join']}/{names['leave']}/{names['allocate']}"
    return run


# ------------------------------------------------------------------------------------------------ C++
# The tests drive his class through CPP_POSTLUDE. The scope's "chooser" finds his class and its join, leave and allocate
# methods by the same keywords as entry() (any class name; methods defined in the class or outside it as Cls::name),
# falling back to the statement's names for a missing one (so the compiler says which method is missing), and hands the
# driver the call __waitlist_ops(Cls, join, leave, allocate): a macro that wraps the three methods in lambdas and runs
# the operations, read from stdin as tokens (join id size / leave id / allocate size, see cpp_args) by __Ops, which
# hides begin() and end() so the driver's own read loop finds nothing to read. The results come back as strings after
# the tag "#waitlist": "#none" for no group ("" or an empty optional), else "=" + the id with '%' and whitespace
# %-escaped; check() decodes them.
CPP_TAG, CPP_NONE = "#waitlist", "#none"
CPP_POSTLUDE = r"""struct __Ops : std::vector<std::string> {  // the operations as tokens, read from stdin (see waitlist.py)
    explicit __Ops(size_t n) {
        reserve(n);
        std::streambuf* in = std::cin.rdbuf();
        std::string w;
        for (size_t i = 0; i < n; i++) {
            w.clear();
            int c = in->sbumpc();
            while (c != EOF && std::isspace(c)) c = in->sbumpc();
            for (; c != EOF && !std::isspace(c); c = in->sbumpc()) w += static_cast<char>(c);
            push_back(w);
        }
    }
    std::string* begin() { return nullptr; }
    std::string* end() { return nullptr; }
};
static std::string __wl_token(std::string_view g) {
    if (g.empty()) return "#none";
    std::string t = "=";
    for (char ch : g) {
        if (ch == '%' || std::isspace(static_cast<unsigned char>(ch))) {
            t += '%';
            t += "0123456789ABCDEF"[static_cast<unsigned char>(ch) >> 4];
            t += "0123456789ABCDEF"[ch & 15];
        } else {
            t += ch;
        }
    }
    return t;
}
static std::string __wl_token(const char* g) { return g ? __wl_token(std::string_view(g)) : "#none"; }
template <class T, std::enable_if_t<std::is_arithmetic_v<T>, int> = 0> static std::string __wl_token(T g) {
    return g == T(-1) ? "#none" : "=" + std::to_string(g);
}
template <class T> static std::string __wl_token(const std::optional<T>& g) { return g ? __wl_token(*g) : "#none"; }
template <class R, class = void> struct __wl_printable : std::false_type {};
template <class R> struct __wl_printable<R, std::void_t<decltype(__wl_token(std::declval<R>()))>> : std::true_type {};
template <class> constexpr bool __wl_never = false;
template <class W, class J, class L, class A> struct __WaitlistOps {  // runs the operations on a new W (his class)
    J join;
    L leave;
    A allocate;
    std::vector<std::string> operator()(const std::vector<std::string>& ops) const {
        if constexpr (!std::is_default_constructible_v<W>) {
            static_assert(__wl_never<W>, "the tests create the class with no arguments, as in the statement");
            return {};
        } else if constexpr (!std::is_invocable_v<const J&, W&, std::string&, long long>) {
            static_assert(__wl_never<W>, "no method join(group_id, size) that takes a string and an int");
            return {};
        } else if constexpr (!std::is_invocable_v<const L&, W&, std::string&>) {
            static_assert(__wl_never<W>, "no method leave(group_id) that takes a string");
            return {};
        } else if constexpr (!std::is_invocable_v<const A&, W&, long long>) {
            static_assert(__wl_never<W>, "no method allocate_table(table_size) that takes an int");
            return {};
        } else if constexpr (!__wl_printable<std::invoke_result_t<const A&, W&, long long>>::value) {
            static_assert(__wl_never<W>, "allocate_table must return the group id: a string, or an optional<string>");
            return {};
        } else {
            auto w = std::make_unique<W>();
            std::vector<std::string> out = {"#waitlist"};
            std::string id;
            for (size_t i = 0; i + 1 < ops.size();) {
                if (ops[i] == "join" && i + 2 < ops.size()) {
                    id = ops[i + 1];
                    join(*w, id, std::stoll(ops[i + 2]));
                    i += 3;
                } else if (ops[i] == "leave") {
                    id = ops[i + 1];
                    leave(*w, id);
                    i += 2;
                } else {
                    out.push_back(__wl_token(allocate(*w, std::stoll(ops[i + 1]))));
                    i += 2;
                }
            }
            return out;
        }
    }
};
template <class W, class J, class L, class A> static __WaitlistOps<W, J, L, A> __waitlist_ops_for(J j, L l, A a) {
    return {j, l, a};
}
// The lambdas are generic, so a method that is missing or takes other types makes the checks above fail (with their
// messages) instead of an error at the driver's line.
#define __waitlist_ops(W, JOIN, LEAVE, ALLOCATE) __waitlist_ops_for<W>(                                              \
    [](auto& w, std::string& group_id, long long size) -> decltype(void(w.JOIN(group_id, size))) {                  \
        w.JOIN(group_id, size); },                                                                                  \
    [](auto& w, std::string& group_id) -> decltype(void(w.LEAVE(group_id))) { w.LEAVE(group_id); },                 \
    [](auto& w, long long table_size) -> decltype(w.ALLOCATE(table_size)) { return w.ALLOCATE(table_size); })
"""
CPP_ROLES = {"join": ("join", "add", "enqueue", "arrive", "insert"),
             "leave": ("leave", "remove", "cancel", "exit", "delete"),
             "allocate": ("alloc", "seat", "assign", "table")}
CPP_DEFAULTS = {"join": "join", "leave": "leave", "allocate": "allocate_table"}
_CPP_OWNER = re.compile(r"\b([A-Za-z_]\w*)\s*::\s*$")


def _cpp_classes(funcs):
    """{class: [method names]} in the order the classes appear (methods in the class, or defined outside as Cls::f)."""
    classes = {}
    for f in funcs:
        m = None if f["owner"] else _CPP_OWNER.search(f["ret"])
        owner = f["owner"] or (m.group(1) if m else None)
        if owner and owner not in ("std", f["name"]) and not f["name"].startswith("_"):
            classes.setdefault(owner, []).append(f["name"])
    return classes


def _cpp_choose(funcs, sc, taken):
    best = None
    for cls, names in reversed(list(_cpp_classes(funcs).items())):  # like entry(): the last class with every role
        mapping = {}
        for role, keys in CPP_ROLES.items():
            hit = sorted(sorted({n for n in names if any(k in n.lower().replace("_", "") for k in keys)}), key=len)
            if hit:
                mapping[role] = hit[0]
        if best is None or len(mapping) > len(best[1]):
            best = (cls, mapping)
    if best is None:
        return None
    cls, mapping = best
    methods = ", ".join(mapping.get(role, CPP_DEFAULTS[role]) for role in CPP_ROLES)
    return {"name": f"__waitlist_ops({cls}, {methods})", "owner": None, "ret": "auto", "types": ["__Ops"]}


CPP = {scope: {"params": ["svec"], "returns": "svec", "chooser": _cpp_choose} for scope in ("base", "followup")}


def cpp_args(t):
    tokens = []
    for op in t["ops"]:
        tokens += [op[0], *map(str, op[1:])]
    return [tokens]


def _norm(v):
    if v is None or v == -1 or v == "" or v == "None":
        return None
    if isinstance(v, (tuple, list)) and v and isinstance(v[0], str):
        return v[0]
    return v


def check(got, t):
    exp = t["expected"]
    if isinstance(got, list) and got[:1] == [CPP_TAG]:  # from the C++ runner: "#none" or "=" + the escaped id
        got = [None if x == CPP_NONE else unquote(x[1:]) for x in got[1:]]
    if not isinstance(got, list) or len(got) != len(exp):
        return False, f"allocate results {short(got)}, expected {short(exp)}"
    norm = [_norm(v) for v in got]
    if norm == exp:
        return True, f"{len(exp)} allocations match"
    i = next(i for i, (a, b) in enumerate(zip(norm, exp)) if a != b)
    return False, f"allocate call #{i + 1} returned {short(got[i])}, expected {short(exp[i])}"


def _random_ops(rng, n_ops, max_size, ids):
    ops, waiting = [], set()
    for _ in range(n_ops):
        r = rng.random()
        if r < 0.45:
            free = [g for g in ids if g not in waiting]
            if not free:
                continue
            g = rng.choice(free)
            ops.append(("join", g, rng.randint(1, max_size)))
            waiting.add(g)
        elif r < 0.65:
            g = rng.choice(ids)
            ops.append(("leave", g))
            waiting.discard(g)
        else:
            ops.append(("allocate", rng.randint(0, max_size + 1)))
            waiting = set(simulate_waiting(ops))
    return ops


def simulate_waiting(ops):
    w = Reference()
    for op in ops:
        if op[0] == "join":
            w.join(op[1], op[2])
        elif op[0] == "leave":
            w.leave(op[1])
        else:
            w.allocate_table(op[1])
    return list(w.size_of)


def hidden_tests():
    tests = []

    def add(label, ops, scope="base", timeout=10):
        tests.append({"label": label, "scope": scope, "ops": ops, "expected": simulate(Reference, ops), "timeout": timeout})

    add("example from the statement", EXAMPLE_OPS)
    for c, ops in [("W1", [("allocate", 4)]),
                   ("W2", [("join", "A", 2), ("allocate", 2), ("leave", "A"), ("allocate", 2)]),
                   ("W3", [("join", "A", 2), ("join", "B", 2), ("leave", "A"), ("join", "A", 2), ("allocate", 2),
                           ("allocate", 2)]),
                   ("W4", [("join", "A", 2), ("join", "B", 4), ("allocate", 4)]),
                   ("W5", [("join", "A", 5), ("join", "B", 6), ("allocate", 3)]),
                   ("W6", [("join", "A", 2), ("join", "B", 6), ("join", "C", 4), ("allocate", 10)]),
                   ("W7", [("join", "A", 1), ("allocate", 0)])]:
        add(next(x["label"] for x in CASES if x["id"] == c), ops)
    add("leave a group that never joined", [("leave", "Z"), ("join", "A", 1), ("allocate", 1)])
    add("seated group joins again", [("join", "A", 3), ("allocate", 3), ("join", "A", 3), ("join", "B", 3),
                                     ("allocate", 3), ("allocate", 3)])
    add("FIFO among many groups of the same size", [("join", f"G{i}", 2) for i in range(6)] + [("allocate", 2)] * 7)
    rng = random.Random(6958796)
    ids = [chr(65 + i) for i in range(10)]
    for i in range(150):
        ops = _random_ops(rng, rng.randint(1, 30), 6, ids)
        add(f"random #{i + 1}", ops)
    big_ids = [f"g{i}" for i in range(60000)]
    ops = [("join", g, rng.randint(1, 100)) for g in big_ids]
    leave = big_ids[:]
    rng.shuffle(leave)
    ops += [("leave", g) for g in leave[:50000]]
    ops += [("allocate", rng.randint(1, 100)) for _ in range(20000)]
    add("large: 60,000 joins, 50,000 leaves, 20,000 tables", ops, timeout=15)
    add("follow-up: sizes up to 10^9", [("join", "A", 3), ("join", "B", 10 ** 9), ("allocate", 10 ** 9),
                                         ("allocate", 10 ** 9 - 1), ("allocate", 2)], scope="followup", timeout=5)
    return tests

"""Timed-out jobs. Day 1 (Foundations), item 8 of the 30-day interview sheet: a Google onsite question from December 2025
(leetcode.com/discuss/post/7406634, Google Europe L3 loop considered for L4, round rated Strong Hire): "Given a list of
events sorted by timestamp, each with a unique ID and a timestamp, and a timeout, determine whether some event lasted
longer than the timeout (end_time - start_time > timeout). Follow-ups: O(1) space; the events are stored in a file;
the events are split across multiple files." The log format, the still-running rule, traps and the rest are this room's
version."""
import random

from .common import EntryNotFound, _accepts, _candidates, _norm, short

ID = "timeout"
TITLE = "Timed-out jobs"
LEVELS = ["L4"]
TOPIC = "Arrays"
SOURCE = ("30-day interview sheet, Day 1 item 8: Google onsite, Dec 2025 (leetcode.com/discuss/post/7406634; follow-ups "
          "O(1) space, one file, many files)")

STATEMENT = """Problem: Timed-out jobs

A scheduler writes a log of job events, sorted by timestamp. Each entry is
[jobId, timestamp, kind]: kind 0 means the job started and kind 1 means it finished.
Every job has a unique ID. Given a timeout, return true if some job ran for longer
than the timeout, and false otherwise.

Example: events = [[7, 1, 0], [3, 2, 0], [7, 4, 1], [3, 9, 1]], timeout = 5
Output: true    (job 3 ran from 2 to 9, which is 7)
With timeout = 7 the output is false (job 3 ran exactly 7).

Implement: has_timeout(events, timeout) -> bool"""

EXAMPLE = ([[7, 1, 0], [3, 2, 0], [7, 4, 1], [3, 9, 1]], 5)

FOLLOWUP_DOC = """FOLLOW-UP: solve it again using O(1) extra memory. The log is read-only: you may not
copy it, and you may not store job IDs or times in anything that grows with the input.

Write it as a new function: has_timeout_low_memory(events, timeout) -> bool"""

FOLLOW_KEYS = ("low", "memory", "space", "o1", "constant", "follow")
BASE_NAMES = {"hastimeout", "solve", "timedout", "anytimeout"}
FOLLOWUP_NAMES = {"hastimeoutlowmemory", "hastimeoutconstantspace", "hastimeouto1", "hastimeoutnospace"}


def reference(events, timeout):
    start = {}
    for jid, t, kind in events:
        if kind == 0:
            start[jid] = t
        elif t - start.pop(jid) > timeout:
            return True
    last = events[-1][1] if events else 0
    return any(last - s > timeout for s in start.values())


def brute(events, timeout):
    """Independent check: for every start, find its finish by scanning; a job with no finish runs until the last entry."""
    last = events[-1][1] if events else 0
    for i, (jid, t, kind) in enumerate(events):
        if kind != 0:
            continue
        end = next((e[1] for e in events[i + 1:] if e[0] == jid and e[2] == 1), last)
        if end - t > timeout:
            return True
    return False


def make_log(rng, jobs, max_start, max_len, open_share=0.2, id_hi=10 ** 9):
    """A valid log: unique IDs, sorted by time, each finish after its start, some jobs never finish."""
    ids = rng.sample(range(id_hi + 1), jobs) if id_hi >= jobs else list(range(jobs))
    rows = []
    for jid in ids:
        s = rng.randint(0, max_start)
        rows.append((s, 0, rng.random(), jid))
        if rng.random() >= open_share:
            rows.append((s + rng.randint(0, max_len), 1, rng.random(), jid))
    rows.sort()
    return [[jid, t, kind] for t, kind, _, jid in rows]


def _fmt(events):
    return "[" + ", ".join(f"[{a}, {b}, {c}]" for a, b, c in events) + "]"


def _case(cid, label, events, timeout, catches):
    return {"id": cid, "label": label, "expected": str(reference(events, timeout)).lower(), "catches": catches,
            "doc": f"events = {_fmt(events)}\ntimeout = {timeout}"}


CASES = [
    _case("T1", "exactly the timeout", [[7, 1, 0], [7, 6, 1]], 5,
          "using >= instead of >: job 7 ran exactly 5, which is not longer than the timeout; correct: false"),
    _case("T2", "a job that never finishes", [[1, 0, 0], [2, 3, 0], [2, 4, 1], [3, 9, 0]], 5,
          "only checking durations at finish entries: job 1 started at 0 and is still running at 9, the last "
          "timestamp, so it has run 9; correct: true"),
    _case("T3", "still running, but not for long", [[1, 0, 0], [2, 2, 0], [2, 3, 1]], 5,
          "treating every unfinished job as timed out: job 1 has run only 3 when the log ends; correct: false"),
    _case("T4", "an empty log", [], 5, "reading events[0] or the last entry of an empty log; correct: false"),
    _case("T5", "huge job IDs", [[1000000000, 4, 0], [5, 6, 0], [5, 7, 1], [1000000000, 8, 1]], 3,
          "an array indexed by job ID (10^9 entries); correct: true (job 1000000000 ran 4)"),
    _case("T6", "times near the 32-bit limit", [[1, 2000000000, 0], [1, 2000000005, 1]], 1000000000,
          "C++ overflow: start + timeout = 3,000,000,000 does not fit in an int and wraps negative, so "
          "'finish > start + timeout' says true; compare finish - start > timeout instead. Correct: false"),
    {"id": "T7", "label": "200,000 entries", "expected": "false",
     "catches": "for each finish, scanning back to find its start: O(n^2), about 10^10 steps when 100,000 jobs "
                "overlap; a hash map from job ID to start time is O(n)",
     "doc": "events = 100,000 jobs: job k starts at time k (k = 0..99,999), then they finish in the same order at "
            "times 100,000..199,999 (each ran exactly 100,000)\ntimeout = 100000"},
    {"id": "F1", "label": "the follow-up statement", "expected": "same answers as the base problem",
     "catches": "use this to give the follow-up: it pastes the O(1)-memory version into the doc", "doc": FOLLOWUP_DOC},
    _case("F2", "follow-up: a job that never finishes", [[4, 0, 0], [5, 1, 0], [5, 2, 1]], 1,
          "a look-ahead that searches the rest of the log for the finish and calls a job with no finish fine: job 4 "
          "never finishes and the log ends at 2, so it has run 2, more than 1; correct: true"),
    _case("F3", "follow-up: the finish is just inside the window", [[4, 0, 0], [6, 3, 0], [4, 3, 1], [6, 4, 1]], 3,
          "stopping the look-ahead one entry too early (or using >= on the times) misses job 4's finish at exactly "
          "start + timeout; correct: false"),
]

SPEC = """Clarifications (reveal only when asked):
- events has 0 to 2 x 10^5 entries. For an empty log, return false.
- Timestamps are integers from 0 to 2 x 10^9 (they fit in a 32-bit int), sorted in non-decreasing order. Several
  entries can share a timestamp; a job's start always comes before its finish in the list.
- Job IDs are integers from 0 to 10^9. Every job starts exactly once and finishes at most once; IDs are never reused.
- A job with no finish entry is still running when the log ends. It counts as timed out if the last timestamp in the
  log minus its start is greater than the timeout.
- "Longer than the timeout" is strict: running exactly timeout is fine. timeout is from 0 to 2 x 10^9.
- Return only true or false. It is fine to stop early.
Key insight: keep a hash map from job ID to start time; at a finish, compare finish - start with the timeout and
remove the job; at the end, check the jobs still running against the last timestamp. O(n) time, O(k) space where k is
the largest number of jobs running at once.
Better streaming variant (strong signal): because starts arrive in time order, keep the running jobs in a FIFO queue
(lazily skipping finished ones); at every entry, if now - (oldest running start) > timeout, return true at once. This
catches never-finishing jobs as early as possible.
Traps to grill (paste the cases with --case):
- T1 exactly the timeout (> versus >=). T2 a job that never finishes (only checking at finish entries misses it).
  T3 the opposite mistake (counting every unfinished job as timed out). T4 empty log.
- T5 job IDs up to 10^9: no array indexed by ID.
- T6 (C++): start + timeout overflows int; compare finish - start > timeout.
- T7 complexity: scanning back from each finish to find its start is O(n^2).
- Ask for time and space in terms of n and k (jobs running at once), and what k is in the worst case.
Hint ladder: 1. "When you reach a finish entry, what do you need to know about that job?" 2. "Where can you keep each
job's start time so you can find it in constant time?" 3. (for T2) "What about a job whose finish never appears?"
Plan: base clarified, explained, coded and dry-run by about minute 18. Grill it (T1, T2 or T3, T5, T6 if C++, T7).
Then give the follow-up with --case F1, let him code it, and grill it with F2 and F3. Then discuss files.
Follow-up F1 (coded; the real Google follow-up "O(1) space"): for each START entry i, scan forward from i + 1 while
the timestamp is at most start + timeout (compare t - start <= timeout to avoid overflow). If the job's finish appears
in that stretch, it is fine. If the scan reaches an entry with t - start > timeout first, the job ran too long (it
finished later or never): return true. If the log ends first, the job is still running but has run only
last - start, which is at most the timeout by construction of the scan: fine. O(n * w) time where w is the most
entries inside one timeout window (O(n^2) worst case), O(1) extra space. A strong candidate states the trade-off
(memory for time) without prompting. Traps: matching on the ID but not the kind; F2 (a job with no finish must count
as timed out once an entry beyond start + timeout appears; searching the whole log for a finish and treating "not
found" as fine is wrong); F3 (the finish exactly at start + timeout must still be found: scan while
t - start <= timeout, not <).
Discussion follow-ups (from the real Google round):
(a) The log is a file too big for memory: one sequential pass with the hash map needs memory only for the jobs running
    at once. For O(1) memory, open the file with two read cursors: one walks the starts, the other scans ahead inside
    the window; the scan re-reads up to w entries per start, so talk about I/O cost and buffering one window.
(b) The log is split across many files: if the files are consecutive time ranges, process them in order and carry the
    running jobs across file boundaries. If each machine wrote its own file sorted by time, do a k-way merge with a
    min-heap on timestamp (O(N log k)) and feed the merged stream to the same check. Or shard by job ID: if every
    entry of a job is routed to the same worker (hash of the ID), each worker checks its own jobs and the answer is
    the OR of the workers' answers; no global ordering needed except per job.
(c) Report the timed-out job as soon as possible in a live stream: the FIFO of running jobs above, O(1) amortized.
(d) Return every timed-out job ID, or the first one to time out.
Calibration (L4): Strong Hire = asks about unfinished jobs, equality and the ID range without prompting; hash map
solution with the end-of-log check, correct O(n) / O(k) analysis, no overflow; codes the O(1)-memory look-ahead
correctly with its O(n * w) cost; solid answers on files and many files (k-way merge or sharding by job ID). Hire =
correct map solution after at most one nudge on unfinished jobs, follow-up working with minor help, reasonable file
discussion. Leaning Hire = misses unfinished jobs until shown, shaky complexity, follow-up partly done. Leaning No
Hire = T1/T2/T5-type bugs not fixed, unclear complexity. No Hire or below = no working base solution."""


def _pick(ns, followup):
    cands = [(label, fn) for label, fn in _candidates(ns) if _accepts(fn, 2)]
    names = [_norm(label) for label, _ in cands]
    is_f = [any(k in n for k in FOLLOW_KEYS) for n in names]
    if followup:
        exact = [c for c, n in zip(cands, names) if n in FOLLOWUP_NAMES]
        keyed = [c for c, f in zip(cands, is_f) if f]
        hit = exact[-1] if exact else keyed[-1] if keyed else None
        if hit is None:  # e.g. has_timeout2: another timeout-looking function besides the base one
            base_label = _pick(ns, False)[1]
            others = [c for c, n in zip(cands, names) if "timeout" in n and c[0] != base_label]
            hit = others[-1] if others else None
    else:
        exact = [c for c, n in zip(cands, names) if n in BASE_NAMES]
        keyed = [c for c, n, f in zip(cands, names, is_f) if not f and "timeout" in n]
        rest = [c for c, f in zip(cands, is_f) if not f]
        hit = exact[0] if exact else keyed[0] if keyed else rest[-1] if rest else None
    if hit is None:
        raise EntryNotFound("no " + ("follow-up function (has_timeout_low_memory)" if followup
                                     else "function taking (events, timeout)") + " found")
    return hit[1], hit[0]


def entry(ns):
    fn, label = _pick(ns, False)

    def run(t):
        f = _pick(ns, True)[0] if t["scope"] == "followup" else fn
        return f([list(e) for e in t["events"]], t["tmo"])
    run.label = label
    return run


CPP = {"base": {"params": ["grid", "int"], "returns": "bool", "exclude": FOLLOW_KEYS,
                "names": ["has_timeout", "hasTimeout", "solve"]},
       "followup": {"params": ["grid", "int"], "returns": "bool", "require": FOLLOW_KEYS,
                    "names": ["has_timeout_low_memory", "hasTimeoutLowMemory"]}}


def cpp_args(t):
    return [t["events"], t["tmo"]]


def check(got, t):
    if isinstance(got, bool) or got in (0, 1):
        res = bool(got)
    else:
        return False, f"returned {short(got)}; expected true or false"
    if res == t["expected"]:
        return True, str(res).lower()
    return False, f"returned {str(res).lower()}, expected {str(t['expected']).lower()}"


def hidden_tests():
    tests = []

    # "tmo" is the problem's timeout; "timeout" and "cpp_timeout" are the runners' time limits in seconds.
    def add(label, events, tmo, scope="base", cpp_timeout=2):
        tests.append({"label": label, "scope": scope, "events": events, "tmo": tmo,
                      "expected": reference(events, tmo), "timeout": 10, "cpp_timeout": cpp_timeout})

    def from_case(cid):
        ns = {}
        exec(next(c for c in CASES if c["id"] == cid)["doc"], {}, ns)
        return ns["events"], ns["timeout"]

    add("example from the statement", *EXAMPLE)
    add("example with timeout 7", EXAMPLE[0], 7)
    for cid in ("T1", "T2", "T3", "T4", "T5", "T6"):
        add(next(c for c in CASES if c["id"] == cid)["label"], *from_case(cid))
    add("one job, still running, log has only its start", [[9, 4, 0]], 0)
    add("finish at the same time as the start, timeout 0", [[9, 4, 0], [9, 4, 1]], 0)
    add("timeout 0, a job that lasted 1", [[9, 4, 0], [9, 5, 1]], 0)
    rng = random.Random(7406634)
    for i in range(150):
        jobs = rng.randint(0, 6)
        add(f"random jobs={jobs} #{i + 1}", make_log(rng, jobs, 20, 10, id_hi=rng.choice([9, 10 ** 9])),
            rng.randint(0, 10))

    add("follow-up: example", *EXAMPLE, scope="followup")
    add("follow-up: example with timeout 7", EXAMPLE[0], 7, scope="followup")
    for cid in ("T1", "T2", "T3", "T4", "T6"):
        add("follow-up: " + next(c for c in CASES if c["id"] == cid)["label"], *from_case(cid), scope="followup")
    for cid in ("F2", "F3"):
        add(next(c for c in CASES if c["id"] == cid)["label"], *from_case(cid), scope="followup")
    for i in range(40):
        jobs = rng.randint(0, 6)
        add(f"follow-up: random jobs={jobs} #{i + 1}", make_log(rng, jobs, 20, 10), rng.randint(0, 10),
            scope="followup")

    n = 100000
    overlap = [[k, k, 0] for k in range(n)] + [[k, n + k, 1] for k in range(n)]
    add("large: 100,000 overlapping jobs, each ran exactly the timeout", overlap, n, cpp_timeout=3)
    short_jobs = make_log(rng, n, 10 ** 9, 50, open_share=0.0)
    add("large: 100,000 short jobs, none too long", short_jobs, 1000, cpp_timeout=3)
    add("large: a job that never finishes, then 199,998 short entries",
        [[123456789, 0, 0]] + make_log(rng, 99999, 10 ** 6, 5, open_share=0.0, id_hi=10 ** 8), 500000, cpp_timeout=3)
    base = 2000000000 - 200000
    edge = []
    for k in range(100000):
        edge.append([k, base + 2 * k, 0])
        edge.append([k, base + 2 * k + 1, 1])
    add("large: 100,000 jobs near the 32-bit time limit, timeout 10^9", edge, 10 ** 9, cpp_timeout=3)

    add("follow-up large: 100,000 short jobs, none too long", short_jobs, 1000, scope="followup", cpp_timeout=3)
    late = make_log(rng, 99999, 10 ** 8, 30, open_share=0.0)
    mid = len(late) // 2
    t0 = late[mid][1]
    late = late[:mid] + [[1000000001, t0, 0]] + late[mid:]
    add("follow-up large: 100,000 short jobs and one that never finishes", late, 1000, scope="followup",
        cpp_timeout=3)
    return tests

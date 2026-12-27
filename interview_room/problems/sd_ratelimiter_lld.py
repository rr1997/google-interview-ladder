"""Design a rate limiter (low-level design). Learning session, Day 6 of the 30-day design track.

Built from the LLD reports for this topic in sysdesign/data (topics.json, questions.json and the post texts in
posts.json), Jul-Nov 2026: Amazon (SDE1 onsite, AWS SDE-2 phone screen, SDE2 HM + LLD round), Atlassian, Uber,
Razorpay, Zomato, Adobe, LinkedIn, LotusFlare and a PhonePe-tagged write-up: 11 rounds in 11 posts. Post 8521767
is second-hand: its tagged round was a parking lot, and the rate limiter is one of three later machine-coding rounds
at companies the author does not name. Post 8612509 is tagged Amazon, Salesforce and Adobe, but its rate limiter
round is the LotusFlare onsite (held in August). Day 1 ("Design a rate limiter", sd_ratelimiter) was the
high-level design; today is classes, patterns, C++ and thread safety inside one process. The C++ on boards K1, K2,
P1 (the factory), K3, P2, CON, DIST and T compiles as one C++17 file in that order (clang++ and g++ 16, -std=c++17
-Wall -Wextra, no warnings), passed ASan + UBSan and TSan runs, randomized comparisons against slow reference
implementations, and reproduces the traces on boards ALG and T. Memory and speed numbers on board ALG were measured
on this Mac (Apple Silicon, libc++, -O2) and with g++ / libstdc++.
"""

ID = "sd_ratelimiter_lld"
TITLE = "Design a rate limiter (LLD)"
LEVELS = ["L4", "L5"]
TOPIC = "Low-level design"
KIND = "learn"
TRACK = "LLD"
DURATION_MIN = 120

SOURCES = [
    {"company": "LotusFlare", "level": "level not stated (3.4 YOE)",
     "round": "onsite round 3 (held Aug 2026): a rate limiter with running test cases, then a resume deep dive",
     "date": "2026-11-14", "post": 8612509},
    {"company": "Atlassian", "level": "Backend Engineer II",
     "round": "45-minute screen: OO code for a single-client limiter in 20-25 min, multi-client scale-up as an "
              "approach only", "date": "2026-10-23", "post": 8585621},
    {"company": "Uber", "level": "L5A (Senior Software Engineer)",
     "round": "coding screen: the working core of a rate limiter (he used C++ and a queue)", "date": "2026-10-01",
     "post": 8549567},
    {"company": "Amazon", "level": "SDE1 (new grad, AWS S3 Glacier)",
     "round": "onsite round 4 (Aug 2026): 15 min LP, then 45 min LLD of a rate limiter, OOP in C++",
     "date": "2026-09-23", "post": 8535500},
    {"company": "PhonePe", "level": "level not stated",
     "round": "second-hand write-up: the tagged round was a parking lot; a later machine-coding rate limiter "
              "(company not named) got the same race follow-up", "date": "2026-09-14", "post": 8521767},
    {"company": "Amazon", "level": "SDE2",
     "round": "HM + LLD round (26 Aug): algorithms, many app instances, Redis, locks, consistency",
     "date": "2026-09-09", "post": 8512004},
    {"company": "Adobe", "level": "MTS-2",
     "round": "round 2, design + problem solving: sliding window rate limiter, then Java locks and synchronization",
     "date": "2026-08-26", "post": 8483965},
    {"company": "LinkedIn", "level": "Senior Software Engineer",
     "round": "phone screen: how would you implement a simple rate limiter?", "date": "2026-08-22", "post": 8475477},
    {"company": "Amazon", "level": "SDE-2 (AWS Dublin)",
     "round": "phone screen: a DSA question like a sliding window log rate limiter", "date": "2026-08-16",
     "post": 8464434},
    {"company": "Razorpay", "level": "SDE-2",
     "round": "machine coding: token bucket on HackerRank (45 min), then a sliding window in a concurrent "
              "environment with an interviewer (60 min)", "date": "2026-07-07", "post": 8382736},
    {"company": "Zomato", "level": "SDE-1",
     "round": "round 2 (team lead): rate limiting talk, then implement token bucket, fixed window, sliding window",
     "date": "2026-07-05", "post": 8377019},
]

STATEMENT = """Question: Design a rate limiter (low-level design, machine coding, C++)

An API server must stop any single client from sending too many requests. Design and code
an in-process rate limiter: allow(clientId) answers at once whether this request may pass,
under a rule such as "at most 100 requests per minute per client". The algorithm (fixed
window, sliding window log, sliding window counter or token bucket) comes from config, and
adding one later must not change the limiter or its callers. One server handles about
20,000 requests per second from up to a million client IDs on 16 threads, so allow() must
be O(1), thread-safe and bounded in memory. Write clean, working C++ with classes and
interfaces, test it with a fake clock, then handle the twists below.

Variants asked recently:
- Atlassian (Oct 2026): OO code for one client in 20-25 minutes, then scale it to many clients.
- Razorpay SDE-2 (Jul 2026): token bucket on HackerRank, then a sliding window under concurrency.
- Amazon (Aug-Sep 2026): SDE2 many app instances + consistency; SDE-2 a sliding log; SDE1 in C++.
- Zomato SDE-1 (Jul 2026): implement token bucket, fixed window and sliding window.
- Adobe MTS-2 (Aug 2026): a sliding window limiter, then Java locks and synchronization.
- Uber L5A (Oct 2026): the working core of a rate limiter in a screen (built with a queue).
- PhonePe-tagged write-up (Sep 2026): two requests race on the shared counter: where is the lock?
- LinkedIn Senior SWE (Aug 2026): explain how you would implement a simple rate limiter.
- LotusFlare (Nov 2026): a rate limiter with running test cases."""

SPEC = """MENTOR NOTES: DESIGN A RATE LIMITER (LLD, machine coding, C++). Day 6 of Rahil's 30-day design track.
WHO HE IS TODAY: he codes in C++ and is preparing for Google L4/L5 and other big-tech loops. Day 1 was the
high-level design of this same system (placement, the five algorithms, Redis counters, the Lua script, fail
open or closed); Day 2 was his first LLD (LRU/LFU cache: strategy, factory, decorator, observer, composition
over inheritance, SOLID, one mutex because get writes, a fake clock for TTL tests). Today is Day 1's
code-level twin: classes, four patterns (strategy and factory again, proxy and singleton new), C++ that
runs, tests, and thread safety inside one process. It is still the learn week: let him try each step for a
minute or two, then fill the gaps and paste the board. In his coding mocks the recurring gaps were no
clarifying questions, an over-complex first approach, weak dry runs and stalling on follow-ups: so make him
ask questions first, build the simplest limiter that works, dry-run it aloud against the trace, and push
through each follow-up. Do not re-teach Day 1: when Redis, Lua or regions come up, give one sentence and
move on (board DIST is the LLD view of it).

==========================================================================================================
1. WHAT REAL INTERVIEWERS ASKED AND PROBED (LeetCode Discuss reports, Jul-Nov 2026: 11 rounds in 11 posts)
==========================================================================================================
- Atlassian Backend Engineer II, 45-minute technical screen (Oct 2026, post 8585621): "The standard Rate
  Limiter question was asked (can be found in other Atlassian experiences)": object-oriented code for a
  single-client rate limiter, then a scale-up to multiple clients, discussed as an approach only because the
  round is strictly 45 minutes (20-25 minutes of code, then a design talk on placement, config storage,
  algorithms and trade-offs: Day 1). "The questions were easy-moderate, but the only catch is the time."
  Qualified. He codes in C++, and a later round's feedback was "my code quality was not good" (he guessed
  the interviewer was not comfortable with C++): for Rahil, plain readable C++ (clear names, no clever
  templates, a sentence on what unique_ptr or chrono does) is part of the answer. From memory, not in our
  data: other Atlassian reports give the base as rateLimit(customerId) -> bool for "N requests per T
  seconds", plus a "credits" follow-up where unused requests carry over up to a cap, which is a token bucket
  in disguise.
- Razorpay SDE-2, machine coding (a June loop, post 8382736 of Jul 2026): round 1, 45 minutes on HackerRank:
  "implement the token bucket algo"; round 2, 60 minutes, "an extension of the prev round with an
  interviewer": a sliding window "in concurrent env". Then an agentic coding round (a background job service
  with leases, retries and tests that must exercise concurrency). Rejected without a specific reason.
- Amazon SDE2, HM + LLD round (26 Aug, post 8512004 of Sep 2026): ~15 minutes of Leadership Principles, then
  "Design a Rate Limiter": fixed window, sliding window, token bucket, distributed rate limiting, Redis,
  locks / concurrency, "handling rate limiting across multiple application instances", trade-offs;
  follow-ups on distributed systems and consistency. He had prepared it: "one of my strongest rounds",
  positive HM feedback (the loop ended in an SDE1 offer because of the HLD and bar raiser rounds).
- Amazon SDE1 (new grad, AWS S3 Glacier), onsite round 4 (Aug 2026, post 8535500 of Sep 2026): 15 minutes of
  LP on ownership, then "45 min on low-level design: design a rate limiter. I did the OOP design in C++." No
  more detail; rejected (he blamed an unresponsive interviewer in another round). Exactly Rahil's format.
- Amazon SDE-2, AWS Dublin, phone screen (post 8464434, Aug 2026): "2 LPs and DSA question similar to
  implementation of sliding window log (Rate Limiter)". Rejected after the loop.
- Uber L5A, Bangalore, screen (post 8549567, Oct 2026): "Implement a rate limiter working core. Made it in
  C++. Using queue" (a queue of timestamps is the sliding window log). All rounds positive; hiring freeze.
- Zomato SDE-1, round 2 with a team lead (post 8377019, Jul 2026): a basic rate limiting design discussion,
  then "Implemented: Token Bucket, Fixed Window. Couldn't fully implement Sliding Window." (Ghosted; the
  feedback he got was about another round.) Lesson: be able to type each of the three in a few minutes.
- Adobe MTS-2 (Java backend), round 2 "Design + Problem Solving" (post 8483965, Aug 2026): "Rate Limiter
  (Sliding Window Algo)", a subsequences problem, then project trade-offs and Java concurrency (locks,
  synchronization). The first three rounds went well; rejected after the director round.
- LinkedIn Senior Software Engineer, phone screen (post 8475477, Aug 2026): after resume questions, "If you
  had to implement a simple rate limiter, how would you do it?", then a matrix problem. Offer. Practise the
  60-second spoken answer on board X.
- LotusFlare onsite, round 3 (held in Aug; post 8612509 of Nov 2026, a 3.4-YOE Java engineer): "Implemented
  a Rate Limiter with running test cases, followed by an in-depth resume discussion." Selected. Running code
  plus tests.
- PhonePe-tagged write-up (post 8521767, Sep 2026), SECOND-HAND: the author's tagged round was a parking
  lot; he says the same follow-up came in three later machine-coding rounds (a rate limiter, a wallet, seat
  booking) at companies he does not name: "if (count < max) count++. people say 'i made count an
  AtomicInteger so it's safe.' two atomic operations are not one atomic operation ... you want a single
  compare-and-set loop, or the count and the window under one lock." His script: name the shared state, the
  critical section, the primitive, and what it costs ("if that's a bottleneck i'd shard the lock per floor",
  in his parking lot); and "if the problem never mentioned concurrency, don't build it. say it."
Related signals (not in the 11): Google (Sep 2026, post 8500920) asked a Logger Rate Limiter (LeetCode 359)
variant in a stream: hide BOTH copies of a message repeated within 10 s, so output must wait (the author
then asks how to stop the tracking map growing forever); Microsoft (Oct 2026, post 8551527) had a K-second
message filter in a DSA round; an Amazon SDE intern OA (Sep 2026, post 8495014) filled in a RateLimitingUtil
holding Map<String, List<LocalDateTime>> (a sliding log per user) and returned 429; Apple SDE 3 (Oct 2026,
post 8565715): design it verbally, then implement the sliding window; a Teradata Cloud AI round (Oct 2026,
post 8559932) wanted "the relevant design patterns and trade-offs".
Pattern: SDE-1 to L5A / SDE2 (L3-L5). Every round wanted working code for one to three algorithms; the
follow-ups were many clients (Atlassian), concurrency (Razorpay, Adobe, the write-up, Amazon SDE2), many
instances and consistency (Amazon SDE2) and tests (LotusFlare, HackerRank). The misses: an unfinished
sliding window (Zomato) and time (Atlassian's 20 minutes).

==========================================================================================================
2. CONCEPTS TO TEACH (prerequisites first; each: what it is / everyday analogy / why it matters here)
==========================================================================================================
Prerequisites (check each with one question; teach only what he is unsure of)
- std::chrono: steady_clock is monotonic (for intervals; it never jumps), system_clock is the wall clock
  (NTP or an admin can move it: a window could restart or a bucket refill hours at once). subtracting two
  time_points gives a duration; a duration divided by a duration is a plain number. Analogy: a stopwatch
  versus the clock on the wall. Here: every algorithm is arithmetic on time. Across machines steady_clock
  values mean nothing (each has its own epoch, often boot), so a shared store uses its own clock (Redis
  TIME).
- Interfaces (Day 2 refresher): pure virtual functions (= 0), a virtual destructor, override. A virtual call
  costs a few nanoseconds (from memory): nothing next to a hash lookup or a lock.
- Ownership: unique_ptr = one owner (each client's algorithm belongs to its map entry); a reference =
  borrowed, so the owner must outlive it (the proxy holds Handler& and RateLimiter&); std::function = any
  callable (the injected clock, the factory's creators).
- Mutex and scoped_lock: a critical section that one thread at a time runs; scoped_lock unlocks when it
  leaves the scope, even on an exception (RAII). Analogy: the one key to a shop's till. Measured on this
  Mac: an uncontended lock + unlock ~3.5 ns; under contention threads queue and throughput collapses
  (numbers on ALG).
- Atomics and compare-and-swap (CAS): std::atomic makes ONE read, write or read-modify-write indivisible
  (fetch_add, compare_exchange). CAS = "set it to B only if it is still A, else give me the current value".
  Analogy: a shared doc that rejects your save if someone saved since you opened it: reload and retry.
  compare_exchange_weak may fail spuriously, so it always sits in a loop.
- Data race versus race condition: a data race = two threads touch the same memory without synchronisation
  and one writes (undefined behaviour; ThreadSanitizer finds it). A race condition = the result depends on
  timing; check-then-act on atomics is one, and TSan stays silent. Measured here: allowBroken (board CON)
  went over its limit in 0-4 of 200 rounds in normal builds and in 145-161 of 200 under TSan's scheduling,
  with no TSan report; the same FixedWindow called by threads without a lock was reported as a data race.
Core concepts
- The algorithms as data structures (Day 1 taught their behaviour; today their state and code): fixed window
  = window id + count; sliding window log = a deque of allowed timestamps (Uber's "queue"); sliding window
  counter = window id + previous + current count, estimate = previous x (share of the previous window still
  inside) + current; token bucket = tokens + last refill time. A leaky bucket (queue form) needs a draining
  thread: only if asked to delay, not reject. GCRA (board CON) is a token bucket in one number.
- Lazy time: no thread refills buckets or resets windows; each call computes the state as of now. Analogy: a
  parking meter that computes the fee when you come back, not every minute. Why: zero threads, O(1), exact.
- Half-open windows: the log keeps (now - W, now]; a request exactly W old has left. Say the convention and
  test it (at 1000 ms the 0 ms request no longer counts). Interviewers probe this off-by-one.
- Injected clock: algorithms take now as a parameter; the limiter takes a now() function (default
  steady_clock::now). Tests pass a fake clock and never sleep. Analogy: a flight simulator controls the
  weather. Why: LotusFlare and HackerRank run test cases, and sleep-based tests are slow and flaky.
- Check-then-act and the critical section: one client's state (count + window, or tokens + last) must be
  read, decided and written as one step: one lock around tryAcquire, or one CAS on one word. Read the clock
  inside that lock, or a thread holding an older now could reset a window or refill backwards (FixedWindow's
  id > windowId_ and TokenBucket's now > last_ make them tolerate it anyway).
- Lock striping: N shards, each a mutex + its own map; shard = hash(clientId) % N. Analogy: sixteen checkout
  lanes instead of one. Measured on this Mac (token bucket, 10k clients, 8 threads, -O2): one lock ~5M
  allow/s, slower than a single thread (~30M/s); 16 stripes ~11M/s; 64 stripes ~19M/s. A hot client still
  hits one stripe.
- Why not a reader-writer lock: allow() always writes (a count, tokens), like Day 2's get. A shared_mutex
  fits only a lookup that changes nothing, with a second per-client lock for the algorithm (two-level
  locking; the entry must then outlive the lookup: shared_ptr): more code than striping for little gain.
- Idle-client eviction: the map grows with every new ID (IPs, rotating keys). Drop a client once it has been
  idle long enough for its state to be fresh again: one window (fixed, log), two windows (sliding counter),
  capacity / rate (token bucket). Then eviction changes no decision; 2 x window covers all four. Analogy: a
  cloakroom clears coats left past closing time. Day 2's LRU with a size cap is the fallback when IDs arrive
  faster than they age.
- Fail fast: validate rules once in the factory at startup (limit >= 0, window > 0, a known name), never on
  the request path.
- tryAcquire versus acquire: tryAcquire answers now (an API returns 429); acquire waits until a permit is
  free (a client pacing its own calls to a partner). Guava's RateLimiter: acquire() blocks, tryAcquire()
  does not, and an expensive request is granted at once while the NEXT request pays for it (its
  documentation says so); Go's golang.org/x/time/rate Limiter is a token bucket with Allow, Reserve and Wait
  (from memory).
Design patterns of the day (teach each through its need here, and always say when NOT to use it)
- Strategy (refresher): a family of algorithms behind one interface, picked at runtime. Analogy: payment
  methods at a till. Need: interviewers ask for two or three algorithms in one round (Zomato all three;
  Razorpay token bucket, then sliding window) and the limiter must not change. Not when: one algorithm
  forever (YAGNI), or the choice is fixed at compile time on a very hot path (a template parameter: inlined,
  but not configurable).
- Factory: one place that turns config into objects. Analogy: a kitchen turning an order slip into a dish.
  Need: rules arrive as text ("token_bucket", 100, 60 s), and the limiter builds one algorithm per NEW
  client (Atlassian's scale-up) without naming classes. The step up from Day 2's switch: a registry of
  creators (add a line, edit nothing: open / closed) that also validates. Not when: one class and no config
  (call make_unique); never a self-registering global registry (static initialisation order across files, a
  hidden singleton). Names: this is a simple factory + registry; GoF Factory Method = a subclass decides
  what to create; Abstract Factory = families.
- Proxy: an object with the SAME interface as the real one that controls access to it. Analogy: a
  receptionist who decides who reaches the manager. Need: put the limiter in front of handlers without
  editing them (RateLimitedHandler: a protection proxy); SharedRateLimiter is a remote proxy (it looks
  local, it talks to Redis); a virtual proxy creates the real object lazily. Versus decorator (Day 2): the
  same shape, but a proxy may never call the real object, while a decorator always forwards and adds
  behaviour. Not when: the caller must react to throttling (queue, degrade): make it explicit in its API;
  and a remote proxy must not hide latency and errors.
- Singleton (and why to avoid it): one instance with a global access point. Analogy: the one office stamp
  that everybody borrows. The need it seems to fill: every thread must share ONE limiter (two instances =
  two counts = twice the limit). C++11 made a function-local static's initialisation thread-safe (the Meyers
  singleton), so no double-checked locking; the classic class form adds a private constructor, deleted copy
  operations and a static instance(). Why avoid: a hidden dependency (no constructor shows it); tests share
  its state (no fake clock, no limit of 2, order-dependent tests); one configuration forever; destruction
  order at exit; and it is one per PROCESS: ten servers still allow ten times the limit. Prefer dependency
  injection: build one limiter in main (the composition root) and pass references. Acceptable: a truly
  process-wide, stateless or immutable service (a clock, a metrics sink), still passed in where possible.
  Day 23 (logging framework) comes back to it.

==========================================================================================================
3. REFERENCE WALKTHROUGH, PHASE BY PHASE (what a strong candidate says and decides, and why)
==========================================================================================================
Phase 1 (0-5) Welcome, show_problem, context: asked Jul-Nov 2026 at Amazon (three rounds: SDE1 onsite, SDE-2
  phone screen, SDE2 HM + LLD), Atlassian, Razorpay, Zomato, Adobe, Uber, LinkedIn and LotusFlare, plus a
  PhonePe-tagged write-up. These rounds judge running code with tests, clean classes, two or three
  algorithms, and the concurrency follow-up. Atlassian gives 20-25 minutes for the code; Amazon SDE1 gave 45
  minutes in C++.
Phase 2 (5-15) Requirements and use cases (board U). If he asks, answer as the interviewer: an in-process
  library inside an API server; allow(clientId) -> bool, decided at once (reject, do not wait); one rule for
  all clients at first, 100 per minute; the algorithm from config; ~20k requests/s per server on 16 threads;
  up to 1M client IDs; single-threaded first, then thread-safe; rejected requests do not count; many servers
  is a follow-up. Nouns -> entities (RateLimiter, Client, Rule, RateLimitAlgorithm and its kinds,
  AlgorithmFactory, Clock); verbs -> behaviours (allow, tryAcquire, refill, roll the window, evict). He
  writes: "allow(clientId) O(1), thread-safe, bounded memory; algorithm by config (fixed, sliding log,
  sliding counter, token bucket); injected clock; out of scope: HTTP server, many servers (follow-up),
  billing." Paste U after his list.
  The LLD estimate (2 minutes): 1M clients x ~120 B = ~120 MB for counters or buckets; a sliding log at 100
  per minute is ~4 KB per client with libc++ (one 4 KB deque block): ~4 GB, so the log only for small
  limits. 20k requests/s x ~33 ns per allow() is under 0.1% of a core: contention, not speed, is the risk.
Phase 3 (15-35) Classes, attributes, relationships, interfaces (boards C and ALG). Let him draw first.
  Reference: RateLimiter interface (allow); InMemoryRateLimiter implements it with shards (mutex + map
  clientId -> Client), the rule, the factory and the injected clock; Client = algorithm + lastSeen;
  RateLimitAlgorithm interface (tryAcquire(now)) with FixedWindow, SlidingWindowLog, SlidingWindowCounter,
  TokenBucket; RuleConfig; AlgorithmFactory. Decisions to draw out of him: (1) an algorithm holds ONE
  client's state and the limiter holds the map, so Atlassian's single-client code becomes the multi-client
  one by adding the map, no rewrite; (2) now is a parameter, so tests control time; (3) callers depend on
  the RateLimiter interface: in memory today, a shared store tomorrow. If he puts a map inside every
  algorithm (allow(clientId) on each), it works, but each algorithm repeats the map, the lock and the
  eviction: ask what a fifth algorithm costs. When algorithms come up, let him name the state each needs,
  then paste ALG and walk the trace (the fixed window lets 900, 1000 and 1050 through: 3 in 150 ms). Paste C
  after his own boxes.
Phase 4 (35-50) Patterns, each through its need (boards P1, P2). Ask: "Zomato wanted all three algorithms:
  which pattern keeps the limiter unchanged?" (strategy); "rules come from YAML and each new client needs
  its own algorithm object: who creates it?" (factory); "how do we put the limiter in front of the orders
  handler without editing it?" (proxy); "every thread must share one limiter: a singleton?" (no: one
  instance built in main and injected). Paste P1 after strategy and factory, P2 after proxy and singleton.
  Proxy versus decorator in one sentence; why no singleton in one sentence ("each test needs its own limiter
  with a fake clock").
Phase 5 (50-95) Code in C++ together; he types, you review. Order and minutes:
  (a) 50-55 clock types + the interface (K1 top): steady_clock, tryAcquire(Time now), virtual destructor.
  (b) 55-62 FixedWindow; dry-run its trace row aloud.
  (c) 62-70 SlidingWindowLog with a deque (Uber's queue, AWS Dublin's ask): pop what left the window;
      rejected requests are not logged. Paste K1 after both.
  (d) 70-80 TokenBucket (Razorpay round 1) with lazy refill; SlidingWindowCounter (Adobe, Razorpay round 2)
      if time allows. Paste K2; trace the bucket row.
  (e) 80-90 InMemoryRateLimiter: the map, creation through the factory on the first request, the injected
      clock; then the lock (ask first: "16 threads call allow on u42 at once: what breaks?"). Paste K3.
  (f) 90-95 tests: the trace with a fake clock, limit 0, eight threads with a frozen clock (board T).
  The code = K1 + K2 + P1's factory + K3 (+ P2, CON, DIST, T): one C++17 file in that order; it compiles
  cleanly with clang++ and g++ (-Wall -Wextra) and passed ASan, UBSan and TSan runs and randomized
  comparisons with slow reference implementations. Complexity: allow() O(1) average (a hash, a lock, O(1)
  algorithm work; the log's pops are amortized O(1)); memory O(clients) for counters and buckets, O(clients
  x limit) for the log.
  C++ checks while he types: const members for the rule; durations, not raw integers (or the unit in the
  name: windowMs); a static_cast when comparing size() with an int; std::min of two doubles (an int and a
  double do not compile); no new: make_unique; scoped_lock; emplace returns (iterator, inserted); erase(it)
  returns the next iterator; never a call inside assert() (NDEBUG deletes it); no sleep() in tests.
Phase 6 (95-110) Deep dives from the real follow-ups; pick two or three by his pace.
  DD1 Concurrency [Razorpay round 2, Adobe, the write-up, Amazon SDE2 "locks"]: the check-then-act race; why
    an atomic count is not enough; the lock per shard; the four sentences (shared state, critical section,
    primitive, cost); the clock read under the lock; nothing slow under the lock (the proxy calls the real
    handler after allow() returned); CAS and GCRA for L5. Paste CON after he answers.
  DD2 Many clients [Atlassian's scale-up]: the map of per-client algorithms, creation on the first request,
    idle eviction and why 2 x window is safe; per-tier rules (look up the client's tier, then the factory
    builds that rule's algorithm). Back to K3.
  DD3 Many app instances and consistency [Amazon SDE2]: three in-memory limiters = 3x the limit; options
    (limit / N, sticky routing, a shared store with an atomic INCR or script, local buckets + sync); the
    CounterStore seam; the fail mode with a local fallback; the store's clock. Paste DIST; one sentence back
    to Day 1.
  DD4 Tests and running code [LotusFlare, Razorpay's HackerRank, Uber]: traces, edge cases and failures as
    tests; a random comparison with a slow reference; the frozen-clock thread test under TSan (board T).
  DD5 (stretch) Extensions: Retry-After (each algorithm can say when the next request would pass: fixed =
    end of the window; log = oldest + W; bucket = (1 - tokens) / rate); weighted requests (a cost parameter
    on tryAcquire); several rules per request (check all, then take from all, under the client's one lock);
    Atlassian's credits (from memory) = a token bucket whose capacity exceeds the per-window limit.
Phase 7 (110-120) Recap: he explains the design in two minutes, then paste X; then the LinkedIn drill: "how
  would you implement a simple rate limiter?" in 60 seconds. Three tips: (1) ask the four questions (bursts?
  reject or wait? per tier? threads?) and say "strategy pattern" before typing; (2) get ONE algorithm
  running with a trace test in 15 minutes, then add the map, then the lock; (3) for concurrency, give the
  four sentences and the cost. To review: board CON; LeetCode 359 (Logger Rate Limiter) and 362 (Design Hit
  Counter); the LeetCode concurrency set (1114-1117, 1188, 1226); cppreference on compare_exchange_weak and
  scoped_lock; refactoring.guru on proxy and singleton; Guava's RateLimiter docs. Next: Day 7 is BookMyShow
  (HLD), where the same check-then-act returns as double booking; Day 9's notification LLD reuses this
  limiter per channel (Adobe asked for that).

==========================================================================================================
4. SOCRATIC QUESTION BANK (Q = ask him; A = the answer you expect; H = the hint if he is stuck)
==========================================================================================================
Phase 2
  Q: What does the caller need from us, in one function? A: allow(clientId) -> bool, at once. H: the handler
     has a request in hand and wants a yes or a no.
  Q: "100 per minute": may a client send all 100 in the first second? A: it depends: fixed window and token
     bucket allow bursts; the log never passes 100 in any 60 s. Ask the interviewer. H: what does a burst
     cost the backend?
  Q: Reject or wait? A: reject at once for an API (429); wait (acquire) for a client pacing its own calls.
     H: a user on a phone app, or a batch job calling a partner?
  Q: How many clients, and what is a client ID? A: up to 1M: user IDs, API keys, IPs; memory must stay
     bounded. H: what happens to the map if every IP on the internet calls once?
  Q: Single-threaded first? A: yes, and say so; thread safety is the follow-up. H: what did the write-up say
     about building concurrency nobody asked for?
  Q: How will you test a 1-minute window in a 1-second test? A: inject the clock. H: who decides the time?
Phase 3
  Q: What state does each algorithm keep per client? A: fixed: id + count; log: timestamps; counter: id +
     previous + current; bucket: tokens + last refill. H: what must you remember to answer the next request?
  Q: Where does the map of clients live: inside each algorithm, or above them? A: above: one map, one lock,
     one eviction for every algorithm. H: what would a fifth algorithm have to repeat?
  Q: Why does tryAcquire take now as a parameter? A: no clock inside: deterministic tests, one clock read
     per call. H: how would you test the window edge at 999 and 1000 ms?
  Q: Who owns each client's algorithm, and with what? A: its map entry, a unique_ptr. H: when the client is
     evicted, what must happen to its algorithm?
  Q: What do callers depend on? A: the RateLimiter interface. H: it moves to Redis tomorrow: what stays?
Phase 4
  Q: Three algorithms, chosen from config: which pattern? A: strategy. H: Day 2's EvictionPolicy.
  Q: Who creates the algorithm for a client we have never seen? A: a factory, from the rule. H: the limiter
     should never contain the word TokenBucket.
  Q: Day 2's factory was a switch. What is better here? A: a registry: add an algorithm without editing the
     factory; it validates every rule once. H: open / closed.
  Q: How do you rate-limit the orders handler without changing its code? A: a proxy with the same Handler
     interface. H: a receptionist in front of the manager.
  Q: Proxy or decorator: what is the difference? A: same shape; a proxy may never call the real object, a
     decorator always forwards and adds behaviour. H: on a 429, does the real handler run?
  Q: Make the limiter a singleton so every thread shares it? A: no: inject one instance; a singleton hides
     the dependency, breaks tests and is per process anyway. H: two tests need limits of 2 and 100.
Phase 5
  Q: Which fixed window are we in? A: time since the epoch / window. H: divide two durations.
  Q: In the log, why pop from the front? A: timestamps arrive in order, so the oldest leave first. H: a
     queue at a ticket counter.
  Q: Does a rejected request go into the log? A: usually not (else a client that keeps retrying never
     recovers); say the choice. H: a client retries every millisecond while blocked.
  Q: How does the bucket refill without a timer thread? A: lazily: tokens += elapsed x rate, capped, on each
     call. H: the parking meter.
  Q: Limit 0, capacity 0, the first request of a new client? A: always reject; always reject; a full bucket
     or an empty window. H: what does the constructor set?
  Q: Complexity of allow(), and the memory? A: O(1) average; O(clients), or O(clients x limit) for the log.
     H: what does the log hold per client?
  Q: (Uber) Build the core with a queue. A: the sliding log: a deque of timestamps. H: which algorithm
     remembers every request?
Phase 6
  Q: (Razorpay, the write-up) 8 threads call allow on u42 at once: what breaks? A: two read 99 and both
     allow: 101; and the deque or the map can be corrupted (a data race). H: walk two threads through it.
  Q: "I made count an atomic." Safe? A: no: the check and the increment are two steps. H: two atomic steps
     are not one atomic step.
  Q: Where exactly does the lock go, and what does it cost? A: around find-or-create + tryAcquire, per
     shard; threads of one shard wait. H: what is the shared state?
  Q: Can it be done without a lock? A: one atomic word + a CAS loop; GCRA for a token bucket. H: what if the
     whole state were one number?
  Q: (Atlassian) Many clients: what changes? A: a map clientId -> algorithm, built by the factory on first
     use; eviction; striping. H: what did your single-client class already do?
  Q: The map holds 50M entries after a scan: fix it. A: evict clients idle >= 2 windows (no decision
     changes); cap it with an LRU if needed. H: an idle bucket after one window?
  Q: (Amazon SDE2) Three servers each run this limiter: how many requests does a client get? A: up to 3x.
     Options: limit / N, sticky routing, a shared store (atomic INCR or Lua), local + sync. H: what does
     server 2 know about server 1's count?
  Q: The store times out: allow or reject? A: per rule: open with a local fallback; closed for login, OTP,
     payments. H: which endpoint would an attacker love to find unprotected?
  Q: How do you test all this? A: a fake clock, traces, edge cases, 8 threads with a frozen clock -> exactly
     N, TSan, a random comparison with a slow reference, fakes for the store. H: how do you provoke a race?
Phase 7
  Q: The whole design in two minutes, then in 60 seconds (a phone screen). A: the order on board X.

==========================================================================================================
5. COMMON MISTAKES AND HOW REAL INTERVIEWERS REACT
==========================================================================================================
- sleep() or a real clock inside the algorithm -> "How do you test a one-minute window?" Fix: now as a
  parameter, an injected now() in the limiter, a fake clock in tests.
- system_clock for intervals -> "An admin moves the clock back an hour: what happens?" Fix: steady_clock.
- if (count < limit) count++ on an atomic, or a lock around the increment only -> "Two threads read 99."
  Fix: the check and the act in one critical section, or one CAS loop.
- A data race on the map: find-or-insert without a lock, or a shared_mutex around allow() -> "allow()
  writes: two readers change one deque." Fix: one exclusive lock per shard.
- One global lock, then "it is thread-safe, done" -> "What does it cost at 16 threads?" Fix: name the cost;
  stripe.
- A map inside every algorithm -> the map, the lock and the eviction are copied into each one.
- The client map grows forever -> "Every IP on the internet calls once." Fix: evict idle clients.
- Fixed window presented as exact -> "100 at 0:59 and 100 at 1:00?" Fix: name the edge; offer a sliding
  window.
- A sliding log for a large limit -> memory per client grows with the limit (~4 KB per client with libc++).
- Logging rejected requests too -> a client that keeps retrying stays blocked forever; say the choice.
- A timer thread per client to refill buckets -> a million timers; refill lazily inside tryAcquire.
- An unstated off-by-one (>= versus >) -> "is a request exactly 60 s old still inside?"
- Integer division for the refill rate (100 / 60 = 1 token per second) -> double, or integer nanoseconds.
- A singleton limiter -> "How do you test it with a limit of 2 and a fake clock? And with 10 servers?"
- A proxy that also logs, retries and caches -> it stopped being a proxy; one job per wrapper.
- Calling the downstream (I/O) while holding the limiter's lock -> one slow call blocks the whole shard.
- Twenty minutes of UML, no running code -> Atlassian gives 20-25 minutes: get one algorithm running.
- Concurrency, Redis and five algorithms before one works -> Zomato's candidate never finished the third.
- Not asking reject-or-wait, per-tier and burst questions -> a correct limiter for the wrong requirements.

==========================================================================================================
6. WHAT AN L4 ANSWER COVERS VERSUS AN L5 ANSWER
==========================================================================================================
L4 (solid mid-level; the bar for SDE2, Backend Engineer II, SDE-2 machine-coding rounds):
- Clarifies bursts, reject or wait, per-client limits and threading before coding.
- An interface + two or three algorithms that compile and pass a trace test; each one's edge behaviour.
- The multi-client map, built on first request; one lock with the reason (check-then-act); striping.
- An injected clock and a few tests; complexity and memory per algorithm.
- Names strategy and factory with their needs; avoids the singleton when asked.
- One follow-up done well: concurrency, or many instances with a shared store.
L5 (senior; Uber L5A, Amazon SDE2's "consistency" follow-ups, the write-up's bar):
- Drives the round: questions, interfaces in minutes, one algorithm running by minute 15, tests unprompted.
- Concurrency precisely: data race versus race condition, the four sentences, what a lock costs and striping
  numbers, the clock read under the lock, nothing slow under the lock, a CAS loop (GCRA) as the lock-free
  option.
- Memory: idle eviction and why it is exact after 2 windows; the log's real cost per client.
- Many instances: the options with their error and hop, the CounterStore seam, fail open or closed per rule,
  the store's clock; Retry-After; several rules per request.
- Patterns as trade-offs: runtime strategy versus a template; a registry versus a switch; proxy versus
  decorator; dependency injection instead of a singleton, with the reasons.
- Production touches: validation at startup, metrics (allowed and rejected per rule), shadow mode for a new
  rule (Day 1), and tests that prove the limit under threads (TSan, a random comparison with a reference).

==========================================================================================================
7. RECAP CHECKLIST (about 2 minutes), THE ROUND SCRIPT AND THE STUDY NOTES
==========================================================================================================
He should say, in order, without notes:
  [ ] scope: allow(clientId), O(1), thread-safe, bounded memory, the algorithm by config, an injected clock
  [ ] classes: RateLimiter <- InMemoryRateLimiter (striped map); RateLimitAlgorithm <- the four algorithms
  [ ] patterns: strategy, factory (registry), proxy (RateLimitedHandler); injection instead of a singleton
  [ ] each algorithm's state and its edge behaviour (the trace)
  [ ] concurrency: check-then-act, the lock per shard and its cost, the clock under the lock, CAS / GCRA
  [ ] memory: idle eviction after 2 windows; the log only for small limits
  [ ] tests: fake clock, traces, edge cases, 8 threads -> exactly N, TSan, a random reference comparison
  [ ] many instances: the CounterStore seam, an atomic INCR, fail open or closed, the store's clock
45-minute machine-coding script: 0-4 clarify and list the entities; 4-8 the interfaces, "strategy pattern";
8-18 fixed window + sliding log, dry-run the edge; 18-26 token bucket (+ sliding counter if asked) and 3-4
checks; 26-34 the multi-client limiter with the factory and the injected clock, then the lock; 34-42
follow-ups (concurrency, CAS, eviction, many instances); 42-45 complexity, what you would add, your
questions. 20-minute version (Atlassian): one interface, one algorithm, the map, the lock, two tests; say
the rest out loud.
Board order: U (end of requirements), ALG (when choosing algorithms), C (after his classes), P1 and P2
(after he names the patterns), K1, K2, K3 (after each part of his code), T (tests), CON (concurrency deep
dive), DIST (many instances), F (follow-up drill), X (after his own recap).
The study notes must cover: the four algorithms as state + code, with the trace; the class diagram; the four
patterns with the need, a snippet and when not to use each (singleton: why injection instead); the
check-then-act race and both fixes (a lock per shard, a CAS loop); idle eviction and why it is exact; the
many-instances options and the fail mode; his C++ slips from today; flashcards on the trace values and the
pattern names; next steps (LeetCode 359, 362 and the concurrency set; Day 7 BookMyShow, where the same race
is double booking)."""

CASES = [
    {"id": "U", "label": "Requirements, use cases and the questions to ask", "expected": "",
     "catches": "Phase 2, around minutes 12-15: after Rahil has listed his own functional and non-functional "
                "requirements, his questions and the nouns and verbs. Compare and fill the gaps people forget "
                "(reject or wait, bursts, bounded memory, an injected clock, thread safety).",
     "doc": """REQUIREMENTS AND USE CASES (agree the scope you will code: about 5 minutes)

Use cases: stop one client from flooding an API server (a retry loop, a scraper, a script
guessing passwords); keep tenants fair; cap calls to a paid or fragile downstream.

Functional
  1. allow(clientId) -> true / false, decided at once (reject; do not block or queue).
  2. Rule: at most N requests per window W per client (100 per minute to start).
  3. Algorithm chosen by config: fixed window, sliding log, sliding counter, token bucket;
     adding one must not change the limiter or its callers.
  4. Many clients, each with its own independent state (Atlassian's scale-up).
  5. Follow-ups: limits per tier, Retry-After, many app instances (distributed).

Non-functional
  - O(1) per call, well under a microsecond: allow() runs on every request.
  - Thread-safe: ~16 request threads call allow() at once; never more than N pass.
  - Memory bounded: up to 1M client IDs (IPs!) must not grow memory forever.
  - Testable: deterministic tests with a fake clock, no sleep().
  - Exactly the behaviour the chosen algorithm promises at window edges.

Out of scope (say it out loud)
  - The HTTP server, authentication, billing quotas.
  - Many app instances: a follow-up (Day 1 has the Redis design).

Questions to ask before coding
  - Exactly N in any window, or are short bursts fine?  -> which algorithm
  - Reject at once, or make the caller wait?            -> tryAcquire, not acquire
  - One rule for everyone, or per client / tier / API?  -> a rule lookup
  - Do rejected requests count against the client?      -> usually not
  - Single-threaded first, then thread-safe?            -> yes, and say so
  - May I inject the clock?                             -> tests without sleep()

Entities (nouns): RateLimiter, Client, Rule (RuleConfig), RateLimitAlgorithm (FixedWindow,
SlidingWindowLog, SlidingWindowCounter, TokenBucket), AlgorithmFactory, Clock.
Behaviours (verbs): allow, tryAcquire, refill, roll the window, evict idle clients."""},
    {"id": "ALG", "label": "Algorithms as data structures: state, cost, a trace, memory and speed", "expected": "",
     "catches": "Phase 3, around minutes 20-28, when he chooses algorithms: after he has named the state each "
                "algorithm needs per client. Have him predict a few cells of the trace before you reveal them; use "
                "the memory lines as the LLD estimate (why the log is only for small limits).",
     "doc": """ALGORITHMS AS DATA STRUCTURES (rule: 2 per 1000 ms; token bucket: capacity 2, 2 per second)

Algorithm        State per client in C++           allow()          At the edges
---------------  --------------------------------  ---------------  ----------------------------
Fixed window     window id + count                 O(1)             up to 2x the limit across a
                                                                    window boundary
Sliding log      deque<Time> of ALLOWED requests   O(1) amortized   exact: <= N in ANY window
Sliding counter  window id + previous + current    O(1)             close: assumes the previous
                                                                    window was evenly spread
Token bucket     tokens (double) + last refill     O(1)             a burst of capacity, then
                                                                    the refill rate
Leaky bucket     a FIFO queue + a draining thread  O(1) + a worker  smooth output; callers WAIT
GCRA (CON)       ONE atomic number                 O(1), no lock    the same as a token bucket

Trace: requests at these times (ms); A = allowed, R = rejected
                   0    900  950  1000 1050 1500 1600 1950 2000 2600   allowed
  fixed window     A    A    R    A    A    R    R    R    A    A      6
  sliding log      A    A    R    A    R    R    R    A    A    R      5
  sliding counter  A    A    R    R    R    A    R    R    A    R      4
  token bucket     A    A    A    R    R    A    R    A    R    A      6
  fixed: 900, 1000 and 1050 all pass: 3 in 150 ms, though the rule says 2 per second
  log at 1000: the 0 ms request has left the half-open window (now - 1000, now]
  counter at 1500: previous 2 x (500 / 1000 still inside) + current 0 = 1; 1 + 1 <= 2: A
  bucket at 950: 1 token + 0.05 s x 2 per s = 1.1 -> A; at 1000 only 0.2 is left -> R

Memory for 1M client IDs (measured on this Mac: map node + 12-char key + the object)
  fixed window, sliding counter, token bucket   ~120-130 B per client  -> ~125 MB
  sliding log at limit 100, libc++ (macOS)      ~4.3 KB (one 4 KB deque block) -> ~4.3 GB
  sliding log at limit 100, libstdc++ (g++)     ~0.8-1.3 KB (512 B blocks)     -> 0.8-1.3 GB
  -> the log only for small limits (login: 10 per 15 minutes per IP); counters elsewhere

Speed (this Mac, -O2, token bucket, 10k clients): one thread ~30M allow()/s (~33 ns each);
8 threads on ONE lock ~5M/s (slower than one thread), 16 stripes ~11M/s, 64 stripes ~19M/s.
20k requests/s per server x 33 ns: under 0.1% of one core. Contention matters, not speed."""},
    {"id": "C", "label": "Class diagram (ASCII UML) and relationships", "expected": "",
     "catches": "Phase 3, around minutes 28-35: after Rahil has named his classes and drawn his own boxes. "
                "Compare, then ask why the algorithm gets `now` as a parameter and why the client map lives in the "
                "limiter rather than in every algorithm.",
     "doc": """CLASS DIAGRAM   (<|-- implements    <>-- owns    --> uses    ..> creates)

 <<interface>> Handler                     <<interface>> RateLimiter
 + handle(req): Response                   + allow(clientId): bool
        ^ <|--                                     ^ <|--
        +-- OrdersHandler (the real one)           +-- InMemoryRateLimiter     (one process)
        +-- RateLimitedHandler (PROXY)             |     - shards: mutex + map clientId -> Client
              - real --> Handler&                  |     - factory: AlgorithmFactory
              - limiter --> RateLimiter&           |     - rule: RuleConfig
                                                   |     - now: function<Time()>  (injected)
                                                   |     + allow, evictIdle(idleFor)
                                                   +-- SharedRateLimiter       (board DIST)
                                                         - store --> CounterStore (Redis)

 Client { algo <>--1 RateLimitAlgorithm, lastSeen: Time }     one per client ID

 <<interface>> RateLimitAlgorithm  (STRATEGY: the rule + the state of ONE client)
 + tryAcquire(now): bool
        ^ <|--
        +-- FixedWindow            window id, count
        +-- SlidingWindowLog       deque<Time> of allowed requests
        +-- SlidingWindowCounter   window id, previous count, current count
        +-- TokenBucket            tokens, last refill time
        +-- AtomicTokenBucket      one atomic number (GCRA, board CON)

 AlgorithmFactory (FACTORY)  create(RuleConfig) ..> a RateLimitAlgorithm
                             a registry name -> creator; validates each rule once
 RuleConfig                  { algorithm: "token_bucket", limit: 100, window: 60 s }

Relationships in words
 - InMemoryRateLimiter IS-A RateLimiter; it HAS one Client per ID; each Client OWNS its
   algorithm (unique_ptr). The limiter decides WHO and WHEN; the algorithm says yes or no.
 - Algorithms get `now` as a parameter: no clock inside, so a test can pass any time.
 - Only the factory names concrete algorithms; callers and the proxy see interfaces only.
 - Single client (Atlassian's base) = one algorithm object; many clients = add the map."""},
    {"id": "P1", "label": "Patterns 1: strategy and factory (registry), with C++ and when not to use them",
     "expected": "",
     "catches": "Phase 4, around minutes 38-44: after Rahil has named strategy and factory from the needs himself "
                "(several algorithms chosen by config; one algorithm object per new client). Ask what Day 2's "
                "switch-based factory would need for a fifth algorithm.",
     "doc": """PATTERNS 1: STRATEGY and FACTORY (each one answers a need of THIS design)
STRATEGY: one interface, many algorithms (Day 2's EvictionPolicy idea); board K1 has it
class RateLimitAlgorithm {                // STRATEGY: the rule + the state of ONE client
 public:
  virtual ~RateLimitAlgorithm() = default;
  virtual bool tryAcquire(Time now) = 0;  // true = allowed (and counted); never blocks
};
Need: Zomato asked for token bucket, fixed window AND sliding window; Razorpay moved to a
sliding window in round 2. The limiter calls algo->tryAcquire(now) and never changes.
Not when: one algorithm forever (just write the class), or fixed at compile time on a hot
path: a template parameter is inlined, but can no longer come from config.

FACTORY: rules arrive as text, and the limiter builds one algorithm per NEW client
(Atlassian's scale-up) without naming a class. Day 2 used a switch; a registry adds an
algorithm with one add() line and validates every rule in one place, at startup.
// One rule from a YAML / JSON config, e.g. {"token_bucket", 100, 60 s}: `limit` requests
// per `window` (token bucket: capacity = limit, refilled with `limit` tokens per window).
struct RuleConfig { std::string algorithm; int limit = 0; Duration window{}; };
using Creator = std::function<std::unique_ptr<RateLimitAlgorithm>(const RuleConfig&)>;
class AlgorithmFactory {             // the ONLY code that names concrete algorithms
 public:
  void add(const std::string& name, Creator make) { creators_[name] = std::move(make); }
  std::unique_ptr<RateLimitAlgorithm> create(const RuleConfig& rule) const {
    if (rule.limit < 0 || rule.window <= Duration::zero())
      throw std::invalid_argument("bad rule");          // validated in ONE place
    auto it = creators_.find(rule.algorithm);
    if (it == creators_.end()) throw std::invalid_argument("unknown " + rule.algorithm);
    return it->second(rule);
  }
 private:
  std::unordered_map<std::string, Creator> creators_;
};
inline AlgorithmFactory makeDefaultFactory() {  // new algorithm = one add() line, no edits
  AlgorithmFactory f;
  f.add("fixed_window", [](const RuleConfig& r) {
    return std::make_unique<FixedWindow>(r.limit, r.window); });
  f.add("sliding_log", [](const RuleConfig& r) {
    return std::make_unique<SlidingWindowLog>(r.limit, r.window); });
  f.add("sliding_counter", [](const RuleConfig& r) {
    return std::make_unique<SlidingWindowCounter>(r.limit, r.window); });
  f.add("token_bucket", [](const RuleConfig& r) {
    const double perSec = r.limit / std::chrono::duration<double>(r.window).count();
    return std::make_unique<TokenBucket>(r.limit, perSec); });
  return f;
}
Not when: one class and no config (just make_unique). Never a self-registering global
registry (static initialisation order across files, a hidden singleton). Names: a simple
factory + registry; GoF Factory Method = a subclass decides; Abstract Factory = families."""},
    {"id": "P2", "label": "Patterns 2: proxy, and singleton versus dependency injection, with C++", "expected": "",
     "catches": "Phase 4, around minutes 44-50: after Rahil has proposed how to put the limiter in front of a "
                "handler and answered 'should the limiter be a singleton so every thread shares it?'. Then ask "
                "proxy versus decorator.",
     "doc": """PATTERNS 2: PROXY and SINGLETON (and why to avoid the singleton)
PROXY: a stand-in with the SAME interface that controls access to the real object.
Need: put the limiter in front of any handler without editing it (gateway middleware in code).
struct Request { std::string clientId, path; };  struct Response { int status; std::string body; };
class Handler {                                     // what the HTTP server calls
 public:
  virtual ~Handler() = default;
  virtual Response handle(const Request& req) = 0;
};
class RateLimitedHandler : public Handler {         // PROXY: same interface as the real one
 public:
  RateLimitedHandler(Handler& real, RateLimiter& limiter) : real_(real), limiter_(limiter) {}
  Response handle(const Request& req) override {
    if (!limiter_.allow(req.clientId)) return {429, "Too Many Requests"};  // real never runs
    return real_.handle(req);                       // the limiter's lock is already released
  }
 private:
  Handler& real_;
  RateLimiter& limiter_;
};
Kinds: protection proxy (this one: it may refuse), remote proxy (SharedRateLimiter on DIST
looks local but talks to Redis), virtual proxy (creates the real object on first use).
Versus decorator (Day 2): the same shape, but a proxy CONTROLS access and may never call
the real object; a decorator ADDS behaviour and always forwards.
Not when: the caller must react to throttling (queue it, degrade): make it explicit in its
API; and a remote proxy must not hide latency and failures (timeouts, a fail mode).

SINGLETON: one instance, reachable from anywhere. The need it seems to answer: every
thread must share ONE limiter (two limiters = two counts = twice the limit).
RateLimiter& globalLimiter() {                      // SINGLETON (Meyers): built on first call;
  static InMemoryRateLimiter instance{              // C++11 makes that first call thread-safe
      makeDefaultFactory(), {"token_bucket", 100, std::chrono::minutes(1)}};
  return instance;
}
Why avoid: no constructor shows the dependency; tests share its state (no fake clock, no
limit of 2); one config forever; and it is one per PROCESS: 10 servers allow 10x the limit.
Prefer DEPENDENCY INJECTION: build ONE in main (the composition root) and pass it in.
struct OrdersHandler : Handler {                    // the real subject
  Response handle(const Request&) override { return {200, "order placed"}; }
};
struct App {                                        // what main() builds ONCE: the composition
  InMemoryRateLimiter limiter{                      // root; tests build one with a fake clock
      makeDefaultFactory(), {"token_bucket", 100, std::chrono::minutes(1)}};
  OrdersHandler orders;
  RateLimitedHandler api{orders, limiter};          // injected, visible in the constructor
};
Acceptable: a process-wide, stateless or immutable service (a clock, a metrics sink),
still passed in where you can. Day 23 (logging framework) comes back to it."""},
    {"id": "K1", "label": "C++ core 1/3: clock types, the strategy interface, fixed window, sliding window log",
     "expected": "",
     "catches": "Phase 5, around minutes 62-70: after Rahil has typed his interface, FixedWindow and "
                "SlidingWindowLog and dry-run the trace. Compare line by line: steady_clock, the id > windowId_ "
                "rule, popping the front, rejected requests not logged, the static_cast on size().",
     "doc": """C++17 CORE 1/3: clock types, the STRATEGY interface, fixed window, sliding window log
// needs <algorithm> <atomic> <chrono> <cstdint> <deque> <functional> <memory> <mutex>
// <stdexcept> <string> <unordered_map> <vector>; boards K1 K2 P1 K3 P2 CON DIST: one file
using Clock = std::chrono::steady_clock;  // monotonic: setting the wall clock cannot break it
using Time = Clock::time_point;
using Duration = Clock::duration;         // nanoseconds

class RateLimitAlgorithm {                // STRATEGY: the rule + the state of ONE client
 public:
  virtual ~RateLimitAlgorithm() = default;
  virtual bool tryAcquire(Time now) = 0;  // true = allowed (and counted); never blocks
};

class FixedWindow : public RateLimitAlgorithm {          // at most `limit` per clock window
 public:
  FixedWindow(int limit, Duration window) : limit_(limit), window_(window) {}
  bool tryAcquire(Time now) override {
    const auto id = now.time_since_epoch() / window_;     // number of the current window
    if (id > windowId_) { windowId_ = id; count_ = 0; }   // a new window starts empty
    if (count_ >= limit_) return false;                   // (an older `now` never resets)
    ++count_;
    return true;
  }
 private:
  const int limit_;
  const Duration window_;
  Duration::rep windowId_ = -1;
  int count_ = 0;
};

class SlidingWindowLog : public RateLimitAlgorithm {     // exact: <= limit in ANY window
 public:
  SlidingWindowLog(int limit, Duration window) : limit_(limit), window_(window) {}
  bool tryAcquire(Time now) override {
    while (!log_.empty() && now - log_.front() >= window_)
      log_.pop_front();                                   // forget what left the window
    if (static_cast<int>(log_.size()) >= limit_) return false;  // rejects are not logged
    log_.push_back(now);
    return true;
  }
 private:
  const int limit_;
  const Duration window_;
  std::deque<Time> log_;                                  // ALLOWED requests, oldest first
};"""},
    {"id": "K2", "label": "C++ core 2/3: sliding window counter and token bucket", "expected": "",
     "catches": "Phase 5, around minutes 76-80: after his TokenBucket (and SlidingWindowCounter if time allows). "
                "Check the lazy refill, the cap at capacity, double tokens, and the roll-forward of the two "
                "windows; trace the bucket row of board ALG together.",
     "doc": """C++17 CORE 2/3: sliding window counter and token bucket (O(1), two numbers per client)
class SlidingWindowCounter : public RateLimitAlgorithm {  // ~exact with just 2 counters
 public:
  SlidingWindowCounter(int limit, Duration window) : limit_(limit), window_(window) {}
  bool tryAcquire(Time now) override {
    const auto id = now.time_since_epoch() / window_;
    if (id > currId_) {                                    // roll the windows forward
      prev_ = (id == currId_ + 1) ? curr_ : 0;             // 2+ windows ago: forgotten
      curr_ = 0;
      currId_ = id;
    }
    const auto into = now.time_since_epoch() % window_;    // time since this window began
    const double prevShare = 1.0 - static_cast<double>(into.count()) / window_.count();
    const double estimate = prev_ * prevShare + curr_;     // requests in the last `window`
    if (estimate + 1 > limit_) return false;
    ++curr_;
    return true;
  }
 private:
  const int limit_;
  const Duration window_;
  Duration::rep currId_ = 0;
  int prev_ = 0, curr_ = 0;
};

class TokenBucket : public RateLimitAlgorithm {    // bursts up to capacity, then rate per s
 public:
  TokenBucket(int capacity, double refillPerSec)
      : capacity_(capacity), rate_(refillPerSec), tokens_(capacity) {}
  bool tryAcquire(Time now) override {
    if (now > last_) {                                     // lazy refill: no timer thread
      const double secs = std::chrono::duration<double>(now - last_).count();
      tokens_ = std::min(static_cast<double>(capacity_), tokens_ + secs * rate_);
      last_ = now;
    }
    if (tokens_ < 1) return false;                         // empty: reject, keep the rest
    tokens_ -= 1;
    return true;
  }
 private:
  const int capacity_;
  const double rate_;                                      // tokens added per second
  double tokens_;                                          // starts full
  Time last_{};
};"""},
    {"id": "K3", "label": "C++ core 3/3: the multi-client limiter (factory, injected clock, lock striping, "
                          "idle eviction)", "expected": "",
     "catches": "Phase 5, around minutes 86-90: after his multi-client limiter and his answer to '16 threads call "
                "allow on u42 at once: what breaks?'. Back to it in Phase 6 for Atlassian's scale-up and idle "
                "eviction (why 2 x window is safe).",
     "doc": """C++17 CORE 3/3: the multi-client limiter (Atlassian's scale-up), thread-safe by striping
class RateLimiter {                                  // what callers (and the proxy) depend on
 public:
  virtual ~RateLimiter() = default;
  virtual bool allow(const std::string& clientId) = 0;
};

class InMemoryRateLimiter : public RateLimiter {     // many clients, many threads, ONE process
 public:
  using Now = std::function<Time()>;                 // injected: tests pass a fake clock
  InMemoryRateLimiter(AlgorithmFactory factory, RuleConfig rule, Now now = Clock::now,
                      std::size_t shards = 16)
      : factory_(std::move(factory)), rule_(std::move(rule)), now_(std::move(now)),
        shards_(std::max<std::size_t>(shards, 1)) {
    factory_.create(rule_);                          // fail fast: a bad rule throws at startup
  }
  bool allow(const std::string& clientId) override {
    Shard& s = shards_[std::hash<std::string>{}(clientId) % shards_.size()];  // striping
    std::scoped_lock lock(s.mu);                     // clients of other shards never wait
    const Time now = now_();                         // read under the lock: never goes back
    auto it = s.clients.find(clientId);
    if (it == s.clients.end())                       // first request: build its algorithm
      it = s.clients.emplace(clientId, Client{factory_.create(rule_), now}).first;
    it->second.lastSeen = now;
    return it->second.algo->tryAcquire(now);         // check AND act in one critical section
  }
  // Bounds memory; call it every few seconds. With idleFor >= 2 windows it changes no
  // decision: an idle client's state is fresh again anyway (window over, bucket full).
  void evictIdle(Duration idleFor) {
    const Time now = now_();
    for (Shard& s : shards_) {
      std::scoped_lock lock(s.mu);
      for (auto it = s.clients.begin(); it != s.clients.end();)
        it = (now - it->second.lastSeen >= idleFor) ? s.clients.erase(it) : std::next(it);
    }
  }
 private:
  struct Client { std::unique_ptr<RateLimitAlgorithm> algo; Time lastSeen; };
  struct Shard { std::mutex mu; std::unordered_map<std::string, Client> clients; };
  AlgorithmFactory factory_;
  RuleConfig rule_;
  Now now_;
  std::vector<Shard> shards_;                        // sized once, never resized
};"""},
    {"id": "T", "label": "Tests, edge cases and failure modes (fake clock, the trace, threads)", "expected": "",
     "catches": "Phase 5 end, around minutes 90-95: after Rahil has listed his own tests (LotusFlare and "
                "HackerRank run test cases). Again in Phase 6 (deep dive 4) for the edge-case and failure table.",
     "doc": """TESTS, EDGE CASES AND FAILURE MODES (a fake clock, no sleep(); also needs <thread>)
void expect(bool ok) { if (!ok) throw std::logic_error("test failed"); }  // not assert():
                                                      // NDEBUG would delete the calls in it
std::string trace(RateLimitAlgorithm& algo, std::initializer_list<int> ms) {  // "A" or "R"
  std::string out;
  for (int m : ms) out += algo.tryAcquire(Time{} + std::chrono::milliseconds(m)) ? 'A' : 'R';
  return out;
}
void testTraces() {                                   // T1: board ALG's trace, a fake clock
  const std::initializer_list<int> ms = {0, 900, 950, 1000, 1050, 1500, 1600, 1950, 2000, 2600};
  FixedWindow fixed(2, std::chrono::seconds(1));
  SlidingWindowLog slidingLog(2, std::chrono::seconds(1));
  SlidingWindowCounter counter(2, std::chrono::seconds(1));
  TokenBucket bucket(2, 2.0);                         // capacity 2, 2 tokens per second
  expect(trace(fixed, ms) == "AARAARRRAA");
  expect(trace(slidingLog, ms) == "AARARRRAAR");
  expect(trace(counter, ms) == "AARRRARRAR");
  expect(trace(bucket, ms) == "AAARRARARA");
}
void testOneClientManyThreads() {                     // T2: run it under -fsanitize=thread
  std::atomic<long long> fakeNs{0};                   // a frozen clock: only the limit decides
  InMemoryRateLimiter limiter(makeDefaultFactory(), {"token_bucket", 100, std::chrono::seconds(1)},
                              [&] { return Time{} + std::chrono::nanoseconds(fakeNs.load()); });
  std::atomic<int> allowed{0};
  std::vector<std::thread> threads;
  for (int t = 0; t < 8; ++t)
    threads.emplace_back([&] { for (int i = 0; i < 1000; ++i) allowed += limiter.allow("u42"); });
  for (auto& th : threads) th.join();
  expect(allowed == 100);                             // exactly the limit, never 101
}
T3: random calls (~1M per algorithm here) against a slow, obviously correct model: same answers.
Edge case or failure            Expected                              Test with
------------------------------  ------------------------------------  ------------------------
limit 0                         every call rejected                   one call
window <= 0, unknown algorithm  throws at startup (the factory)       expect invalid_argument
an older `now` (out of order)   no reset, no negative refill          at(1000) then at(500)
a new client                    a full bucket or an empty window      its first call: A
idle >= 2 windows, evicted      its next answer does not change       evictIdle(2 x window)
evictIdle(0) on a blocked one   fresh again (proves the eviction)     blocked, evict, then A
store down, fail open           the local fallback decides            a fake store that throws
store down, fail closed         rejected (login, OTP, payments)       the same fake store
two app instances, one store    N in total, not 2N                    two limiters, one fake
a 429 from the proxy            the real handler never runs           a counting fake handler"""},
    {"id": "CON", "label": "Concurrency: check-then-act, a lock per shard, and a lock-free CAS loop (GCRA)",
     "expected": "",
     "catches": "Phase 6, deep dive 1 (around minutes 95-102): after Rahil has explained the race in his own words "
                "and proposed his own fix. Ask for the four sentences (shared state, critical section, primitive, "
                "cost), then show the CAS version as the L5 option.",
     "doc": """CONCURRENCY: 8 threads call allow("u42") at the same instant (Razorpay round 2, Adobe's
locks, the PhonePe-tagged write-up, Amazon SDE2's "locks / concurrency")

The bug is CHECK-THEN-ACT: two threads both read 99, both pass the check, both add one.
An atomic counter does NOT fix it (a race condition, not a data race: TSan stays silent):
std::atomic<int> hits{0};                           // BROKEN, although hits is atomic:
bool allowBroken(int limit) {                       // load and ++ are each atomic; the GAP
  if (hits.load() < limit) { ++hits; return true; } // between them is the race: two threads
  return false;                                     // both read 99, both pass, 101 allowed
}
Measured here (50 threads, limit 100, 200 rounds): over the limit in 0-4 rounds in normal
builds, in 145-161 under TSan's slower scheduling (worst 108); TSan reported nothing.

Fix 1 (default): check AND act in ONE critical section. K3 locks the client's shard, reads
  the clock, then calls tryAcquire. The cost: threads of the same shard wait (stripe more).
Fix 2 (lock-free, L5): the whole state in ONE atomic word, changed by a CAS loop. A token
  bucket fits in one number: GCRA keeps the "theoretical arrival time" (TAT).
class AtomicTokenBucket : public RateLimitAlgorithm {  // GCRA: a token bucket in ONE atomic
 public:                                              // (refillPerSec must be > 0)
  AtomicTokenBucket(int capacity, double refillPerSec)
      : step_(static_cast<std::int64_t>(1e9 / refillPerSec)),  // ns between two tokens
        burst_(step_ * (capacity - 1)) {}                      // how far ahead we may run
  bool tryAcquire(Time now) override {
    const std::int64_t t =
        std::chrono::duration_cast<std::chrono::nanoseconds>(now.time_since_epoch()).count();
    std::int64_t tat = tat_.load();                   // "theoretical arrival time"
    for (;;) {
      const std::int64_t start = std::max(tat, t);
      if (start - t > burst_) return false;           // no token left: reject, change nothing
      if (tat_.compare_exchange_weak(tat, start + step_)) return true;  // we won: 1 token
    }                                                 // lost the race: tat was reloaded, retry
  }
 private:
  const std::int64_t step_, burst_;
  std::atomic<std::int64_t> tat_{0};
};
Say it in four sentences: the shared state is one client's counters; the critical
section is read-decide-write; the primitive is a mutex per shard (or one CAS); the cost
is waiting inside a shard, so stripe more if it shows.
Rules: read the clock under the lock; no I/O, logging or callbacks under it (the proxy
calls the real handler after allow() returned); never hold two shard locks; no
shared_mutex for allow() (it always writes, like Day 2's get)."""},
    {"id": "DIST", "label": "Many app instances: the same interface over a shared counter store", "expected": "",
     "catches": "Phase 6, deep dive 3 (around minutes 102-108): after Rahil has answered 'three servers each run "
                "this limiter: how many requests does a client get, and how do you fix it?' (the Amazon SDE2 "
                "follow-up). Keep the Redis details to one sentence: Day 1 covered them.",
     "doc": """MANY APP INSTANCES (Amazon SDE2 HM + LLD round, Aug 2026: "rate limiting across multiple
application instances", "consistency"). 3 instances x InMemoryRateLimiter = 3x the limit.

Option                        Extra hop        Accuracy              Breaks when
----------------------------  ---------------  --------------------  -------------------------
limit / N on each instance    none             approximate           LB uneven, N changes
sticky routing by clientId    none             exact per client      hot client, rebalancing
shared store, atomic INCR     1 (~0.5-1 ms)    exact (one counter)   store down: the fail mode
local buckets + sync / lease  none (sync 1 s)  bounded overshoot     a crash strands its lease
The hop: one same-zone round trip, ~0.5-1 ms (from memory), versus ~33 ns for allow() here.

LLD view: one more RateLimiter implementation; the proxy and the handlers do not change.
class CounterStore {                                 // the seam: Redis in production, a fake
 public:                                             // in tests
  virtual ~CounterStore() = default;
  // ONE atomic step on the server (a Lua script): window = server time / window;
  // INCR key:window; set a TTL if new; return the new count. Throws on error or timeout.
  virtual std::int64_t incrementWindow(const std::string& key, Duration window) = 0;
};
class SharedRateLimiter : public RateLimiter {       // ONE limit across ALL app instances
 public:
  SharedRateLimiter(CounterStore& store, int limit, Duration window, bool failOpen,
                    RateLimiter& fallback)           // fallback: local, limit / instances
      : store_(store), limit_(limit), window_(window), failOpen_(failOpen),
        fallback_(fallback) {}
  bool allow(const std::string& clientId) override {
    try {                                            // decide on the RESULT of the atomic
      return store_.incrementWindow("rl:{" + clientId + "}", window_) <= limit_;  // INCR
    } catch (const std::exception&) {                // store down or too slow: the rule's
      return failOpen_ && fallback_.allow(clientId); // fail mode (closed: login, OTP, pay)
    }
  }
 private:
  CounterStore& store_;
  const int limit_;
  const Duration window_;
  const bool failOpen_;
  RateLimiter& fallback_;
};
The window id comes from the STORE's clock (Redis TIME inside the script): steady_clock
values differ per machine and wall clocks drift. Day 1 has the Lua script, hash tags, hot
keys and regions. Tests: two limiters on one fake store give N in total (board T)."""},
    {"id": "F", "label": "Real follow-ups with company and month", "expected": "",
     "catches": "Phase 6 / 7, around minutes 106-110, for a rapid-fire drill: ask each question aloud and let him "
                "answer in one or two sentences before you paste it. Paste it earlier if he asks what interviewers "
                "actually ask.",
     "doc": """REAL FOLLOW-UPS (LeetCode interview reports, Jul-Nov 2026)

Atlassian, Backend Engineer II screen (Oct 2026), 20-25 minutes of code:
  - Object-oriented code for a single-client rate limiter.
  - Scale it up: rate-limit multiple clients (approach only; the round is 45 minutes).
Razorpay SDE-2, machine coding (Jul 2026):
  - Round 1 (45 min, HackerRank): implement the token bucket algorithm.
  - Round 2 (60 min, live): a sliding window in a concurrent environment.
Amazon SDE2, HM + LLD round (Aug 2026):
  - Fixed window versus sliding window versus token bucket: trade-offs.
  - Rate limiting across multiple application instances; Redis; locks and concurrency.
  - Follow-ups on distributed systems and consistency.
Amazon SDE1 onsite (Aug 2026): design a rate limiter as OOP in C++, in 45 minutes.
Amazon SDE-2 phone screen (Aug 2026): implement a sliding window log rate limiter.
Zomato SDE-1 (Jul 2026): implement token bucket, fixed window and sliding window.
Adobe MTS-2 (Aug 2026): a sliding window rate limiter; Java locks and synchronization.
Uber L5A screen (Oct 2026): the working core of a rate limiter (he used a queue in C++).
LinkedIn Senior SWE phone screen (Aug 2026): "If you had to implement a simple rate
  limiter, how would you do it?"
LotusFlare onsite (Aug 2026, posted Nov): a rate limiter with running test cases.
PhonePe-tagged write-up (Sep 2026): two requests race on the shared counter; "two atomic
  operations are not one atomic operation".
Related: Google asked a Logger Rate Limiter (LC 359) variant (Sep 2026); Microsoft a
K-second message filter (Oct 2026).

Say each answer in one or two sentences:
  1. Which algorithm, and how does it behave at a window edge or under a burst?
  2. Why does the algorithm take `now` as a parameter?
  3. Single client -> many clients: what changes in the code?
  4. 16 threads call allow("u42") at once: where is the lock, and what does it cost?
  5. Why is an atomic counter not enough? What is a CAS loop?
  6. The client map grows forever: what do you evict, and why is it safe?
  7. Three app instances: how many requests does a client get? How do you fix it?
  8. The store is down: allow or reject?
  9. Strategy, factory, proxy: where is each in your code? Why no singleton?
 10. In 60 seconds: how would you implement a simple rate limiter? (LinkedIn)"""},
    {"id": "X", "label": "2-minute recap, the machine-coding round script and the 60-second answer", "expected": "",
     "catches": "Phase 7, around minutes 112-117: after Rahil has given his own two-minute recap. Compare with his "
                "version, then go through the 45-minute and 20-minute scripts and the 60-second phone-screen "
                "answer (LinkedIn).",
     "doc": """2-MINUTE RECAP (say it in this order)
1. Scope: allow(clientId), O(1), thread-safe, bounded memory; N per window per client;
   the algorithm from config; an injected clock; rejects at once.
2. Classes: RateLimiter interface <- InMemoryRateLimiter (striped map clientId -> Client);
   RateLimitAlgorithm interface <- fixed window, sliding log, sliding counter, token bucket.
3. Patterns: strategy (the algorithms), factory (rule text -> object, one per new client),
   proxy (RateLimitedHandler guards the real handler); no singleton: one instance built
   in main and injected.
4. Algorithms: fixed = id + count (2x at edges); log = deque (exact, O(limit) memory);
   counter = previous x share + current; bucket = lazy refill, a burst, then the rate.
5. Concurrency: check-then-act inside one lock per shard; the clock read under the lock;
   lock-free = one CAS loop over one number (GCRA); no I/O under the lock.
6. Memory: evict clients idle >= 2 windows (no decision changes); the log for small limits.
7. Tests: fake-clock traces, edge cases, 8 threads -> exactly N, TSan, random vs reference.
8. Many instances: the same interface over a store (atomic INCR or Lua), fail open / closed.

MACHINE-CODING ROUND SCRIPT (45 minutes)
  00-04  Clarify (bursts? reject or wait? per tier? threads? clock?) and list the entities.
  04-08  Interfaces: RateLimitAlgorithm, RateLimiter; say "strategy pattern".
  08-18  FixedWindow + SlidingWindowLog; dry-run the edge trace aloud.
  18-26  TokenBucket (+ SlidingWindowCounter if asked); 3-4 checks with a fake clock.
  26-34  InMemoryRateLimiter: map + factory + injected clock; then the lock (striped).
  34-42  Follow-ups: concurrency (CAS), eviction, many instances, Retry-After, tiers.
  42-45  Complexity, what you would add, your questions.
20-MINUTE VERSION (Atlassian screen): interface 2, one algorithm 8 (token bucket or fixed
window), multi-client map 4, the lock 3, tests 3. Say the rest out loud.

60-SECOND SPOKEN ANSWER (LinkedIn phone screen): "Per client I keep a token bucket: tokens
and the last refill time. On each request I refill lazily by elapsed time x rate, capped
at the capacity; if a token is left I take it and allow, else I reject with 429. A hash
map holds one bucket per client behind striped locks, and idle clients are evicted. For
many servers the same check runs atomically in Redis."
"""},
]

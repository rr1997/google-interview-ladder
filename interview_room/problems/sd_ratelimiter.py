"""Design a rate limiter (high-level design). Learning session, Day 1 of the 30-day system design track.

Built from the HLD reports for this topic in sysdesign/data (topics.json, questions.json and the post texts in
design_posts.json), Jun-Nov 2026: Amazon SDE 3, SDE2 and SDE II, Walmart (two rounds), Flipkart, Oracle Health,
Atlassian, Adobe and Teradata. Post 8617905 describes a Teradata round (the extracted data labels it Google), and
post 8477884 holds three rate limiter rounds (Walmart, Flipkart, Oracle Health), so SOURCES has one entry per round.
The low-level version (classes, C++ code, thread safety) is Day 6, "Design a rate limiter (LLD)".
"""

ID = "sd_ratelimiter"
TITLE = "Design a rate limiter"
LEVELS = ["L4", "L5"]
TOPIC = "System design"
KIND = "learn"
TRACK = "HLD"
DURATION_MIN = 120

SOURCES = [
    {"company": "Teradata", "level": "Senior Cloud Engineer", "round": "HLD round", "date": "2026-11-19",
     "post": 8617905},
    {"company": "Atlassian", "level": "Backend Engineer II", "round": "45-minute technical screen (last ~20 minutes)",
     "date": "2026-10-23", "post": 8585621},
    {"company": "Walmart", "level": "SSE", "round": "technical managerial round", "date": "2026-09-24", "post": 8537336},
    {"company": "Amazon", "level": "SDE2", "round": "design round (compiled list of Amazon SDE2 questions)",
     "date": "2026-09-13", "post": 8519174},
    {"company": "Walmart", "level": "Senior Software Engineer", "round": "HLD round (Big Billion Days-scale sale)",
     "date": "2026-08-23", "post": 8477884},
    {"company": "Flipkart", "level": "Senior Software Engineer", "round": "HLD round (deep discussion)",
     "date": "2026-08-23", "post": 8477884},
    {"company": "Oracle Health", "level": "SSE (AI role)", "round": "HLD round (no follow-ups)", "date": "2026-08-23",
     "post": 8477884},
    {"company": "Amazon", "level": "SDE 3", "round": "HLD round (queue over-limit requests, share spare capacity)",
     "date": "2026-07-29", "post": 8428653},
    {"company": "Amazon", "level": "SDE II", "round": "behavioural + HLD round", "date": "2026-07-28", "post": 8426283},
    {"company": "Adobe", "level": "MTS-2", "round": "LLD + HLD round", "date": "2026-06-06", "post": 8317368},
]

STATEMENT = """Question: Design a rate limiter

Our company serves public REST APIs (apps, web, partners) through an API gateway that runs on
many servers in front of dozens of services. Design the rate limiter: for every request it
decides whether to let it through or throttle it, using rules such as "100 requests per minute
per user" or "10 login attempts per 15 minutes per IP". Limits differ by tier, API key and
endpoint, operators change them without a redeploy, and throttled clients must learn when they
may retry. Scale: 100 million daily active users, about 1 million requests per second at peak,
and 2-3 times that for a while when a big sale opens.

Variants asked recently:
- Amazon SDE 3 (Jul 2026): internal service, fixed throughput per API key shared by many
  callers; over-limit requests are queued and run later, never rejected; spare capacity must
  not be wasted; 10k requests per second now, 1M later.
- Walmart (Aug 2026): protect the services during a Big Billion Days-scale sale.
- Atlassian (Oct 2026, 20 minutes of a screen): where the limiter sits, where its config is
  stored, which algorithms and their trade-offs.
- Amazon SDE2 (Sep 2026): compare fixed window, sliding window and token bucket; make it work
  across many application instances.
- Adobe MTS-2 (Jun 2026): start from classes and APIs, then scale it out; failure cases."""

SPEC = """MENTOR NOTES: DESIGN A RATE LIMITER (high-level design). Day 1 of Rahil's 30-day system design track.
He is new to system design. Teach the vocabulary as it appears, let him try each step before you paste a
board, and build the simple version first; scale it only when a number or a failure forces a change.
Day 6 is the low-level version (classes, C++ code, thread safety inside one process): today stay at the
distributed level and use code only to show the race condition and the atomic fix.

==========================================================================================================
1. WHAT REAL INTERVIEWERS ASKED AND PROBED (LeetCode Discuss reports, Jun-Nov 2026: 10 rounds in 8 posts)
==========================================================================================================
- Amazon SDE 3, HLD round (Jul 2026, post 8428653), the hardest variant: a distributed limiter for an
  INTERNAL service with a fixed throughput limit per upstream service, keyed by API key; one key is used
  by several services and instances; a request over the limit is NOT rejected but queued and processed
  later; no wasted capacity (if service 1 has spare capacity, service 2 that hit its limit should use
  it); 10k requests/s now, up to 1M later. His answer: Redis Cluster sharded by API key, a dedicated
  shard spun up ahead of time for hot services, a Lua script so the check-and-update is atomic (no
  "check then update" gap), over-limit requests into Kafka queues drained later by workers,
  spare capacity shared through a service priority / tier list (or historical usage) read inside the
  atomic script. Follow-up: "What if you want to avoid the network latency of calling a Redis cluster?"
  He described the real-world design: a central LEASING service grants capacity to each server, servers
  hand unused capacity back, jobs wait in memory per instance. Costs he named: a crashed instance loses
  its leased capacity; a request can be refused on one instance while another holds idle capacity.
  Trade-offs discussed: latency, fairness between two requests, capacity loss, simpler job queueing,
  development effort. He called it "a great discussion, learned something new".
- Amazon SDE2 (Sep 2026, post 8519174, a compiled list; the same text is an Aug 2026 SDE2 hiring-manager
  + LLD round, post 8512004): fixed window, sliding window, token bucket, distributed rate limiting,
  Redis, locks / concurrency, many application instances, trade-offs; follow-ups on distributed systems
  and consistency. That candidate had prepared this topic and called it one of his strongest rounds.
- Amazon SDE II, behavioural + HLD round (Jul 2026, post 8426283): "Design a rate limiter" after
  Leadership Principle questions; no detail; his takeaway: LPs weigh a lot at Amazon.
- Atlassian Backend Engineer II, 45-minute technical screen (Oct 2026, post 8585621): 20-25 minutes of
  object-oriented code for a single-client limiter (scaling to many clients discussed only), then about
  20 minutes of design: "Where will you place the rate limiter?", "Where will the config files be
  stored?", the algorithms and their trade-offs. "The questions were easy-moderate, but the only catch
  is the time."
- Adobe MTS-2, LLD + HLD round (Jun 2026, post 8317368): start from classes and APIs, then scale out.
  Grilled on concurrency, failure cases, DB design, bottlenecks, horizontal scaling, data consistency;
  "every answer was drilled deeper until edge cases were exhausted"; "they are testing real production
  thinking, not textbook LLD". He got the offer.
- Walmart Senior SWE (Aug 2026, post 8477884): "Rate Limiter for Big Billion sale" (Flipkart's yearly
  sale: a sudden spike of many times normal traffic). The author: for Walmart, the top 10 LLD + HLD
  questions are enough.
- Flipkart Senior SWE (same post): "Rate Limiter (Deep discussion)"; expectation: "should know the Rate
  Limiter and should be able to explain each component at deep level".
- Oracle Health SSE, AI role (same post): a rate limiter HLD with no follow-ups from the interviewer
  ("simple interview"): he had to drive it alone.
- Walmart SSE, technical managerial round (Sep 2026, post 8537336): the design squeezed in next to a tree
  question and a project-architecture talk, so a crisp 15-minute version.
- Teradata Senior Cloud Engineer, HLD round (Nov 2026 post 8617905; the extracted data mislabels it as
  Google): "answered most of it and all the follow-ups", still rejected; his guess: the team wanted
  stronger cloud experience. For cloud roles, tie the design to managed options: AWS API Gateway
  throttling (token bucket: rate + burst) and usage plans, AWS WAF rate-based rules, Azure API
  Management rate-limit-by-key, Apigee SpikeArrest and Quota, Envoy local and global rate limiting.
Pattern: levels SDE2 to SDE3 / senior (L4-L5). Every round touched placement, algorithms and trade-offs,
a shared store (Redis) across many instances, atomicity and concurrency, and failure cases. Senior rounds
added hot keys, avoiding the Redis hop, queueing instead of rejecting, and capacity sharing.
Related signals: a PhonePe machine-coding write-up ("two atomic operations are not one atomic operation":
"if (count < max) count++" races even with an atomic integer); fintech rounds ask "your service does
5000 TPS. bank rate-limits at 1000 TPS. now what?" (queue, drain at the partner's rate); a Google L3/L4
coding list had Logger Rate Limiter (LeetCode 359).
Candidates' lessons: know this design deeply (the Walmart / Flipkart author puts it in the top 10 to
know); be fast (Atlassian gave it 20 minutes); be ready to drive with no prompts (Oracle Health); expect
"what happens if X fails?" (Adobe).

==========================================================================================================
2. CONCEPTS TO TEACH (prerequisites first; each: what it is / everyday analogy / why it matters here)
==========================================================================================================
Prerequisites (check each with one question; teach only what he is unsure of)
- Stateless servers behind a load balancer: identical servers that keep no user state between requests;
  the load balancer (LB) spreads requests over them. Analogy: any free cashier can serve you. Here: one
  user's requests land on many gateway nodes, so no single node sees all of that user's traffic.
- API gateway (a reverse proxy): the single front door for all APIs; does TLS, auth, routing, logging.
  Analogy: the reception desk of an office tower. Here: the natural home of the limiter.
- Redis (in-memory key-value store): a separate server keeping data in RAM, sub-millisecond, with atomic
  commands (INCR), types (string, hash, sorted set) and per-key expiry (EXPIRE, TTL). It executes
  commands one at a time on one thread. Analogy: a shared whiteboard with a single marker. Here: the
  counter store that every gateway node shares.
- Sharding and replication: sharding splits keys across servers (a phone book in volumes A-F, G-M, ...);
  replication keeps copies for failover (a photocopy of the ledger in another office). Here: ~2M counter
  calls/s will not fit on one server, and losing one server must not stop the API.
- TTL (time to live): a key deletes itself after a set time. Analogy: a parking ticket valid for an hour.
  Here: idle counters clean themselves up, and a missing key simply means a fresh, full bucket.
Core concepts
- Rate limiting: cap how many requests a caller may make per unit of time; extra ones are rejected or
  delayed. Analogy: a club bouncer who lets in N people a minute. Why: stops abuse (password guessing,
  scraping, a buggy client in a retry loop), keeps tenants fair (no noisy neighbour), controls cost
  (SMS, paid third-party APIs), protects backends from overload and cascading failure, enables tiers.
- Placement: client / SDK (cannot be trusted: only polite backoff), edge / CDN / WAF (early but coarse:
  IP only), API gateway (one place for every service, rejects before any backend work: the default),
  middleware inside a service (business context such as OTPs per phone number), or a sidecar / separate
  rate limit service (Envoy style). Analogy: airport security at the entrance versus at each gate.
- Keys (identity): what we count per: user ID (logged in), API key or tenant (partners), IP (anonymous
  endpoints such as login and signup); tier and endpoint pick which rule applies. Analogy: a buffet limit
  per plate versus per family. Why: IP-only keys punish everyone behind one office NAT or mobile carrier
  NAT (CGNAT) and miss attackers who rotate IPs; an IPv6 user controls a whole /64, so limit per /64;
  trust X-Forwarded-For only when your own proxy set it.
- Fixed window counter: count per calendar window (10:00:00-10:00:59), reset at the boundary. Analogy: a
  gym allowing 100 entries per clock hour. Flaw: 100 requests at 10:00:59 and 100 at 10:01:00 make 200
  within one second: up to 2x the limit across a boundary. Cheapest: one INCR.
- Sliding window log: store every request's timestamp (a Redis sorted set), drop those older than the
  window, count the rest. Analogy: a guestbook with arrival times. Exact, but memory grows with the
  limit. A design choice: whether rejected requests are logged too (that punishes hammering clients).
- Sliding window counter: estimate = this window's count + the previous window's count x the share of the
  previous window still inside the rolling window. Analogy: guessing the last 60 minutes from this hour's
  count plus three quarters of last hour's. Two counters, smooth, small error (it assumes the previous
  window's traffic was evenly spread; Cloudflare measured ~0.003% of 400M requests decided wrongly).
- Token bucket: a bucket holds up to B tokens and refills at r tokens/s; each request takes one (or its
  "cost"); empty means reject. Analogy: a metro card topped up automatically every second up to a maximum
  balance; the saved balance can be spent in a burst. Allows bursts of B and a long-run rate r; at most
  B + r x T requests in any T seconds. Used by AWS API Gateway (rate and burst) and Stripe.
- Leaky bucket: requests join a fixed-size queue and leave at a constant rate; when it is full, new ones
  are dropped. Analogy: a funnel with a small hole: pour fast and it still drips steadily. Smooths output
  and delays bursts; NGINX limit_req uses it. Its "meter" form (GCRA) stores one timestamp per key and
  behaves like a token bucket; the queue form is what interviewers usually mean.
- Race condition (check-then-act): two actors read the same value, both decide, both write; one decision
  is wrong. Analogy: two people booking the last cinema seat, both see it free. Here: two gateways read
  99, both allow, and the count ends at 101 with both requests through.
- Atomic operation: one indivisible step that nothing can interleave with. Analogy: a bank teller who
  finishes one customer before taking the next. Redis INCR is atomic, but INCR + EXPIRE must also go
  together (MULTI/EXEC or a script); a Lua script (EVAL / EVALSHA, or Redis 7 Functions) runs atomically
  inside Redis; MULTI/EXEC runs a batch atomically but cannot branch on a value it read; WATCH adds
  optimistic check-and-retry, which degrades under contention.
- Distributed rate limiting: one limit enforced across many gateway nodes and regions. Options: central
  store (Redis), sticky routing (same key to the same node), local limit/N per node, local buckets with
  periodic sync or capacity leases. Analogy: branch offices sharing one monthly budget.
- Local plus global limits: a cheap in-memory limiter on each node (coarse, stops floods, still works when
  Redis is down) in front of the accurate global limiter in Redis. Analogy: a petty-cash float at each
  branch plus the head-office accounts. Envoy offers both (local filter + global rate limit service).
- Consistency versus latency: asking the shared store on every request is accurate but costs a network
  hop (~0.5-1 ms in a zone, 50-150 ms across regions); deciding locally is instant but over-admits until
  counts sync. Analogy: phoning head office for every expense versus reconciling weekly.
- Fail open versus fail closed: when the limiter cannot decide, allow (open) or reject (closed). Analogy:
  a broken stadium exit gate opens; a broken bank vault lock stays shut. Here: open for normal APIs (with
  a local fallback), closed for login, OTP, password reset, SMS, payments.
- HTTP 429 Too Many Requests (RFC 6585) + Retry-After (seconds or an HTTP date) + X-RateLimit-Limit,
  X-RateLimit-Remaining, X-RateLimit-Reset (a widespread convention, e.g. GitHub; the IETF is
  standardising RateLimit and RateLimit-Policy fields). 503 + Retry-After means the whole service is
  overloaded, not this client. Analogy: a "kitchen full, come back in 10 minutes" sign. Why: good
  clients back off instead of retrying blindly.
- Rules / config service: limits stored centrally (SQL table or YAML in Git), validated, versioned and
  audited, pushed or polled into an in-memory cache on every gateway; never read from a DB per request.
  Analogy: head office publishes the price list; every shop keeps a printed copy and gets updates.
- Hot key: one key gets a huge share of traffic and overloads the one shard that owns it. Analogy: the one
  checkout counter where a celebrity signs autographs. Here: a big tenant's API key, or a global
  per-endpoint counter.
- Clock skew: servers' clocks differ slightly, so they disagree on when a window starts or how much to
  refill. Analogy: two watches a few seconds apart. Fix: use Redis's clock (TIME) inside the script; NTP
  keeps servers within milliseconds, which matters only for sub-second windows.
- Monitoring: metrics, logs and alerts showing allowed versus throttled per rule, limiter latency, Redis
  health and hot keys. Analogy: a car dashboard. Why: a bad rule can block real customers silently.
- Tell apart from its neighbours: load shedding (drop low-priority work when the whole system is
  overloaded: hospital triage), circuit breaker (stop calling a failing dependency: a house fuse),
  backpressure (a full queue makes producers slow down), concurrency limit (cap requests in flight, not
  requests per second; Stripe runs one next to its request-rate limiter).

==========================================================================================================
3. REFERENCE WALKTHROUGH, PHASE BY PHASE (what a strong candidate says and decides, and why)
==========================================================================================================
Phase 1 (0-5) Welcome, show_problem, context: asked in the last six months at Amazon (three rounds, SDE2 to
  SDE3), Walmart (two), Flipkart, Atlassian, Adobe, Oracle Health and Teradata. Atlassian gave it 20
  minutes (placement, config, algorithms); Amazon SDE 3 went deep (queueing, spare capacity, avoiding the
  Redis hop); Adobe drilled failures and concurrency; Flipkart wanted every component explained deeply.
Phase 2 (5-20) Requirements. A strong candidate asks before drawing. If he asks, answer as the interviewer:
  public and partner REST APIs plus some internal callers; keys are user ID, API key and IP; hard limits
  for login and OTP, approximate elsewhere; reject with 429 (the Amazon variant queues); two regions;
  yes, tell clients when to retry; 100M daily users, ~1M req/s at peak.
  Functional: allow or throttle each request; rules by key, tier and endpoint; several rules per request
  (all must pass); 429 with Retry-After and limit headers; change rules at runtime; (variant) queue.
  Non-functional: adds ~1 ms typical, under ~5 ms at p99 (every request pays it); more available than
  the APIs it protects (never the reason the site is down); 1M req/s peak plus sale spikes; accurate
  enough (a few percent over for a moment is fine, strict for security endpoints); one consistent limit
  across all nodes; rule changes live within seconds; observable.
  Out of scope: network-level DDoS (CDN, WAF, scrubbing), authentication, monthly billing quotas.
  He writes: "Server-side limiter at the API gateway; rules per user / API key / IP by tier and
  endpoint; 429 + Retry-After; under 5 ms p99; fails safe; approximate except security endpoints."
Phase 3 (20-30) Estimates. 100M x 200 calls = 20B/day; / 86,400 s ~= 230k req/s average; the given 1M
  peak is ~4x that (normal for a consumer app: 2-5x); sale 2-3M. Two Redis-backed rules per request ->
  ~2M Redis calls/s. One shard does ~50-100k small scripts/s -> ~31 -> 32 primaries + 32 replicas (for
  the sale pre-scale to ~80, or serve hot keys from local caches). Token bucket key ~200 B with overhead;
  worst case 200M live keys = 40 GB (~1.3 GB per shard); usually far less, because a bucket's TTL is its
  refill time, so only recently active keys exist. Gateways: 1M / 10-20k per node = 50-100 nodes.
  Network ~400 MB/s cluster-wide. Rules ~5 MB, cached everywhere. The lesson: numbers drive the design.
  2M writes/s rules out a disk database and forces sharding; the latency budget rules out cross-region
  calls; memory keeps the sliding log for small limits only.
Phase 4 (30-45) APIs and data model. check(descriptors, cost) -> allowed, limit, remaining, reset_after,
  retry_after, rule_id: an in-process library call inside the gateway, or a gRPC call to a rate limit
  service (Envoy's ShouldRateLimit sends a domain, descriptors and hits_addend, and gets OK or
  OVER_LIMIT back). Clients get 429 + Retry-After + X-RateLimit-*; allowed responses may carry the same
  headers so clients can pace themselves.
  Rules API: create, update, list, delete, with validation, versions, an audit log, shadow (log-only)
  mode and a per-rule fail mode. A rule = match (endpoint, method, tier) + key_by + algorithm +
  parameters (capacity and refill, or limit and window) + action (reject / queue) + mode (enforce /
  shadow) + fail_mode.
  SQL versus NoSQL is decided by access patterns: counters are tiny, hot, read-modify-written on every
  request (~2M/s), short-lived, and losing them is harmless (everyone gets a fresh minute), so an
  in-memory store (Redis) with TTLs and no durability. Rules are small, rarely written, need review and
  audit: a SQL table or YAML in Git as the source of truth, cached in every gateway's memory.
  Key design: rl:{u42}:orders. The {u42} hash tag puts all of one user's counters in the same Redis
  Cluster slot, so one script can check several of that user's rules atomically.
  Identity comes from the request: user ID and tier from the validated JWT; API key -> tenant and plan
  from a directory cached in the gateway. No database call on the request path.
Phase 5 (45-70) High-level design. One request: client -> DNS / CDN / WAF -> load balancer -> gateway node:
  authenticate -> match rules from the in-memory cache -> one Lua call to the Redis shard that owns the
  key -> allowed: forward to the service and add headers; throttled: 429. The rules service pushes
  versioned rules (a watch through etcd, ZooKeeper or Consul, or a poll every 10-30 s); gateways keep the
  last good copy in memory and on disk. Metrics and sampled logs go to monitoring.
  A library inside the gateway (no extra hop) versus a separate rate limit service (one more hop, but
  one implementation for every language, reusable by internal callers, upgraded in one place): either
  is fine if he gives the reason.
  Algorithm: token bucket by default (real traffic is bursty, 2 numbers per key, a cost per call fits
  naturally); sliding window counter when the product promises "N per minute"; sliding log only for
  small strict limits (login: 10 per 15 min per IP); fixed window for cheap coarse limits; leaky bucket
  to smooth calls into a fragile downstream. Token bucket semantics: B + r x T in any T seconds, so
  B = 100 with r = 100/min allows 200 in the first minute; choose B as the burst you accept (say 20).
  Why not per-node counters: round robin over 80 nodes gives a user up to 80x the limit. Why not a SQL
  database: 2M writes/s. Why not a distributed lock: extra round trips; the script already serialises
  the work per key.
Phase 6 (70-100) Deep dives: pick three or four by his pace; each comes from a real follow-up.
  DD1 Algorithm choice and accuracy at the edges [Amazon SDE2, Atlassian, Adobe]. Show the fixed window
    edge (200 in a second), the sliding counter fix (previous 80, current 30, 15 s in: 30 + 80 x 0.75 =
    90 < 100, allow) and token bucket burst math. Should rejected requests count? (Counting punishes
    hammering clients; not counting is fairer.) Decision: token bucket per user / API key; sliding
    counter or log where a per-minute promise or security matters.
  DD2 Atomicity and races [Amazon SDE2 "locks/concurrency", Amazon SDE3 "check then update", Adobe,
    PhonePe]. Scenario: two gateways read 99, both allow. Fixes: decide on INCR's return value, never GET
    first; make INCR + EXPIRE atomic (MULTI/EXEC with EXPIRE ... NX on Redis 7, or a script), because a
    crash between them leaves a counter with no TTL; a token bucket needs read-refill-take-write, so a
    Lua script: one round trip, atomic, and it can use Redis TIME as the single clock (Redis 5+
    replicates script effects, so that is safe). In Redis Cluster every key a script touches must be
    passed in KEYS and live in one slot (hash tags). Several rules for one user: one script over keys
    that share the hash tag; check all, then take from all, so a rejected request costs nothing. No
    distributed locks (Redlock): slower, and pointless when each shard runs commands one at a time.
  DD3 Scaling Redis, hot keys, the Redis hop, regions [Amazon SDE3, Amazon SDE2 "many instances",
    Walmart sale]. Redis Cluster: 16,384 hash slots, slot = CRC16(key) mod 16384 (only the {tag} part if
    present); shard by the limited key; each primary has an async replica; add shards by moving slots;
    pool connections and pipeline. Hot key (one API key at 300k req/s, or a global per-endpoint counter):
    split the budget into sub-keys rl:{k#0} .. rl:{k#7} with limit/8 each, picked at random; lease token
    batches to gateways; give it a dedicated shard (the SDE3 candidate's answer); and cache "over limit
    until T" on the gateway so a blocked client stops costing Redis calls.
    Avoid the hop (the SDE3 follow-up): (a) local limit/N per node: zero hops, wrong when the LB is
    uneven or N changes; (b) sticky routing by key (consistent hashing): accurate, but a hot key
    overloads one node and rebalancing resets counts; (c) local buckets that sync every 100 ms - 1 s, or
    capacity leases from a quota service (YouTube's open-source Doorman works this way): the error is
    bounded by tokens handed out but not yet reported; a crashed node strands its lease until expiry.
    Regions: one Redis cluster per region, never a cross-region call on the request path; split a global
    limit into regional shares rebalanced every few seconds, or add up per-region counts asynchronously
    (CRDT counters) and accept a small overshoot.
  DD4 Failure handling [Adobe "failure cases", Flipkart "each component", Walmart sale]. A Redis primary
    dies: its replica is promoted after detection (Redis Cluster's default node timeout is 15 s, often
    tuned lower); meanwhile a short client timeout (~5-10 ms) and a circuit breaker apply the rule's fail
    mode: open (allow, with the local fallback limiter) by default, closed for login, OTP, password
    reset, SMS, payments and contract-limited partners. Async replication loses a few counts on failover:
    brief over-admission, acceptable. Rules service down: last known good rules. Bad rule: validation,
    shadow mode, canary, versioned rollback, kill switch. Retry storms: Retry-After plus exponential
    backoff with jitter. For the sale: pre-scale gateways and Redis, load test, prioritise checkout and
    payment over browsing, size per-endpoint limits from downstream capacity, a waiting room for the
    hottest flows.
  DD5 (stretch, L5) Queue instead of reject, and share spare capacity [Amazon SDE3]. Over-limit work goes
    to a Kafka topic partitioned by API key (or a queue per key); workers drain each key at its rate
    (that is a leaky bucket); idempotency keys, a maximum age, a DLQ, a bounded depth; the caller gets
    202 + a job id. Only for asynchronous work: a user waiting on a synchronous call times out first.
    Sharing: each key has a guaranteed rate g_k with sum(g_k) <= capacity C; hierarchical token buckets
    let an empty bucket borrow from a shared pool refilled by unused capacity; owners get their share
    back first; tiers decide who borrows first. Or the central leasing service from the report. Soft
    limits: a small overshoot or burst credit for paying tiers, with an alert; hard limits never exceed.
Phase 7 (100-112) Trade-offs, failures, monitoring, the level bar (section 6). Trade-offs to name:
  accuracy versus latency (shared check versus local); memory versus accuracy (log versus counters);
  availability versus protection (open versus closed); simplicity versus smoothness (fixed versus
  sliding window); a library in the gateway versus a separate service.
  Monitoring: allowed and throttled per rule and for the top keys; shadow-mode would-be rejections;
  limiter latency p50 / p99; Redis timeouts and fail-open events; Redis CPU per shard (its one thread
  near 80% = a hot shard), memory and evictions, replication lag; hot keys (redis-cli --hotkeys needs an
  LFU maxmemory-policy, or sample keys in the gateway); the rule version on each gateway. Alerts: a jump
  in 429s (attack or bad rule), fail-open lasting minutes, one shard's CPU. Support: "why was customer X
  throttled?" -> a per-key usage API and logs that carry the rule id.
Phase 8 (112-120) Recap: he presents in about three minutes, then paste X. Three tips: (1) state the scale
  and the latency budget early and use them to justify Redis and sharding; (2) name the algorithm
  trade-off with a concrete window-edge or burst example; (3) always say what happens when Redis fails,
  and why open or closed. To review: Redis INCR, EXPIRE, Lua and Cluster hash slots; token bucket math;
  Stripe's "Scaling your API with rate limiters"; Cloudflare's sliding-window write-up; Envoy's global
  rate limiting docs; Alex Xu, System Design Interview vol. 1, chapter 4. Day 6 builds the same limiter
  as C++ classes with thread safety.

==========================================================================================================
4. SOCRATIC QUESTION BANK (Q = ask him; A = the answer you expect; H = the hint if he is stuck)
==========================================================================================================
Phase 1
  Q: Where have you been rate limited as a user? A: OTP "resend in 30 s", "too many attempts", an API
     quota error. H: what does a banking app do after five wrong PINs?
Phase 2
  Q: Who are we protecting, and from what? A: backends from overload and abuse; fairness; cost. H: a script
     sends 10,000 login attempts a second: what breaks first?
  Q: Can we enforce it in the mobile app? A: no; polite backoff there, enforcement on the server. H: can you
     trust code that runs on someone else's phone?
  Q: What do we count per? A: user ID, API key, IP for anonymous endpoints; tier and endpoint pick the
     rule. H: on the login page, who is "the user" before they log in?
  Q: What should a throttled client get back? A: 429, Retry-After, limit headers. H: the "come back in 10
     minutes" sign: what does it tell you?
  Q: How much latency may the limiter add? A: ~1 ms, a few ms at p99, because every request pays it.
     H: one page makes 30 API calls; add 5 ms to each.
  Q: If the limiter breaks, should the API break? A: no: it must be more available than what it guards;
     fail open by default. H: on sale day, which is worse: some extra traffic, or no traffic at all?
  Q: Does 101 instead of 100 matter? A: rarely; approximate is fine except for login, OTP and billing.
     H: who is hurt by one extra product search? who by one extra password guess?
  Q: What is out of scope? A: network-level DDoS, authentication, billing quotas. H: what do the CDN and
     the WAF already do for us?
Phase 3
  Q: 100M daily users x 200 calls: requests per second? A: 20B / 86,400 ~= 230k; peak ~1M. H: a day has
     86,400 seconds; round it to 100,000.
  Q: How many Redis calls per second? A: requests x Redis-backed rules per request, ~2M. H: how many rules
     does one request check?
  Q: How many Redis shards? A: ~30, so 32 primaries plus replicas. H: one shard does about 50-100k small
     operations per second.
  Q: How much memory? A: ~200 B per key; 40 GB worst case, usually far less. H: what does a token bucket
     store? two numbers and a key name.
  Q: Why care how many gateway nodes there are? A: a user's requests spread over all of them, so the
     count must be shared. H: what does node 7 know about node 12's traffic?
Phase 4
  Q: What does the gateway ask the limiter, and what comes back? A: keys + cost in; allowed, remaining,
     reset / retry-after, rule id out. H: what do you need to build the 429 response?
  Q: How does an operator change a limit at 2 a.m.? A: rules API -> versioned store -> pushed to every
     gateway in seconds, no redeploy. H: would you redeploy 80 gateways to change one number?
  Q: Where are the config files stored? (Atlassian) A: SQL or Git YAML as the source of truth, cached in
     every gateway's memory, pushed or polled. H: rules are read a million times a second and changed
     twice a week.
  Q: SQL or Redis for the counters? A: Redis: tiny, hot, short-lived, loss is harmless; 2M writes/s.
     H: what happens if we lose every counter right now?
  Q: Why a TTL on every key? A: cleanup; a missing key means a full bucket. H: what if a user never
     comes back?
Phase 5
  Q: Walk one request from the phone to the orders service. A: LB -> gateway auth -> rule match -> Redis
     check -> forward or 429. H: what is the first box after the load balancer?
  Q: Where will you place the rate limiter, and why? (Atlassian) A: gateway middleware; coarse IP limits
     at the edge; business limits in the service. H: if we reject at the gateway, how much backend work
     was wasted?
  Q: Each of 80 nodes counts on its own: how many requests can a user make? A: up to 80x the limit.
     H: round robin sends request 1 to node 1, request 2 to node 2, and so on.
  Q: Which algorithm, and why? A: token bucket by default, with reasons, plus the fixed window edge.
     H: 100 requests at 10:00:59 and 100 more at 10:01:00.
  Q: Token bucket or leaky bucket for a bursty mobile app? A: token bucket: bursts pass, the average is
     capped; a leaky bucket queues them. H: which one lets you spend tokens you saved?
Phase 6
  Q: Two gateways check the same user in the same microsecond: what happens? A: a race; fix with INCR's
     result or a Lua script. H: both read 99...
  Q: Why not lock the key? A: extra round trips and contention; the script is already atomic. H: how many
     network trips does a lock add to every request?
  Q: INCR, then EXPIRE in a second call: what can go wrong? A: a crash in between leaves no TTL. H: the
     gateway dies right after INCR; when does that counter disappear?
  Q: "Avoid the network latency of calling Redis." (Amazon SDE3) A: local buckets with periodic sync or
     leases, limit/N locally, sticky routing, each with its error. H: how does a bank branch spend money
     without phoning head office every time?
  Q: One enterprise API key sends 300k req/s: what happens to its shard? A: it saturates; split the key,
     lease tokens, or give it a dedicated shard. H: how many operations per second can one shard do?
  Q: A Redis shard is gone for 15 seconds: allow everything or reject everything? A: per rule: open with
     the local fallback for normal APIs, closed for login / OTP / payments. H: which endpoint would an
     attacker love to find unprotected?
  Q: Mumbai and Virginia users share one global limit: how? A: regional shares or async sums; never a
     cross-region call per request. H: what is the round trip between those two regions?
  Q: (Amazon SDE3) Over-limit requests must wait, not fail. A: a queue per key drained at the key's rate,
     202 + job id, idempotency, borrowing of spare capacity. H: where can a request wait for a token?
Phase 7
  Q: What is on your dashboard? A: throttled per rule, limiter p99, fail-open count, Redis CPU and memory
     per shard, hot keys, rule version. H: how would you notice a bad rule blocking real customers?
  Q: How do you launch a new rule safely? A: shadow mode, canary, quick rollback. H: can you measure whom
     it WOULD block before it blocks anyone?
  Q: Rate limiting, load shedding, circuit breaker: the difference? A: a per-client quota / system-wide
     triage under overload / stop calling a failing dependency. H: bouncer, triage nurse, fuse.
Phase 8
  Q: Present the whole design in three minutes, as you would in the interview. A: the order on board X.

==========================================================================================================
5. COMMON MISTAKES AND HOW REAL INTERVIEWERS REACT
==========================================================================================================
- One global counter for everyone, or one Redis key per endpoint at 1M req/s -> "So one abusive user
  blocks everybody?" / "That key lives on one shard: what is its CPU?" Fix: per-key counters; global
  limits enforced locally or split into sub-keys.
- Counters in each gateway's memory with no word on how nodes agree -> "Round robin over 80 nodes: how
  many requests does the user get?" Fix: a shared store, or local limit/N stated as an approximation.
- GET then INCR (check-then-act), or "an atomic integer makes it safe" -> "Two requests read 99 at once."
  Fix: decide on INCR's return value; a Lua script for the token bucket.
- INCR and EXPIRE as separate calls -> "The gateway crashes after INCR: when does the counter expire?"
- Rules read from the database on every request -> "Your rules DB now takes 1M QPS." Fix: an in-memory
  cache fed by push or poll.
- No plan when Redis fails, or "we reject everything" -> "Redis is down as the sale starts: is the site
  down?" Fix: timeout + circuit breaker + per-rule fail mode + local fallback.
- Mixing up token bucket and leaky bucket, or calling them identical -> the interviewer asks which one
  lets a burst through. Token bucket passes bursts up to B; leaky bucket queues them, steady output.
- Estimates from the average only, or forgetting several rule checks per request -> "What about the
  peak? The sale?" Always apply the peak factor and multiply by rules per request.
- Client-side only (bypassed), or only inside each service (duplicated, inconsistent, work already done).
- A sliding window log for a 10,000-per-minute limit -> memory per key explodes; use counters.
- A distributed lock per request -> latency and throughput collapse.
- Wrong status (403, 500, 503) or no Retry-After -> clients retry blindly and make the overload worse.
- IP-only keys for logged-in APIs -> offices and carriers share IPs, attackers rotate them; trusting any
  X-Forwarded-For header -> spoofed keys.
- Synchronous cross-region counter calls -> 50-150 ms added to every request.
- "Queue the excess" for a user waiting on a synchronous HTTP call -> the client times out anyway.
- Jumping to CRDTs and multi-region before a simple one-region flow exists -> interviewers want the
  simple design first, then scaling driven by numbers.
- Losing track of time: in a 20-minute slot (Atlassian), ten minutes of requirements leaves no design.

==========================================================================================================
6. WHAT AN L4 ANSWER COVERS VERSUS AN L5 ANSWER
==========================================================================================================
L4 (solid mid-level; the bar for SDE2 / Backend Engineer II):
- Clear requirements including non-functional ones (latency, availability, accuracy); quick estimates.
- Gateway placement with a reason; 429 + Retry-After + rate limit headers.
- Knows fixed window, sliding log, sliding counter, token bucket, leaky bucket; explains the window edge
  and picks one with a reason.
- Shared Redis counters across nodes; explains the race and fixes it with INCR's result or Lua; TTLs.
- Rules in a store, cached at the gateways.
- A basic failure answer: Redis replicas, timeouts, fail open. Needs some prompting to go deeper.
L5 (senior; Amazon SDE 3, Walmart / Flipkart senior, the Adobe drill):
- Drives the whole round and its timeline without prompts (Oracle Health asked no follow-ups).
- Numbers drive choices: shard count, memory, latency budget, why not a database.
- Explicit accuracy / latency / availability trade-offs, with error bounds for local caching and leases.
- Hot keys: sub-key splitting, dedicated shards, local "over limit until T" caching; Redis hash tags.
- Avoiding the Redis hop and multi-region quotas, saying what is lost (fairness, capacity on a crash).
- Per-rule fail open / closed, local fallback, shadow mode, canary, versioned config, kill switch.
- Queueing for asynchronous work, capacity borrowing (hierarchical buckets or leasing), priorities and
  tiers, soft versus hard limits; concurrency limits and load shedding as separate tools (Stripe runs
  four: request rate, concurrent requests, fleet usage shedder, worker utilization shedder).
- Operability: dashboards, alerts, per-tenant visibility, answering "why was I throttled?".
- Cloud fluency when the role wants it: AWS API Gateway throttling and usage plans, WAF rate-based rules,
  Envoy global (gRPC rate limit service + Redis) and local (token bucket) limits.

==========================================================================================================
7. RECAP CHECKLIST (about 3 minutes) AND THE 45-MINUTE INTERVIEW SCRIPT
==========================================================================================================
He should say, in order, without notes:
  [ ] scope and numbers: gateway limiter, keys and tiers, 1M req/s peak, ~1 ms added, fails safe
  [ ] placement and why; layered limits (edge, gateway, service)
  [ ] the algorithm with one concrete trade-off (window edge or burst)
  [ ] APIs: the check call, 429 + headers, the rules API
  [ ] data: Redis keys with hash tags and TTLs; rules store + in-memory cache
  [ ] the flow diagram, in words
  [ ] the atomic Lua check, and why not locks
  [ ] scale: 32 shards + replicas, hot keys, avoiding the hop, regions
  [ ] failures: open versus closed per rule, local fallback, last known good rules
  [ ] monitoring and safe rule rollout (shadow mode)
45-minute script: 0-5 clarify and write the requirements; 5-10 estimates; 10-15 APIs and data model;
15-25 diagram, placement, algorithm; 25-38 two or three deep dives (race + Lua; scaling, hot keys and the
Redis hop; failures); 38-43 trade-offs, monitoring, extensions (queueing, tiers); 43-45 summary, questions.
20-minute version (Atlassian screen): placement 2, config 3, algorithms + trade-offs 8, distributed
counters + atomicity 5, wrap-up 2.
Board order: R (end of requirements), E (after his arithmetic), A and D (after his API and keys), H1
(after his own request walk), ALG (algorithm choice), LUA (race deep dive), H2 (scale, the hop, regions),
FAIL (failures), Q (queueing stretch), F (follow-up drill), X (after his own recap)."""

CASES = [
    {"id": "R", "label": "Requirements checklist", "expected": "",
     "catches": "Phase 2, around minutes 15-20: after Rahil has listed his own functional and non-functional "
                "requirements and what is out of scope. Compare and fill the gaps people forget (latency "
                "budget, fail-safe availability, accuracy, one limit across many nodes).",
     "doc": """REQUIREMENTS CHECKLIST

Functional
  1. For every API request decide: allow, or throttle (reject; in one variant, queue).
  2. Rules: N requests per time window per key (user ID, API key, IP, tenant), different by
     tier (free / paid / internal) and by endpoint (POST /login stricter than GET /products).
  3. Several rules can apply to one request (per user AND per IP AND per endpoint): all must pass.
  4. Throttled callers get HTTP 429 + Retry-After + X-RateLimit-* headers.
  5. Operators add or change rules at runtime, without a redeploy.
  6. (Amazon variant) over-limit requests are queued and run later instead of rejected.

Non-functional
  - Latency: adds ~1 ms typical, under ~5 ms at p99 (it runs on every single request).
  - Availability: more available than the APIs it protects; never the reason the site is down.
  - Scale: ~1M requests/s at peak, 2-3x during a big sale, 100M daily users.
  - Accuracy: approximate is fine (a few % over for a moment); strict for login / OTP / billing.
  - Consistency: one limit across ALL gateway nodes and regions (not N x limit for N servers).
  - Rule changes take effect within seconds; every change is audited.
  - Observable: allowed / throttled counts per rule, limiter latency, fail-open events.

Out of scope (say it out loud)
  - Network-level DDoS (L3/L4 floods): CDN / WAF / scrubbing in front of us.
  - Authentication itself: we read user ID, tier and API key from the validated request.
  - Monthly billing quotas and invoices (the same counters could feed them later).
  - Client retry logic (we send good headers; our own SDKs back off with jitter).

Questions to ask before designing
  - Who calls us: public clients, partners with API keys, internal services?
  - Hard limit (never exceed) or soft limit (a small overshoot is OK)?
  - Reject, or queue and process later?
  - One region or several? Is the limit global or per region?
  - Should clients see their remaining quota on every response?"""},
    {"id": "E", "label": "Worked estimates", "expected": "",
     "catches": "Phase 3, around minutes 25-30: after Rahil has done the arithmetic himself (requests per "
                "second, peak, Redis calls, shards, memory). Use it to check his numbers and to show how each "
                "number drives a design decision.",
     "doc": """WORKED ESTIMATES (round numbers; say every assumption out loud)

Traffic
  100M daily active users x ~200 API calls each = 20 billion requests/day
  1 day = 86,400 s (round to 100,000 for mental math)
  Average: 20e9 / 86,400 ~= 230,000 req/s    (mental math: 20e9 / 1e5 = 200,000)
  Peak: ~4x average ~= 1M req/s (2-5x is normal). Big sale: plan for 2-3M req/s, pre-scaled.

Limiter load
  Redis-backed rules per request: ~2 (per user + per IP or API key) -> ~2M Redis calls/s at peak
  (global per-endpoint limits are enforced locally on each gateway: see board H2)
  One Redis shard (one thread): ~50k-100k small Lua calls/s
  -> 2M / ~65k ~= 31 -> 32 primary shards + 1 replica each = 64 Redis nodes
  Sale at 2.5M req/s = 5M calls/s -> pre-scale to ~80 primaries, or cut calls with local caches
  Gateways: ~10-20k req/s per node -> 50-100 gateway nodes (one user hits many of them)

Memory (token bucket = 2 numbers per key)
  key ~40 B + tokens + timestamp + Redis overhead -> budget ~200 B per key
  Worst case 100M users + 100M IPs / API keys all live = 200M keys x 200 B = 40 GB
  -> ~1.3 GB per primary with 32 shards (the same again on replicas): easy
  Usually far less: TTL = time to refill the bucket (seconds), so only recent keys exist
  Sliding window LOG at 100 req/min: up to 100 timestamps per key = a few KB per key
  -> 10M active users x ~3 KB = ~30 GB for ONE rule: keep the log for small limits only

Network
  2M calls/s x ~200 B (request + reply) = 400 MB/s ~= 3.2 Gb/s across the cluster
  -> ~100 Mb/s per shard: fine

Latency budget
  Same-zone Redis round trip ~0.2-1 ms; the script itself runs in ~10-50 microseconds
  Cross-region round trip 50-150 ms -> never on the request path

Rules
  ~10k rules x ~500 B = ~5 MB -> cached in memory on every gateway

What the numbers decide: 2M writes/s -> in-memory store, sharded, not a disk database;
~1 ms budget -> one round trip per check, same zone; log memory -> counters or buckets."""},
    {"id": "A", "label": "API sketch: check call, 429 response, rules API", "expected": "",
     "catches": "Phase 4, around minute 35: after Rahil proposes the check call and what the client sees. "
                "Use it to add the response headers, the 429 versus 503 distinction and the rules (admin) API.",
     "doc": """API SKETCH

1) The check (gateway -> limiter): an in-process library call, or gRPC to a separate rate
   limit service (Envoy's ShouldRateLimit works this way)

   check(request) -> decision
     request:  descriptors = [ {user_id: "u42"}, {ip: "203.0.113.7"},
                               {endpoint: "POST /orders", tier: "free"} ]
               cost = 1                        (an expensive call may cost 5)
     decision: allowed = false, rule_id = "orders-free-per-user",
               limit = 100, remaining = 0, reset_after_s = 12, retry_after_s = 12

2) What the client sees

   Allowed:   200 OK, optionally with   X-RateLimit-Limit: 100
                                        X-RateLimit-Remaining: 37
                                        X-RateLimit-Reset: 12
   Throttled: HTTP/1.1 429 Too Many Requests
              Retry-After: 12
              X-RateLimit-Limit: 100
              X-RateLimit-Remaining: 0
              X-RateLimit-Reset: 12
              {"error": "rate_limited", "retry_after_s": 12}
   Reset here = seconds until reset (GitHub sends epoch seconds: say which one you use).
   429 = THIS caller is over its quota. 503 + Retry-After = the whole service is overloaded.

3) Rules API (control plane: a few calls a day, admins only)

   PUT    /v1/rules/{rule_id}       create or update (validated, versioned, audited)
   GET    /v1/rules?endpoint=...    list
   DELETE /v1/rules/{rule_id}
   GET    /v1/usage/{key}           current counters for one key (support, debugging)

   PUT /v1/rules/orders-free-per-user
   {"match": {"endpoint": "POST /orders", "tier": "free"}, "key_by": ["user_id"],
    "algorithm": "token_bucket", "capacity": 20, "refill_per_s": 1.67,
    "action": "reject", "mode": "enforce", "fail_mode": "open"}

   capacity 20 + refill 1.67 tokens/s = about 100 per minute, with bursts of up to 20
   action: reject | queue     mode: enforce | shadow (log only)     fail_mode: open | closed"""},
    {"id": "D", "label": "Data model and Redis keys", "expected": "",
     "catches": "Phase 4, around minutes 40-45: after Rahil proposes what to store and where. Use it for the "
                "Redis key design (hash tags, TTLs), the rules schema, and the SQL-versus-Redis decision from "
                "access patterns.",
     "doc": """DATA MODEL

A) Counters: tiny, hot, short-lived, losing them is harmless -> Redis (in memory), with TTLs

   Token bucket (default)  HASH   rl:{u42}:orders    tokens = 7.5   ts = 1796400000123 (ms)
                           TTL = time to refill completely (capacity / rate) + 1 s
   Fixed window            STRING rl:{u42}:orders:29940000 -> 57
                           window id = epoch seconds / 60; TTL 60 s
   Sliding window counter  two fixed-window keys: this minute and the previous minute
   Sliding window log      ZSET   rl:{203.0.113.7}:login   score = time in ms, member = request id
                           drop old entries, count, add: all in one script

   Key = rl:{<who>}:<rule>
     {<who>} is the Redis Cluster hash tag: only it is hashed, so all of u42's rules live in
     one slot and one Lua script can check them together
     <who> = user ID | API key | IP (IPv6: the /64 prefix) | tenant ID
     A missing key = full bucket / zero count, so letting keys expire is always safe

B) Rules: small, read on every request, changed rarely -> source of truth in SQL (or YAML in
   Git, reviewed like code), served by a config service, cached in memory on every gateway

   rules(rule_id PK, version, endpoint, method, tier, key_by, algorithm,
         capacity, refill_per_s, limit, window_s, action, mode, fail_mode,
         priority, enabled, updated_by, updated_at)

   - rule_id: login-per-ip
     match: {endpoint: "POST /login"}
     key_by: [ip]
     algorithm: sliding_window_log
     limit: 10
     window_s: 900
     action: reject
     fail_mode: closed

C) Caller identity: user ID + tier from the validated JWT; API key -> tenant + plan from a
   directory cached in the gateway. No database call on the request path.

Why not SQL for counters? ~2M writes/s of throwaway numbers: disk, transactions and
replication cost milliseconds and many shards, for durability we do not need."""},
    {"id": "ALG", "label": "Algorithm comparison: fixed window, sliding log, sliding counter, token bucket, "
                           "leaky bucket", "expected": "",
     "catches": "Phase 5, around minutes 58-65, when choosing the algorithm (earlier if he lacks the "
                "vocabulary), and in deep dive 1 (accuracy at window edges). Let him name the algorithms "
                "and the window-edge problem first.",
     "doc": """ALGORITHMS (example rule: 100 requests per minute per user)

Algorithm        State per key            Accuracy                  Bursts
---------------  -----------------------  ------------------------  ------------------------------
Fixed window     1 counter per window     weak at window edges      up to 2x limit across an edge
Sliding log      every timestamp in the   exact                     never more than the limit in
                 window (sorted set)                                ANY 60 s
Sliding counter  2 counters (this and     close: assumes the last   about the limit in any 60 s
                 the previous window)     window was evenly spread
Token bucket     tokens + last refill     exact for rate + burst    up to B at once, then r per s
Leaky bucket     a FIFO queue (meter      exact, steady output      queued, not passed: adds delay
                 form: 1 timestamp)

Memory per key: counters and buckets ~100-200 B; the log grows with the limit (KBs).

Fixed window edge: 100 at 10:00:59 + 100 at 10:01:00 = 200 in one second, yet each calendar
minute saw only 100.

Sliding counter: estimate = current + previous x (share of the previous window still inside
the last 60 s). Previous minute 80, current 30, 15 s into this minute:
  30 + 80 x 45/60 = 90 -> under 100, allow. (Cloudflare: ~0.003% of requests decided wrongly.)

Token bucket: capacity B, refill r tokens/s, refilled lazily when a request arrives:
  tokens = min(B, tokens + elapsed x r); if tokens >= 1: take one and allow; else 429.
  At most B + r x T requests in any T seconds (B = 100, r = 100/min allows 200 in a minute).
  AWS API Gateway (rate + burst) and Stripe use token buckets.

Leaky bucket: requests wait in a queue of size B and leave at a fixed rate r; a full queue drops.
  Smooth output for a fragile downstream. NGINX limit_req works this way.

Do not mix them up: token bucket = spend saved tokens now (the burst passes, then reject);
leaky bucket = queue and drip out at a constant rate (the burst waits, output stays flat).

Default: token bucket per user / API key. Sliding counter when you promise "N per minute".
Sliding log only for small strict limits (login: 10 per 15 min per IP)."""},
    {"id": "H1", "label": "First high-level design (one region) and where the limiter can live", "expected": "",
     "catches": "Phase 5, around minute 55: after Rahil has walked one request end to end in his own words "
                "and drawn his boxes. Also when the Atlassian follow-up 'Where will you place the rate "
                "limiter?' comes up.",
     "doc": """HIGH-LEVEL DESIGN v1 (one region)

 Clients: mobile apps, browsers, partner servers
     |
     v
 [ DNS / CDN / WAF ]   coarse per-IP limits, network DDoS filtering (out of scope)
     |
     v
 [ Load balancer ]     round robin: one user's requests reach MANY gateway nodes
     |
     v
 +------------- API gateway node (50-100 of them, stateless) --------------+
 | 1 authenticate -> user ID, tier, API key (from the validated token)     |
 | 2 match rules  -> in-memory rule cache <-- push/poll -- [Rules service] |
 | 3 rate limit   -> check(keys, cost) -- 1 call --> [Redis cluster]       |
 | 4 allowed? yes -> forward to the backend + X-RateLimit-* headers        |
 |            no  -> 429 Too Many Requests + Retry-After + X-RateLimit-*   |
 +-------------------------------------------------------------------------+
     |                                            |
     v                                            v
 [ Backend services: orders, search, login ]   [ Metrics, logs, alerts ]

 [Rules service] admin API + rules store (SQL or YAML in Git), versioned and audited;
                 gateways keep the last known good copy if it is down
 [Redis cluster] token buckets / counters, sharded by key; every shard has a replica

Where can the limiter live?
 Client / SDK      can be bypassed: polite backoff only, never enforcement
 Edge / CDN / WAF  cheap and early, but coarse: IP only, no user identity
 API gateway       one place for every service; rejects before any backend work  <- main
 Inside a service  full business context (OTPs per phone number); every team repeats it
 Sidecar / RLS     Envoy-style sidecar or a shared gRPC rate limit service (RLS);
                   good for service-to-service limits
 Strong answer: layered. Coarse IP limits at the edge, user / API-key limits at the
 gateway, business limits inside the service."""},
    {"id": "LUA", "label": "Atomic token bucket in Redis (Lua script)", "expected": "",
     "catches": "Phase 6, deep dive on races and atomicity (around minutes 72-80): after Rahil has seen the "
                "'two gateways both read 99' scenario and proposed his own fix. Walk through it line by line "
                "in words; do not make him memorise Lua.",
     "doc": """ATOMIC TOKEN BUCKET IN REDIS (one round trip, no race)

Race: two gateways run "GET tokens; if > 0 then SET tokens - 1" at once: both read 1, both allow.
A Lua script runs atomically inside Redis: no other command runs in the middle of it.

-- KEYS[1] = bucket key, e.g. rl:{u42}:orders
-- ARGV[1] = capacity B, ARGV[2] = refill rate r (tokens per second), ARGV[3] = cost
local cap  = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local t    = redis.call('TIME')              -- Redis clock: one clock, no gateway skew
local now  = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)   -- milliseconds
local b    = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = tonumber(b[1]) or cap         -- no key yet = a full bucket
local ts     = tonumber(b[2]) or now
local elapsed = math.max(0, now - ts)
tokens = math.min(cap, tokens + elapsed * rate / 1000)      -- lazy refill
local allowed, wait_ms = 0, 0
if tokens >= cost then
  tokens = tokens - cost
  allowed = 1
else
  wait_ms = math.ceil((cost - tokens) * 1000 / rate)        -- becomes Retry-After
end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'ts', now)
redis.call('PEXPIRE', KEYS[1], math.ceil(cap * 1000 / rate) + 1000)  -- idle = full: drop
return {allowed, math.floor(tokens), wait_ms}

Call: EVALSHA <sha1> 1 rl:{u42}:orders 20 1.67 1   (loaded once with SCRIPT LOAD; Redis 7
also offers FUNCTION / FCALL). In Redis Cluster pass every key in KEYS, all in one slot.

Fixed window, also atomic (Redis 7+):
  MULTI
  INCR   rl:{u42}:orders:29940000           (window id = epoch seconds / 60)
  EXPIRE rl:{u42}:orders:29940000 60 NX     (set the TTL only if there is none)
  EXEC   -> allow if the INCR result <= 100

Pitfalls: INCR then EXPIRE as two separate calls: a crash in between leaves a key with no TTL.
Not needed: a distributed lock (Redlock) per request: extra round trips, and the script is
already atomic. MULTI/EXEC alone cannot branch on a value it read; WATCH retries under load."""},
    {"id": "H2", "label": "Scaled design: many gateway nodes, Redis Cluster, hot keys, two regions", "expected": "",
     "catches": "Phase 6, deep dive on scale (around minutes 80-90): after Rahil has tried to answer how the "
                "design survives many gateway nodes, a hot API key, the Amazon follow-up 'what if you want to "
                "avoid the network latency of calling a Redis cluster?', and a second region.",
     "doc": """SCALED DESIGN: many gateway nodes, two regions

        REGION A (Mumbai)                               REGION B (Virginia)
 [LB] -> [GW 1] [GW 2] ... [GW 60]               [LB] -> [GW 1] ... [GW 40]
         each GW: rule cache + local                    (same inside)
         token cache for hot keys
            |  1 Lua call per check                        |
            v                                              v
 +--------- Redis cluster A ----------+          +---- Redis cluster B ----+
 | 32 primaries, 1 replica each       |  async   | 16 primaries + replicas |
 | slot = CRC16(key) mod 16384;       | <------> |                         |
 | only the {hash tag} is hashed      |  sums of |                         |
 +------------------------------------+  global  +-------------------------+
                                         counts, every ~1 s
 [Rules service] -- versioned rules pushed to every gateway in both regions

Request path: GW -> hot key with local tokens? serve locally -> else one EVALSHA to the
shard that owns rl:{key} -> allow or 429. Users stick to their home region (GeoDNS).

Scaling knobs
 - More throughput: add shards (slots move online); connection pools + pipelining in GWs
 - Hot key (one API key at 300k req/s, a global per-endpoint counter): split it into
   rl:{k#0} .. rl:{k#7} with limit/8 each (pick one at random), lease token batches to
   gateways, or give it a dedicated shard; cache "over limit until T" on the gateway
 - Skip the network hop: (a) local limit/N per gateway, (b) sticky routing by key,
   (c) local buckets that sync every 100 ms - 1 s, or leases from a quota service.
   The error is bounded by tokens handed out but not yet reported.
 - Global limit across regions: regional shares (e.g. 60/40 by traffic) rebalanced every
   few seconds, or per-region counters summed asynchronously (CRDT counters)
 - Never call another region's Redis on the request path (+50-150 ms)

Trade-off to say out loud: every step away from "one atomic call per request" buys
latency and survivability with a little accuracy (a short, bounded overshoot)."""},
    {"id": "FAIL", "label": "Failure modes and fail open versus fail closed", "expected": "",
     "catches": "Phase 6 failure deep dive or Phase 7 (around minutes 92-105): after Rahil has answered "
                "'Redis is down right as the sale starts: what now?' himself.",
     "doc": """FAILURE MODES

What fails                  What happens, what we do
--------------------------  ------------------------------------------------------------------
Redis shard primary dies    replica promoted after detection (Redis Cluster default node
                            timeout 15 s, often tuned lower). Until then: short timeout
                            (~5-10 ms) + circuit breaker -> apply the rule's fail mode.
                            Async replication loses a few counts: brief over-admission, OK.
Redis cluster down or slow  breaker open: stop calling Redis, use the local in-memory
                            limiter (limit / number of gateways), page the on-call
Gateway node dies           stateless: the LB drops it; counters live in Redis; its leased
                            tokens simply expire
Rules service / DB down     gateways keep the last known good rules (memory + local disk);
                            only rule changes wait
Bad rule pushed (limit 0)   validation, shadow mode first, canary on a few gateways, one-click
                            rollback to the previous version, a global kill switch
Region cut off              each region keeps enforcing its own share; reconcile afterwards
Redis memory full           alert at ~70%; with an LRU eviction policy an evicted counter only
                            resets that key (small over-admission) instead of errors
Retry storm after 429s      Retry-After + exponential backoff with jitter in our SDKs; clients
                            that keep hammering get a longer penalty
Clock skew between nodes    Redis TIME inside the script (one clock per key); NTP keeps
                            servers within ms, fine for windows of a second or more
Sale-day spike (Walmart)    pre-scale gateways + Redis, load test, priority for checkout and
                            payment, per-endpoint limits sized from downstream capacity,
                            a waiting room for the hottest pages

Fail open vs fail closed (decide PER RULE and store it in the rule)
  Fail open:   cannot decide -> ALLOW. Default for normal API traffic: the limiter must never
               take the site down. Keep the local fallback limiter as a safety net.
  Fail closed: cannot decide -> REJECT. Login, OTP and password reset (brute force), SMS and
               email sends (money), partners with hard contract limits, payments."""},
    {"id": "Q", "label": "Amazon SDE 3 variant: queue instead of reject, share spare capacity", "expected": "",
     "catches": "Stretch deep dive (around minutes 92-100) if he is moving well, or whenever the Amazon SDE 3 "
                "variant comes up: over-limit requests must wait instead of failing, and idle capacity must "
                "be lent to busy callers. Let him propose the queue first.",
     "doc": """VARIANT: QUEUE INSTEAD OF REJECT + SHARE SPARE CAPACITY (Amazon SDE 3, Jul 2026)

Ask: an internal upstream has a fixed capacity per API key (one key used by many services
and instances). Over-limit requests are NOT rejected: they wait and run later. No wasted
capacity: if key A is idle, key B may use A's share. 10k req/s now, 1M req/s later.

 callers --> [ limiter check (Redis Lua, sharded by API key) ] -- token --> upstream service
                       | no token                                              ^
                       v                                                       |
          [ Kafka topic "deferred", partitioned by API key ]                   |
                       |                                                       |
                       v                                                       |
          [ worker pool ] -- drains each key at its allowed rate --------------+
            (a leaky bucket: steady output; retries with backoff; DLQ for poison messages)

Sharing spare capacity (work-conserving)
 - Each key k gets a guaranteed rate g_k; the sum of all g_k <= upstream capacity C.
 - Two-level (hierarchical) token bucket: take from your own bucket first; if it is empty,
   borrow from a shared bucket refilled with the unused part of C. Owners always get their
   guaranteed share back; priority / tier decides who borrows first.
 - Alternative from the report: a central capacity "leasing" service hands each instance
   a lease of N tokens for a few seconds; instances return what they do not use. No Redis
   call per request. Costs: a crashed instance's lease is lost until it expires, and a
   request can wait on one instance while another holds idle capacity (fairness).

Rules for queueing
 - Only for asynchronous work: a user waiting on an HTTP response times out first.
 - Each request needs an idempotency key (workers retry), a maximum age (drop stale work),
   and the queue needs a size limit (backpressure) or it silently hides an outage.
 - The caller gets 202 Accepted + a job id, not 429; publish queue depth and wait time.

Scale 10k -> 1M req/s: Redis Cluster sharded by API key, dedicated shards or split
sub-buckets for hot keys, enough Kafka partitions and workers for the backlog you accept."""},
    {"id": "F", "label": "Real follow-ups with company and month", "expected": "",
     "catches": "Phase 7 (around minutes 105-110) for a rapid-fire drill: ask each question aloud and let him "
                "answer in one or two sentences. Paste it earlier if he asks what interviewers actually ask.",
     "doc": """REAL FOLLOW-UPS (LeetCode interview reports, Jun-Nov 2026)

Atlassian, Backend Engineer II screen (Oct 2026), ~20 minutes of design after coding:
  - Where will you place the rate limiter?
  - Where will the config files (the rules) be stored?
  - Which rate limiting algorithms exist, and what are their trade-offs?
Amazon SDE 3, HLD round (Jul 2026), internal service, limit per API key, 10k -> 1M req/s:
  - Over-limit requests must be queued and processed later, never rejected. How?
  - Spare capacity of one service must be usable by another. How?
  - One API key is shared by many services and instances. How do you count it?
  - What if you want to avoid the network latency of calling a Redis cluster?
Amazon SDE2 (Sep 2026 list; the same as an Aug 2026 hiring-manager round):
  - Compare fixed window, sliding window and token bucket.
  - Make it work across multiple application instances (Redis, locks / concurrency).
  - Follow-ups on distributed systems and consistency.
Adobe MTS-2, LLD + HLD round (Jun 2026):
  - Start with classes and APIs, then scale out; drilled on concurrency, failure cases,
    DB design, bottlenecks, horizontal scaling and data consistency.
Walmart Senior SWE (Aug 2026): a rate limiter for a Big Billion Days-scale sale.
Flipkart Senior SWE (Aug 2026): a deep discussion; "explain each component at deep level".
Walmart SSE, managerial round (Sep 2026): a short rate limiter design next to a tree problem.
Amazon SDE II, behavioural + HLD round (Jul 2026): no details reported.
Oracle Health SSE (Aug 2026): no follow-ups at all, so you drive the whole design yourself.
Teradata Senior Cloud Engineer (Nov 2026): "answered most of it and all the follow-ups".

Say each answer in one or two sentences:
  1. Placement, and why there       2. Where the rules live and how they reach every node
  3. Your algorithm, and how it behaves at a window edge or under a burst
  4. The race, and the Lua fix      5. Redis is down: open or closed, and why?
  6. Avoiding the Redis hop         7. One hot API key at 300k req/s
  8. Queue instead of reject        9. One global limit across two regions"""},
    {"id": "X", "label": "3-minute recap and the 45-minute interview script", "expected": "",
     "catches": "Phase 8 (around minutes 112-117): after Rahil has presented his own three-minute recap. "
                "Compare with his version, then go through the 45-minute script and the 20-minute variant.",
     "doc": """3-MINUTE RECAP (say it in this order)

1. Scope: server-side limiter for public APIs; rules per user / API key / IP by tier and
   endpoint; 429 + Retry-After; ~1M req/s peak; adds ~1 ms; never takes the API down.
2. Placement: API gateway middleware (one place, rejects before backend work); coarse IP
   limits at the edge; business limits inside services.
3. Algorithm: token bucket (bursts up to B, average r, 2 numbers per key); fixed window
   breaks at the edges; the sliding log is exact but memory-heavy.
4. State: Redis Cluster sharded by key (hash tags), replicas, TTLs; ~32 shards, ~40 GB max.
5. Atomicity: one Lua script per check (refill + take + TTL), Redis TIME as the clock.
6. Rules: SQL / Git source of truth -> config service -> in-memory cache on every gateway.
7. Scale: hot keys split or leased; local buckets synced every ~1 s to skip the hop;
   regions enforce their own shares and sync asynchronously.
8. Failures: short timeout + circuit breaker; fail open with a local fallback, fail closed
   for login / OTP / payments; last known good rules.
9. Operations: allowed / throttled per rule, limiter p99, Redis health, hot keys; shadow
   mode for every new rule.

45-MINUTE INTERVIEW SCRIPT
  00-05  Clarify: who calls, which keys, hard or soft, reject or queue, regions. Write the
         requirements (functional, non-functional, out of scope).
  05-10  Estimates: peak req/s, Redis calls/s, shards, memory. Keep it short.
  10-15  APIs (check call, 429 response, rules API) and data model (Redis keys, rules).
  15-25  High-level design: draw the flow, placement, the algorithm and its trade-offs.
  25-38  Deep dives (offer them, let the interviewer pick): race + Lua; scaling Redis and
         hot keys; avoiding the Redis hop; regions; failure handling.
  38-43  Trade-offs, monitoring, safe rule rollout, extensions (queueing, tiers).
  43-45  Summarise the design in 30 seconds; ask your questions.

20-MINUTE VERSION (Atlassian screen): placement 2, config 3, algorithms + trade-offs 8,
distributed counters + atomicity 5, wrap-up 2."""},
]

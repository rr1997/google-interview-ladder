"""Design a notification system (high-level design). Learning session, Day 5 of the 30-day system design track.

Built from the HLD reports for this topic in sysdesign/data (topics.json, questions.json and the post texts in
design_posts.json), posts of Jul-Aug 2026: Salesforce (Senior SWE, SMTS, MTS), Zomato SDE-1 (two rounds), Amazon
SDE II, Oracle Health IC4, Microsoft Azure Senior SWE and Razorpay. Post 8477884 holds two of these rounds
(Salesforce and Microsoft), and post 8372399 holds two Salesforce MTS interviews about the same resume project (the
HLD, then a senior manager's follow-ups), so SOURCES has one entry per round. The low-level version (classes,
patterns, C++ code) is Day 9, "Design a notification service (LLD)"; the scheduler behind send_at is Day 15,
"Design a distributed job scheduler".
"""

ID = "sd_notification"
TITLE = "Design a notification system"
LEVELS = ["L4", "L5"]
TOPIC = "System design"
KIND = "learn"
TRACK = "HLD"
DURATION_MIN = 120

SOURCES = [
    {"company": "Salesforce", "level": "Senior Software Engineer", "round": "onsite R2, 1.5-hour HLD (priorities, "
     "templates, preferences, DND; Kafka in depth)", "date": "2026-08-23", "post": 8477884},
    {"company": "Microsoft", "level": "Senior Software Engineer (Azure)", "round": "R3, 1.5-hour HLD: a multi-tenant "
     "OTP service plus a notification service", "date": "2026-08-23", "post": 8477884},
    {"company": "Razorpay", "level": "level not stated", "round": "design round (from a summary of real reports): "
     "part of a notification delivery service", "date": "2026-08-18", "post": 8467184},
    {"company": "Amazon", "level": "SDE II", "round": "hiring manager HLD + LP round (Spotify announcements to "
     "Alexa users; held on 31 Jul)", "date": "2026-08-12", "post": 8457154},
    {"company": "Oracle", "level": "IC4 (Oracle Health)", "round": "round 2, notification service HLD (no "
     "follow-ups asked)", "date": "2026-07-29", "post": 8428653},
    {"company": "Salesforce", "level": "SMTS", "round": "90-minute LLD + HLD round (Klaviyo-like event-driven "
     "platform)", "date": "2026-07-29", "post": 8428080},
    {"company": "Zomato", "level": "SDE-1", "round": "round 1 (integration by other teams, duplicates, user and "
     "team cooldowns, APIs)", "date": "2026-07-09", "post": 8385519},
    {"company": "Zomato", "level": "SDE-1", "round": "round 3 with a senior engineering manager (duplicates, "
     "crashes, retries; MySQL vs PostgreSQL)", "date": "2026-07-05", "post": 8377019},
    {"company": "Salesforce", "level": "MTS", "round": "interview 2 with a lead engineer (HLD of the Kafka "
     "notification system on his resume)", "date": "2026-07-02", "post": 8372399},
    {"company": "Salesforce", "level": "MTS", "round": "interview 3 with a senior manager (poison message, DLQ, "
     "circuit breaker, consumer races, outbox)", "date": "2026-07-02", "post": 8372399},
]

STATEMENT = """Question: Design a notification system

Dozens of internal services at a large food-delivery and shopping app (orders, payments,
login, marketing) need to notify users. Design the one platform they all call: it delivers
by push (iOS and Android), SMS, email and an in-app inbox, using templates in the user's
language. Some notifications are urgent (a login OTP), others can wait (a weekend offer).
Users choose which kinds they get on which channels and set do-not-disturb hours. No team
may spam users, nobody gets the same notification twice, and nothing is lost if a server
crashes. Scale: 100 million daily active users, about 1 billion messages a day, five times
the average rate at dinner time, and campaigns that target 50 million users at once.

Variants asked recently:
- Salesforce Senior SWE (Aug 2026): high/low priority, templates, user preferences,
  do-not-disturb; scalability, resilience, availability; Kafka in depth.
- Zomato SDE-1 (Jul 2026, two rounds): other teams integrate with it; no duplicates;
  cooldowns per user and per team; crash resilience and retries; why MySQL or PostgreSQL?
- Salesforce MTS (Jul 2026): poison messages, a Kafka DLQ, circuit breakers, consumer races.
- Amazon SDE II (Aug 2026): let Spotify announce a new feature to Alexa users (offline too).
- Salesforce SMTS (Jul 2026): a Klaviyo-like platform that ingests client businesses'
  events, filters them and triggers notifications. Also Oracle Health, Microsoft, Razorpay."""

SPEC = """MENTOR NOTES: DESIGN A NOTIFICATION SYSTEM (high-level design). Day 5 of Rahil's 30-day system design track.
He is new to system design. Day 1 (rate limiter) gave him the API gateway, Redis counters with TTLs, the
token bucket, sharding, replication, fail open versus fail closed, and (in a line each) circuit breakers
and backoff with jitter. Today's new core is ASYNCHRONOUS processing: queues, Kafka, delivery guarantees,
idempotency, retries, dead-letter queues. Start from the naive synchronous call, break it with a slow SMS
vendor, then add the queue; add each box only when a need or a failure appears. Day 9 is the low-level
version (classes, patterns, C++): stay distributed today. Reuse Day 1: quotas, caps and provider limits.

==========================================================================================================
1. WHAT REAL INTERVIEWERS ASKED AND PROBED (LeetCode Discuss, posts of Jul-Aug 2026: 10 rounds in 8 posts)
==========================================================================================================
- Salesforce Senior SWE, onsite R2, 1.5 hours (Aug 2026 post 8477884, 7 YOE): "Design HLD of notification
  service.(NotificationPriority-High/low, Template, UserPreferences, User-DND)", then scalability,
  resilience and availability, and "discussion in depth on Kafka". The same loop's manager round asked for
  a messaging system design too. This is the canonical version of today's question.
- Microsoft Azure Senior SWE, R3 HLD, 1.5 hours (same post): a multi-tenant OTP service plus a notification
  service in one round. OTPs are today's critical lane: tenant isolation, per-tenant quotas, templates and
  sender IDs, a fast SMS path, expiry.
- Zomato SDE-1, round 3 with a senior engineering manager (Jul 2026, post 8377019): "a resilient
  notification system at Zomato scale": avoid duplicate notifications, crash resilience, retry guarantees,
  fault tolerance. He had a workable design quickly and answered 3-4 follow-ups (one took him 2 minutes),
  yet was rejected. Feedback: not justifying "why MySQL vs PostgreSQL" confidently was a major concern;
  instead of over-explaining he could have said "I don't yet have enough real-world exposure to confidently
  make that trade-off"; needing 2-3 iterations to understand one follow-up was also read as a negative.
- Zomato SDE-1, round 1 (Jul 2026, post 8385519, another team): design a notification system; "the
  interviewer kept adding constraints": how other teams and services integrate with it, preventing
  duplicate notifications, cooldowns at the user level AND the team level, API design, scalability.
- Salesforce MTS, 2.5 YOE (Jul 2026, post 8372399): interview 2 (a lead engineer) asked for the HLD of the
  Kafka-based notification system on his resume ("explained him comfortably": strong hire). Interview 3 (a
  senior manager) drilled it: why move from a monolith to microservices; why asynchronous event-driven
  instead of synchronous calls; why Kafka and not RabbitMQ or Redis; how he designed the notification
  system; what happens if a poison message enters the stream, and how he would debug and fix it; how
  other teams benefit, and where a circuit breaker goes; how he would prevent race conditions among his
  consumers ("First of all how is race condition happening here"); the DLQ pattern for Kafka at a high
  level; the outbox and sidecar patterns; on-call and what he does when paged. No hire: the manager "was
  not getting satisfied" -> answers need mechanisms (where it sits, what triggers it, what it costs).
- Amazon SDE II, hiring manager HLD + LP round (held 31 Jul, post 8457154 of Aug 2026): a third-party
  service such as Spotify wants to broadcast / notify Alexa users about a newly launched feature. He
  started with entity models; the interviewer wanted the HLD flow. Happy path first, then failures: "what
  happens when the device is offline", fallbacks, fault tolerance; plus product-decision questions, which
  went well. Rejected anyway for "concerns around design depth" at SDE II.
- Oracle Health IC4, round 2 (Jul 2026, post 8428653, 8+ YOE): a notification service HLD with no cross
  questions or deep dives; he raised "a separate queue for critical messages" on his own. Drive it alone.
- Salesforce SMTS, 90-minute LLD + HLD (Jul 2026, post 8428080): "far from the usual template", a
  Klaviyo-like platform: ingest events from client businesses (Amazon / Zomato-type), event processing and
  filtering logic, scalability, extensibility; "a very tough and ambiguous round. Took time just to fully
  understand the problem." Clarifying questions are part of the grade.
- Razorpay (Aug 2026, post 8467184, a summary of real reports): "designing a piece of a notification
  delivery service"; design shows up even at early-career levels; DBMS, OS and OOP fundamentals help.
Pattern: SDE-1 to senior (L4-L5). Every detailed round asked for priorities, preferences / DND, duplicates,
retries and crash safety, Kafka, failure handling (provider down, device offline, poison messages) and
integration by other teams. Senior rounds added Kafka internals, DLQs, circuit breakers, consumer races,
multi-tenancy and deliberately ambiguous product framing.
Related signals: Oracle Cloud HLD (Aug 2026): a message scheduler delivering to 1-10k users within 1 s of
the scheduled time; Amazon SDE 1 bar raiser (Nov 2026): RabbitMQ vs SQS vs Kafka in depth; Adobe MTS-2 (Jul
2026): where Kafka, RabbitMQ and Redis fit; Google SWE III (Sep 2026): drop duplicate events within 10 s.
LLD rounds (Day 9) asked: urgent ones to all channels, normal ones to the preferred channel (Amazon); a
token bucket per user and channel (Adobe); "a user changes preferences: what is affected?" (Salesforce).
Candidates' lessons: lead with the HLD flow, not classes (Amazon); get the happy path fast, then go deep on
failures; answer trade-offs crisply and admit limits in one sentence (Zomato); restate a follow-up before
answering it (Zomato); explain Kafka, DLQ, outbox and circuit breakers as mechanisms (Salesforce); drive
the whole round if the interviewer stays silent (Oracle Health).

==========================================================================================================
2. CONCEPTS TO TEACH (prerequisites first; each: what it is / everyday analogy / why it matters here)
==========================================================================================================
Prerequisites (check each with one question; teach only what he is unsure of)
- Synchronous versus asynchronous: synchronous = the caller waits until the work is done; asynchronous = the
  work is accepted, queued and done later, and the caller gets "accepted" plus an id at once. Analogy:
  waiting at the counter while your coffee is made versus taking a token and sitting down. Here: an SMS
  vendor takes 100 ms to several seconds and sometimes fails; checkout must not wait for it or fail with it.
- Message queue (broker): a durable buffer between producers and consumers; producers write, consumers read
  at their own pace. Analogy: the order-ticket rail between waiters and cooks. Why: decoupling, absorbing
  spikes (load levelling), retries without the caller, scaling each side alone. Two families: queues
  (RabbitMQ, SQS: a message goes to one consumer and is deleted after its ack) and logs (Kafka: messages are
  kept for days and every reader tracks its own position).
- Push providers and device tokens: an iPhone takes pushes only through Apple's APNs, an Android phone
  through Google's FCM (it can also relay to iPhones via APNs). The app registers and gets a device token:
  the address of one app install on one device. A user has several; tokens change (reinstall, refresh) and
  die (uninstall: APNs answers 410 Unregistered, FCM answers UNREGISTERED). Analogy: a postal address that
  changes when you move. Here: a device table per user, kept clean.
- SMS and email providers: SMS aggregators (Twilio, Vonage; in India MSG91, Gupshup, Kaleyra) hand messages
  to carriers and send delivery reports (DLRs) back by webhook; email providers (Amazon SES, SendGrid,
  Mailgun) take SMTP or HTTP calls and report bounces and complaints. Analogy: a courier: you hand over the
  parcel and get tracking updates later. Here: our job ends at "the provider accepted it"; each provider
  has quotas, outages and its own error codes.
Core concepts
- Kafka basics. Topic: a named log split into partitions. Partition: an ordered, append-only list; each
  message gets an offset (0, 1, 2, ...). Key: hash(key) mod partition count picks the partition, so one
  user's messages stay in order on one partition; there is no order across partitions. Consumer group: a
  team sharing the partitions, each partition read by exactly one member at a time (parallelism <=
  partitions); another group reads the same data independently. Committed offset: the group's bookmark
  (the next offset to read), stored in Kafka. Retention: messages stay (say 3-7 days) whether read or not,
  so a group can rewind and replay. Analogy: numbered conveyor belts; a team of workers splits the belts,
  each keeps a bookmark; a second team (analytics) reads the same belts with its own bookmarks. Why: order
  per user, parallel workers, independent readers (status, analytics), replay after a bug.
- Kafka durability: replication factor 3 (a leader and two followers on different brokers), acks=all (the
  leader answers only when all in-sync replicas have the message), min.insync.replicas=2 (refuse writes
  when fewer than two copies are in sync), idempotent producer (the default since Kafka 3.0: the broker
  drops a duplicate caused by a producer retry). Analogy: a receipt only after two offices have filed a
  copy. Why: "nothing is lost if a server crashes".
- Delivery semantics. At-most-once: commit, then process (a crash loses the message). At-least-once:
  process, then commit (a crash repeats it): the standard choice. Exactly-once: Kafka transactions give it
  only for Kafka-to-Kafka steps (read, process, write and commit offsets atomically). Sending an SMS is
  outside any transaction: if the vendor sends and its reply is lost, nobody can know whether it went (the
  Two Generals problem). Analogy: a courier who may deliver twice when the receipt gets lost. Why: say
  "at-least-once plus idempotency = effectively once", never "exactly-once delivery".
- Idempotency and deduplication: idempotent = doing it twice has the same effect as doing it once.
  Idempotency key: a unique id the caller sends ("orders:order-123:delivered"); the server remembers it
  (Redis SET NX with a TTL, plus a unique key in the database as the backstop) and answers repeats with
  the first result. Analogy: a cheque number: the bank never cashes the same cheque twice. Why: callers
  retry after timeouts and consumers reprocess after crashes: dedup at every hop (API, worker, device).
- Retries with exponential backoff and jitter: wait base x 2^attempt (capped), and pick a random wait
  between 0 and that (full jitter). Analogy: redialling a busy number after 1, 2, 4, 8 minutes, and not
  all callers at the same second. Why: providers fail briefly; synchronized retries hit a recovering
  provider all at once (a retry storm). Do not retry most 4xx errors (429 is the exception).
- Dead-letter queue (DLQ) and poison messages: a poison message fails every time it is processed (bad
  format, a missing template parameter, a value the code cannot handle); a DLQ is where such messages, and
  those out of retries, are parked with their error for inspection and later replay (redrive). Analogy:
  the post office's undeliverable-mail desk; the poison message is the letter that jams the sorting
  machine each time it is fed in. Why: in Kafka a stuck message blocks its whole partition (head-of-line
  blocking), since the offset cannot move past it. Kafka consumers have no built-in DLQ: we build one.
- Priority lanes and bulkheads: Kafka has no per-message priority, so one topic per priority with its own
  consumers. Bulkhead: a watertight compartment; one flooded section does not sink the ship. Analogy: an
  ambulance lane. Why: an OTP must not wait behind a 50M-user campaign (Oracle Health's "separate queue for
  critical messages"; Salesforce's high / low). Map them to the providers' own priorities too: APNs
  priority 10 (now) versus 5 (power-friendly), FCM high versus normal (high wakes a dozing Android phone).
- Fan-out: one input becomes many outputs: one notification to several channels, or one campaign to 50M
  users (expanded in chunks, paced). For one broadcast in every inbox: fan-out on write (a row per user)
  versus fan-out on read (one broadcast row merged in when an inbox is read). Analogy: a teacher messaging
  each parent versus pinning one notice on the class board. Why: campaigns and the Alexa variant.
- Provider rate limits: FCM has a per-project quota (by default about 600,000 messages a minute, 10k/s;
  it can be raised) and per-device limits (about 240 a minute to one Android device); APNs returns 429 for
  too many pushes to one device token; SES gives each account a maximum send rate; SMS vendors sell
  throughput in messages per second. Over the limit: 429, often with Retry-After. Analogy: a courier that
  takes N parcels an hour from you. Why: our ~30k/s Android peak is above FCM's default: a token bucket per
  provider account (Day 1), pacing for marketing, capacity reserved for OTPs.
- Circuit breaker: wraps calls to a dependency: CLOSED (normal) -> too many failures -> OPEN (fail fast for,
  say, 30 s) -> HALF-OPEN (a few trial calls) -> CLOSED, or OPEN again. Analogy: a fuse that trips, and an
  electrician who tries the switch after a while. Why: a dead SMS vendor must not hold every worker on 10 s
  timeouts; when open, fail over to vendor B, or pause consuming and let Kafka hold the backlog.
- Backpressure and load shedding: when consumers fall behind, slow the producers or delay the least
  important work. Analogy: a kitchen that stops taking orders for ten minutes. Here: pause marketing (p2)
  first when OTP or order lag grows.
- Transactional outbox: write the business change and an "event to publish" row in ONE database
  transaction; a relay (a poller, or change data capture such as Debezium reading the MySQL binlog or the
  Postgres WAL) publishes it to Kafka afterwards. Analogy: drop the letter in the office outbox tray in the
  same moment you file the paperwork; the mailroom posts it later. Why: "the order is marked delivered but
  the notification never went" (the dual-write problem); Salesforce asked about it.
- Templates and localization: a template per (id, channel, locale, version) with placeholders; locale
  fallback (hi-IN -> hi -> en); numbers, dates and money formatted per locale; channel limits (SMS: 160
  GSM-7 or 70 Unicode characters per SMS; push payloads at most 4 KB). Analogy: a form letter with blanks,
  printed in the reader's language. Why: teams send ids and parameters, not text; copy changes without a
  deploy; regulators want registered templates (India's DLT for SMS).
- User preferences, quiet hours, caps and cooldowns: opt-in / out per category and channel; quiet hours in
  the user's own time zone; frequency caps (at most N a day) and cooldowns (at least T between messages)
  per user and per team. Analogy: a "do not disturb" sign on a hotel door; a shop that promises one flyer a
  week. Why: Salesforce (preferences, DND), Zomato (user and team cooldowns); spam drives uninstalls.
- Scheduling: send later (reminders, campaigns at 19:00 local time, messages deferred by quiet hours): a
  table of due sends indexed on time, claimed by scheduler workers (SELECT ... FOR UPDATE SKIP LOCKED) and
  published when due. Analogy: post-dated letters in a dated tray. Day 15 covers schedulers in depth.
- Delivery tracking and analytics: a status per message (accepted, suppressed + reason, queued, sent,
  delivered, opened, clicked, failed, bounced) built from our workers, provider webhooks and app events;
  updates come late, twice or out of order, so a status only moves forward. Analogy: parcel tracking.
  Why: "why didn't I get my OTP?", campaign reports, provider quality. APNs / FCM "accepted" is not
  "delivered", and email opens are inflated by Apple Mail Privacy Protection.
- SQL versus NoSQL here: choose per data by its access pattern (board D): SQL for small, relational,
  carefully edited data (templates, categories, preferences, devices, schedules); a wide-column store
  (Cassandra, DynamoDB) for the huge, append-heavy, expiring log and inbox; Redis for tiny hot keys that
  expire; an OLAP store for analytics.

==========================================================================================================
3. REFERENCE WALKTHROUGH, PHASE BY PHASE (what a strong candidate says and decides, and why)
==========================================================================================================
Phase 1 (0-5) Welcome, show_problem, context: posts of Jul-Aug 2026 from Salesforce (Senior SWE, SMTS, two
  MTS interviews), Zomato (two SDE-1 rounds), Amazon SDE II, Oracle Health IC4, Microsoft Azure, Razorpay.
  Salesforce went deep on Kafka, poison messages, DLQs and circuit breakers; Zomato drilled duplicates,
  crashes and cooldowns, and one candidate lost the offer over "MySQL vs PostgreSQL"; Amazon wanted the
  happy path, then the offline device; Oracle Health asked nothing, so the candidate drove.
Phase 2 (5-20) Requirements. If he asks, answer as the interviewer: callers are our own services (each team
  integrates) plus marketing campaigns; push, SMS, email, in-app; three priorities (critical: OTP, security,
  payment; transactional: orders; marketing); critical cannot be opted out of; quiet hours in the user's
  time zone; a duplicate OTP beats a missing one, a missing promo beats a duplicate; one order's updates in
  order; 30 days of history; delivery and open rates wanted; one region (India) now, a second later.
  Functional and out of scope: board R. Non-functional: OTP to the provider in ~1-2 s, transactional in
  seconds, marketing paced; nothing accepted is ever lost; no duplicates in normal running; accepting stays
  up while a provider is down; priority and team isolation; observability; consent and unsubscribe.
  He writes: "Async multi-channel platform: API returns 202 + id, dedup by idempotency key; three priority
  lanes; preferences, quiet hours and caps before sending; at-least-once + dedup; OTP to the provider in
  under 2 s; 1B messages/day, ~60k/s peak, 50M-user campaigns."
Phase 3 (20-30) Estimates (board E). 1B/day = ~11.6k/s average, ~60k/s at the 5x peak; per channel at peak:
  push ~40k/s, in-app ~12k/s, email ~5k/s, SMS ~600/s. A 50M campaign in an hour = ~14k/s (83k/s in 10
  minutes: pace it). Android push ~30k/s versus FCM's default 10k/s: raise the quota, pace marketing. Kafka
  ~60 MB/s, ~18 TB of disk; 64 partitions for push (worker parallelism). Delivery log 500 GB/day, 15 TB for
  30 days, ~170k writes/s at peak; inbox 6 TB; preferences ~100 GB; ~100 GB of idempotency keys in Redis;
  email ~250 MB/s out; SMS costs tens of thousands of dollars a day. The lesson: peak per channel versus
  provider quotas, and the log's write rate, decide the design.
Phase 4 (30-45) APIs and data model (boards A and D). POST /v1/notifications with an Idempotency-Key ->
  202 Accepted + notification_id (the asynchronous contract); 400 at once for an unknown template or a
  missing parameter (a poison message stopped at the door); 429 when a team is over its quota. Campaigns:
  one call with a segment id. Status by id; preferences; device registration and removal (often
  forgotten); one-click unsubscribe; templates with preview; inbox APIs; signed provider webhooks.
  Storage by access pattern: templates, categories, quotas, preferences, devices, schedules -> SQL +
  caches; delivery log and inbox -> wide-column with a TTL; dedup keys, cooldowns, caps -> Redis;
  analytics -> Kafka to an OLAP store.
  Zomato's "why MySQL vs PostgreSQL?" in 20 seconds: "Both work for templates, preferences and schedules;
  I'd pick what the team already runs well. PostgreSQL for JSONB preferences with GIN indexes and partial
  indexes on pending rows; MySQL / InnoDB for update-heavy rows (in-place updates, no VACUUM bloat) and
  Vitess for sharding. The billion-a-day log goes to a Cassandra-like store anyway." If he has not run
  both, one honest sentence ("I haven't operated both at scale; I would weigh ..."): that is what the
  Zomato interviewer wanted; over-explaining cost the offer.
Phase 5 (45-70) High-level design. Start naive: the orders service calls the SMS vendor inside its HTTP
  request. Break it: the vendor takes 3 s and times out, so checkout is slow and fails; a 50M campaign
  cannot run in a request; no retries, no preferences. Then build the pipeline (board H1), one reason per
  box. API: authenticate the team, validate, team quota, dedup, publish (acks=all), then 202. Kafka keyed
  by user_id: per-user order, a durable buffer for peaks. Processor (a consumer group): preferences, quiet
  hours, caps, contacts, rendering; one task per channel (id = notification_id + channel); suppressions
  stored with a reason. Channel topics and workers: a slow email provider never stalls push; each channel
  scales, rate-limits and retries alone, behind provider adapters (APNs, FCM, SMS vendors, SES). Inbox
  writer: the copy the user can always see, live over a WebSocket when online. Status store, webhooks,
  analytics. Walk one OTP (p0, skips preferences, SMS fast lane, the delivery report updates the status)
  and one campaign message (p2, paced, may be capped or deferred). Day 1 reappears three times: team
  quotas at the API, user caps in the processor, provider limits in the workers.
Phase 6 (70-100) Deep dives: pick three by his pace; each comes from a real follow-up.
  DD1 No duplicates, no losses [Zomato R3 "avoid duplicates, crash resilience, retry guarantees"; Zomato
    R1 "preventing duplicates"; Salesforce MTS "outbox"]. Walk the crash points. (a) The caller times out
    and retries: Idempotency-Key -> SET NX -> the same id back. Order matters: store the key as PENDING,
    publish, then mark it ACCEPTED; a retry that finds an old PENDING republishes the same id (downstream
    dedups by id); otherwise a crash between SET NX and the publish swallows the notification. (b) The
    orders service commits "delivered" and dies before calling us: a transactional outbox in its database
    plus a relay or CDC; the relay is at-least-once, so the event id is the idempotency key. (c) Our API
    answers 202 only after Kafka's ack (acks=all, RF 3, min.insync.replicas=2); Kafka down -> 503 and the
    caller retries from its outbox. (d) The processor dies after producing channel tasks, before
    committing: reprocessed, the same deterministic delivery ids come out, workers skip what is SENT
    (Kafka transactions could make this Kafka-to-Kafka step exactly-once; Redis cap counters stay outside,
    and an over-count only means fewer promos). (e) The worker dies after the provider accepted, before
    saving SENT: ambiguous. Resend critical (a duplicate OTP beats none), skip marketing; for push the APNs
    collapse id / Android notification tag = notification id, so a repeat replaces the first on screen.
    Two workers on one task (a rebalance zombie): a conditional claim QUEUED -> SENDING with a lease. Say
    it aloud: exactly-once delivery to a provider is impossible; at-least-once + idempotency at every hop
    = effectively once, with a small gap chosen per category.
  DD2 Kafka in depth, priorities, consumer races [Salesforce Senior SWE "Kafka in depth"; Salesforce MTS
    "why Kafka and not RabbitMQ or Redis", "race conditions among consumers"; Oracle Health "separate
    queue for critical messages"]. Board Q. A topic per priority with its own consumers; p2 paced and
    paused first. Partitions = the most consumers you will ever run (64 for push); adding partitions later
    changes hash(key) mod N, so per-user order breaks for a moment. How consumers race: (1) a rebalance: a
    slow consumer passes max.poll.interval.ms (5 min default), its partitions move while it is still
    sending, so two consumers handle the same messages; its later commit fails (CommitFailedException: the
    group moved to a new generation) but its sends already happened -> the claim stops the second send;
    (2) threads inside one consumer working a partition in parallel lose order and can commit past
    unfinished work -> commit only the finished prefix (the Confluent Parallel Consumer does this, keeping
    order per key); (3) a webhook's "delivered" and a worker's "sent" hit one row out of order -> a status
    only moves forward (QUEUED < SENT < DELIVERED < OPENED). Milder rebalances: the cooperative-sticky
    assignor, static membership (group.instance.id), smaller max.poll.records. Why Kafka here: replay,
    independent readers (processor, status, analytics, audit), order per user, huge throughput; RabbitMQ
    queues have per-message acks, priorities and dead-letter exchanges built in, but a message is gone once
    acked; SQS is managed with a built-in DLQ; Redis Pub/Sub loses messages, Streams live in memory.
  DD3 Poison messages, retries, DLQ, circuit breakers, offline devices [Salesforce MTS "poison message:
    debug and fix", "DLQ pattern for Kafka", "where would you add a circuit breaker"; Zomato R3 "retry
    guarantees", "fault tolerance"; Amazon SDE II "the device is offline", "fallbacks"]. Boards RETRY and
    FAIL. Poison: symptoms (one partition's lag climbs while the others are fine, the same offset in every
    error log, a crash loop); stop the bleeding (ship a per-message try / catch that sends non-retryable
    errors to the DLQ and commits, or move the stopped group past the offset with kafka-consumer-groups
    --reset-offsets); find the cause (a schema change, a missing parameter, an unexpected null or enum);
    prevent it (a schema registry with compatibility checks, validation at the API, a deserializer that
    does not throw; Spring Kafka has @RetryableTopic, DeadLetterPublishingRecoverer and
    ErrorHandlingDeserializer); then fix and redrive from the DLQ (idempotency makes it safe). Retries:
    topics with fixed delays (30 s, 5 min, 1 h), then the DLQ; each tier is already in due-time order.
    Circuit breakers: per provider in the workers (fail over to vendor B, or pause the topic and let Kafka
    hold the backlog); around the preference and template services (serve cached data); in the producers'
    client (fall back to its outbox). Offline device: APNs stores only the latest notification per app;
    FCM keeps up to 100 per device, then drops them all; set a TTL (an OTP expires in minutes); the inbox
    is the source of truth, synced when the app opens; unopened critical alerts can escalate to SMS.
  DD4 Preferences, quiet hours, cooldowns, templates, campaigns [Salesforce Senior SWE "templates, user
    preferences, DND, priority"; Zomato R1 "cooldowns per user and per team", "how other teams
    integrate"; Amazon "broadcast to Alexa users"]. Board PREF. The order of checks (cheapest first, every
    suppression recorded); quiet hours in the user's time zone with a policy per category (bypass, defer,
    drop); cooldowns with SET NX EX (atomic: only the winner sends); daily caps with INCR + EXPIRE in one
    script (Day 1's lesson); team quotas as token buckets; teams onboard by registering categories,
    templates, owners and quotas. Campaigns: segment -> chunks of 1,000 users -> p2 at a fixed rate, one
    run per time zone; one broadcast inbox item by fan-out on read. A preference change: write SQL, publish
    an event, caches drop the entry (Day 9's follow-up "which components are affected?").
  DD5 (stretch, L5) The variants. Alexa (Amazon SDE II): partners call a partner API (auth, a quota per
    partner from Day 1, content review); only users who enabled the skill and granted notification
    permission are targeted; chunked fan-out; one notification per user (not per Echo), shown on all the
    user's devices and cleared everywhere once read; an offline device gets it on reconnect unless it
    expired; product rules: a cap per partner per week, never interrupt playback, a light ring plus "Alexa,
    what are my notifications?" instead of speaking unprompted (Alexa's real Proactive Events API is opt-in
    with fixed event schemas). Klaviyo-like (Salesforce SMTS): a multi-tenant track-event API -> Kafka
    keyed by (tenant, profile) -> a profile store and flow rules (trigger on event X, filter on properties,
    wait N hours, send template Y) -> this delivery pipeline; per-tenant quotas, templates and sender
    domains; event ids for dedup; new triggers and channels as plugins. OTP (Microsoft): a 6-digit code
    stored only as a hash with a 5-minute TTL and an attempt counter, limits per phone and per tenant, the
    p0 SMS lane with vendor failover, per-tenant templates and sender IDs.
Phase 7 (100-112) Trade-offs, failures, monitoring, the level bar (section 6). Trade-offs to name: duplicate
  versus miss (per category); latency versus cost (SMS fallback); order versus throughput (key by user;
  retries reorder); freshness versus load (cached preferences); per-user sends versus FCM topic messaging
  (Google fans out for you, but no per-user preferences or tracking); fan-out on write versus on read; one
  shared Kafka cluster versus full isolation for p0. Monitoring: consumer lag per topic and priority (page
  if p0 lag passes ~5 s), accepted-to-sent latency p50 / p99 per priority, provider errors and latency,
  breaker state changes, 429s, DLQ inflow, suppressions by reason (a jump in "quiet hours" can mean a
  time-zone bug), delivery, open, bounce, complaint and unsubscribe rates (Gmail wants spam complaints under
  0.3%), dead tokens, SMS cost per day; trace each notification_id through Kafka headers, workers and
  webhooks. On-call (Salesforce asked): mitigate first (fail over the vendor, pause campaigns, add
  consumers), then find the cause; runbooks for redrive and offset resets.
Phase 8 (112-120) Recap: he presents in about three minutes, then paste X. Three tips: (1) say "async: 202 +
  id + idempotency key" early and justify the queue with slow, flaky, rate-limited providers; (2) for every
  box say what happens when it crashes, and say "at-least-once + dedup", never "exactly-once"; (3) isolate
  priorities with separate topics and consumers, and pace campaigns against provider quotas. To review:
  Kafka consumer groups, offsets and delivery semantics (Kafka: The Definitive Guide, the chapters on
  consumers and reliable delivery); Uber's "Building Reliable Reprocessing and Dead Letter Queues with
  Apache Kafka"; AWS's "Exponential Backoff And Jitter"; microservices.io on the transactional outbox; Alex
  Xu, System Design Interview vol. 1, chapter 10; the APNs and FCM docs on errors, priority, collapse and
  TTL. Day 9 builds the classes; Day 15 the scheduler.

==========================================================================================================
4. SOCRATIC QUESTION BANK (Q = ask him; A = the answer you expect; H = the hint if he is stuck)
==========================================================================================================
Phase 1
  Q: Which notifications did you get today, and which annoyed you? A: an OTP, order updates, offers; offers
     at night annoy. H: what did your phone show at 11 p.m. yesterday?
Phase 2
  Q: Who calls this system? A: our own services and teams, plus campaigns; not end users. H: who decides
     that "your order has arrived" must be sent?
  Q: Are all notifications equally urgent? A: no: critical, transactional, marketing, each with its own
     latency and rules. H: your OTP is queued behind a promo for 50 million users...
  Q: Can a user turn off OTPs? A: no: critical ones skip preferences and quiet hours. H: then how to log in?
  Q: Is a duplicate worse than a miss? A: per category: a missing OTP is worse, a duplicate promo is worse.
     H: two "50% off" pushes versus no OTP.
  Q: Which non-functional requirements get forgotten? A: durability after "accepted", dedup, priority
     isolation, provider limits, compliance. H: a server crashes right after saying "accepted"...
Phase 3
  Q: 1B messages a day: per second? A: ~11.6k average, ~60k at the 5x peak. H: 86,400 s; round it to 1e5.
  Q: Which number do you compare with a provider's quota? A: the peak per channel: Android push ~30k/s
     versus FCM's default 10k/s. H: what does FCM answer when you go over?
  Q: A 50M campaign in 10 minutes? A: ~83k/s, above our whole peak: pace it over about an hour (~14k/s).
     H: divide 50 million by 600.
Phase 4
  Q: The orders service times out and retries: what stops a second notification? A: 202 + id, and the
     Idempotency-Key: SET NX, the first id returned. H: what does a bank do with a cheque it has seen?
  Q: Where do device tokens come from, and when do they go? A: the app registers them; deleted on logout and
     on 410 / UNREGISTERED. H: how does Apple know which phone is yours?
  Q: SQL or NoSQL for the delivery log? For templates? A: wide-column with a TTL (~170k writes/s); SQL plus
     caches for small relational data. H: one MySQL server at 170k writes a second?
  Q: (Zomato) Why MySQL or PostgreSQL? A: the 20-second answer in phase 4, plus the honest line. H: what
     would you say if you have only ever used one of them?
Phase 5
  Q: The orders service calls the SMS vendor inside its request: what goes wrong? A: latency, coupling, an
     outage fails orders, no retries, no campaigns. H: the vendor takes 3 s, then times out.
  Q: Walk one OTP from the login service to the phone. A: API -> p0 -> processor (skips preferences) ->
     sms.p0 -> SMS worker -> vendor -> delivery report -> status. H: what is the first box after the API?
  Q: Why key messages by user_id? A: per-user order; one consumer owns a user's caps; even spread. H: what
     if "delivered" overtakes "picked up"?
Phase 6
  Q: The worker sent the SMS and crashed before saving SENT: what happens on retry? A: ambiguous: resend
     critical, skip marketing; collapse ids for push. H: will the vendor tell you it already sent it?
  Q: The orders DB commits "delivered", then the service dies before publishing. A: the dual write;
     an outbox plus a relay or CDC. H: can a database commit and a Kafka write be one transaction?
  Q: A 50M campaign is queued and an OTP arrives: when does it go? A: at once with a p0 topic and its own
     consumers; after the campaign with one queue. H: a single FIFO queue...
  Q: How can two consumers race on one message? A: a rebalance while the old owner still works; a webhook
     and a worker updating one row. H: a consumer takes longer than max.poll.interval.ms...
  Q: One message makes the consumer throw every time: what do you see and do? A: one partition's lag climbs,
     the same offset in the logs; DLQ + commit, fix, redrive. H: can the group move past that offset?
  Q: The SMS vendor is down for 10 minutes. A: the breaker opens -> vendor B, or pause and keep the backlog;
     jittered retries, no storm on recovery. H: 20,000 retries all due at minute ten...
  Q: (Salesforce) Where would you add circuit breakers? A: per provider in the workers; around preference
     and template services with cached fallbacks; in the producers' client. H: which calls can hang?
  Q: A promo at 23:00 for a Mumbai user with quiet hours 22:00-08:00, and an OTP at the same moment? A:
     defer the promo to 08:00 local (or drop it if expired); send the OTP now. H: whose clock says 23:00?
  Q: (Amazon) The Echo is offline for two days. A: kept per user, delivered on reconnect unless expired,
     once per user across devices. H: should a stale announcement play when the user is back?
Phase 7
  Q: What is on your dashboard? A: lag per priority, accepted-to-sent latency, provider errors, DLQ rate,
     suppressions by reason, delivery rates, SMS cost. H: how would you learn OTPs are late first?
  Q: Add WhatsApp in three months: what changes? A: a channel topic, workers, an adapter,
     approved templates, a preference column; nothing upstream. H: which boxes know about channels?
Phase 8
  Q: Present the whole design in three minutes, as in the interview. A: the order on board X.

==========================================================================================================
5. COMMON MISTAKES AND HOW REAL INTERVIEWERS REACT
==========================================================================================================
- Calling the SMS vendor inside the request -> "Slow vendor today: is checkout slow too?" Fix: a queue.
- One queue for every priority -> "Where is the OTP while 50 million promos are ahead of it?" Fix: a topic
  per priority with its own consumers; pace campaigns.
- No idempotency -> "The caller retried after a timeout: two OTPs?" Fix: Idempotency-Key + SET NX + a unique
  key; deterministic delivery ids downstream.
- "Kafka gives exactly-once" -> "Into the SMS vendor? How?" Fix: at-least-once + dedup; name the gap.
- Immediate or endless retries, or a sleep inside the consumer -> "The vendor is back after 10 minutes: what
  hits it?" / "What happens to the rest of the partition?" Fix: retry topics, backoff + jitter, a DLQ.
- No poison-message plan -> "One bad message: is that partition stuck forever?"
- Ignoring provider limits and errors -> "FCM says 429, or UNREGISTERED: then what?" Fix: a token bucket per
  provider, Retry-After, dead tokens deleted. "APNs said 200, so it was delivered" -> "Did the user see it?"
- Quiet hours in server time -> "A user in Dubai at 03:00?" Preferences applied to OTPs (nobody can log in),
  or marketing sent despite an opt-out (a legal problem).
- One SQL table for a billion rows a day with no retention plan -> "What does it look like after a month?"
- Forgetting device registration, several devices per user, token clean-up, or the dual write (outbox).
- Campaigns blasted at once in server time -> provider 429s and night-time pushes; pace per time zone.
- Starting an HLD round with entities and classes (Amazon) -> start with the flow and the happy path.
- Over-explaining a trade-off you do not know (Zomato) -> say what you know, then one honest sentence.
- Needing several tries to understand a follow-up (Zomato) -> restate it in one sentence and confirm.
- Patterns as buzzwords (Salesforce MTS) -> for each: where it sits, what triggers it, what it costs.

==========================================================================================================
6. WHAT AN L4 ANSWER COVERS VERSUS AN L5 ANSWER
==========================================================================================================
L4 (solid mid-level; SDE-1 / SDE-2 / MTS):
- Requirements with channels, priorities, preferences, quiet hours, templates and duplicates, plus latency
  per priority, durability, availability and scale; quick estimates per channel.
- APIs: 202 + id with an idempotency key, campaigns, preferences, devices, status.
- The async pipeline: API -> Kafka -> processor -> channel topics -> workers -> providers; inbox; status.
- Kafka basics right (partitions, keys and order, consumer groups, offsets, at-least-once); a topic per
  priority; retries with backoff and jitter, a DLQ, dedup; preferences, quiet hours and caps in Redis; SQL
  versus NoSQL per data with reasons. Needs prompting for the crash-point walk.
L5 (senior; Salesforce Senior SWE / SMTS, Microsoft Azure, SDE 3):
- Drives the round and its timeline alone and offers the deep dives (Oracle Health asked nothing).
- Walks every crash point (outbox, acks and in-sync replicas, commit order, deterministic ids, claims, the
  ambiguous provider ack) and says which way to err per category.
- Kafka depth: replication settings, rebalances and zombies, lag, partition sizing and key remapping, order
  versus retries; Kafka versus RabbitMQ / SQS / Redis with reasons; poison messages end to end.
- Provider realities: quotas, 429 + Retry-After, dead tokens, APNs / FCM priorities, collapse ids, TTLs,
  store-and-forward limits, SMS encoding and DLT, email deliverability (SPF, DKIM, DMARC, one-click
  unsubscribe, bounces, complaint rate).
- Isolation (bulkheads per priority, channel and tenant; reserved capacity; pacing; shedding); campaigns
  (segments, chunks, time zones, fan-out on read); multi-tenancy (team onboarding, quotas, sender IDs).
- Operability (SLOs per priority, tracing, suppression reasons, runbooks, cost) and product judgement (what
  deserves an interruption; caps as a product rule, which the Amazon interviewer valued).

==========================================================================================================
7. RECAP CHECKLIST (about 3 minutes) AND THE 45-MINUTE INTERVIEW SCRIPT
==========================================================================================================
He should say, in order, without notes:
  [ ] scope and numbers: 4 channels, 3 priorities, preferences + quiet hours, no duplicates or losses;
      1B/day, ~60k/s peak, 50M-user campaigns
  [ ] APIs: 202 + id with an Idempotency-Key; campaigns; preferences; devices; templates; status
  [ ] the flow: API -> Kafka by priority -> processor -> channel topics -> workers -> providers / inbox
  [ ] Kafka: key = user_id, partitions = parallelism, consumer groups, commit after processing, RF 3
  [ ] no duplicates: keys, deterministic ids, claims, collapse ids: effectively once, not exactly once
  [ ] failures: retry topics + jitter, DLQ + redrive, a breaker per provider + failover, the outbox
  [ ] preferences, quiet hours in the user's zone, caps and cooldowns, templates; campaigns paced
  [ ] data: SQL + caches; wide-column log and inbox with TTLs; Redis keys; monitoring per priority
45-minute script: 0-5 clarify and write the requirements; 5-9 estimates; 9-15 APIs and data model; 15-25 the
flow and why async; 25-38 two or three deep dives (duplicates and crashes; Kafka, priorities and races;
retries, DLQ, poison messages, breakers; preferences and campaigns); 38-43 failures, monitoring, trade-offs,
a new channel or region; 43-45 summary and questions.
Board order: R (end of requirements), E (after his arithmetic), A and D (after his APIs and storage), H1
(after his own walk of one OTP), Q (Kafka), RETRY (duplicates and retries), PREF (preferences), H2 (scale),
FAIL (failure drill), F (follow-up drill), X (after his own recap)."""

CASES = [
    {"id": "R", "label": "Requirements checklist", "expected": "",
     "catches": "Phase 2, around minutes 15-20: after Rahil has listed his own functional and non-functional "
                "requirements and what is out of scope. Compare and fill the gaps people forget (latency per "
                "priority, durability after 'accepted', duplicate versus miss, priority isolation, compliance).",
     "doc": """REQUIREMENTS CHECKLIST

Functional
  1. Our services and teams notify a user, a list or a segment (by API call or by event).
  2. Channels: push (iOS, Android), SMS, email, in-app inbox; one notification may use several.
  3. Templates per channel and language, filled with parameters (no free text from callers).
  4. Priorities: critical (OTP, security, payments), transactional (orders), marketing.
  5. Preferences per category and channel; quiet hours (do-not-disturb); one-click unsubscribe.
  6. Scheduled sends (send_at) and campaigns to millions of users.
  7. No spam: caps and cooldowns per user and per team; no duplicate notifications.
  8. Status per notification: sent, delivered, failed, suppressed (and why); analytics.

Non-functional
  - Latency by priority: OTP handed to the provider in ~1-2 s; transactional in seconds;
    marketing paced over minutes or hours.
  - Durability: once we answer "accepted", it is never lost, even if servers crash.
  - Delivery: at-least-once + dedup = effectively once; no duplicates in normal running.
  - Availability: accepting stays up (99.99%) even while a provider is down.
  - Scale: 100M daily users, ~1B messages/day, 5x peak at dinner, 50M-user campaigns.
  - Isolation: marketing never delays an OTP; one team cannot flood users or the system.
  - Observability and compliance: status per message, consent, unsubscribe, retention.

Out of scope (say it out loud)
  - Delivering to phones ourselves: APNs, FCM, SMS vendors and email providers do that.
  - Choosing campaign audiences: a segment service hands us the user ids.
  - Content tools for marketers; A/B tests of copy.
  - Class design and code (the LLD round, Day 9).

Questions to ask before designing
  - Who calls us? Do they need "delivered", or "accepted" plus an id?
  - Which notifications are urgent? Can a user turn off OTPs? (No.)
  - Is a duplicate worse than a miss, and for which categories?
  - Must one order's updates arrive in order (placed -> picked up -> delivered)?
  - How long do we keep history? Do we need delivery and open rates?
  - One region or several?"""},
    {"id": "E", "label": "Worked estimates", "expected": "",
     "catches": "Phase 3, around minutes 25-30: after Rahil has done the arithmetic himself (messages per "
                "second, peak per channel, the campaign rate, storage). Use it to check his numbers and to show "
                "how each number drives a decision (provider quotas, pacing, the log's write rate).",
     "doc": """WORKED ESTIMATES (round numbers; say every assumption out loud)

Traffic (count MESSAGES: one notification on one channel)
  100M daily users x ~10 messages each = 1 billion messages/day
  Average: 1e9 / 86,400 s ~= 11,600/s        (mental math: 1e9 / 1e5 = 10,000/s)
  Peak: 5x at dinner time ~= 58,000/s -> plan for 60,000/s

By channel            share   per day   average    peak (5x)
  push (iOS+Android)    70%     700M    8,100/s    ~40,000/s
  in-app inbox          20%     200M    2,300/s    ~12,000/s
  email                  9%      90M    1,000/s     ~5,000/s
  SMS (OTP, critical)    1%      10M      120/s       ~600/s

Campaign: 50M users in 1 hour = 50e6 / 3,600 ~= 14,000/s. In 10 minutes it would be
  ~83,000/s, more than our whole peak -> pace it, and keep it away from dinner time.
Provider check: FCM's default quota is ~600,000/minute = 10,000/s per project. With ~75%
  of devices on Android, the push peak sends ~30,000/s to FCM -> get the quota raised AND
  pace marketing; keep part of the quota for OTPs.

Kafka: ~1 KB per message -> ~60 MB/s at peak: easy for a few brokers
  ~2 TB/day across topics x 3 days retention x 3 replicas ~= 18 TB of disk
  Partitions follow worker parallelism, not bytes: one push worker ~1,000 sends/s ->
  40 workers at peak -> 64 partitions for push (adding partitions later remaps user keys)

Storage
  Delivery log: 1B/day x ~500 B = 500 GB/day; 30 days = 15 TB (45 TB with 3 replicas)
    writes: ~3 per message (queued, sent, delivered) = ~35,000/s avg, ~170,000/s peak
  Inbox: 200M/day x ~1 KB = 200 GB/day; 30 days = 6 TB (18 TB with 3 replicas)
  Preferences + settings: 100M x ~1 KB = 100 GB; device tokens: 150M x ~300 B = 45 GB
  Templates: a few thousand x languages x channels: under 1 GB, cached everywhere
  Redis idempotency keys: ~1B/day x ~100 B = ~100 GB for a 24 h TTL -> a sharded cluster

Bandwidth: email HTML ~50 KB x 5,000/s = 250 MB/s (2 Gb/s) to the email provider, the
  biggest pipe -> Kafka carries template_id + params; the email worker renders the HTML.
Cost: 10M SMS/day at around a cent or less each = tens of thousands of dollars a day ->
  SMS only for OTPs and critical alerts; dedup and caps save real money.

What the numbers decide: ~170k writes/s that expire -> a wide-column store, not one SQL
server; peaks + campaigns + provider quotas -> a queue with pacing and per-provider limits."""},
    {"id": "A", "label": "API sketch: send, campaigns, status, preferences, devices, templates", "expected": "",
     "catches": "Phase 4, around minute 35: after Rahil proposes the send call and what it returns. Use it to add "
                "the idempotency key, 202 Accepted, the campaign call, preferences, device registration, the "
                "unsubscribe link and provider webhooks.",
     "doc": """API SKETCH (internal REST/JSON; the callers are our own services, authenticated per team)

1) Send one notification
   POST /v1/notifications
   Idempotency-Key: orders:order-123:delivered
   {"user_id": "u42", "category": "order_update", "template_id": "order_delivered",
    "params": {"order_id": "123", "restaurant": "Pizza Hub"}, "priority": "high",
    "channels": ["push", "in_app"],          (optional: default = category + preferences)
    "send_at": null, "expires_at": "2026-12-08T20:30:00Z", "collapse_key": "order-123"}
   -> 202 Accepted {"notification_id": "n_7f3a", "status": "accepted"}
   Same Idempotency-Key again -> the same 202 and id; nothing is sent twice
   Unknown template or a missing param -> 400 now (not a poison message later)
   Team over its quota -> 429 + Retry-After (Day 1)

2) Campaigns (bulk)
   POST /v1/campaigns
   {"campaign_id": "weekend-offer-49", "segment_id": "active_30d_mumbai",
    "template_id": "weekend_offer", "priority": "low", "send_at": "2026-12-12T19:00",
    "time_zone": "user_local", "max_rate_per_s": 15000}
   -> 202 {"job_id": "c_91"}          GET /v1/campaigns/c_91 -> progress and counts
   Small lists: POST /v1/notifications/batch with up to 1,000 user ids

3) Status
   GET /v1/notifications/n_7f3a
   -> {"push": "delivered", "in_app": "read", "sms": "suppressed: quiet_hours"}

4) Preferences and devices (the apps call these through the API gateway)
   GET | PUT /v1/users/u42/preferences
     {"order_update": {"push": true, "sms": false}, "promotions": {"push": false},
      "quiet_hours": {"start": "22:00", "end": "08:00", "tz": "Asia/Kolkata"}}
   POST   /v1/users/u42/devices   {"platform": "android", "token": "<FCM token>"}
   DELETE /v1/users/u42/devices/d_9         (logout, or the provider says the token is dead)
   GET    /v1/unsubscribe?t=<signed token>  (the one-click link in every marketing email)

5) Templates (admin): PUT /v1/templates/order_delivered/push/hi-IN, POST .../preview
6) Inbox (the apps): GET /v1/me/inbox?cursor=..., POST /v1/me/inbox/{id}/read
7) Provider webhooks: POST /v1/callbacks/{provider} (signed: SMS DLRs, bounces, complaints)"""},
    {"id": "D", "label": "Data model: SQL versus NoSQL per access pattern, Redis keys", "expected": "",
     "catches": "Phase 4, around minutes 40-45: after Rahil proposes what to store and where. Use it for SQL versus "
                "NoSQL by access pattern, the Redis keys, and the Zomato follow-up 'why MySQL vs PostgreSQL?'.",
     "doc": """DATA MODEL: pick the store per access pattern

What                        Access pattern                         Store
--------------------------  -------------------------------------  ------------------------------
Templates, categories,      tiny; read for every message; edited   SQL (source of truth) + an
team quotas                 rarely; needs versions and review      in-memory cache in each worker
Preferences, quiet hours,   100M users, ~100 GB; read ~60k/s at    SQL sharded by user_id (or a
contacts, device tokens     peak; written rarely                   key-value store) + Redis cache
Delivery log                1B/day, ~170k writes/s at peak; read   wide-column (Cassandra,
                            by id and by user; expires in 30 days  DynamoDB, ScyllaDB) with a TTL
In-app inbox                per user, newest first, paginated      wide-column: user_id, time desc
Dedup keys, cooldowns,      tiny, hot, expire on their own         Redis (SET NX EX, INCR, TTL)
caps, unread counts
Scheduled sends             "what is due now?" every second        SQL, INDEX (status, send_at)
Analytics events            append-only, summed per campaign       Kafka -> OLAP (ClickHouse...)

Key tables
  templates(template_id, channel, locale, version, title, body, params_schema, status,
            dlt_template_id)                          PK (template_id, channel, locale, version)
  categories(category PK, priority, critical, dnd_policy, default_channels, daily_cap, team)
  preferences(user_id, category, channel, enabled)   PK (user_id, category, channel)
  user_settings(user_id PK, locale, tz, quiet_start, quiet_end, marketing_opt_in)
  devices(device_id PK, user_id, platform, token UNIQUE, app_version, last_seen, active)
  deliveries   partition (notification_id), cluster (channel): user_id, template_id, version,
               status, attempts, provider, provider_msg_id, error, updated_at     TTL 30 days
  deliveries_by_user   partition (user_id, day), cluster (created_at desc): support lookups
  inbox        partition (user_id), cluster (created_at desc): title, body, link, read_at
  scheduled(id PK, send_at, status, payload)           INDEX (status, send_at)

Redis keys
  idem:{orders}:order-123:delivered -> n_7f3a   SET NX EX 86400 (backstop: a unique key)
  cd:{u42}:promotions                          SET NX EX 7200 (a 2-hour cooldown)
  cap:{u42}:promotions:20261208                INCR + EXPIRE in one script; allow while <= 3

MySQL or PostgreSQL (Zomato)? Both fit this data; pick what the team runs well. PostgreSQL:
JSONB + GIN indexes, partial indexes (WHERE status = 'PENDING'); updates leave old row
versions for VACUUM. MySQL (InnoDB): in-place updates, clustered primary key, Vitess for
sharding. Unsure? Say "I haven't run both at scale" and name the factors you would weigh."""},
    {"id": "H1", "label": "First high-level design (one region, the happy path)", "expected": "",
     "catches": "Phase 5, around minutes 55-60: after Rahil has broken the naive synchronous call himself and "
                "walked one OTP end to end in his own words. Compare his boxes and the reason for each.",
     "doc": """HIGH-LEVEL DESIGN v1 (one region, the happy path)

 [Producers: orders, payments, login (OTP), marketing, ...]
        | POST /v1/notifications + Idempotency-Key       (or publish an event)
        v
 [Notification API]  stateless, behind the load balancer / API gateway
   1 authenticate the team; validate template + params; team quota (token bucket)
   2 dedup: SET NX idem:{team}:{key} -> seen before? return the first notification_id
   3 publish to Kafka (acks=all), then answer 202 + notification_id
        v
 [Kafka topic "notifications"]  key = user_id: one user's messages stay in order
        v
 [Processor]  (a consumer group)
   preferences, quiet hours, caps (Redis cache over SQL) -> send, defer or suppress (+ why)
   contacts: device tokens, phone, email; render the template in the user's language
   one task per channel, id = notification_id + channel
        v
 [Kafka topics: push | sms | email | inapp]
        |               |                |                  |
        v               v                v                  v
 [Push workers]   [SMS workers]    [Email workers]    [Inbox writer]
   APNs, FCM        SMS vendor       SES / SendGrid     inbox store; live over a
                                                        WebSocket if the app is open
        |
        v
 [Delivery status store] <-- provider webhooks (SMS delivery reports, email bounces)
 [Analytics] sent / delivered / opened / clicked -> dashboards

Why a queue: providers are slow (100 ms to seconds), flaky and rate-limited. The order
service must not wait for an SMS vendor or fail with it. The queue absorbs dinner peaks
and campaigns, and every stage can retry on its own.

The naive version, to break first: orders service -> SMS vendor inside the HTTP request:
+2 s per order, a vendor outage fails checkout, no retries, no preferences, no campaigns."""},
    {"id": "Q", "label": "Kafka: topics, partitions, keys, consumer groups, offsets, priorities", "expected": "",
     "catches": "Phase 6, Kafka deep dive (around minutes 70-80), or at the end of phase 5 if he lacks the "
                "vocabulary: after he has tried to explain partitions, keys and consumer groups, and how an OTP "
                "avoids waiting behind a campaign. Also for 'why Kafka and not RabbitMQ or Redis?'.",
     "doc": """KAFKA IN THIS DESIGN

Topic = a named log split into PARTITIONS. A partition is an ordered, append-only list;
each message gets an OFFSET (0, 1, 2, ...). Messages stay for the retention time (3-7
days) whether read or not, so a group can rewind and replay.

  notif.p1, partition 7:  [0][1][2][3][4][5][6][7]   <- producers append at the end
                                          ^ group "processor" committed 5 (next to read)
                                    ^ group "analytics" committed 3 (reads on its own)

Key -> partition: hash(user_id) mod partition count: the same user always lands on the
same partition, so one user's messages are in order. There is NO order across partitions.

Consumer group: each partition is read by exactly ONE member of the group at a time.
64 partitions -> at most 64 busy consumers; a 65th sits idle. Parallelism = partitions.

Offsets and delivery
  process, THEN commit -> at-least-once (crash before the commit = processed again)
  commit, THEN process -> at-most-once (crash after the commit = lost)
  exactly-once = transactions, but only Kafka -> Kafka; the SMS is outside them
Durability: replication factor 3, acks=all, min.insync.replicas=2, idempotent producer
  (the default since Kafka 3.0): an acknowledged message survives losing one broker.

Priorities: Kafka has no per-message priority -> one topic per priority
  notif.p0  OTP, security, payments   12 partitions, own consumers, over-provisioned
  notif.p1  transactional (orders)    64 partitions, own consumers
  notif.p2  marketing, campaigns      64 partitions, paced; paused first when p0/p1 lag
  -> a 50M campaign in p2 never delays an OTP in p0 (a bulkhead)

Rebalance: a consumer joins, dies or exceeds max.poll.interval.ms (5 min default) ->
  its partitions move; uncommitted messages are processed again by the new owner.
Key metric: CONSUMER LAG = latest offset - committed offset, per partition and group.

Kafka versus the alternatives
  Kafka     replayable log, very high throughput, many groups, order per key; no
            per-message ack, delay or DLQ: we build retries and the DLQ from topics
  RabbitMQ  per-message acks, priority queues, dead-letter exchanges; gone once acked
  SQS       managed; visibility timeout; DLQ via maxReceiveCount; delays up to 15 min
  Redis     Pub/Sub drops messages nobody is listening for; Streams live in memory"""},
    {"id": "RETRY", "label": "Retries, backoff with jitter, DLQ, idempotency and dedup", "expected": "",
     "catches": "Phase 6, deep dive on duplicates and retries (around minutes 80-90): after Rahil has walked the "
                "crash points himself (caller retry, processor crash, worker crash after the provider accepted) "
                "and proposed retries. Use it for backoff with jitter, retry topics, the DLQ and dedup per hop.",
     "doc": """RETRIES, BACKOFF, DLQ, DEDUP

Classify every failure first
  retryable:      timeout, connection reset, 5xx, 429 (wait at least its Retry-After)
  not retryable:  400 bad payload, unknown template, invalid number, hard email bounce,
                  APNs 410 Unregistered / FCM UNREGISTERED -> deactivate that token

Exponential backoff with full jitter
  wait = random(0, min(cap, base x 2^attempt))         base 1 s, cap 10 min
  attempt 1: 0-2 s, attempt 2: 0-4 s, attempt 3: 0-8 s, ...
  Jitter spreads the retries, so a recovering provider is not hit by everyone in the
  same second (a retry storm). Budget by priority: OTP ~3 quick tries in 30 s, then the
  backup vendor, then stop (an OTP is useless after 5 min); orders up to ~1 h;
  marketing until expires_at.

Non-blocking retries (never sleep in the main consumer: it blocks the whole partition)
  push.p1 --fail--> push.retry.30s --fail--> push.retry.5m --fail--> push.retry.1h
          --fail--> push.dlq
  Each retry topic has ONE fixed delay, so its messages are already in due-time order:
  its consumer waits until the head message is due, then processes it.
  p0 lanes use short tiers (2 s, 5 s, 15 s) and then fail over; p2 can wait hours.

Dead-letter queue: a topic for messages that failed for good, or are poison
  headers: original topic / partition / offset, error, stack trace, attempts, first failure
  alert on its rate -> inspect -> fix the code or the data -> REDRIVE to the main topic

Dedup at every hop
  API        Idempotency-Key: SET NX idem:{team}:{key} = id, PENDING -> publish -> ACCEPTED;
             a repeat gets the first id (an old PENDING is republished with the same id);
             a unique key in the notification store is the durable backstop
  Processor  delivery id = notification_id + channel: a replay makes the SAME id
  Worker     claim before sending: -> SENDING only if still QUEUED or RETRY (a conditional
             update with a lease); anything else = already sent or taken -> skip
  Device     push collapse id / Android tag = notification_id: a repeat replaces, not stacks
  Content    same user + template + params within 10 min -> drop (SET NX, 10 min TTL)

The gap that remains: the provider sent it, then we crashed before saving SENT. On retry
nobody knows. Critical (OTP, payment): resend; a duplicate beats a miss. Marketing: skip;
a miss beats a duplicate. "Exactly-once" here really means at-least-once + idempotency."""},
    {"id": "PREF", "label": "Preferences, quiet hours, caps and cooldowns, templates, scheduling", "expected": "",
     "catches": "Phase 6, deep dive on preferences, quiet hours, cooldowns and templates (around minutes 88-95), "
                "or in phase 5 when the processor's checks come up: after Rahil has proposed the order of the "
                "checks and where caps and cooldowns live (the Salesforce and Zomato follow-ups).",
     "doc": """PREFERENCES, QUIET HOURS, CAPS, TEMPLATES (in the processor; cheapest check first)

For each notification and each candidate channel:
  1 expired? (expires_at passed: an old OTP, "rider is 2 min away") -> drop
  2 critical category (OTP, security, payment)? -> skip checks 3, 4 and 6: no opting out
  3 user opted out of this category or channel? -> suppress (reason: preference)
  4 inside quiet hours in the USER's time zone (22:00-08:00 Asia/Kolkata)? the category's
      dnd_policy: bypass (a live order) | defer to 08:00 via the scheduler (promos) | drop
  5 reachable on this channel? an active device token, a verified phone or email
  6 caps and cooldowns (Redis, as on Day 1):
      per user:           <= 3 promotional pushes a day; 2 h between promotions
      per team per user:  the growth team may message a user once a day
      per team overall:   a token bucket on messages/s, so a buggy job cannot flood users
  7 same content to this user in the last 10 min? -> drop
  -> render, emit one task per channel; store every suppression WITH its reason
  (6 and 7 write to Redis, so they run last, together in one script)

Race-free counters: a cooldown is SET cd:{u42}:promo NX EX 7200 (only the winner sends);
a daily cap is INCR + EXPIRE in one script (a crash between two calls leaves no TTL).

Preferences: SQL is the source of truth, cached in Redis and in-process (5-10 min TTL);
a "preferences changed" event drops cached copies at once. Store down? Critical still
goes (it ignores preferences); marketing waits (no proof of consent = no send): Day 1's
fail open versus fail closed, decided per category.

Templates: one per (template_id, channel, locale, version) with {{placeholders}}
  locale fallback hi-IN -> hi -> en; numbers, dates and money formatted per locale
  validate params at the API (400 early); escape values inside HTML email
  render from a cached copy; the log keeps template_id + version, not the text
  SMS: 160 GSM-7 characters (153 per part when split); one Hindi letter or emoji
  switches to UCS-2: 70 (67 per part) -> twice the parts, twice the cost
  India: SMS templates and sender IDs must be registered on the DLT platform or carriers
  block them; promotional SMS skip numbers on the national DND registry

Scheduling: send_at, or deferred by quiet hours -> a row in "scheduled" with
INDEX (status, send_at); scheduler workers claim due rows every second with
SELECT ... FOR UPDATE SKIP LOCKED and publish them. Campaigns at 19:00 local time = one
run per time zone. Cancel = mark the row CANCELLED before it is due. (Day 15: schedulers.)"""},
    {"id": "H2", "label": "Scaled design: priority lanes, channel workers, failover, campaigns, regions",
     "expected": "",
     "catches": "End of phase 6 (around minutes 95-100): after Rahil has tried to scale v1 himself: priority "
                "lanes, provider limits and failover, retries and the DLQ, campaigns, the scheduler, a second "
                "region.",
     "doc": """SCALED DESIGN (one region shown; a second region runs the same stack)

 Teams --> [API x N] --> dedup (Redis Cluster) --> Kafka (acks=all)
 Orders DB outbox --CDC--> Kafka      [Campaign service] segment -> chunks of 1,000 users,
                                       paced by a token bucket, one run per time zone
        +-------------------------+-----------------------------+
        v                         v                             v
 [notif.p0] OTP, security   [notif.p1] orders, payments   [notif.p2] marketing, campaigns
  12 partitions, own          64 partitions, own            64 partitions, paced, paused
  consumers, over-sized       consumers                     first under load (shedding)
        +-------------------------+-----------------------------+
                                  v
 [Processors] preferences, quiet hours, caps, dedup, templates  <-- [Scheduler] due and
              (Redis + in-memory caches over SQL)                   deferred sends
                                  |
        +----------------+--------+---------+-----------------+
        v                v                  v                 v
 [push.p0|p1|p2]   [sms.p0|p1]        [email.p1|p2]      [inapp]
 [Push workers]    [SMS workers]      [Email workers]    [Inbox writer]
  APNs + FCM        vendor A + B       SES + a backup     inbox store, unread counts,
                                                          WebSocket gateway
 Every worker pool: a token bucket per provider account (~20% kept for p0), a circuit
 breaker per provider, failover, retry topics 30 s / 5 min / 1 h -> a DLQ per channel
        |
 [Status updater] <-- webhooks (SMS DLRs, bounces, complaints) + app open events;
        |             moves a status only forward; delivery log in Cassandra (TTL 30 d)
        v
 [Analytics] Kafka -> stream jobs -> OLAP: sent / delivered / opened / clicked

Scale knobs: consumers autoscale on lag (up to the partition count); more Redis shards
for dedup and caps; more Cassandra nodes for the log; raise provider quotas before big
campaigns; a separate Kafka cluster for p0 if isolation must be total.
Regions: users homed to one region; Kafka RF 3 across zones; MirrorMaker 2 copies topics
to the other region for disaster recovery; a failover may resend a few messages."""},
    {"id": "FAIL", "label": "Failure modes, circuit breakers, poison messages, offline devices", "expected": "",
     "catches": "Phase 7 (around minutes 100-106): after Rahil has answered 'the SMS vendor is down', 'a poison "
                "message arrives' and 'the device is offline' himself. Also for the Salesforce follow-up 'where "
                "would you add a circuit breaker?'.",
     "doc": """FAILURE MODES

What fails                   What happens, what we do
---------------------------  ------------------------------------------------------------------
SMS vendor A down or slow    the breaker for vendor A opens (e.g. > 50% errors in the last 100
                             calls) -> fail over to vendor B; after 30 s HALF-OPEN lets a few
                             trial sends through; never hold workers on 10 s timeouts
APNs or FCM down (there is   breaker opens -> pause consuming that topic; Kafka keeps the
no backup for them)          backlog; p0 falls back to SMS; the inbox still gets it
Provider 429 (over quota)    our token bucket stays under the quota; honour Retry-After;
                             keep ~20% of the quota for p0
Poison message               the same offset fails forever; one partition's lag climbs while
                             the others are fine -> catch per message, non-retryable -> DLQ
                             at once, commit, move on; then fix and redrive; schema registry
Worker crashes mid-batch     offsets not committed -> the new owner reprocesses; the claim
                             and collapse ids stop duplicate sends
Consumer too slow (more      removed from the group; its partitions move while it is still
than 5 min between polls)    working (a zombie); its commit then fails; the claim protects;
                             fix: smaller batches, cooperative rebalancing
API dies after the DB        the dual write: row saved, event lost -> the outbox: row +
write, before publishing     event in one transaction; a relay or CDC publishes it
Kafka broker dies            RF 3, acks=all, min.insync.replicas=2 -> nothing acked is lost
Redis (dedup, caps) down     dedup falls back to the unique key in the store; caps:
                             transactional goes (fail open), marketing waits (fail closed)
Device offline for days      APNs keeps only the LAST notification per app; FCM keeps up to
                             100 per device (then drops them all); set TTLs; the inbox is
                             the truth and syncs when the app opens
Campaign floods the system   p2 is paced by a token bucket and paused first (load shedding)
Region down                  users fail over to the other region; topics mirrored with
                             MirrorMaker 2; expect a few resends

Circuit breaker: CLOSED (normal) -> too many failures -> OPEN (fail fast, ~30 s) ->
HALF-OPEN (a few trial calls) -> success: CLOSED; failure: OPEN again.
Where (Salesforce MTS): around each provider in the channel workers; around the preference
and template services (serve cached data); in the producers' client (fall back to an outbox)."""},
    {"id": "F", "label": "Real follow-ups with company and month", "expected": "",
     "catches": "Phase 7 (around minutes 106-110) for a rapid-fire drill: ask each question aloud and let him "
                "answer in one or two sentences. Paste it earlier if he asks what interviewers actually ask.",
     "doc": """REAL FOLLOW-UPS (LeetCode interview reports, posts of Jul-Aug 2026)

Salesforce Senior SWE, onsite R2, 1.5 hours (Aug 2026):
  - NotificationPriority high / low, templates, user preferences, user DND.
  - Scalability, resilience, availability; Kafka in depth.
Salesforce MTS, senior manager round (Jul 2026), about his own Kafka notification system:
  - Why asynchronous and event-driven instead of synchronous calls?
  - Why Kafka and not RabbitMQ or Redis?
  - A poison message enters the stream: what happens, and how do you debug and fix it?
  - How do other teams benefit? Where would you add a circuit breaker?
  - How can your consumers race, and how do you prevent it?
  - The DLQ pattern for Kafka, at a high level. Also: outbox, sidecar, on-call.
Zomato SDE-1, round 3 (Jul 2026): no duplicates, crash resilience, retry guarantees, fault
  tolerance; "Why MySQL vs PostgreSQL?" (a shaky answer here cost the offer).
Zomato SDE-1, round 1 (Jul 2026): how other teams integrate; no duplicates; cooldowns per
  user and per team; API design; scalability. New constraints kept coming.
Amazon SDE II, hiring manager round (Aug 2026): Spotify announces a feature to Alexa users.
  - Happy path first. Then: the device is offline? Fallbacks? Product decisions.
Oracle Health IC4 (Jul 2026): no follow-ups at all; he raised a queue for critical messages.
Salesforce SMTS (Jul 2026): Klaviyo-like: ingest client businesses' events, filter them,
  trigger notifications; scalability and extensibility; ambiguous on purpose.
Microsoft Azure Senior SWE (Aug 2026): a multi-tenant OTP service plus this service.
Razorpay (Aug 2026): design a piece of a notification delivery service.

Answer each in one or two sentences:
   1. Why a queue at all?                    2. Why Kafka; when RabbitMQ or SQS instead?
   3. How does an OTP skip a 50M campaign?   4. The caller retries after a timeout: twice?
   5. The worker crashed after sending       6. Poison message: symptoms, fix, prevention
   7. A DLQ for Kafka                        8. Where do circuit breakers go?
   9. How do consumers race? The fix?       10. The device is offline for two days
  11. A promo and an OTP at 23:00, inside the user's quiet hours
  12. MySQL or PostgreSQL, in 20 seconds"""},
    {"id": "X", "label": "3-minute recap and the 45-minute interview script", "expected": "",
     "catches": "Phase 8 (around minutes 112-117): after Rahil has presented his own three-minute recap. "
                "Compare with his version, then go through the 45-minute script.",
     "doc": """3-MINUTE RECAP (say it in this order)

1. Scope: one platform for every team; push, SMS, email, in-app; three priorities;
   templates; preferences + quiet hours; no duplicates, no losses; 1B/day, ~60k/s peak.
2. API: POST /notifications with an Idempotency-Key -> 202 + id; campaigns by segment;
   preferences; devices; templates; status.
3. Flow: API (validate, team quota, dedup) -> Kafka topic per priority -> processor
   (preferences, quiet hours, caps, templates) -> channel topics -> workers -> APNs /
   FCM / SMS / email / inbox -> status + analytics.
4. Kafka: key = user_id (order per user); partitions = parallelism; consumer groups;
   commit after processing (at-least-once); RF 3, acks=all, min.insync.replicas=2.
5. No duplicates: idempotency keys, deterministic delivery ids, a claim before sending,
   collapse ids; exactly-once is impossible with providers; effectively once is achievable.
6. Failures: retry topics with backoff + jitter, DLQ + redrive, a circuit breaker per
   provider with failover, pause and keep the backlog in Kafka, the outbox.
7. Data: SQL for templates, preferences, devices; wide-column for the log and inbox
   (TTL 30 days); Redis for dedup, caps, cooldowns.
8. Operations: lag per priority, provider errors, DLQ rate, suppressions by reason, cost.

45-MINUTE INTERVIEW SCRIPT
  00-05  Clarify: channels, priorities, who calls, preferences / quiet hours, scale,
         duplicate versus miss. Write the requirements.
  05-09  Estimates: per day, peak per channel, campaign rate, storage. Keep it short.
  09-15  APIs (send, campaign, preferences, devices, templates) and the data model.
  15-25  Draw the flow: why async; priority topics; processor; channel workers;
         providers; inbox; status.
  25-38  Deep dives (offer them, let the interviewer pick): duplicates and crash safety;
         Kafka partitions, groups and races; retries, DLQ, poison messages, circuit
         breakers; preferences, quiet hours, caps, templates, campaigns.
  38-43  Failures, monitoring, trade-offs, extensions (a new channel, a second region).
  43-45  Summarise in 30 seconds; ask your questions."""},
]

"""Design an LRU/LFU cache (low-level design). Learning session, Day 2 of the 30-day design track.

Built from the LLD reports for this topic in sysdesign/data (topics.json, questions.json and the post texts in
design_posts.json), Jul-Nov 2026: Amazon (SDE 1, SDE II twice, SDE 3, SDE 2 Android), Microsoft SDE-2, Salesforce
AMTS, LinkedIn IC2, LotusFlare and Adobe CS1. Posts 8426715 and 8477383 are the same Microsoft report posted twice,
so SOURCES has one entry for that round. Post 8612509 is tagged Amazon, Salesforce and Adobe, but its LRU round is
the LotusFlare onsite (questions.json); its Amazon "LRU + LFU Cache" DSA round is listed with the related signals.
The C++ on boards K1, K2, K3, P (the factory) and CON compiles as one C++17 file in that order, and the TTL board's
fragments compile inside a TTL-aware cache class (checked with clang++ -std=c++17 -Wall -Wextra and sanitizers).
"""

ID = "sd_lrucache"
TITLE = "Design an LRU/LFU cache (LLD)"
LEVELS = ["L4", "L5"]
TOPIC = "Low-level design"
KIND = "learn"
TRACK = "LLD"
DURATION_MIN = 120

SOURCES = [
    {"company": "Amazon", "level": "SDE 1 (AWS Dublin)",
     "round": "technical screen: 30 min of LPs, then LRU Cache as an OO design with LRU and LFU evictors",
     "date": "2026-11-24", "post": 8623926},
    {"company": "Amazon", "level": "SDE II (AWS)", "round": "LLD round: LRU, dry run, TTL follow-up",
     "date": "2026-11-19", "post": 8618120},
    {"company": "LotusFlare", "level": "level not stated (3.4 YOE)",
     "round": "onsite round 2: LRU with test cases, Java questions, system design", "date": "2026-11-14",
     "post": 8612509},
    {"company": "Salesforce", "level": "AMTS", "round": "technical round 2 (OOP / LLD): production-ready LRU, then LFU",
     "date": "2026-09-10", "post": 8514030},
    {"company": "LinkedIn", "level": "IC2", "round": "AI + coding round: LRU with counters, hit ratio per workload",
     "date": "2026-09-10", "post": 8513597},
    {"company": "Adobe", "level": "CS1", "round": "round 1: resume deep dive + design a cache", "date": "2026-08-19",
     "post": 8470010},
    {"company": "Amazon", "level": "SDE II", "round": "DSA + LP round: file-system storage cache (LRU)",
     "date": "2026-08-12", "post": 8457154},
    {"company": "Amazon", "level": "SDE 3", "round": "LLD round: LFU cache with TTL", "date": "2026-07-29",
     "post": 8428653},
    {"company": "Microsoft", "level": "SDE-2 (L61/L62)", "round": "LLD round: LRU cache with dependencies",
     "date": "2026-07-28", "post": 8426715},
    {"company": "Amazon", "level": "SDE 2 (Android)", "round": "hiring manager round: LPs + LRU cache (LLD)",
     "date": "2026-07-04", "post": 8376181},
]

STATEMENT = """Question: Design an LRU/LFU cache (low-level design, machine coding, C++)

A service keeps hot data in memory to avoid slow database and disk reads. Design and code a
generic in-memory key-value cache: get(key) returns the value or a miss, put(key, value)
inserts or updates, and the cache never holds more than N entries (N = its capacity). When
it is full, an eviction policy picks the entry to remove: LRU (least recently used) first,
then LFU (least frequently used), and adding a policy later must be easy. get and put should
run in O(1). Many request threads will share one cache. Write clean, working C++ with
classes and interfaces, test and dry-run it, then handle the twists below.

Variants asked recently:
- Amazon SDE 1 (Nov 2026, 30 minutes): LRU Cache as an OO design: several classes and
  interfaces, an Evictor with LRU and LFU implementations; explain the pattern you used.
- Amazon SDE II (Nov 2026): dry-run your LRU, then support a TTL on entries.
- Amazon SDE 3 (Jul 2026): an LFU cache with TTL, several eviction policies applied together.
- Amazon SDE II (Aug 2026): a file-system storage cache: cache file paths or file contents?
- Salesforce AMTS (Sep 2026): production-ready OOP LRU, then extend it to LFU.
- LinkedIn IC2 (Sep 2026): LRU with hit and miss counters; predict the hit ratio per workload.
- Microsoft SDE-2 (Jul 2026): an LRU cache that also maintains dependencies between entries."""

SPEC = """MENTOR NOTES: DESIGN AN LRU/LFU CACHE (LLD, machine coding). Day 2 of Rahil's 30-day design track.
He is new to low-level design and codes in C++. Teach the vocabulary as it appears, let him try each step
before you paste a board, and get a WORKING LRU before anything fancy: in these rounds running code beats a
beautiful diagram. Day 1 was the rate limiter (high-level design); the rate limiter LLD later in the track
reuses today's tools (strategy pattern, one lock around check-then-act, tests with a fake clock).

==========================================================================================================
1. WHAT REAL INTERVIEWERS ASKED AND PROBED (LeetCode Discuss reports, Jul-Nov 2026: 10 rounds in 11 posts)
==========================================================================================================
- Amazon SDE 1, AWS Dublin, technical screen (Nov 2026, post 8623926): 30 minutes of Leadership Principles,
  then 30 minutes on LeetCode 146 (LRU Cache), "but it was not direct LRU Cache": explain the strategy
  pattern, create multiple classes and an interface, and an Evictor class with LRU and LFU implementations.
  "All this in 30 minutes was very tough." He passed (the interviewer was a Principal SDE); the loop was
  later rejected on HLD. Lesson: speed (interfaces 5 minutes, LRU 10, LFU 10, talking while typing).
- Amazon SDE II, AWS Seattle, LLD round (Nov 2026, post 8618120): two LPs, then "similar to the LRU Cache":
  a hash map and a doubly linked list, a dry run, follow-ups on supporting a TTL ("answered it right"), then
  time and space complexity. He rated the round a strong hire (the loop was rejected; he blamed HLD).
- Amazon SDE II, DSA + LP round (held 29 Jul, post 8457154 of Aug 2026): "design a file-system storage
  cache". He saw that the eviction policy, not the storage, was the core, and chose LRU with a doubly linked
  list + unordered_map. While he coded: "when moving a node, do we delete the existing node and create a new
  one at the head, or simply reposition it?" He first said delete and recreate (fearing dangling pointers)
  and lost minutes. Then: store only the file path and name (content read from disk when needed) or the
  content? He said one huge file would eat the capacity and it depends on the requirements (accepted), then
  had to change the code to store the content. He ran out of time. Feedback: "concerns around my design
  depth".
- Amazon SDE 3, LLD round (Jul 2026, post 8428653; the same post as Day 1's SDE 3 rate limiter): "design LFU
  cache with TTL". His view: "the trick here is to use composition instead of inheritance": a CachingContext
  holding every applicable eviction strategy (LFU and TTL), with eviction candidates decided by applying the
  policies in priority order. He implemented only part of the code "given the complexity".
- Salesforce AMTS, technical round 2, OOP / LLD (Sep 2026, post 8514030): LRU "from scratch" as production-
  ready OOP code (class design, separation of responsibilities, data structures, time complexity,
  maintainable code), then extend it to LFU, design plus code. Working code by the end: Strong Hire.
- LinkedIn IC2, round 2 "AI + coding" (Sep 2026, post 8513597): "LRU Cache with counters", then "given
  different workloads, predict/calculate the cache hit/miss ratio". A LinkedIn applications-team round (Oct
  2026, post 8585409) gave LRU boilerplate with four sequential tasks, all changes made through an AI tool.
- Microsoft SDE-2 (L61/L62), LLD round, second of nine (Jul 2026, post 8426715; re-posted unchanged as
  8477383 in Aug 2026): "designed and implemented an LRU cache along with maintaining dependencies using
  topological sort". Selected. No more detail, so practise clarifying it (Phase 6, E6).
- LotusFlare onsite, round 2 (Nov 2026, post 8612509): LRU implementation with test cases, then detailed
  Java questions and system design; selected. (The same post lists an Amazon "DSA: LRU + LFU Cache" round.)
- Amazon SDE 2 (Android), hiring manager round (Jul 2026, post 8376181): 2-3 LPs, then "LLD question: LRU
  cache implementation".
- Adobe CS1, Bangalore hiring drive, round 1 (Aug 2026, post 8470010): mostly the resume, plus "design a
  cache"; the first three rounds got positive feedback (then a hiring freeze).
Related signals: Amazon SDE2 loops asked LFU Cache (Sep 2026, post 8575075: "not able to achieve the optimal
O(1) time complexity for all operations", rejected), a variation of LFU (Sep 2026, post 8524405) and LRU in
O(1) (Oct 2026, post 8567817; Sep 2026, post 8536211); Salesforce MTS asked LRU in O(1) (Sep 2026); Adobe
MTS-2 asked LFU Cache with running code on their 6-8 test cases (Aug 2026, post 8483965); a Google L3/L4
hard-question list includes LFU Cache, LeetCode 460 (Jul 2026, post 8412485); Apple asked to make a
time-based key-value store thread-safe (Sep 2026); a PhonePe machine-coding write-up (Sep 2026, post
8521767): "LC 146 ... get is a mutation. It is not a reader ... a ReadWriteLock on an LRU cache is
straightforwardly broken ... LFU (460) is the same story, the frequency bump is a write."
Pattern: levels SDE 1 / AMTS / CS1 / IC2 up to SDE II and SDE 3 (L3-L5). Every round wanted working code and
complexity; the OO rounds (Amazon SDE 1, Salesforce, Amazon SDE 3) wanted interfaces and the strategy
pattern; follow-ups: LFU, TTL, node repositioning, file content versus path, counters and hit ratios,
dependencies; thread safety in related rounds. The misses: time (Amazon SDE II) and O(1) LFU (Amazon).

==========================================================================================================
2. CONCEPTS TO TEACH (prerequisites first; each: what it is / everyday analogy / why it matters here)
==========================================================================================================
Prerequisites (check each with one question; teach only what he is unsure of)
- Cache vocabulary: a small fast store in front of a big slow one. Hit = found, miss = not found, hit ratio
  = hits / (hits + misses), eviction = removing an entry to make room. Analogy: the drawer of your desk
  versus the filing cabinet down the hall. Here: every choice is about which entries deserve the drawer.
- Hash map (std::unordered_map): finds a key in O(1) on average (the hash picks a bucket); worst case O(n)
  when keys collide; the key type needs std::hash<K> and ==. Analogy: a coat check: the ticket number takes
  you straight to the coat. Here: find a key's value or list node without scanning.
- Doubly linked list (std::list): nodes linked both ways; given a node you can unlink or move it in O(1),
  but finding a node needs a scan. Analogy: a train: uncouple one carriage and couple it at the front
  without touching the others. Here: it remembers the order (recency) that a hash map cannot.
- Interfaces in C++: only pure virtual functions (= 0) plus a virtual destructor; implementations inherit
  and mark their functions override. Analogy: a wall socket: any plug of the right shape works. Here: the
  cache talks to an EvictionPolicy, callers to a Cache. Without the virtual destructor, deleting through a
  base pointer (our unique_ptr<EvictionPolicy<K>>) is undefined behaviour.
- RAII and smart pointers: a destructor releases what the object owns; std::unique_ptr = one owner,
  std::shared_ptr = shared, counted ownership; raw pointers and references only borrow. Analogy: a hotel key
  card that stops working at checkout. Here: the cache owns its policy (unique_ptr); no node ever leaks.
Core concepts
- LRU (least recently used): evict the entry untouched for the longest time; it bets on temporal locality
  (used recently = used again soon). Analogy: the pile of clothes on a chair: the shirt at the bottom has
  waited longest, so it goes back first. Here: the default policy; get AND put both count as a use.
- O(1) LRU = hash map + doubly linked list: the list orders keys from most recent (front) to least recent
  (back); the map points from each key to its node. get: look up, move the node to the front. put of a new
  key: if full, drop the back node and its map entry, then insert at the front. Doubly linked because
  unlinking needs the previous node; each node stores its key so eviction can erase it from the map.
  Analogy: a librarian's desk pile (order) plus a card index (lookup). Scanning for the oldest is O(n).
- Repositioning, not recreating (the Amazon SDE II follow-up): moving a node to the front only relinks
  pointers: std::list::splice, O(1), no allocation, and the map's iterator stays valid. Deleting and
  re-creating costs an allocation and leaves the map pointing at freed memory. Analogy: move the carriage.
- Iterators and invalidation: an iterator is a handle to an element in a container. std::list iterators
  survive insertions, splice and the erasure of OTHER elements. std::unordered_map: an insert may rehash
  and invalidate all iterators (references and pointers stay valid); erase kills only the erased element.
  std::vector: growth or a front insert moves elements, so stored indices go stale. Analogy: a tracking tag
  on a parcel follows it anywhere; "the fifth parcel on the shelf" changes when one is added in front.
- std::list + unordered_map of iterators versus a hand-written list: the idiomatic C++ LRU is std::list<K>
  (or list<pair<K, V>>) + unordered_map<K, list<...>::iterator>: the list owns its nodes, splice relinks in
  O(1), nothing to free by hand. A hand-written Node {key, value, prev, next} with dummy head and tail
  sentinels is fine, but then he owns the memory: delete on erase and in the destructor, and delete or
  deep-copy the copy operations (rule of five), or a copied cache frees nodes twice. unique_ptr next + raw
  prev works (a very long chain is destroyed recursively and can overflow the stack); shared_ptr both ways
  leaks through the cycle. Interviewers accept either; they want to hear who owns the nodes.
- LFU (least frequently used): evict the entry used the fewest times; among equal counts, the least
  recently used. Analogy: a library removes the books borrowed least often; between two equally unpopular
  books, the one untouched longest goes. Better than LRU when popularity is stable; worse when it shifts
  (old counts linger) and for brand-new entries.
- O(1) LFU = frequency buckets + minFreq (Shah, Mitra and Matani, 2010; LeetCode 460): key -> (count,
  position); count -> list of keys, most recent at the front; minFreq = the smallest count that has keys.
  Access: move the key to the front of bucket count + 1; if the old bucket is now empty and was minFreq,
  minFreq += 1. Insert: bucket 1, minFreq = 1. Evict: the back of bucket minFreq. No search is needed on
  these paths: an insert sets minFreq to 1 and an access raises it by exactly one. Analogy: floors of a
  building: everyone starts on floor 1 and climbs one floor per use; the victim has waited longest on the
  lowest occupied floor. Here: the part candidates fail ("not able to achieve O(1)").
- Tie-breaking within a frequency by recency: each bucket is an LRU list, so among equal counts the least
  recently used key leaves (LeetCode 460 requires it). An unordered_set per bucket makes the victim
  arbitrary; a heap or std::set of (count, last-used time) works but costs O(log n).
- Strategy pattern: interchangeable algorithms behind one interface; the context (the cache) never knows
  which one runs. Analogy: a maps app's route option (fastest, shortest, no tolls). Here: EvictionPolicy
  with LRUPolicy and LFUPolicy is the Amazon SDE 1 "Evictor"; adding FIFO touches no cache code (open /
  closed principle).
- Composition over inheritance: build behaviour by holding objects instead of subclassing. Analogy: a phone
  with apps, not a new phone model per combination of apps. Here: LRUCache / LFUCache / LFUWithTTLCache
  subclasses multiply; a cache that HAS a policy (and decorators that HAVE a cache) combine freely.
- Factory: one place that creates the right object from a config value. Analogy: the latte button on a
  coffee machine. Here: makePolicy(PolicyType::LFU) is the only code naming concrete policies.
- Decorator: a wrapper with the same interface that adds behaviour around the call it forwards. Analogy: a
  phone case. Here: SynchronizedCache (a mutex), StatsCache (hit / miss counters, the LinkedIn ask).
- Templates (generics) in C++: template <typename K, typename V> writes the cache once for every type; K
  needs std::hash<K> and == (custom keys need a hash functor); V must be copyable or movable; template code
  lives in headers; dependent types need typename. Analogy: a cookie cutter. Runtime strategy (virtual,
  chosen from config) versus compile-time strategy (template <class Policy>: inlined, fixed per type).
- TTL (time to live): an entry is invalid from expiresAt = put time + ttl. Lazy expiry: check on read
  (expired = miss, remove it). Active expiry: remove expired entries before evicting or in the background
  (an index by expiry time, a cleaner thread, Redis-style sampling, a timing wheel). Use steady_clock
  (monotonic), not system_clock (it jumps when someone sets the clock). Analogy: checking the milk's date
  when you pick it up (lazy) versus a weekly fridge clean-out (active). Here: Amazon SDE II and SDE 3.
- Thread safety: a data race (two threads touch the same memory, one writes, no synchronisation) is
  undefined behaviour in C++. std::mutex + std::scoped_lock makes a block exclusive; std::shared_mutex
  (C++17) allows many readers OR one writer. Why reads in LRU are writes: get moves the node (LFU: bumps
  the count), so get needs the exclusive lock; two "readers" splicing one list corrupt it (ThreadSanitizer
  reports the race inside std::list::splice). Sharding (lock striping): N caches, shard = hash(key) % N, one
  lock each: less waiting, but order and capacity become per shard and a hot key still hits one shard.
  Atomics suit independent counters, not multi-step updates. Deadlock: threads wait for each other forever
  (one lock order; no loader, listener or I/O under the lock; std::mutex is not recursive). Production
  caches cut lock traffic: memcached bumps an item at most once a minute; Java's Caffeine buffers reads and
  replays them in batches. Analogy: one bathroom key; a museum where every visitor rearranges the exhibits.
- Write policies (stretch, not asked here): cache-aside (the caller loads on a miss and puts), read-through
  (the cache calls a loader), write-through (cache and store together), write-back (flush dirty entries
  later or on eviction: fast, but a crash loses data). Analogy: copying each receipt into the ledger at once
  (write-through) or at the end of the day (write-back). Only if asked how the cache stays in sync.
- Distributed cache (stretch, L5, one minute at the end): consistent hashing over cache nodes, each running
  this LRU, plus replicas (Redis, Memcached). Analogy: branch libraries with a rule for which branch keeps
  which book. Redis evicts approximately: it samples a few keys (maxmemory-samples, default 5); its LFU
  keeps an 8-bit logarithmic counter that decays.
- Hit ratio and workloads (LinkedIn): it depends on the workload, the capacity and the policy. Analogy: how
  often what you need is already in the drawer depends on your habits more than on the drawer. Belady's
  optimal policy (evict the key used furthest in the future) is the upper bound; LRU fails on loops a bit
  larger than the cache and on one-time scans; LFU fails when popularity shifts; ARC, 2Q, LRU-K and
  W-TinyLFU (Caffeine) mix both ideas.

==========================================================================================================
3. REFERENCE WALKTHROUGH, PHASE BY PHASE (what a strong candidate says and decides, and why)
==========================================================================================================
Phase 1 (0-5) Welcome, show_problem, context: asked in the last five months at Amazon (five rounds, SDE 1
  to SDE 3), Microsoft, Salesforce, LinkedIn, LotusFlare and Adobe. These rounds judge working code at the
  end, clean classes with one job each, O(1) data structures, extension without rewrites (LFU, TTL), edge
  cases, tests, and talking while coding. Amazon SDE 1 gave 30 minutes for interfaces + LRU + LFU.
Phase 2 (5-15) Requirements and use cases. If he asks, answer as the interviewer: in memory, one process;
  generic keys and values; capacity in entries (file variant: bytes); get returns the value or a miss; put
  inserts or overwrites, and an overwrite counts as a use; evict only when inserting a NEW key into a full
  cache; LRU first, LFU next, the policy chosen when the cache is built; O(1) average; many threads; TTL
  and statistics later. Nouns -> entities (Cache, CacheEntry, EvictionPolicy, stats); verbs -> behaviours
  (get, put, erase, evict, expire, count a hit). He writes: "Generic in-memory cache; get / put / erase O(1)
  average; capacity N entries; pluggable eviction (LRU, LFU); thread-safe next; TTL and hit/miss stats as
  extensions; out of scope: persistence, distribution, loading on a miss."
Phase 3 (15-35) Classes, attributes, relationships, interfaces. Reference (board C):
  Cache<K, V> interface: get, put, erase. Callers and decorators depend on it.
  InMemoryCache<K, V> implements Cache: capacity_, store_ (unordered_map<K, V>; K -> CacheEntry later),
    policy_ (unique_ptr<EvictionPolicy<K>>). It owns the data, decides WHEN to evict (full + a new key)
    and asks the policy WHO.
  EvictionPolicy<K> interface: onInsert, onAccess, onErase, evict. Policies see keys only: reusable for any
    V and testable alone. LRUPolicy<K>: list<K> + unordered_map<K, list iterator>. LFUPolicy<K>: key ->
    (count, iterator), count -> list<K>, minFreq.
  CacheEntry<V>: value + per-entry metadata (expiresAt for TTL, size in bytes for the file variant).
  makePolicy(PolicyType) factory; decorators SynchronizedCache and StatsCache; an optional Storage<K, V>
  interface only if the interviewer says storage may change (memory today, disk later).
  If he proposes an abstract cache with LRUCache and LFUCache subclasses, agree it works for two, then ask
  what LFU + TTL + thread-safe + stats becomes (a class per combination). Use an interface when there are
  (or will be) several implementations, or to test with a fake. Cost of the clean split: two hash lookups
  per operation (store + policy), still O(1); merging them (the store's entry keeps the policy's list
  iterator) is faster but couples the two: say it, don't build it. Paste C after his own boxes.
Phase 4 (35-50) Patterns, each through the need it solves: strategy (swap LRU / LFU / add FIFO without
  editing the cache: the Amazon SDE 1 Evictor); factory (the policy from config, in one place); decorator
  (thread safety and counters without touching the core); composition, as a composite or chain of policies
  (LFU + TTL by priority: Amazon SDE 3); observer (an eviction listener: write back a dirty entry, close a
  file, emit a metric). Not a fit: singleton (hides a dependency, tests share state). C++ note: virtual
  strategy = chosen at runtime; template strategy = zero overhead, fixed at compile time. SOLID on board P.
  Paste P after he has named at least strategy and decorator himself.
Phase 5 (50-95) Code in C++ together; he types, you review. Order and minutes:
  (a) 50-57 the two interfaces (K1's first half): virtual destructor, = 0, std::optional<V> for a miss,
      const K& parameters, V by value in put (the caller can move into it).
  (b) 57-65 InMemoryCache get / put / erase: watch "update an existing key" (overwrite + onAccess, no
      eviction), capacity 0, eviction BEFORE the insert, onAccess inside get. Paste K1 when he is done.
  (c) 65-75 LRUPolicy: std::list<K> + unordered_map<K, list<K>::iterator>; onAccess = splice to the front;
      evict = copy back(), pop_back, erase from the map. Ask "reposition or recreate?" here (Amazon). A
      hand-written list is fine: dummy head and tail; ask who frees the nodes. DS if stuck, K2 after.
  (d) 75-80 a main() with asserts for T1-T4 (board T) and a dry run aloud of T1.
  (e) 80-95 LFUPolicy: buckets + minFreq; dry-run T5-T8. If minFreq stalls him for 5 minutes, paste DS
      (its LFU half), then K3 after his attempt.
  The code he should end up with = K1 + K2 + K3 + the factory on P: one C++17 file in that order (CON and
  TTL extend it); all of it compiles cleanly and passed tests, sanitizers and a randomized comparison.
  Complexity: get, put, erase O(1) average (hash lookups + O(1) relinks); evict O(1) (LRU: the back; LFU:
  the back of bucket minFreq); O(n) worst case only through hash collisions; space O(capacity), each key
  stored three times (store, policy list, policy map). LFU's while-loop in evict runs only after an erase
  or back-to-back evictions (the byte-capacity variant), costing O(gap between counts) then; an ordered
  std::map of buckets, or the 2010 paper's list of frequency nodes, avoids it. A TTL index makes put
  O(log n).
  C++ checks while he types: typename before dependent types; pos_.at(key) or find(), never pos_[key] for a
  lookup (it inserts on a miss); copy the key before pop_back (a reference to back() dangles); splice
  arguments (destination position, source list, iterator); references from buckets_[f] survive a rehash
  but not erasing that bucket; return std::optional<V> by value, never V& or a pointer into the cache;
  std::move the value into the map; capacity_ as std::size_t; override on every method; includes <list>,
  <memory>, <optional>, <unordered_map>, <utility> (plus <mutex> and <vector> for CON).
Phase 6 (95-110) Extensions from the real follow-ups; pick two or three by his pace.
  E1 TTL [Amazon SDE II Nov, Amazon SDE 3]: clarify per-entry or global, fixed or sliding; CacheEntry gets
    expiresAt; get checks it lazily (expired = miss, remove); an expiry index (multimap<time_point, K>, its
    iterator kept in the entry for O(1) removal) lets put purge expired entries before evicting a live
    one; a cleaner thread only if memory must be freed on time (same lock, clean stop); steady_clock; an
    injectable clock for tests; one global TTL = insertion order = a FIFO list, O(1). Paste TTL after.
  E2 LFU + TTL together [Amazon SDE 3]: expired entries leave first, then the LFU victim. Compose: policies
    in priority order [TTL, LFU] (or a CompositePolicy asking each in turn); every policy hears every
    onInsert / onAccess / onErase; TTLPolicy.evict() returns an expired key or nothing. Raise the interface
    question: how does the TTL policy learn expiresAt? (entry metadata in onInsert, or the cache owns the
    expiry index). Not an LFUWithTTLCache subclass.
  E3 Thread safety [PhonePe write-up; Apple]: SynchronizedCache first (one mutex, board CON); why not
    shared_mutex; sharding when one lock is the bottleneck; atomic counters; no I/O or callbacks under the
    lock; return copies. Stampede: two threads miss the same key and both load it from the database: a
    getOrLoad with one in-flight load per key (single flight), or accept it. Paste CON after his answer.
  E4 File-system cache [Amazon SDE II Aug]: key = path, value = content; capacity in BYTES: evict in a loop
    until the file fits (back-to-back evictions: LFU's while-loop matters); a file bigger than the whole
    cache is not cached; store std::shared_ptr<const std::string> so readers keep the bytes alive after an
    eviction and get copies a pointer; keep path + metadata only for huge, rarely re-read files; invalidate
    on change (modification time and size, or a file watcher) or it serves stale content.
  E5 Counters and hit ratio [LinkedIn IC2]: hits, misses, evictions; a StatsCache decorator or members;
    std::atomic<std::uint64_t>, relaxed increments, when shared. Paste T; let him predict W1-W5 first.
    Answers (checked by simulation):
      W1 loop 1 2 3 4, capacity 3: LRU 0%, LFU 0% (each key leaves just before it returns; LFU acts like
         LRU when all counts stay 1); Belady's optimal about 67%; MRU or random beat LRU here.
      W2 uniform over 1,000 keys, capacity 100: about 10% for any policy (capacity / keys).
      W3 80/20, 200 hot keys, capacity 200: LRU about 58% (cold requests push hot keys out), LFU about 76%.
      W4 hot set + one scan of 10,000 keys: LRU loses every hot key (scan pollution); LFU keeps all 50.
      W5 popularity shift: LRU recovers within about one cache-size of requests; LFU stays near 1% because
         the old counts never fall: age them (halve all counts now and then, as TinyLFU does) or put a
         small LRU window in front (W-TinyLFU, Caffeine).
  E6 Dependencies [Microsoft SDE-2]: clarify the rule. (a) Cascade: if B depends on A, removing A removes B
    and its dependents: DFS / BFS over unordered_map<K, unordered_set<K>> dependents, O(affected). (b)
    Protect: A stays while a cached entry depends on it, so the victim is the least recently used entry
    with no cached dependents: with edges from a dependent to what it depends on, the zero in-degree nodes
    of Kahn's topological sort; keep them in their own LRU list. Reject a dependency that closes a cycle
    (entries on a cycle could never leave). Topological order = a safe eviction order (dependents first).
  E7 Testing (LotusFlare and Adobe ran the code on test cases): asserts per behaviour (board T); policies
    tested alone; a fake clock for TTL; invariants (size <= capacity, policy keys == store keys); a
    randomized comparison with a slow reference; TSan and ASan. Paste T after his own test list.
  E8 (stretch, L5) Many machines: consistent hashing over cache nodes, each running this LRU; replicas; a
    small in-process cache in front of Redis for the hottest keys.
Phase 7 (110-120) Recap: he explains the design in two minutes, then paste X. Three tips: (1) settle the
  capacity unit, update semantics and the LFU tie rule before coding; (2) say "hash map plus doubly linked
  list, everything O(1)", then type interfaces, core, tests in that order; (3) when it works, dry-run two
  tests aloud and mention thread safety and TTL unprompted. To review: LeetCode 146 and 460 (from memory,
  twice), 2622 (Cache With Time Limit), 981 (Time Based Key-Value Store); cppreference on list::splice and
  iterator invalidation; refactoring.guru on strategy, decorator, factory method; the Redis "Key eviction"
  docs; Caffeine's W-TinyLFU notes. Next: Day 3 is a GenAI design (an AI agent with tools).

==========================================================================================================
4. SOCRATIC QUESTION BANK (Q = ask him; A = the answer you expect; H = the hint if he is stuck)
==========================================================================================================
Phase 1
  Q: Where have you seen a cache that forgets things when full? A: browser cache, CPU caches, Redis with
     maxmemory, a "recent files" list. H: your phone's list of recently used apps.
  Q: What does a machine-coding round judge? A: working code, clean classes, extensibility, edge cases,
     tests, explaining while coding. H: what will the interviewer try to run at minute 45?
Phase 2
  Q: Which operations? A: get, put, erase (size optional). H: what does a service do with it per request,
     and when the data changes?
  Q: What does get return on a miss? A: an empty std::optional<V>, not -1 or nullptr. H: what if -1 is a
     real value?
  Q: put on an existing key? A: overwrite, count it as a use, never evict for it. H: the cache is full and
     you put an existing key: must anyone leave?
  Q: Capacity in what unit? A: entries by default; bytes when values differ a lot (files). H: one cached
     file is 2 GB, the rest are 1 KB.
  Q: Capacity 0? Capacity 1? A: 0 stores nothing and must not crash; 1 evicts the previous key on every new
     put. H: what does list.back() do on an empty list?
  Q: Which nouns and verbs do you hear? A: cache, entry, key, value, capacity, policy, stats; get, put,
     erase, evict, expire. H: underline them in the question.
  Q: Out of scope? A: persistence, other machines, loading on a miss. H: who fetches the data on a miss?
Phase 3
  Q: What changes between LRU and LFU, and what stays? A: only who is evicted and the bookkeeping per use.
     H: to add FIFO tomorrow, which lines would you touch?
  Q: Subclasses LRUCache and LFUCache, or a cache that has a policy? A: a policy: policies swap and combine
     without new classes. H: count the subclasses for {LRU, LFU} x {TTL or not} x {locked or not}.
  Q: Why does the policy see keys but not values? A: one job each; any V; testable alone. H: does LRU need
     the value to decide?
  Q: Which events must the policy hear? A: insert, access (get hit or overwrite), erase, "evict now".
     H: which events change the order?
  Q: Who owns the policy, with which pointer? A: the cache, std::unique_ptr. H: does anything need the
     policy after the cache is gone?
  Q: Where does an expiry time belong? A: in the entry (CacheEntry.expiresAt), plus an index by time.
     H: a property of the key, of the policy, or of the stored entry?
Phase 4
  Q: The cache hands "who leaves" to a swappable object: which pattern? A: strategy. H: a maps app's route
     options.
  Q: Pick the policy from a config string? A: a factory. H: in how many places may "new LFUPolicy" appear?
  Q: Add locking or counters without editing InMemoryCache? A: a decorator. H: a phone case.
  Q: LFU and TTL together? A: composition: policies by priority (expired first, then LFU), not a subclass.
     H: next month they also want a size limit.
  Q: A singleton cache? A: no: hidden global state, tests share it; pass it in. H: two tests, two
     capacities?
  Q: Virtual policy or template parameter? A: virtual if chosen at runtime from config; a template if fixed
     and every nanosecond counts. H: does the policy ever change while the program runs?
Phase 5
  Q: Which structures give O(1) get and O(1) eviction for LRU? A: hash map + doubly linked list. H: the map
     finds a key; who remembers the order?
  Q: Why doubly linked? A: unlinking needs the previous node. H: take a carriage out of the middle.
  Q: Why does each list node hold the key? A: to erase the evicted key from the map. H: you pop the last
     node: which map entry do you delete?
  Q: (Amazon SDE II) On a get, delete the node and create a new one at the head, or reposition it?
     A: reposition with splice: O(1), no allocation, the iterator stays valid. H: what does the map point
     to after you delete the node?
  Q: What does your map store in C++? A: std::list<K>::iterator. H: why not an index into a vector?
  Q: get(1) on a full cache holding 1 and 2, then put(3): who leaves? A: 2. H: what did get(1) change?
  Q: LFU: the least used key without a scan? A: buckets by count + minFreq. H: the lowest occupied floor.
  Q: When does minFreq change? A: 1 on every insert; +1 when an access empties the minFreq bucket.
     H: after the access, where is that key now?
  Q: Two keys both used once: which leaves? A: the least recently used. H: what order is kept in a bucket?
  Q: Complexity of get, put, evict, and the space? A: O(1) average each; O(capacity). H: a hash map's worst
     case, and when does it happen?
Phase 6
  Q: (Amazon SDE II, Nov) Support a TTL. A: expiresAt per entry; lazy check on get; an expiry index to purge
     before evicting; an optional cleaner. H: milk in the fridge.
  Q: Which clock? A: std::chrono::steady_clock. H: an admin sets the server clock back an hour.
  Q: Full cache with one expired entry: evict by LRU or drop the expired one? A: the expired one. H: would
     you throw away fresh food while expired food is still in the fridge?
  Q: (Amazon SDE 3) LFU and TTL together, in which order? A: TTL first, then LFU, by composition.
     H: which entries are already useless?
  Q: Two threads call get at the same moment: what breaks? A: both relink one list: corrupted links, a data
     race, undefined behaviour. H: what does get write?
  Q: Gets are reads, so a reader-writer lock? A: no: get writes the order; a shared lock only when get
     changes nothing. H: the PhonePe write-up: "get is a mutation".
  Q: One lock is the bottleneck at 64 threads: now? A: shards with their own locks and capacity / N; order
     per shard. H: one checkout lane versus eight.
  Q: Your loader runs under the lock and calls the database: problem? A: one slow call blocks every
     thread; a loader that calls back into the cache deadlocks a std::mutex; load outside the lock (single
     flight per key). H: the database takes 2 seconds.
  Q: (Amazon SDE II, Aug) Cache file contents instead of paths: what changes? A: capacity in bytes, evict
     until it fits, skip huge files, shared_ptr<const string>, invalidate on change. H: one 2 GB file.
  Q: (LinkedIn) Predict W1-W5 on board T. A: Phase 6, E5. H: in W1, what does LRU evict just before key 1
     comes back?
  Q: (Microsoft) B depends on A: what happens when A must go? A: ask: cascade (remove B too) or protect
     (evict B first); keep the graph acyclic. H: a header file and the object files built from it.
  Q: How do you test it? A: asserts per behaviour, policies alone, a fake clock, a randomized comparison,
     TSan. H: how do you test a 10-minute TTL in a 1-second test?
Phase 7
  Q: Explain the whole design in two minutes, as at the end of the round. A: the order on board X.

==========================================================================================================
5. COMMON MISTAKES AND HOW REAL INTERVIEWERS REACT
==========================================================================================================
- Eviction by scanning (a timestamp or count per key, then a search for the minimum) -> "What is put's
  complexity when the cache is full? Can you make it O(1)?" Fix: the list order (LRU), buckets (LFU).
- Not updating recency on get, or on put of an existing key -> "get(1), then put(3): which key goes?" He
  evicts 1, the key just used. Fix: onAccess on both paths.
- Updating an existing key wrongly: a second node for the same key, evicting although the key exists, or
  not bumping LFU's count -> "put(1) twice on a full cache: what happened to key 2?" Check the store first.
- Capacity 0 -> back() / pop_back() on an empty list (undefined behaviour, usually a crash). Capacity 1 ->
  evicting the key just inserted if the insert comes first. Fix: return on 0; evict, then insert.
- A list node without the key -> nothing to erase from the map on eviction.
- LFU without minFreq (scan the buckets), or wrong minFreq rules (not reset to 1 on insert, not raised when
  the minimum bucket empties) -> "Dry-run T7." A heap or std::set of (count, time) is O(log n): fine as a
  first version only if he says so. No recency tie-break -> "two keys used once: which goes?"
- Iterator and reference bugs: vector indices or unordered_map iterators kept across inserts; auto& victim
  = order_.back() then pop_back (dangling); using a bucket reference after erasing that bucket; pos_[key]
  in a lookup creating phantom entries. Interviewers ask "is that iterator still valid here?"
- A hand-written list with raw new / delete and no destructor or copy control -> leaks or double frees;
  "delete and recreate the node on every get" -> extra allocations and a map pointing at freed memory.
- Returning V& or a pointer into the cache -> it dangles after an eviction or another thread's put.
- Thread safety: a shared lock in get, locking only put, or atomics for a multi-step update -> "two threads
  call get at once: draw the list". Deadlocks: a loader or listener under the lock that re-enters the
  cache (std::mutex is not recursive), or two locks taken in different orders.
- Inheritance explosion (LFUWithTTLCache, ThreadSafeLRUCache ...) -> "now add a size limit".
- Twenty minutes of UML and no running code: unfinished code is the most common way to fail a machine-coding
  round (the Amazon SDE II candidate in August ran out of time). Get LRU working by mid-round.
- TTL with system_clock, sleeps in tests, a cleaner thread never stopped (destroying a joinable std::thread
  calls std::terminate), or now + a "forever" ttl (overflow): use time_point::max().
- A global singleton cache -> "how do you test it with capacity 2?" Silent assumptions: not asking the
  capacity unit, the tie rule or what a miss returns.

==========================================================================================================
6. WHAT AN L4 ANSWER COVERS VERSUS AN L5 ANSWER
==========================================================================================================
L4 (solid mid-level; the bar for Amazon SDE II, Salesforce AMTS, LinkedIn IC2, Microsoft SDE-2):
- Clarifies capacity, update semantics, the miss value and the LFU tie rule before coding.
- Cache and EvictionPolicy interfaces with LRU and LFU strategies; explains the strategy pattern and why
  composition beats subclasses.
- O(1) LRU with a hash map + doubly linked list, compiling, correct for updates and capacity 0 and 1;
  dry-runs it.
- LFU with buckets and minFreq, perhaps after one hint about minFreq; explains ties.
- Complexity per operation and space; a few asserts.
- One follow-up done well: lazy TTL, or a mutex with the reason get needs the exclusive lock.
L5 (senior; Amazon SDE 3, the Salesforce "production-ready" bar):
- Drives: interfaces in minutes, a working LRU by mid-round, LFU without hints, tests without being asked.
- Explains minFreq's invariant (1 on insert, +1 on access) and where it breaks (erase, back-to-back
  evictions), and knows the ordered alternative (frequency nodes in order).
- Composes LFU + TTL by priority (Amazon SDE 3), designs the expiry index and its cost, injects the clock.
- Concurrency beyond one mutex: why shared_mutex is wrong here, sharding and its costs (per-shard order,
  uneven shards, hot keys), atomics for counters, nothing slow under the lock, single-flight loading.
- C++ ownership and memory: who owns the nodes, iterator invalidation, copies or shared_ptr<const V> out,
  byte-based capacity, keys stored three times, exception safety (if onInsert throws after the store insert,
  undo the insert).
- Workload reasoning: predicts hit ratios, names scan pollution and LFU ageing, knows ARC and W-TinyLFU.
- Production touches: metrics (hit ratio, evictions), an eviction listener, configuration, sanitizers and a
  randomized comparison against a reference in the tests.

==========================================================================================================
7. RECAP CHECKLIST (about 2 minutes) AND THE MACHINE-CODING ROUND SCRIPT
==========================================================================================================
He should say, in order, without notes:
  [ ] scope: generic in-memory cache, get / put / erase O(1), capacity N, pluggable eviction, thread-safe
  [ ] classes: Cache -> InMemoryCache (store + policy); EvictionPolicy -> LRUPolicy, LFUPolicy; CacheEntry
  [ ] patterns: strategy, factory, decorator; composition for LFU + TTL
  [ ] LRU structure and why each part (the map finds, the list orders, the node keeps its key, splice moves)
  [ ] LFU structure: buckets by count, LRU order inside a bucket, the minFreq rules
  [ ] edge cases: update, capacity 0 and 1, a missing key, ties, erase
  [ ] complexity per operation and the memory
  [ ] concurrency: one mutex because get writes; then shards; nothing slow under the lock
  [ ] TTL: lazy check + expiry index; expired entries leave first
  [ ] the tests he would write
45-60 minute machine-coding script: 0-5 clarify and write the requirements; 5-10 entities, class diagram,
the strategy pattern; 10-15 interfaces in code; 15-28 InMemoryCache + LRUPolicy, a main() with 3-4 asserts,
run or dry-run; 28-40 LFUPolicy + its tests + complexity; 40-50 follow-ups (TTL, thread safety, counters);
50-55 edge cases, what he would add with more time; then his questions. If the interviewer stops the coding
early, talk through the rest. 30-minute version (Amazon SDE 1 screen): interfaces 4, cache class 6, LRU 8,
LFU 8, pattern + complexity 4: never start LFU before LRU works.
Board order: U (end of requirements), C (after his classes), P (after his patterns), DS (when choosing the
structure; its LFU half later), K1 (after his interfaces and cache class), K2 (after his LRU), T (tests,
later the hit-ratio drill), K3 (after his LFU), TTL and CON (extensions), F (follow-up drill), X (after his
own recap)."""

CASES = [
    {"id": "U", "label": "Requirements, use cases and the questions to ask", "expected": "",
     "catches": "Phase 2, around minutes 12-15: after Rahil has listed his own functional and non-functional "
                "requirements, his questions and the nouns and verbs. Compare and fill the gaps people forget "
                "(update semantics, capacity unit, LFU ties, what a miss returns, thread safety).",
     "doc": """REQUIREMENTS AND USE CASES (agree the scope you will code: about 5 minutes)

Use cases: a service keeps DB rows, API responses, file contents or sessions in memory to
cut latency and the load on the slow store behind it.

Functional
  1. get(key) -> value, or a miss.   put(key, value) -> insert, or OVERWRITE if present.
  2. Fixed capacity (number of entries; file variant: total bytes).
  3. Full + a NEW key -> evict one entry chosen by a policy: LRU now, LFU next, more later;
     the policy is chosen when the cache is built (config), not hard-coded.
  4. erase(key) to invalidate an entry.
  5. Follow-ups: TTL per entry, hit / miss statistics, thread safety.

Non-functional
  - get, put, erase in O(1) on average: they sit on every request's hot path.
  - Thread-safe: many request threads share one cache.
  - Generic key and value types; memory bounded by the capacity.
  - Extensible: a new policy without editing the cache (open / closed).
  - Testable: each policy testable alone; the clock injectable for TTL tests.

Out of scope (say it out loud)
  - Persistence, and a cache spread over many machines (a stretch at the very end).
  - Loading on a miss: the caller reads the database and calls put (cache-aside).

Questions to ask before designing
  - Capacity in entries or in bytes? A value bigger than the whole capacity?
  - Does put on an existing key count as a use? (yes: refresh recency / bump the count)
  - LFU tie: two keys with the same count -> evict the least recently used one?
  - What does a miss return? (std::optional, not -1 or a null pointer)
  - Single-threaded first, then thread-safe? A TTL per entry?

Entities (nouns): Cache, CacheEntry (key, value, expiry, size), EvictionPolicy (LRU, LFU),
CacheStats, PolicyFactory.    Behaviours (verbs): get, put, erase, evict, expire, count hits."""},
    {"id": "C", "label": "Class diagram (ASCII UML) and relationships", "expected": "",
     "catches": "Phase 3, around minutes 28-35: after Rahil has named his classes, their fields and "
                "relationships and sketched his own boxes. Compare, then ask why the policy sees keys only and "
                "why the cache owns it through a unique_ptr.",
     "doc": """CLASS DIAGRAM   (<|-- implements     <>-- owns (composition)     ..> creates)

                    Client code --uses--> Cache<K,V> (never a concrete class)

 <<interface>> Cache<K,V>                    <<interface>> EvictionPolicy<K>
 + get(key): optional<V>                     + onInsert(key)    a new key was stored
 + put(key, value)                           + onAccess(key)    get hit or overwrite
 + erase(key): bool                          + onErase(key)     erase() or expiry
        ^                                    + evict(): optional<K>  pick, forget, return
        | <|--                                         ^
        +-- InMemoryCache<K,V>                         | <|--
        |     - capacity: size_t                       +-- LRUPolicy<K>
        |     - store: K -> CacheEntry<V>              |     - order: list<K> (front = newest)
        |     - policy <>--1 EvictionPolicy<K> ------->|     - pos: K -> list iterator
        |     + get / put / erase                      +-- LFUPolicy<K>
        |                                              |     - nodes: K -> (count, iterator)
        +-- SynchronizedCache<K,V>  (decorator)        |     - buckets: count -> list<K>
        |     - mutex, inner <>--1 Cache<K,V>          |     - minFreq: int
        +-- StatsCache<K,V>  (decorator)               +-- later: TTLPolicy, CompositePolicy
              - hits, misses, inner <>--1 Cache<K,V>

 CacheEntry<V>   value, expiresAt (TTL), sizeBytes (file variant); the store holds many
 PolicyFactory   makePolicy(PolicyType::LRU | LFU) ..> LRUPolicy<K> / LFUPolicy<K>
 Optional        Storage<K,V> interface (memory today, disk later) if storage may change

Relationships in words
 - InMemoryCache IS-A Cache and HAS-A EvictionPolicy (it owns it: unique_ptr, one each).
 - LRUPolicy and LFUPolicy ARE EvictionPolicies: the cache never knows which one it has.
 - Decorators ARE Caches and HAVE a Cache: they wrap any implementation, even each other.
 - Policies see keys only, never values: reusable for any V, testable without a cache.
 - The cache decides WHEN to evict (full + a new key); the policy decides WHO leaves."""},
    {"id": "P", "label": "Design patterns used and why (with the factory code) + SOLID", "expected": "",
     "catches": "Phase 4, around minutes 44-50: after Rahil has named the patterns from the needs himself (at "
                "least strategy and decorator). Walk through the factory code and the SOLID lines; ask which "
                "pattern answers the Amazon SDE 3 'LFU + TTL' twist.",
     "doc": """DESIGN PATTERNS THAT FIT (each one answers a need of THIS problem)

Strategy: EvictionPolicy with LRUPolicy, LFUPolicy (the Amazon SDE 1 "Evictor")
  Need: switch LRU -> LFU, or add FIFO, without touching the cache. The cache (the context)
  calls policy_->evict() and never knows which algorithm runs. Open / closed principle.
Factory: makePolicy() is the only code that names the concrete policies
  enum class PolicyType { LRU, LFU };
  template <typename K>
  std::unique_ptr<EvictionPolicy<K>> makePolicy(PolicyType type) {
    switch (type) {
      case PolicyType::LRU: return std::make_unique<LRUPolicy<K>>();
      case PolicyType::LFU: return std::make_unique<LFUPolicy<K>>();
    }
    throw std::invalid_argument("unknown eviction policy");
  }
  // InMemoryCache<std::string, int> cache(100, makePolicy<std::string>(PolicyType::LFU));
Decorator: SynchronizedCache, StatsCache wrap ANY Cache<K,V> behind the same interface
  Need: add locking, hit / miss counters (LinkedIn) or logging without editing the core.
Composition over inheritance (Amazon SDE 3: LFU + TTL)
  Not LFUWithTTLCache : LFUCache (a subclass per combination: LRU+TTL, LFU+TTL, +stats,
  +lock ...). The cache HAS policies in priority order [TTL, LFU]: a composite / chain of
  responsibility where the first policy with a victim wins.
Observer: EvictionListener::onEvict(key, value)
  Need: write back a dirty entry, close a file, emit a metric when an entry leaves.
  Call listeners AFTER releasing the lock.
C++ only: a compile-time strategy   template <class K, class V, class Policy> class Cache
  No virtual call, inlined; but fixed per type: it cannot be chosen from config at runtime.
Not a fit: Singleton (a global cache hides the dependency, and tests share its state).

SOLID check
  S  the cache stores, the policy orders, the decorator locks, the factory creates
  O  a new policy or decorator = a new class, no edits    L  any policy works in any cache
  I  two small interfaces, not one fat one     D  cache -> EvictionPolicy, clients -> Cache"""},
    {"id": "DS", "label": "Data structures for O(1) LRU and O(1) LFU, with worked examples", "expected": "",
     "catches": "Phase 5 start, around minutes 50-57: after Rahil proposes his own structure for O(1) LRU "
                "(earlier if he lacks hash map + doubly linked list). Come back to the LFU half around minute 80 "
                "if minFreq stalls him. Have him trace both worked examples aloud.",
     "doc": """DATA STRUCTURES FOR O(1) LRU AND O(1) LFU

LRU = hash map (find) + doubly linked list (order)
  list  front [k3] <-> [k1] <-> [k2] back      front = most recent, back = next victim
  map   k1 -> node, k2 -> node, k3 -> node     (C++: std::list<K>::iterator)
  get(k)    find in the map -> move its node to the front (relink only, no new node)
  put new   full? drop the BACK node and its map entry; push_front; map[k] = new node
  why both  the map alone has no order; the list alone needs an O(n) search
  doubly    unlinking needs prev; each node stores its key so eviction can erase it from the map

Worked example, capacity 2 (list shown front -> back)
  put(1,A) [1]          put(2,B) [2,1]           get(1)=A  [1,2]
  put(3,C) full: evict the back 2 -> [3,1]       get(2)=miss
  put(1,Z) update + move to front -> [1,3]       put(4,D)  evict 3 -> [4,1]

LFU = key map + frequency buckets + minFreq
  nodes    key -> (count, position in its bucket)
  buckets  count -> list of keys, front = most recent (LRU order inside one count)
  minFreq  smallest count that has keys; the victim = back of buckets[minFreq]
  access   move the key from buckets[c] to the FRONT of buckets[c+1];
           if buckets[c] is now empty and c == minFreq -> minFreq = c + 1
  insert   full? evict the back of buckets[minFreq] first; then buckets[1].push_front,
           minFreq = 1 (a new key always has the lowest count)
  ties     same count -> the least recently used of them leaves (that is why lists)

Worked example, capacity 2 (count: keys front -> back)
  put(1,A)   1:[1]                                    minFreq 1
  put(2,B)   1:[2,1]                                  minFreq 1
  get(1)=A   1:[2]   2:[1]                            minFreq 1 (count 1 still has key 2)
  put(3,C)   full: evict back of 1:[2] = 2 -> 1:[3]   2:[1]          minFreq 1
  get(3)=C   2:[3,1]                                  minFreq 2 (count 1 emptied)
  get(1)=A   2:[3]   3:[1]                            minFreq 2
  put(4,D)   full: evict back of 2:[3] = 3 -> 1:[4]   3:[1]          minFreq 1

Where LRU and LFU disagree, capacity 2: put(1) get(1) get(1) put(2) put(3)
  LRU evicts 1 (older), LFU evicts 2 (used once). Same structures, different bet."""},
    {"id": "K1", "label": "C++ skeleton: the Cache and EvictionPolicy interfaces + the cache class", "expected": "",
     "catches": "Phase 5, around minutes 62-65: after Rahil has typed his own interfaces and InMemoryCache "
                "get / put / erase. Compare line by line: virtual destructor, optional for a miss, an update "
                "without eviction, capacity 0, evict before insert, onAccess inside get.",
     "doc": """C++17 SKELETON (needs <list> <memory> <optional> <unordered_map>): interfaces + cache
template <typename K, typename V> struct Cache {      // what callers depend on
  virtual ~Cache() = default;
  virtual std::optional<V> get(const K& key) = 0;     // empty optional = miss
  virtual void put(const K& key, V value) = 0;        // insert or overwrite
  virtual bool erase(const K& key) = 0;               // false if the key was absent
};
template <typename K> struct EvictionPolicy {         // strategy: who leaves when full
  virtual ~EvictionPolicy() = default;
  virtual void onInsert(const K& key) = 0;            // a new key was stored
  virtual void onAccess(const K& key) = 0;            // get hit, or put on an existing key
  virtual void onErase(const K& key) = 0;             // erase() or TTL expiry
  virtual std::optional<K> evict() = 0;               // pick a victim, forget it, return it
};
template <typename K, typename V> class InMemoryCache : public Cache<K, V> {  // the context
 public:
  InMemoryCache(std::size_t capacity, std::unique_ptr<EvictionPolicy<K>> policy)
      : capacity_(capacity), policy_(std::move(policy)) {}
  std::optional<V> get(const K& key) override {
    auto it = store_.find(key);
    if (it == store_.end()) return std::nullopt;
    policy_->onAccess(key);                           // a read changes the order
    return it->second;                                // a copy: safe after an eviction
  }
  void put(const K& key, V value) override {
    if (capacity_ == 0) return;
    if (auto it = store_.find(key); it != store_.end()) {
      it->second = std::move(value);                  // update: a use, never an eviction
      policy_->onAccess(key);
      return;
    }
    if (store_.size() == capacity_) store_.erase(policy_->evict().value());  // full
    store_.emplace(key, std::move(value));
    policy_->onInsert(key);
  }
  bool erase(const K& key) override {
    if (store_.erase(key) == 0) return false;
    policy_->onErase(key);
    return true;
  }
 private:
  std::size_t capacity_;
  std::unordered_map<K, V> store_;                    // TTL step: V -> CacheEntry
  std::unique_ptr<EvictionPolicy<K>> policy_;
};"""},
    {"id": "K2", "label": "C++ LRU: LRUPolicy (std::list + map of iterators) and the one-class version",
     "expected": "",
     "catches": "Phase 5, around minutes 72-75: after Rahil's LRUPolicy (or a one-class LRU) is written and "
                "dry-run on T1. Use it for the Amazon follow-up 'reposition or recreate the node?' and to ask "
                "which iterators stay valid.",
     "doc": """LRU POLICY (C++17): recency list + key -> list position. Every operation O(1) on average.
template <typename K>
class LRUPolicy : public EvictionPolicy<K> {
 public:
  void onInsert(const K& key) override {
    order_.push_front(key);                         // newest at the front
    pos_[key] = order_.begin();
  }
  void onAccess(const K& key) override {            // reposition the existing node: no new
    order_.splice(order_.begin(), order_, pos_.at(key));   // node, iterator stays valid
  }
  void onErase(const K& key) override {
    auto it = pos_.find(key);
    if (it == pos_.end()) return;
    order_.erase(it->second);
    pos_.erase(it);
  }
  std::optional<K> evict() override {
    if (order_.empty()) return std::nullopt;
    K victim = order_.back();                       // least recently used: COPY the key,
    order_.pop_back();                              // a reference would dangle after this
    pos_.erase(victim);
    return victim;
  }
 private:
  std::list<K> order_;                              // front = most recent, back = victim
  std::unordered_map<K, typename std::list<K>::iterator> pos_;
};
Why O(1): the map finds the node; splice, push_front, pop_back and erase(iterator) only
relink pointers. std::list iterators survive splice and the erasure of OTHER nodes, so
pos_ never holds a dangling iterator (indices into a vector would shift).
pos_.at(key) throws if the key is missing; pos_[key] would silently insert it.

One-class version (LeetCode 146; when the round wants a single class):
  std::list<std::pair<K, V>> items_;                // front = most recent
  std::unordered_map<K, typename std::list<std::pair<K, V>>::iterator> index_;
  get: it = index_.find(key); none -> std::nullopt; else
       items_.splice(items_.begin(), items_, it->second); return it->second->second;
  put: found -> overwrite it->second->second and splice it to the front; return.
       full  -> index_.erase(items_.back().first); items_.pop_back();
       then items_.emplace_front(key, std::move(value)); index_[key] = items_.begin();"""},
    {"id": "K3", "label": "C++ LFU: LFUPolicy with frequency buckets and minFreq", "expected": "",
     "catches": "Phase 5, around minutes 88-95: after Rahil's LFU attempt (or after 5 stuck minutes on minFreq, "
                "following the LFU half of DS). Trace T7 through it; ask why minFreq only resets to 1 or rises "
                "by one, and why evict() needs the while loop (erase, back-to-back evictions).",
     "doc": """LFU POLICY (C++17): count buckets + minFreq. Least used leaves; tie -> least recently used.
template <typename K>
class LFUPolicy : public EvictionPolicy<K> {
 public:
  void onInsert(const K& key) override {
    buckets_[1].push_front(key);                    // a new key starts at count 1,
    nodes_[key] = {1, buckets_[1].begin()};
    minFreq_ = 1;                                   // the lowest possible count
  }
  void onAccess(const K& key) override {
    Node& n = nodes_.at(key);
    auto& from = buckets_[n.freq];
    auto& to = buckets_[n.freq + 1];                // a rehash keeps references valid
    to.splice(to.begin(), from, n.it);              // move to count + 1, as its newest
    if (from.empty()) {
      buckets_.erase(n.freq);
      if (minFreq_ == n.freq) ++minFreq_;           // the key itself now sits at freq + 1
    }
    ++n.freq;                                       // n.it is still valid after splice
  }
  void onErase(const K& key) override {
    auto it = nodes_.find(key);
    if (it == nodes_.end()) return;
    auto b = buckets_.find(it->second.freq);
    b->second.erase(it->second.it);
    if (b->second.empty()) buckets_.erase(b);       // minFreq_ may go stale: see evict()
    nodes_.erase(it);
  }
  std::optional<K> evict() override {
    if (nodes_.empty()) return std::nullopt;
    while (!buckets_.count(minFreq_)) ++minFreq_;   // stale only after onErase or evict
    auto& keys = buckets_[minFreq_];
    K victim = keys.back();                         // least recent among the least used
    keys.pop_back();
    if (keys.empty()) buckets_.erase(minFreq_);     // the next onInsert resets minFreq_
    nodes_.erase(victim);
    return victim;
  }
 private:
  struct Node { int freq; typename std::list<K>::iterator it; };
  std::unordered_map<K, Node> nodes_;               // key -> (use count, list position)
  std::unordered_map<int, std::list<K>> buckets_;   // count -> keys, front = most recent
  int minFreq_ = 0;
};
All O(1) on average; the while loop runs only after an erase or two evictions in a row."""},
    {"id": "T", "label": "Tests, dry run and the hit-ratio drill", "expected": "",
     "catches": "Phase 5 end, around minutes 76-80 (T1-T4), and again in Phase 6 around minutes 95-100: after "
                "Rahil proposes his own tests. The hit-ratio drill (LinkedIn) is for Phase 6: let him predict "
                "W1-W5 before you give the answers from your notes.",
     "doc": """TESTS AND DRY RUN (asserts in main(); say each expected value BEFORE running the line)

LRU, capacity 2
 T1 put(1,A) put(2,B) get(1)=A put(3,C) get(2)=miss get(1)=A get(3)=C   2 was least recent
 T2 put(1,A) put(2,B) put(1,Z) put(3,C) get(1)=Z get(2)=miss             an update is a use
 T3 capacity 0: put(1,A) get(1)=miss, no crash. capacity 1: put(1,A) put(2,B) get(1)=miss
 T4 erase(9)=false; put(1,A) erase(1)=true get(1)=miss; put(2,B) put(3,C) put(4,D) get(2)=miss
LFU, capacity 2
 T5 put(1,A) put(2,B) get(1) put(3,C) get(2)=miss get(3)=C              2 had count 1
 T6 put(1,A) put(2,B) get(1) get(2) put(3,C) get(1)=miss get(2)=B       tie at count 2
 T7 put(1,A) get(1) put(2,B) get(2) put(3,C) get(1)=miss get(2)=B       minFreq went 1 -> 2
 T8 put(1,A) get(1) get(1) put(2,B) put(3,C) get(2)=miss get(1)=A       new keys leave first
TTL (a fake clock, no sleeping)
 T9 put(1,A, ttl 10 s) at t=0: get(1) at t=9 -> A, at t=10 -> miss. A full cache holding an
    expired entry: put(new) drops the expired entry, not the least recent live one.
Concurrency
 T10 8 threads x 100,000 random get / put / erase, capacity 100: no crash, size <= 100;
     build with -fsanitize=thread (data races) and -fsanitize=address (dangling iterators)
Invariants after every step: size <= capacity; the policy tracks exactly the store's keys.
Randomized: 100,000 random operations against a slow O(n) reference cache, same answers.

HIT-RATIO DRILL (LinkedIn IC2, Sep 2026): add hit / miss counters, then predict LRU and LFU
 W1 capacity 3; requests 1 2 3 4 1 2 3 4 1 2 3 4 ... forever
 W2 capacity 100; 1,000 keys, each request picks one uniformly at random
 W3 capacity 200; 1,000 keys: 200 hot keys get 80% of requests, 800 cold keys get 20%
 W4 capacity 100; a hot set of 50 keys used all day, then ONE scan over 10,000 other keys,
    then the hot set again
 W5 capacity 100; 100 keys hot all morning, then 100 different keys hot all afternoon"""},
    {"id": "TTL", "label": "TTL expiry design: lazy versus active, and LFU + TTL together", "expected": "",
     "catches": "Phase 6, around minutes 95-103: after Rahil has proposed his own TTL design (the Amazon SDE II "
                "follow-up). Use the last lines for the Amazon SDE 3 twist (LFU + TTL applied together).",
     "doc": """TTL DESIGN: entries expire (Amazon SDE II, Nov 2026; Amazon SDE 3: LFU + TTL, Jul 2026)
Clarify: a TTL per put, or one for all? Fixed at put, or does get extend it (sliding)?
An expired entry is a miss. Must memory be freed on time, or is "never served" enough?

using Clock = std::chrono::steady_clock;  // monotonic: changing the wall clock can neither
                                          // expire nor revive entries
template <typename K, typename V> struct CacheEntry {
  V value;
  Clock::time_point expiresAt;                       // Clock::time_point::max() = never
  typename std::multimap<Clock::time_point, K>::iterator expiryPos;  // O(1) unindexing
};
// Cache members: store_ (K -> CacheEntry), expiry_ (multimap<time_point, K>, earliest
// first), now_ (an injectable clock: tests move a fake clock instead of sleeping).
std::optional<V> get(const K& key) override {
  auto it = store_.find(key);
  if (it == store_.end()) return std::nullopt;
  if (it->second.expiresAt <= now_()) {              // LAZY: expired = miss; remove it
    remove(key);                                     // from store_, policy_ and expiry_
    return std::nullopt;
  }
  policy_->onAccess(key);
  return it->second.value;
}
void purgeExpired() {                                // ACTIVE: before evicting, or a timer
  const auto now = now_();
  while (!expiry_.empty() && expiry_.begin()->first <= now) {
    K key = expiry_.begin()->second;                 // copy: remove() frees that node
    remove(key);
  }
}
put(key, value, ttl): existing key -> new value, re-index the expiry, onAccess. New key ->
  if full: purgeExpired(); if still full: evict the policy's victim; insert + index.
Costs: get O(1); put O(log n) for the index; purge O(1) amortized per expired entry.
Lazy only: no index, no thread, but dead entries hold capacity until touched or evicted.
Cleaner thread: same lock; stop it cleanly (flag + condition_variable, join in the
  destructor). Redis does both: lazy on access, plus (per its docs) 10 times a second it
  samples 20 keys with a TTL, deletes the expired ones, repeats if over 25% had expired.
One TTL for all entries: expiry order = insertion order -> a FIFO list instead, O(1).
LFU + TTL (Amazon SDE 3): expired entries leave first, then the LFU victim. Compose it:
  policies in priority order [TTL, LFU]; TTL.evict() returns an expired key or nothing."""},
    {"id": "CON", "label": "Thread safety: one mutex (decorator), sharding, why not a reader-writer lock",
     "expected": "",
     "catches": "Phase 6, around minutes 100-106: after Rahil has answered 'two threads call get at the same "
                "moment: what breaks?' and proposed his own locking. Ask why a reader-writer lock is wrong here "
                "and what sharding costs.",
     "doc": """THREAD SAFETY: many request threads share one cache
Trap: get() WRITES in LRU and LFU (it relinks the list / bumps the count), so a shared lock
in get (std::shared_mutex) lets two "readers" relink one list at once: a data race.
1 One mutex (code below): correct and simple; every call waits for the same lock.
2 Shards (lock striping): N caches, shard = hash(key) % N, one mutex each; far less
  waiting, but LRU order and capacity become per shard; a hot key still hits one shard.
3 shared_mutex only if get changes nothing (FIFO, or a sampled LRU with atomic timestamps).
Rules: no I/O, loader or listener calls while locked (slow; re-entry deadlocks a mutex);
never hold two shard locks; get returns a copy, never a reference. Counters: std::atomic.
template <typename K, typename V>
class SynchronizedCache : public Cache<K, V> {       // decorator: same interface + a lock
 public:
  explicit SynchronizedCache(std::unique_ptr<Cache<K, V>> inner)
      : inner_(std::move(inner)) {}
  std::optional<V> get(const K& key) override {
    std::scoped_lock lock(mu_);                      // exclusive, even for get
    return inner_->get(key);
  }
  void put(const K& key, V value) override {
    std::scoped_lock lock(mu_);
    inner_->put(key, std::move(value));
  }
  bool erase(const K& key) override {
    std::scoped_lock lock(mu_);
    return inner_->erase(key);
  }
 private:
  std::mutex mu_;
  std::unique_ptr<Cache<K, V>> inner_;
};
template <typename K, typename V>
class ShardedCache : public Cache<K, V> {            // lock striping: N >= 1 locks, not one
 public:
  ShardedCache(std::size_t shards, std::size_t capacityPerShard, PolicyType type) {
    for (std::size_t i = 0; i < shards; ++i)
      shards_.push_back(std::make_unique<SynchronizedCache<K, V>>(
          std::make_unique<InMemoryCache<K, V>>(capacityPerShard, makePolicy<K>(type))));
  }
  std::optional<V> get(const K& key) override { return shard(key).get(key); }
  void put(const K& key, V value) override { shard(key).put(key, std::move(value)); }
  bool erase(const K& key) override { return shard(key).erase(key); }
 private:
  Cache<K, V>& shard(const K& key) { return *shards_[std::hash<K>{}(key) % shards_.size()]; }
  std::vector<std::unique_ptr<Cache<K, V>>> shards_;
};"""},
    {"id": "F", "label": "Real follow-ups with company and month", "expected": "",
     "catches": "Phase 6 / 7, around minutes 105-110, for a rapid-fire drill: ask each question aloud and let "
                "him answer in one or two sentences before you paste it. Paste it earlier if he asks what "
                "interviewers actually ask.",
     "doc": """REAL FOLLOW-UPS (LeetCode interview reports, Jul-Nov 2026)

Amazon SDE 1, AWS screen (Nov 2026), 30 minutes after the LPs:
  - Not plain LRU Cache: several classes and interfaces, an Evictor with LRU and LFU
    implementations, and explain the design pattern behind it.
Amazon SDE II, LLD round (Nov 2026):
  - LRU with a hash map and a doubly linked list; do a dry run.
  - How would you support a TTL on entries? Time and space complexity?
Amazon SDE II, DSA round (Aug 2026, a file-system storage cache):
  - Moving a node: delete it and create a new one at the head, or reposition it?
  - Store only the file path and name, or the file content? Now store the content.
Amazon SDE 3, LLD round (Jul 2026):
  - An LFU cache with TTL, several eviction policies applied together by priority.
Salesforce AMTS, OOP / LLD round (Sep 2026):
  - A production-ready, maintainable LRU with clean OOP; then extend it to LFU.
LinkedIn IC2, AI + coding round (Sep 2026):
  - LRU with hit / miss counters; predict the hit ratio for different workloads.
Microsoft SDE-2, LLD round (Jul 2026):
  - An LRU cache that also maintains dependencies between entries.
LotusFlare onsite (Nov 2026): LRU with test cases.   Amazon SDE 2 Android, HM round
(Jul 2026): implement an LRU cache.   Adobe CS1 (Aug 2026): design a cache (resume round).
Related: Amazon SDE2 loops asked LFU Cache in O(1) (Sep 2026); a PhonePe write-up (Sep
2026): "a ReadWriteLock on an LRU cache is broken: get is a mutation".

Say each answer in one or two sentences:
  1. Why a hash map AND a doubly linked list?     2. Reposition or recreate a moved node?
  3. LFU: what is minFreq, when does it change?   4. Two keys with the same count: who goes?
  5. TTL: lazy or active? What leaves first when the cache is full?
  6. LFU + TTL together without a class per combination?
  7. Which lock, and why not a reader-writer lock?   8. Caching file contents: what changes?
  9. LRU's hit ratio on a loop over capacity + 1 keys?   10. Entries that depend on others?"""},
    {"id": "X", "label": "2-minute recap and the machine-coding round script", "expected": "",
     "catches": "Phase 7, around minutes 112-117: after Rahil has given his own two-minute recap. Compare with "
                "his version, then go through the machine-coding script and the 30-minute version.",
     "doc": """2-MINUTE RECAP (say it in this order)
1. Scope: generic in-memory cache; get / put / erase O(1); capacity N; pluggable eviction
   (LRU, LFU); thread-safe; TTL and stats as extensions.
2. Classes: Cache interface <- InMemoryCache (store + policy); EvictionPolicy interface <-
   LRUPolicy, LFUPolicy; CacheEntry; a factory; decorators for locking and stats.
3. Patterns: strategy (who leaves), factory (from config), decorator (lock, counters),
   composition for LFU + TTL; no singleton.
4. LRU: hash map + doubly linked list; get = splice to the front; evict the back.
5. LFU: key -> (count, position), count -> LRU list, minFreq: 1 on insert, +1 when an
   access empties the minimum bucket; the victim is the back of bucket minFreq.
6. Edge cases: an update is a use and never evicts; capacity 0 and 1; misses; ties; erase.
7. Concurrency: one mutex because get writes; then shards; nothing slow under the lock.
8. TTL: steady_clock, a lazy check on get, an expiry index, expired entries leave first.
9. Tests: eviction order, update, capacity 0 / 1, LFU ties and minFreq, fake clock, TSan.

MACHINE-CODING ROUND SCRIPT (45-60 minutes)
  00-05  Requirements + questions (capacity unit, update = use?, ties, threads, TTL).
  05-10  Entities, the class diagram, "strategy pattern for the eviction policy".
  10-15  Code the interfaces (Cache, EvictionPolicy), then InMemoryCache get / put / erase.
  15-28  LRUPolicy; main() with 3-4 asserts (T1-T4); run it or dry-run it aloud.
  28-40  LFUPolicy; tests T5-T8; the complexity of every operation and the memory.
  40-50  Follow-ups: thread safety (decorator + mutex), TTL, counters, file contents.
  50-55  Edge cases and what you would add with more time; then your questions.
30-MINUTE VERSION (Amazon SDE 1 screen): interfaces 4, cache class 6, LRU 8, LFU 8,
pattern + complexity 4. Never start LFU before LRU runs."""},
]

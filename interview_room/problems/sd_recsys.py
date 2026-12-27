"""Design a recommendation system (ML system design). Learning session, Day 4 of the 30-day design track.

Built from the MLSD reports for this topic in sysdesign/data (topics.json, questions.json and the post texts in
ml_posts.json), Dec 2025 - Jun 2026: LinkedIn (two rounds of one loop: the AI system design round and the hiring
manager round), Meta IC6 MLE, Atlassian MLE P40, Amazon SDE 2 and eBay Data Science. Post 7405614 holds both
LinkedIn rounds, so SOURCES has one entry per round. Two Amazon HLD reports about the same product (posts 8315883
and 8353900) and the LinkedIn feed-ranking report (post 7421217) appear in SPEC only as related signals.
Search ranking (Day 11), feed ranking (Day 18) and the content embedding platform (Day 25) come later: this
session stays on product recommendations.
"""

ID = "sd_recsys"
TITLE = "Design a recommendation system"
LEVELS = ["L4", "L5"]
TOPIC = "ML system design"
KIND = "learn"
TRACK = "MLSD"
DURATION_MIN = 120

SOURCES = [
    {"company": "eBay", "level": "Data Science", "round": "managerial round (how would you improve our recommender)",
     "date": "2026-06-10", "post": 8325645},
    {"company": "Amazon", "level": "SDE 2", "round": "system design round (people who bought this also bought that; "
     "the loop was in Jan 2026)", "date": "2026-03-10", "post": 7638107},
    {"company": "Atlassian", "level": "MLE P40", "round": "ML system design round (many side questions on depth)",
     "date": "2026-01-19", "post": 7505865},
    {"company": "Meta", "level": "IC6 MLE", "round": "ML design round (video recommendations for Instagram)",
     "date": "2025-12-14", "post": 7413972},
    {"company": "LinkedIn", "level": "Software Engineer, Machine Learning",
     "round": "AI system design round (cold-start recommender)", "date": "2025-12-10", "post": 7405614},
    {"company": "LinkedIn", "level": "Software Engineer, Machine Learning",
     "round": "hiring manager round (recommendation and ranking system)", "date": "2025-12-10", "post": 7405614},
]

STATEMENT = """Question: Design a recommendation system

We run a large e-commerce marketplace (think Amazon or eBay). Design the system behind two
widgets: "Recommended for you" on the home page and "Customers who bought this also bought"
on every product page. Today both show best-sellers to everyone; the business wants more
purchases from them. Shoppers rarely rate anything: we see views, clicks, add-to-carts,
orders and returns. New shoppers and about 100,000 new products arrive every day.
Scale: 100 million daily active users, 10 million products, 5 million orders a day, about
1 billion recommendation requests a day (~35k per second at peak); a widget must answer
within 200 ms.

Variants asked recently:
- Amazon SDE 2 (Jan 2026): "people who bought this also bought that", from order history.
- eBay Data Science (Jun 2026): how would you improve our existing recommendation system?
- LinkedIn ML Engineer (Dec 2025): a recommender that handles cold start with sparse,
  implicit data; in the hiring-manager round, a recommendation and ranking system.
- Meta IC6 MLE (Dec 2025): video recommendations for Instagram.
- Atlassian MLE P40 (Jan 2026): a recommendation system, with side questions on every part."""

SPEC = """MENTOR NOTES: DESIGN A RECOMMENDATION SYSTEM (ML system design). Day 4 of Rahil's 30-day design track.
He is new to ML system design: he can program and knows at most some ML words (model, feature, training).
Name and explain every term the first time it appears, with an everyday example, and let him try each step
before you paste a board. Keep the order interviewers reward: product and goal, metrics, data, a simple
baseline, then the two-stage system, training, serving, evaluation and monitoring. Numbers before boxes.
Neighbouring topics come later: search ranking (Day 11: queries, inverted index, BM25), feed ranking (Day
18: multi-task heads, DLRM in depth), a content embedding platform (Day 25). Today: product recommendations
on an e-commerce site, with the video and cold-start variants as twists.

==========================================================================================================
1. WHAT REAL INTERVIEWERS ASKED AND PROBED (LeetCode Discuss, Dec 2025 - Jun 2026: 6 rounds in 5 posts)
==========================================================================================================
- Amazon SDE 2, system design round of a Bangalore onsite loop (held Jan 2026, reported Mar 2026, post
  7638107): "Design 'People who bought this also bought that'". His design: product associations from order
  history; "Order events -> aggregation -> recommendation store -> API"; precomputation, caching, scalable
  storage (NoSQL / Elastic). His verdict: "the round where I think I screwed up big time": nervous, he "did
  not understood/discussed the problem in depth and jumped straight to FR/NFR", then fumbled with no clear
  path to his functional requirements and could not use the interviewer's hints. Rejected (his fourth
  Amazon rejection). Lesson: even an SDE round wants the product defined first (what "also bought" means:
  same order or same customer, which window, how many items, how fresh), then a simple explainable model
  (normalised co-purchase counts), then the batch pipeline and the serving store, with numbers.
- eBay Data Science, sixth (managerial) round (Jun 2026, post 8325645): "how can you improve recommendation
  system", next to a SQL question and two product questions. The same loop had a director round on search
  and ranking (Day 11) and a round on "ml models evaluation metrics ab testing and guardrail metrics".
  Rejected, generic feedback. Lesson: "improve an existing recommender" means diagnose first (which metric,
  which segment, which stage loses the good items), then hypotheses, then A/B tests with guardrails.
- LinkedIn Software Engineer, Machine Learning (Dec 2025, post 7405614), two rounds of one loop. (a) AI
  System Design: "Cold-start Recommender System"; "Discussed heavily: Data preparation & pipelines, Feature
  engineering strategy, Handling sparse/implicit data, Model training & candidate generation". (b) Hiring
  Manager: behavioural questions, a project deep dive, then "A system design problem - recommendation and
  ranking system". Offer (one of three). The loop's fundamentals round asked about embeddings,
  tokenization, attention, BERT, dropout and weight decay.
- Meta IC6 MLE (Dec 2025, post 7413972): "Design a video recommendation system for the Instagram platform"
  (his other ML design: a general-purpose content embedding platform, Day 25). No details given; IC6 is
  Meta's staff level (above senior), so the candidate drives. For video the labels become watch time,
  completion, likes, shares, follows and "not interested"; new videos arrive every second (exploration,
  creator cold start); integrity filters run before ranking.
- Atlassian MLE P40 (Jan 2026, post 7505865): "a recommendation type question where they asked many side
  questions to see the depth i had for each topic". Offer. Lesson: every box gets a "why": why this label,
  loss, metric, negative sampling, cold-start plan, drift check.
Related signals: Amazon SDE II (L5) HLD round (Jun 2026, post 8315883): a high-throughput async backend for
an e-commerce recommendations and user-action platform ("People who bought this also bought" tracking):
microservice synchronisation, Redis Cluster caching, message-queue partitioning; offer accepted. Amazon
SDE2 HLD (Jun 2026, post 8353900): Prime Video titles "in order of most popular titles and other rankings".
LinkedIn AI Engineer IC2 feed ranking (Dec 2025, post 7421217, Day 18): he used a two-tower model as the
second-pass ranker over ~500 candidates and was rejected; his own post-mortem: two-tower is for retrieval
(speed), ranking needs feature interactions (DLRM, Wide & Deep), and like / comment / share are not
mutually exclusive (one sigmoid head each, not a softmax). Google L3/L4 coding list (Mar 2026, post
7701662): "Movie Recommendation Graph", the coding cousin of item-to-item recommendations.
Pattern: SDE rounds (Amazon) judge the pipeline and serving around a simple co-occurrence model; MLE rounds
(LinkedIn, Meta, Atlassian) judge ML depth: objective, labels, features, candidate generation, ranking,
cold start, evaluation; data science rounds (eBay) judge metrics, A/B tests and improvement plans. Rahil
(SWE, L4/L5) needs both halves: a clean two-stage system with numbers, and enough ML vocabulary to survive
Atlassian-style side questions. The Amazon report is the warning: clarify the product, then keep one
clear path from goal to architecture.

==========================================================================================================
2. CONCEPTS TO TEACH (prerequisites first; each: what it is / everyday analogy / why it matters here)
==========================================================================================================
Prerequisites (check each with one question; teach only what he is unsure of)
- Model, training, inference: a model is a function with learned parameters that maps inputs to a score;
  training fits the parameters to past examples by lowering a loss (its error); inference (serving) runs
  it on new inputs. Analogy: a shop assistant who studied a year of receipts now advises customers.
- Features, labels, probabilities: features = numbers describing an example (user, item, context); label =
  the answer to learn (clicked: 1 or 0); a classifier outputs p = P(click), judged by log loss = -[y log p
  + (1 - y) log(1 - p)]. Analogy: quiz questions with an answer key; a "70% rain" forecast. Sort by p.
- Overfitting and time-based splits: a model can memorise the past and fail on new data, so test on LATER
  days, never a random sample. Analogy: practise on last year's paper, sit this year's exam.
- Embedding: a short vector (say 64 numbers) learned so that similar things are close (dot product or
  cosine). Analogy: map coordinates of taste: tents near hiking boots, far from lipstick. Here: retrieval
  becomes "find the items nearest to this user's vector".
- Batch versus streaming: batch jobs process a day of data on a schedule (Spark); streaming handles each
  event within seconds (Kafka + Flink). Analogy: weekly laundry versus washing each cup after use.
Core concepts
- Framing a business goal as an ML task: goal (purchases, GMV = gross merchandise value) -> product proxy
  (purchases from the widget per user) -> ML objective: predict P(click | user, item, context) and
  P(purchase | click), rank by their product (x price or margin for GMV or profit): pointwise learning to
  rank; pairwise learns "A above B" (BPR, RankNet); listwise optimises a list metric such as NDCG
  (LambdaMART). Analogy: "sell more" becomes "the right items at eye level for each shopper". Why: every
  later choice (labels, metrics, model) follows from it.
- Explicit versus implicit feedback: explicit = ratings and reviews (rare, skewed to extremes); implicit =
  views, clicks, carts, purchases, dwell, returns (plentiful, noisy; no click is not dislike: maybe never
  seen). Analogy: comment cards versus watching what diners order and finish. Labels: click (weak), cart,
  purchase (strong) as positives; seen-but-not-clicked as negatives; delayed labels (purchases hours later,
  returns weeks later) wait out an attribution window (24 h). Here: LinkedIn's "sparse/implicit data".
- Offline metrics (held-out logs; k = list length): precision@k = relevant in the top k / k; recall@k =
  relevant in the top k / all relevant for that user; hit rate@k = share of users with at least one hit;
  NDCG@k = DCG / ideal DCG with DCG = sum over positions i of rel_i / log2(i + 1), so top positions count
  more (0 to 1); MRR = mean of 1 / rank of the first hit; AUC = P(a random positive scores above a random
  negative) (0.5 = random; blind to calibration); log loss; calibration = mean predicted / observed rate
  (~1.0); coverage = share of the catalog ever recommended. Analogy: of 10 dishes a waiter suggests, how
  many you like (precision), how many of your favourites he found (recall), did the best come first (NDCG).
  Why: cheap model selection: recall for retrieval, NDCG / AUC for ranking.
- Online metrics (live users, A/B test): CTR = clicks / impressions; conversion = orders / clicks;
  add-to-cart rate; purchases and GMV per user; retention. Guardrails must not get worse: latency, errors,
  returns, TOTAL site revenue (the widget may just steal sales from search), coverage, seller fairness,
  complaints. Analogy: CTR = shoppers who pick the item up; conversion = who pay; guardrail = the aisles
  stay walkable. Why: offline metrics use biased logs and may not move the business (eBay's fifth round).
- Two-stage funnel: candidate generation (retrieval: cheap, high recall, 10M -> ~1,000 in ~25 ms), ranking
  (a heavy, precise model with rich features: ~1,000 -> top 100 in ~35 ms), re-ranking (diversity, rules,
  exploration: -> 20 shown). Analogy: hiring: resume screen, interviews, final team match. Why: no heavy
  model can score 10M items per request; YouTube's 2016 paper (Covington et al.) made the split famous.
- Collaborative filtering (CF): recommend from the behaviour of similar users or items without knowing
  what the items are. User-based: users like you -> their items (costly with 100M users). Item-based:
  items co-bought with yours (Amazon item-to-item CF, Linden, Smith and York, 2003: item similarities are
  stable and precomputable). Analogy: "people with your taste also liked". Weak: cold start, popularity.
- Matrix factorisation (MF): approximate the sparse user x item matrix R (100M x 10M, ~0.001% filled) by
  U x V^T (d ~ 64), so score(u, i) = u . v_i. Explicit ratings: squared error + L2 (the Netflix Prize);
  implicit (Hu, Koren, Volinsky, 2008): 0/1 preferences weighted by confidence 1 + alpha x count, fitted
  by alternating least squares (ALS). Analogy: hidden "taste dials" (budget, sporty, kid-friendly). Why:
  the classic CF model and the root of embeddings; IDs only, so it cannot handle cold start.
- Two-tower model (dual encoder): a user tower (user ID, profile, recent items, context) and an item tower
  (item ID, category, brand, price, text and image embeddings) each output a 64-number vector; score = dot
  product. Trained with a softmax over each batch of (user, chosen item) pairs, the batch's other items
  acting as negatives (in-batch negatives); popular items appear as negatives more often, so training
  subtracts log(item's sampling probability) from each score (logQ correction, Yi et al., Google, 2019).
  Item vectors are precomputed and indexed; per request only the user vector is computed. Analogy: two
  people fill in a questionnaire apart; a matchmaker compares the answers. Why: the standard retriever;
  new items get a vector from content. Limit: no user x item crosses, so not a ranker (LinkedIn lesson).
- Item-to-item co-occurrence ("also bought"): count customers who bought both A and B (same order =
  "bought together", complements; same customer within 30-90 days = "also bought"; "also viewed" finds
  substitutes). Normalise, or best-sellers appear everywhere: P(B | A) = n(AB) / n(A) favours popular B;
  cosine = n(AB) / sqrt(n(A) x n(B)); lift = P(A,B) / (P(A) x P(B)) = observed / expected by chance (the
  idea behind Amazon's 2017 "Two Decades" article); >= 5 shared buyers; drop variants; down-weight heavy
  buyers. Analogy: pasta sauce shelved next to pasta. Why: the whole Amazon round; a baseline; a source.
- Approximate nearest neighbour (ANN) search: find the closest vectors without comparing with all of them,
  trading a little recall for speed: HNSW (a layered graph walked greedily), IVF (k-means clusters, search
  the nearest few), PQ (compressed codes); FAISS, ScaNN, HNSWlib, Annoy. Exact search reads all 2.6 GB of
  vectors per query (~0.1 s of a core); HNSW finds ~95% of the true top 500 in a few ms; 2.6 GB + ~1.3 GB
  of links fits in RAM: replicate (~10). Analogy: go to the right neighbourhood first, not every shop.
- Ranking models: logistic regression on hand-made crosses -> GBDT (gradient boosted decision trees:
  LightGBM, XGBoost; hundreds of shallow trees, each fixing the errors of the ones before; strong on
  tabular features, fast on CPU; weak with millions of raw IDs and text) -> deep models (ID embeddings +
  dense features + learned interactions: Wide & Deep (Google, 2016), DCN, DLRM (Meta, 2019); attention over
  recent items keyed by the candidate: DIN (Alibaba, 2018)), one sigmoid head per outcome. Analogy: GBDT =
  a committee of yes/no checklists, each fixing the last. Why: a ranker must see user x item together.
- Features (board D): user (ID embedding, country, device, orders in 30 days, top categories, usual price,
  last 50 items), item (ID embedding, category, brand, price, rating, age, 24 h sales, 7-day CTR, text and
  image embeddings, stock), context (page, anchor item, time, device, session clicks), cross (user-category
  affinity, price / usual price, viewed before, co-purchase score with the anchor, two-tower score).
  Analogy: a good assistant weighs who you are, the item, the moment and the fit. Why: features beat models.
- Training data from logs, negative sampling, position bias: log every impression (request ID, user, item,
  position, page, model version, scores, features used); join clicks and orders within the window ->
  labelled rows. ~99% are negatives: keep all positives and a fraction w of negatives, then correct p_true
  = p / (p + (1 - p) / w) (He et al., Facebook ads, 2014). Retrieval needs catalog-wide negatives:
  in-batch, random, hard (similar but not chosen). Position bias: slot 1 is clicked because it is slot 1:
  train with position as a feature and give every candidate the same value at serving (Rules of ML #36),
  or weight clicks by 1 / P(seen at that slot) (inverse propensity weighting), measured with a little
  randomisation. Analogy: eye-level shelves sell more. Why: our labels come from our own past choices.
- Cold start: new user (popularity by context, session clicks, onboarding interests, a user tower that runs
  on context alone); new item (content features in the item tower, the average vector of similar items,
  exploration slots chosen by a bandit, a "new arrivals" source). Bandit = explore versus exploit:
  epsilon-greedy, UCB (optimism for the uncertain), Thompson sampling (sample each item's belief, take
  the best). Analogy: a bestseller table for strangers, a new-arrivals table for new books. Why: LinkedIn.
- Feature store and training/serving skew: a feature store (Feast, Tecton, Vertex AI / SageMaker Feature
  Store, Uber's Michelangelo) defines each feature once and serves it twice: offline (full history,
  point-in-time correct joins for training) and online (latest value per key in Redis / Cassandra /
  Bigtable, ~5-10 ms batch reads). Skew = different values online than in training (two code paths,
  freshness, missing-value defaults), so offline gains vanish. Fix: one definition; log served features
  and train on them (Rules of ML #29); compare distributions. Analogy: rehearse with fresh tomatoes, serve
  canned ones.
- Batch versus real-time features and inference: batch features daily or hourly (30-day affinity, 7-day
  CTR); streaming in seconds (session clicks, last-hour CTR, stock); request-time (time, page, anchor).
  Batch inference precomputes lists (cheap, stale, wasted on absent users); online inference scores per
  request (fresh, costlier). Hybrid: precompute the slow and stable (item vectors, ANN index, co-occurrence
  lists), compute the momentary (user vector, ranking). Analogy: a morning buffet versus cooking to order.
- A/B testing: randomise USERS (not requests); fix one primary metric and the guardrails in advance; size
  it: n per arm ~= 16 x variance / effect^2 (alpha 0.05, power 80%); run 1-2 full weeks (weekly cycles,
  novelty); check sample ratio mismatch; no peeking (or sequential tests). Interleaving (team draft: merge
  two rankers' lists for one user, credit clicks to the owner) is far more sensitive (Netflix: ~100x fewer
  users). Analogy: a drug trial with a placebo group. Why: the judge of the business goal; eBay asked it.
- Feedback loops, popularity bias, diversity, freshness: recommended -> clicked -> trained on -> shown more;
  the long tail starves, lists converge (rich get richer, filter bubbles). Fixes: exploration, propensity
  weighting, popularity-normalised similarity, diversity in re-ranking (MMR: next item = argmax of lambda x
  relevance - (1 - lambda) x max similarity to items already picked; or caps), freshness boosts, time decay.
  Analogy: a radio station playing only the top 10. Why: senior interviewers ask about long-term effects.
- Monitoring and drift: data drift (inputs change: a festival sale, a new app version), concept drift (the
  input -> label relation changes: tastes, prices), label drift (base CTR moves). Watch data quality and
  pipeline freshness, feature distributions (PSI, population stability index: > 0.25 = a big shift),
  predictions and calibration, per-segment metrics, latency per stage, source mix. Act: alert, fall back
  to the last good model or popularity, retrain daily, validate first. Analogy: a car dashboard + service.

==========================================================================================================
3. REFERENCE WALKTHROUGH, PHASE BY PHASE (what a strong candidate says and decides, and why)
==========================================================================================================
Phase 1 (0-5) Welcome, show_problem, context: Amazon SDE 2 ("also bought"; he skipped clarifying and was
  rejected), eBay (improve the recommender), LinkedIn (cold start; recommendation and ranking), Meta IC6
  (Instagram videos), Atlassian (side questions on every part). Today: home page and "also bought".
Phase 2 (5-20) Goal -> ML task, metrics. He asks first; answer as the interviewer: two surfaces (home: user
  -> 20 items; product page: item -> 10 complements, lightly personalised); goal = purchases / GMV without
  hurting the rest of the site; ~30% of visits logged out; ratings on under 1% of orders, so implicit
  feedback; 10M items, +100k a day, stock and prices change hourly; p99 under 200 ms; no out-of-stock or
  restricted items; today = best-sellers for everyone (the baseline to beat).
  Numbers: 1B requests a day / 86,400 s ~= 11.6k per second; peak ~3x ~= 35k. 20 items per response, ~10
  seen -> 10B seen impressions a day; CTR ~1% -> 100M clicks; ~1% of clicks buy -> ~1M purchases a day
  from recommendations (~20% of the 5M orders).
  ML task: score = P(click | user, item, context) x P(purchase | click) ~= P(purchase | shown), x price or
  margin if the goal is GMV or profit. Clicks alone reward clickbait; purchases alone are too sparse (~1
  per 10,000 seen items); two models use the plentiful clicks plus purchase labels learned on clicked rows.
  Metrics: offline recall@1000 (retrieval), NDCG@20, AUC, log loss, calibration (ranking), coverage;
  online primary purchases (or GMV) per user; diagnostics CTR, add-to-cart, conversion; guardrails
  latency p99, errors, returns, total site revenue, coverage, complaints.
  He writes: "Rank items per user and page by P(click) x P(buy | click); offline recall@k and NDCG@20;
  online purchases / GMV per user; guardrails latency, returns, total revenue."
Phase 3 (20-40) Data, labels, features. Sources: the impression log (we build it: request ID, items,
  positions, model version, features), click stream (app and web events -> Kafka), orders and returns
  (order DB -> change data capture), catalog and inventory, user profiles, search queries, few reviews.
  Labels: click, add-to-cart, purchase within 24 h of the click (day D is final on D+1); returns as a
  late negative; negatives = seen but not clicked (viewable impressions only). Imbalance: ~99% negatives:
  keep all 100M positives + 1% of the 9.9B negatives (~100M) = ~200M rows a day x ~1 KB = ~200 GB a day;
  30 days ~= 6B rows; correct probabilities (w = 0.01: a balanced model's 0.5 means ~1% real CTR). Judge
  with AUC and log loss, never accuracy. Sparsity: 10^15 user-item cells, ~10^10 interactions: 0.001%.
  Features in four groups with freshness (board D). Leakage: anything computed after the impression (a
  daily total that includes the click being predicted), random splits -> point-in-time joins and a time
  split (train days 1-28, validate 29, test 30).
Phase 4 (40-60) Models: baseline first, then the funnel.
  Baseline 0: best-sellers per category and country over 7 days (today's system).
  Baseline 1: item-to-item co-occurrence: "also bought" on product pages; on the home page, neighbours of
  the user's last 5 viewed or bought items. Explainable, cheap, precomputed daily.
  Why not one model over everything: 10M items x 35k req/s = 350B scorings per second; at ~20
  microseconds per item a single request would need 200 CPU-seconds. Hence the funnel (board A):
    retrieval: sources in parallel with quotas (two-tower ANN 500, co-occurrence of recent items 300,
    trending in the user's categories 150, new arrivals 50) -> merge, dedupe, filter -> ~1,000;
    ranking: GBDT v1 (~200 features, log loss), then a deep model v2 (ID embeddings, crosses, attention
    over the last 50 items, sigmoid heads for click and purchase) -> top 100;
    re-ranking: max 3 per category, no near-duplicates, 1-2 exploration slots -> 20.
  MF (implicit ALS) is a fine step between co-occurrence and two-tower. The two-tower model retrieves; it
  cannot rank precisely because "this user" never meets "this item's price" before the dot product.
Phase 5 (60-85) Training and serving.
  Offline (board TR): events -> Kafka -> data lake (Parquet) -> Spark: label join, point-in-time feature
  join, negative downsampling -> train the ranker daily (GBDT on CPUs; the deep model warm-started on
  GPUs over 30 days), the two-tower daily or weekly, co-occurrence lists daily -> automatic validation
  gate (beats the live model on the newest held-out day, overall and per segment; calibration ~1.0) ->
  registry -> shadow -> canary -> A/B. Item tower over 10M items -> new ANN index daily, new items added
  every ~15 minutes. Flink streaming features -> online store. Features logged at serving.
  Online (board SV): user and session features 10 ms; candidate sources in parallel 25 (user tower 3 +
  ANN 5; KV lookups; caches); merge and filter 5; hydrate ~1,000 candidates 15; rank in one batch 35;
  re-rank 5; respond and log async 5 -> ~100 ms typical, p99 under 200. Timeouts and fallbacks per stage:
  skip a slow source; ranking late -> order by the two-tower or co-occurrence score; service down -> a
  cached list, then best-sellers. Never an empty widget.
  Capacity: 35k x 1,000 = 35M scorings per second; GBDT at ~10-50 microseconds per item per core = 350 to
  1,750 cores (tens of machines), or GPU batches for the deep model; ANN ~4 GB per replica, ~5k req/s each
  -> ~10 replicas; also-bought store 10M x 50 x 12 B = 6 GB; item features 10M x 1 KB = 10 GB (hot cached).
  "Also bought" is batch: order events -> daily aggregation -> KV store -> API + cache: the Amazon
  candidate's architecture, now with a definition and numbers (a KV store fits lookups by item ID;
  Elasticsearch adds nothing unless you need search-style filtering).
Phase 6 (85-105) Evaluation, monitoring, and three or four deep dives from the real follow-ups.
  Offline gate as above; A/B by user (board EV): primary purchases per user, guardrails, 1-2 weeks, ~760k
  users per arm to detect +0.1 point on a 5% conversion; interleaving to pre-screen rankers; a long-term
  1% holdout. Monitoring: feature PSI, null rates, pipeline freshness, calibration, per-segment metrics,
  latency per stage, candidate source mix, coverage; daily retraining; one-click rollback.
  DD1 "Also bought" end to end [Amazon SDE 2; Amazon SDE II HLD]. Define it: same customer within 90 days
    (also bought) versus same order (bought together). Order events go to Kafka keyed by customer ID (one
    customer's events stay ordered); a daily Spark job takes each customer's distinct items of the last
    90 days, capped at the 100 most recent (n items make n(n-1)/2 pairs: 100 -> 4,950; a reseller with
    10,000 items would make 50M), weights pairs down for heavy buyers and by age, counts n(AB) and n(A),
    computes cosine or lift with at least 5 shared buyers, keeps the top 50 per item, writes a new
    versioned table to the KV store (Cassandra / DynamoDB / Redis) and switches atomically; the API
    reads through a cache (CDN for logged-out pages). Freshness: a Flink job adds the last hours' pairs
    for new and trending items. Serve: drop out-of-stock items, variants of the anchor and items this
    user already bought; optionally re-rank the 50 with the personal ranker -> 10. Cold anchors:
    content-similar items or category best-sellers. Complements (bought together: phone -> case) versus
    substitutes (viewed together: phone -> other phones): after a purchase show complements. Evaluate:
    hit rate@10 of next purchases offline; add-to-cart and items per order in the A/B test.
  DD2 Cold start with sparse, implicit data [LinkedIn AI system design]. New user: context priors,
    session neighbours after 1-2 clicks, a user tower on context alone, onboarding (video). New item:
    content features in the item tower, exploration slots via Thompson sampling until a few hundred
    impressions, a "new arrivals" quota. Sparse data: pool weighted signals (views, carts, purchases),
    share statistics up the category tree, use search logs. Measure the cold segments separately.
  DD3 Improve the existing recommender [eBay managerial; Atlassian depth]. Diagnose first: the funnel
    (recall of later-bought items in the candidates, NDCG on recalled items, items lost to filters, is
    the widget even seen?), segments (new users, mobile, long-tail categories, countries), labels (clicks
    rewarding clickbait?), staleness (daily lists versus session intent), skew (online versus offline
    features), loops (coverage, exposure concentration). Then ranked hypotheses: a purchase-aware
    objective, real-time session features, a two-tower source with content features, a deep ranker,
    diversity and exploration, explanations ("because you viewed X"). Each: offline check -> A/B test.
  DD4 The ranker and its biases [LinkedIn HM "recommendation and ranking"; Atlassian; the LinkedIn feed
    lesson]. GBDT then deep; pointwise log loss; calibration so the product of probabilities means
    something; position bias (one constant position value at serving, or inverse propensity weights);
    why not the two-tower as the ranker; one sigmoid per outcome.
  DD5 (stretch, L5) Video variant [Meta IC6]. Labels: watch time and completion (long videos win on raw
    time, so normalise), likes, shares, follows, skips, "not interested"; score = a weighted sum of
    predicted outcomes; sources: followed creators, two-tower, trending, fresh uploads; integrity and
    dedupe before ranking; new videos need exploration within minutes, so more frequent or near-real-time
    training (ByteDance's Monolith).
Phase 7 (105-120) Recap: he presents in about three minutes, then paste X. Three tips: (1) goal, ML task
  and metrics before any model, one sentence each; (2) a baseline first, then the funnel with numbers per
  stage; (3) close each component with how it is measured and what happens when it fails or is cold. To
  review: YouTube's 2016 paper, Amazon's item-to-item CF (2003) and "Two Decades" (2017), Google's Rules
  of ML, Chip Huyen's "Designing Machine Learning Systems", Ali Aminian and Alex Xu's "Machine Learning
  System Design Interview" (video and event recommendation chapters). Day 11 is search ranking.

==========================================================================================================
4. SOCRATIC QUESTION BANK (Q = ask him; A = the answer you expect; H = the hint if he is stuck)
==========================================================================================================
Phase 1
  Q: Where did an app recommend something to you this week? A: "also bought", the next YouTube or Instagram
     video, Netflix rows, Swiggy restaurants. H: what does a shop show under the product you just opened?
Phase 2
  Q: Why would the company pay for this widget? A: more purchases / GMV without hurting the rest of the
     site. H: which number would the CEO look at?
  Q: Turn "more purchases" into something a model can predict. A: P(click) and P(purchase | click) per
     user, item and context; rank by the product. H: if you knew one number per user-item pair, which?
  Q: Why not just maximise clicks? A: clickbait, cheap items, returns. H: which gets more clicks: a weird
     gadget photo or the phone case the user needs?
  Q: Which metric for retrieval, which for ranking? A: recall@k; NDCG / AUC. H: in the first stage, which
     is worse: a bad item kept or a great item lost?
  Q: NDCG in plain words? A: credit for wanted items, more credit the higher they sit. H: is the right
     item at position 1 worth the same as at position 9?
  Q: AUC is 0.5: what does it mean? A: random ordering. H: how often does a coin flip rank a positive first?
  Q: Name two guardrails. A: latency, returns, total site revenue, complaints. H: what could hurt the
     business even if widget clicks rise?
Phase 3
  Q: Nobody rates products: what do we learn from? A: implicit signals (views, clicks, carts, purchases,
     returns), each with a strength. H: what does a shop learn from what goes into baskets?
  Q: Which rows are negatives? A: shown, seen, not clicked; never-shown items are unknown. H: if you never
     saw an item, did you dislike it?
  Q: The purchase comes six hours after the click: how do you label? A: a 24 h attribution window; labels
     final the next day. H: when are you sure a 9 a.m. impression did not lead to a sale?
  Q: 99% of rows are negatives: now what? A: downsample negatives, recalibrate, AUC / log loss instead of
     accuracy. H: how accurate is a model that always says "no click"?
  Q: One feature from each group? A: user top categories; item price or 7-day CTR; context time or page;
     cross user-category affinity. H: who, what, when, and how well do they match?
  Q: How could a feature leak the future? A: computed after the impression, or a random split. H: does
     training know something production cannot know at 9 a.m.?
Phase 4
  Q: What could you ship tomorrow without ML? A: best-sellers by category and country. H: what does the
     site show today?
  Q: How would you compute "also bought"? A: count customers who bought both, normalise (cosine or lift),
     minimum support, top 50 per item, daily. H: picture the orders table: what would you count?
  Q: Why is a phone charger under every product? A: raw counts favour popular items; normalise by
     popularity. H: what does almost everyone buy?
  Q: Why not run the best model on all 10M items? A: 350B scorings a second. H: 20 microseconds x 10M?
  Q: Why is the two-tower model fast? A: independent towers: item vectors precomputed, ANN per request.
     H: what can you compute before the user arrives?
  Q: Why not use it as the ranker? A: no user x item crosses. H: can it learn "buys brand X only on sale"?
  Q: GBDT or a deep model first? A: GBDT (tabular, fast, easy to debug); deep later for IDs, sequences and
     scale. H: which would you debug faster on a Monday?
  Q: Click, cart, purchase: one softmax or three sigmoids? A: sigmoids, not exclusive. H: click AND buy?
Phase 5
  Q: What is precomputed, what is computed per request? A: item vectors, ANN index, also-bought lists,
     batch features / the user vector, ranking, re-ranking. H: what changes every second, what daily?
  Q: Walk one request with milliseconds. A: 10 + 25 + 5 + 15 + 35 + 5 + 5 ~= 100 ms; p99 200. H: start
     from 200 ms: which stage costs most?
  Q: What is training/serving skew? A: different feature values online and offline; one definition, log
     served features, monitor. H: same recipe, fresh versus canned tomatoes.
  Q: The ranker is slow? A: timeout -> cheap order or cached list -> best-sellers. H: a decent list or none?
  Q: How often do you retrain, and what stops a bad model? A: daily; validation gate, shadow, canary.
     H: how fast does the catalog change? who checks the new model?
Phase 6
  Q: Offline NDCG +3%, A/B flat: why? A: biased logs, leakage, skew, click labels, novelty, an
     underpowered test. H: whose choices produced the test data?
  Q: A/B split and length? A: by user, sized in advance, 1-2 weeks. H: model A at 9 a.m., model B at 9 p.m.?
  Q: How would you notice drift? A: feature PSI, prediction mean and calibration, segment metrics, alerts.
     H: what happens to your data in a festival-sale week?
  Q: A feedback loop here? A: popular items shown, clicked and trained on more; exploration, diversity,
     propensity weights. H: how does a never-shown item ever get a click?
  Q: A product listed an hour ago? A: content features in the item tower, new-arrivals quota, exploration
     slots. H: what do we know about it with zero clicks?
  Q: A first-time visitor? A: context best-sellers, then session neighbours. H: what do we know pre-login?
  Q: (eBay) How would you improve our recommender? A: diagnose by stage and segment, then hypotheses and
     A/B tests. H: where in the funnel would you look first?
  Q: (Meta) What changes for Instagram videos? A: labels (watch time, shares, skips), freshness, creator
     cold start, integrity. H: what is a good recommendation when watching costs nothing?
Phase 7
  Q: Present the whole design in three minutes, as in the interview. A: the order on board X.

==========================================================================================================
5. COMMON MISTAKES AND HOW REAL INTERVIEWERS REACT
==========================================================================================================
- A model before the objective and metrics ("I'd use a transformer") -> "What are you optimising? How
  will you know it worked?" Fix: goal -> ML task -> label -> metrics, one sentence each. The Amazon
  candidate jumped to FR/NFR without understanding the product, then had no path.
- No baseline -> "What would you ship in week one? What must your model beat?" Fix: best-sellers, then
  co-occurrence; every model is A/B-tested against the live system.
- One heavy model over all 10M items -> "How many items, requests per second, milliseconds?" Fix: the
  funnel with numbers per stage.
- The two-tower model as the final ranker -> "Where do user and item features interact?" (the LinkedIn
  feed rejection). Fix: two-tower retrieves; a ranker with crosses orders.
- Ignoring cold start -> "A product listed an hour ago? A first-time visitor?" Fix: content features,
  session signals, exploration slots, popularity by context.
- Offline metrics only -> "Did it make money? What got worse?" Fix: A/B by user, a primary metric,
  guardrails; offline is the filter, online is the judge.
- Accuracy on 99% negatives, or unseen items as negatives -> "Always predict no-click: 99% accurate?" /
  "Did they dislike it, or never see it?"
- Random splits, features from after the event -> "Offline AUC 0.95, online flat: why?" Fix: time split,
  point-in-time joins, logged features.
- Clicks as the only label -> clickbait and returns. Raw co-occurrence counts -> best-sellers in every
  list. Fix: a purchase-aware score; cosine or lift with minimum support.
- No position bias or feedback loops (L5) -> "Is your model good, or is it just slot 1?"
- A softmax over click / cart / purchase -> they are not mutually exclusive.
- No latency budget or fallbacks -> "The ranker is slow: does the page hang?"
- Fancy first (reinforcement learning, huge sequence models) before a simple working funnel -> they ask
  for the simple version; every improvement must be justified by numbers or metrics.
- The clock: 15 minutes of requirements in a 45-minute round, or none (the Amazon story); aim for ~5.

==========================================================================================================
6. WHAT AN L4 ANSWER COVERS VERSUS AN L5 ANSWER
==========================================================================================================
L4 (solid mid-level; the bar for Amazon SDE 2 and a mid-level LinkedIn ML engineer):
- Clarifies the product; states the ML task with a clear label; offline and online metrics and a
  guardrail; implicit versus explicit feedback; seen-not-clicked negatives; imbalance handled.
- A baseline (popularity, normalised co-occurrence) and the two-stage funnel with rough numbers; a GBDT
  ranker; knows what a two-tower model and ANN search do.
- A training pipeline (logs -> labels -> daily training -> validation -> deploy), a serving path with a
  latency budget, precompute versus online; cold-start basics; A/B basics.
- Needs prompting for position bias, skew, delayed labels and feedback loops.
L5 (senior; Atlassian-style depth and the LinkedIn hiring-manager bar; Meta's IC6 round is staff level):
- Drives the round and the clock; asks the questions that change the design (surfaces, objective, scale,
  latency, share of cold traffic); states assumptions.
- A multi-objective score with calibration and business weights (GMV versus margin versus retention).
- Several sources with quotas, each measured by recall; two-tower training (in-batch negatives, logQ);
  ANN choice and memory math; why the ranker needs crosses; sequence features.
- Data rigour: delayed labels, position and exposure bias with remedies, point-in-time joins, logged
  serving features, downsampling with recalibration, skew monitoring.
- Evaluation rigour: time split, counterfactual caveats, A/B sizing, SRM, novelty, interleaving,
  long-term holdouts, marketplace interference (buyers share stock, sellers see both arms).
- Operations: drift (PSI, calibration), per-segment dashboards, retraining cadence, rollback, fallbacks,
  cost (CPU versus GPU, caching).
- Product judgment: diversity, freshness, seller fairness, explanations, privacy (no sensitive attributes
  as features), and a diagnosis-first plan to improve an existing system (eBay).

==========================================================================================================
7. RECAP CHECKLIST (about 3 minutes) AND THE 45-MINUTE INTERVIEW SCRIPT
==========================================================================================================
He should say, in order, without notes:
  [ ] goal and ML task: purchases / GMV; P(click) x P(buy | click); scale and latency
  [ ] metrics: recall@k, NDCG@20 / AUC offline; purchases per user online; guardrails
  [ ] data: impression log + clicks + orders (24 h window); negatives; downsampling; four feature groups
  [ ] baselines: best-sellers, then normalised co-occurrence ("also bought")
  [ ] funnel: sources -> ~1,000 -> ranker -> 100 -> re-rank -> 20, with milliseconds per stage
  [ ] models: two-tower + ANN retrieve; GBDT then deep rank; why the two-tower does not rank
  [ ] training pipeline, feature store, training/serving skew
  [ ] serving: budget, caches, fallbacks; "also bought" precomputed daily
  [ ] cold start for users and items; exploration
  [ ] evaluation (time split, A/B by user, interleaving) and monitoring (drift, calibration, loops)
45-minute script: 0-5 clarify (surfaces, goal, scale, signals, latency); 5-10 ML task and metrics; 10-17
data, labels, features; 17-25 baseline and funnel with numbers; 25-32 training and serving; 32-40 two deep
dives (cold start, also-bought at scale, ranker biases, improving the system); 40-43 evaluation and
monitoring; 43-45 summary and questions.
30-minute SDE version (Amazon "also bought"): define it 4, similarity and baseline 6, pipeline and store
10, scale, freshness, caching 5, evaluation 3, wrap-up 2.
Board order: G (after his framing), M (his metrics), D (his data and features), A (after the 10M x 35k
arithmetic), CG (sources), RK (ranker), TR (training), SV (serving), EV (evaluation), CS (cold start and
loops), F (drill), X (after his recap)."""

CASES = [
    {"id": "G", "label": "From business goal to ML task (with clarifying questions and traffic numbers)",
     "expected": "",
     "catches": "Phase 2, around minutes 10-14: after Rahil has stated the business goal and tried to turn it "
                "into something a model can predict. Use it to fix the label (click x purchase), add the "
                "clarifying questions he skipped and check the back-of-the-envelope numbers.",
     "doc": """FROM BUSINESS GOAL TO ML TASK

Business goal     more purchases (GMV) from two widgets, without hurting the rest of the site
Surfaces          home page "Recommended for you": user -> 20 items (personalised)
                  product page "Customers who bought this also bought": item -> 10 items
Signals we have   views, clicks, add-to-carts, orders, returns (implicit); ratings are rare

ML task (pointwise learning to rank)
  For each (user, context) and each candidate item predict
    P(click | shown)   and   P(purchase | click)
  score = P(click) x P(purchase | click)  ~=  P(purchase | shown)
          (x price or margin if the goal is GMV or profit)
  Show the 20 items with the highest score.
  Why not clicks alone?     clickbait: odd photos and cheap gadgets get clicks, not sales
  Why not purchases alone?  ~1 purchase per 10,000 seen items: too sparse to learn from alone
  Other framings: pairwise ("A above B": BPR, RankNet), listwise (optimise NDCG: LambdaMART)

Clarifying questions, with the answers we use today
  Which surfaces?      home + product page       Logged-out visitors?  yes, ~30% of visits
  Goal?                purchases / GMV           Explicit ratings?     rare: use implicit data
  Catalog?             10M items, +100k a day    Prices and stock?     change every hour
  Users and traffic?   100M a day, 35k req/s     Latency?              under 200 ms at p99
  Running today?       best-sellers (baseline)   Hard rules?           no out-of-stock, no adult

Back-of-the-envelope
  1B requests a day / 86,400 s ~= 11.6k req/s average; ~3x at peak ~= 35k req/s
  20 items per response, ~10 actually seen    -> 10B seen impressions a day
  CTR ~1%                                     -> 100M clicks a day
  ~1% of clicks lead to a purchase            -> ~1M purchases a day (~20% of the 5M orders)

Two sub-problems
  retrieval: find ~1,000 promising items out of 10M, fast    (optimise RECALL)
  ranking:   order those ~1,000 precisely                    (optimise PRECISION at the top)

Write in the doc: "Rank items per user and page by P(click) x P(buy | click); two stages
(retrieve, then rank); offline recall@k and NDCG@20; online purchases / GMV per user."""},
    {"id": "M", "label": "Metrics table: offline (precision, recall, NDCG, AUC) and online (CTR, conversion, "
                         "revenue, guardrails)", "expected": "",
     "catches": "Phase 2, around minutes 15-20: after Rahil has proposed his own offline and online metrics. "
                "Use it to define precision, recall, NDCG and AUC exactly (walk the NDCG example out loud), "
                "and to add the guardrails he missed.",
     "doc": """METRICS: OFFLINE (before launch) AND ONLINE (in the A/B test)

Offline: computed on a LATER held-out day (train on days 1-28, test on day 30)
Metric        Definition (k = length of the list)                    Used for
------------  -----------------------------------------------------  ---------------------
Recall@k      relevant items in the top k / all relevant items       retrieval: did the
                                                                     bought item make the
                                                                     top 1,000?
Precision@k   relevant items in the top k / k                        the final 20
Hit rate@k    share of users with >= 1 relevant item in the top k    "also bought" lists
NDCG@k        DCG = sum over positions i of rel_i / log2(i + 1);     order of the ranked
              NDCG = DCG / DCG of the ideal order (0 to 1)           list
AUC           P(a random positive scores above a random negative)    ranker (0.5 = random)
Log loss      -[y log p + (1 - y) log(1 - p)], averaged              ranker probabilities
Calibration   mean predicted p / observed rate (want ~1.0)           scores we multiply
Coverage      share of the catalog recommended at least once         long tail, sellers

NDCG@3 example, binary relevance, relevant items at positions 1 and 3:
  DCG  = 1/log2(2) + 1/log2(4) = 1 + 0.5  = 1.5
  IDCG = 1/log2(2) + 1/log2(3) = 1 + 0.63 = 1.63   (both relevant items at the top)
  NDCG@3 = 1.5 / 1.63 = 0.92

Online: per user, control versus treatment
  Primary       purchases per user (or GMV per user): the business goal
  Diagnostic    widget CTR = clicks / impressions, add-to-cart rate,
                conversion = orders / clicks, share of orders touched by the widget
  Guardrails    page latency p99, error rate, return and cancel rate,
  (must not     TOTAL site revenue (the widget must not just steal sales from search),
  get worse)    catalog coverage and seller fairness, complaints
  Long term     30-day repeat purchases; a small holdout without personalisation

Why both: offline metrics are cheap and fast, but they are computed on logs of what the OLD
system chose to show (biased), so gains often shrink online. Offline = the filter that picks
what to test; the A/B test = the judge of the business goal."""},
    {"id": "D", "label": "Data sources, labels and features table", "expected": "",
     "catches": "Phase 3, around minutes 30-38: after Rahil has listed data sources, labels and features "
                "himself. Use it for negatives (seen but not clicked), delayed labels, imbalance and "
                "downsampling, the four feature groups with their freshness, and leakage.",
     "doc": """DATA, LABELS AND FEATURES

Sources (joined by user_id, item_id, request_id)
  impression log  what we showed: request_id, user, items, positions, page, model version,
                  scores, the features used (we must build this log ourselves)
  click stream    views, clicks, add-to-carts, dwell time (app and web events -> Kafka)
  orders          purchases, cancellations, returns (order DB -> change data capture)
  catalog         title, category, brand, price, images, seller, stock (changes hourly)
  users           account age, location, device, search queries, a few reviews

Labels (implicit feedback)
  Event             Signal      Per day        Note
  seen impression   context     ~10B           a negative only if it was really on screen
  click             weak +      ~100M (1%)     plentiful, noisy, clickbait-prone
  add-to-cart       medium +    ~10M
  purchase          strong +    ~1M            arrives hours later: 24 h attribution window
  return            negative    weeks later    bought it, did not like it
  Ranker negatives: shown and seen but not clicked. Never shown != disliked.
  Imbalance: ~99% negatives -> keep all positives + 1% of negatives (w = 0.01)
    ~100M + ~100M = ~200M rows a day x ~1 KB = ~200 GB a day; 30 days ~= 6B rows
    correct the output: p_true = p / (p + (1 - p) / w); a balanced 0.5 -> ~1% real CTR
  Not accuracy: "nobody ever clicks" is 99% accurate and useless. Use AUC and log loss.

Features
  Group    Examples                                                        Refresh
  -------  --------------------------------------------------------------  ------------
  User     user ID embedding, account age, country, device, orders in      daily
           30 days, top categories, usual price, last 50 items viewed      + streaming
  Item     item ID embedding, category, brand, price, rating and count,    daily
           age, seller rating, sales in 24 h, CTR in 7 days, title and     + hourly
           image embeddings, in stock                                      + real time
  Context  page (home / product), anchor item, hour, weekday, device,      per request
           location, items clicked in this session
  Cross    user's clicks in this item's category, price / usual price,     per request
           viewed it before, co-purchase score with the anchor or recent
           items, two-tower score (user vector . item vector)

Leakage traps: features computed AFTER the impression (a daily total that includes the
click being predicted), random train/test splits. Fixes: point-in-time joins (each value
as of the impression time) and a time-based split."""},
    {"id": "A", "label": "Two-stage architecture: candidate generation, ranking, re-ranking, with numbers",
     "expected": "",
     "catches": "Phase 4, around minutes 45-50: after Rahil has proposed a baseline and worked out (10M items "
                "x 35k requests per second) why one heavy model cannot score every item. Use it to name the "
                "three stages and the numbers per stage.",
     "doc": """TWO-STAGE (FUNNEL) ARCHITECTURE: one home-page request (~35k of these per second at peak)

   10,000,000 items in the catalog
        |
        v
 +-- 1. CANDIDATE GENERATION (retrieval) ------------------------------- ~25 ms --+
 |  cheap, high recall; several sources in parallel, each with a quota            |
 |    two-tower model + ANN index: items nearest to the user vector      500      |
 |    item-to-item "also bought / viewed" of the last 5 items            300      |
 |    trending and best-sellers in the user's top categories             150      |
 |    new arrivals (exploration for items with no history)                50      |
 +--------------------------------------------------------------------------------+
        |  merge, dedupe, filter (out of stock, already bought, blocked)  ~5 ms
        v
   ~1,000 candidates
        |
        v
 +-- 2. RANKING -------------------------------------------------------- ~35 ms --+
 |  heavy model (GBDT first, then a deep model) on user, item, context and cross  |
 |  features: P(click) and P(purchase | click) for all ~1,000 in one batch        |
 +--------------------------------------------------------------------------------+
        |  top ~100 by score
        v
 +-- 3. RE-RANKING ------------------------------------------------------ ~5 ms --+
 |  diversity (max 3 per category), no near-duplicates, 1-2 exploration slots     |
 |  for new items, business and policy rules                                      |
 +--------------------------------------------------------------------------------+
        |
        v
   20 items returned (~10 seen) -> impressions logged with request_id for training

Why two stages? Score every item with the heavy model:
   10M items x 35k req/s  = 350 billion scorings per second: impossible
   1,000 x 35k req/s      = 35 million per second: affordable (tens of machines or GPUs)
Retrieval is judged by RECALL (never lose good items), ranking by PRECISION at the top.

Product page "also bought": the anchor item drives retrieval (its precomputed list of 50);
a light personal ranker picks the final 10. The same funnel, smaller."""},
    {"id": "CG", "label": "Candidate generation methods compared (popularity, co-occurrence, CF, MF, two-tower, "
                          "content) and ANN search", "expected": "",
     "catches": "Phase 4, around minutes 48-55, when choosing candidate sources; and in the Amazon 'also "
                "bought' deep dive for the similarity formulas and the worked example. Let him propose "
                "co-occurrence and spot the popularity problem first.",
     "doc": """CANDIDATE GENERATION: METHODS COMPARED

Method                How it works                             Strong at          Weak at
--------------------  ---------------------------------------  -----------------  ---------------
Popularity, trending  best-sellers per category / country,     new users, cheap,  not personal,
                      last 1-7 days                            the baseline       rich get richer
Item-to-item          customers who bought A also bought B;    product pages,     new items,
co-occurrence         normalised counts, top 50 per item,      explainable,       popular bias
                      precomputed daily                        cheap to serve
User-based CF         similar users -> their items             small sites        100M users
Matrix factorisation  R (users x items) ~= U x V^T, 64 hidden  dense taste        IDs only: no
(implicit ALS)        "taste dials" per user and per item      signal             cold start
Two-tower + ANN       user tower . item tower (dot product);   personal; uses     no user x item
                      item vectors precomputed, ANN per query  content, session   crosses
Content-based         similar title, image, category, brand    new items          more of the same

"Also bought" similarity for items A and B (n = number of customers who bought them)
  P(B | A) = n(A,B) / n(A)                favours best-sellers: everyone buys B
  cosine   = n(A,B) / sqrt(n(A) x n(B))   classic item-to-item CF (Amazon, 2003)
  lift     = P(A,B) / (P(A) x P(B))       observed / expected by chance (> 1 = related)
  + at least ~5 shared buyers; drop variants of A (sizes, colours); down-weight heavy buyers
  Example: 1M customers; n(A) = 1,000, n(B) = 2,000, n(A,B) = 100
    P(B | A) = 100 / 1,000 = 0.1        cosine = 100 / sqrt(1,000 x 2,000) = 0.071
    lift = (100 / 1M) / ((1,000 / 1M) x (2,000 / 1M)) = 100 x 1M / (1,000 x 2,000) = 50

Two-tower training: positives = (user, item clicked or bought); negatives = the other items in
the same batch (in-batch negatives, with the logQ popularity correction) + random items; the
softmax loss pulls each user vector toward the chosen items and away from the rest.

ANN (approximate nearest neighbour) search over 10M item vectors of 64 floats
  exact: 640M multiply-adds and 2.6 GB read per query (~0.1 s): too slow at 35k req/s
  HNSW (graph), IVF (search only the nearest k-means clusters), PQ (compressed vectors)
  FAISS, ScaNN, HNSWlib: a few ms for ~95% of the true top 500
  memory: 10M x 64 x 4 B = 2.6 GB + ~1.3 GB of graph links -> fits in RAM; ~10 replicas

Run several sources in parallel, each with a quota; measure each by recall@k of next-day
purchases and by its share of final clicks."""},
    {"id": "RK", "label": "Ranking model and features (baseline, GBDT, deep model, heads, position bias)",
     "expected": "",
     "catches": "Phase 4, around minutes 55-60: after Rahil has chosen a ranking model and listed features. "
                "Use it for GBDT versus deep models, one sigmoid head per outcome, calibration, position "
                "bias, and why a two-tower model is not a ranker (the LinkedIn feed lesson).",
     "doc": """RANKING: MODEL AND FEATURES (scores the ~1,000 candidates of one request)

Step 0  baselines to beat: best-sellers, then the co-occurrence score
Step 1  logistic regression on hand-made features and crosses: fast, explainable
Step 2  GBDT (gradient boosted decision trees: LightGBM / XGBoost), ~500 shallow trees,
        each new tree corrects the errors of the trees before it
        + strong on tabular features, little tuning, fast on CPU, feature importance
        - weak with millions of raw IDs and with text; crosses still hand-made
Step 3  deep ranking model (Wide & Deep, DCN, DLRM style)
          sparse IDs (user, item, category, brand) -> embedding tables
          dense features (price, counts, CTRs)      -> normalised numbers
          interactions: cross layers or dot products between embeddings
          recent behaviour: attention over the last 50 items, keyed by the candidate (DIN)
          -> MLP -> heads P(click), P(add-to-cart), P(purchase): one SIGMOID each
             (a user can click AND buy: the outcomes are not exclusive, so no softmax)
        + learns its own crosses, uses IDs and sequences, warm-starts from yesterday
        - needs GPUs, more data and more care to debug

Final score (pointwise): P(click) x P(purchase | click)   [x price or margin for GMV]
  each head trained with log loss on logged impressions (the purchase head on clicked rows)
  calibrated, because we multiply probabilities and compare them across items

Why not reuse the two-tower model as the ranker? User and item meet only in one final dot
product, so it cannot learn "this user buys this brand only on discount". Good enough to
fetch 1,000 out of 10M, too coarse to order the top 20. (A LinkedIn candidate who ranked a
feed with a two-tower model named this as his mistake in a rejected loop.)

Position bias: the slot an item was shown in biases its click label
  training: add the position as a feature (or weight clicks by 1 / P(seen at that slot))
  serving:  give every candidate the same position value (say slot 1)

Strongest features, usually: user-category affinity, recent item CTR and sales, price
versus the user's usual price, co-purchase score with the anchor or recent items,
two-tower score, item age, seller rating.

Cost: 1,000 candidates x 35k req/s = 35M scorings/s. GBDT at ~10-50 microseconds per item
per core -> 350-1,750 cores. Deep model: one GPU batch of 1,000 per request, ~10-20 ms."""},
    {"id": "TR", "label": "Training pipeline and feature store (labels, point-in-time joins, validation gate, "
                          "skew)", "expected": "",
     "catches": "Phase 5, around minutes 62-72: after Rahil has described how logs become a trained, deployed "
                "model. Use it for the label join, point-in-time joins, downsampling, the validation gate, "
                "the feature store and training/serving skew.",
     "doc": """TRAINING PIPELINE AND FEATURE STORE

 app / web events ---+
 order DB (CDC) -----+--> [ Kafka ] --+--> [ Flink, streaming ] ---> [ ONLINE feature store ]
 impression logs ----+                |    session clicks, item         latest value per key,
                                      |    CTR last hour, stock         Redis / Cassandra
                                      v
                 [ Data lake: Parquet on S3 / HDFS ] --> [ Spark, daily ] --> batch features
                                      |                                       into BOTH stores
                                      v
                 [ OFFLINE feature store: the full history of every feature ]
                                      |
  1. LABEL JOIN      impressions + clicks + orders within 24 h, by request_id and item_id
  2. POINT-IN-TIME   each feature's value AS OF the impression time (no future leakage)
  3. DOWNSAMPLE      all positives + 1% of negatives -> ~200M rows a day
                                      |
                                      v
  4. TRAIN           ranker daily: GBDT on CPU, or the deep model warm-started on GPU
                     (last 30 days); two-tower daily or weekly; co-occurrence lists daily
                                      |
                                      v
  5. VALIDATE        automatic gate: beats the live model on the newest held-out day (AUC,
                     NDCG, calibration) overall AND per segment (new users, new items, country)
                                      |
                                      v
  6. REGISTRY        versioned model -> shadow -> canary 1% -> A/B -> 100%; one-click rollback
  7. BATCH OUTPUTS   item tower -> 10M item vectors -> new ANN index daily (+ new items every
                     ~15 min); "also bought" top-50 lists -> KV store

FEATURE STORE: one definition per feature, served two ways
  offline store: full history, point-in-time correct, for training
  online store:  latest values, ~5-10 ms batch reads, for serving
TRAINING/SERVING SKEW: the model sees different feature values online than in training (two
  code paths, different freshness, different defaults for missing values), so offline gains
  vanish. Fix: shared definitions; log the features used at serving and train on those logs;
  compare online and offline feature distributions every day."""},
    {"id": "SV", "label": "Serving path, latency budget per stage, fallbacks and the 'also bought' pipeline",
     "expected": "",
     "catches": "Phase 5, around minutes 72-85: after Rahil has walked one home-page request with his own "
                "latency budget. Use it for the per-stage milliseconds, timeouts and fallbacks, precompute "
                "versus online, and the Amazon 'also bought' batch pipeline.",
     "doc": """SERVING PATH AND LATENCY BUDGET (home page; p99 under 200 ms, typical ~100 ms)

 client -> [ API gateway ] -> [ Recommendation service: stateless orchestrator ]
   1. user and session features from the online feature store ................. 10 ms
   2. candidate sources IN PARALLEL, each with its own timeout .................. 25 ms
        user tower -> user vector (3 ms) -> [ ANN service ] top 500 (5 ms)
        [ co-occurrence KV store ] lists of the last 5 items viewed or bought
        [ trending cache ] by category and country       [ new-arrivals pool ]
   3. merge, dedupe, filter (stock, already bought, policy) ...................... 5 ms
   4. features of ~1,000 candidates (batch read; hot items cached in memory) .... 15 ms
   5. [ ranking service ]: GBDT on CPU or deep model on GPU, one batch .......... 35 ms
   6. re-rank: diversity, rules, exploration slots ................................ 5 ms
   7. respond; log impressions (request_id, items, positions, features) async ... 5 ms
                                                                     total ~100 ms

Fallbacks: never an empty widget
  a source is slow   -> skip it, merge the others
  ranking is slow    -> order the candidates by a cheap score (two-tower or co-occurrence)
  service is down    -> the user's last cached list, then best-sellers

"Also bought" on product pages: precomputed (the Amazon round)
  orders -> [ Kafka, keyed by customer ID ] -+-> [ Spark, daily: pairs -> counts -> cosine
                                             |     or lift -> top 50 per item ] --+
                                             +-> [ Flink: pairs from the last     |
                                                   hours, new + trending items ] -+
                                                                                  v
  [ API + cache / CDN ] <-- [ KV store: item_id -> list of (item_id, score) ] <---+
  serve: drop out-of-stock, variants of the anchor, items already bought -> top 10

Precompute what is slow and stable: item vectors, ANN index, also-bought lists.
Compute per request what depends on the moment: user vector, ranking, re-ranking.

Numbers
  35k req/s x ~1,000 candidates = 35M scorings and feature reads per second
  ANN: ~4 GB per replica (vectors + graph), ~5k req/s each -> ~10 replicas with headroom
  also-bought store: 10M items x 50 x 12 B = 6 GB; item features: 10M x 1 KB = 10 GB
  result cache: each user's list for ~5 minutes (refreshes, the back button)"""},
    {"id": "EV", "label": "Offline evaluation and the A/B test plan (sample size, guardrails, interleaving)",
     "expected": "",
     "catches": "Phase 6, around minutes 85-92: after Rahil has proposed how to evaluate offline and how to "
                "run the A/B test. Use it for the time split, the sample-size arithmetic, guardrails, "
                "interleaving and holdouts (eBay's metrics, A/B testing and guardrails round).",
     "doc": """OFFLINE EVALUATION AND A/B TEST PLAN

Offline (every new model, automatically)
  Split by TIME: train days 1-28, validate day 29, test day 30 (never a random split)
  Retrieval: recall@1000 = share of next-day clicked / bought items that the sources found
  Ranking:   AUC, log loss, NDCG@20 on the test day; calibration (predicted / actual ~1.0)
  Slices:    new users, new items, long-tail categories, mobile versus web, countries
  Sanity:    coverage, diversity, model latency, feature importance
  Caveat:    the logs only hold what the OLD model chose to show, so offline numbers favour
             models that imitate it. Use propensity weights, interleaving or an A/B test.

Online A/B test
  Unit         the user (not the request): one user sees one version for the whole test
  Ramp         1% -> 5% -> 50%; control = the live system, treatment = the new one
  Primary      purchases per user (or GMV per user), chosen before the test starts
  Diagnostics  widget CTR, add-to-cart rate, conversion, coverage
  Guardrails   latency p99, errors, returns, TOTAL site revenue, complaints
  Duration     at least 1-2 full weeks (weekday and weekend cycles, novelty effect)
  Sample size  n per arm ~= 16 x variance / (smallest effect worth detecting)^2
               (alpha 0.05, power 80%). Conversion 5%, detect +0.1 point (5.0 -> 5.1%):
               variance = 0.05 x 0.95 = 0.0475 -> 16 x 0.0475 / 0.001^2 = ~760k per arm
  Checks       A/A test first; sample ratio mismatch (is 50/50 really 50/50?); no peeking
               (or a sequential test); one pre-registered primary metric
  Decide       ship if the primary metric rises significantly and no guardrail drops

Interleaving (faster for comparing rankers): merge the lists of A and B for the same user,
alternating picks (team draft); credit each click to the model that contributed the item.
Needs far fewer users than an A/B test (Netflix reports ~100x), then confirm the winner in
an A/B test on business metrics.

Long-term holdout: ~1% of users stay on the old system for months, to measure long-term
value (retention, repeat purchases) and to catch slow feedback-loop effects.
Marketplace caveat (L5): buyers in both arms compete for the same stock and sellers see
both arms; for seller-side changes, randomise by seller or by region."""},
    {"id": "CS", "label": "Cold start (new users, new items) and feedback loops (popularity, position, "
                          "exposure bias)", "expected": "",
     "catches": "Phase 6, the cold-start and feedback-loop deep dive (around minutes 92-100), from the LinkedIn "
                "AI system design round: after Rahil has answered 'a product listed an hour ago, and a "
                "first-time visitor: what happens?' himself.",
     "doc": """COLD START AND FEEDBACK LOOPS

New USER (no history; ~30% of visits are logged out)
  - context priors: best-sellers by country, device, hour, traffic source (ad, search)
  - session first: after 1-2 clicks, the "also viewed / bought" neighbours of those items
  - a user tower fed with context and session features only (no user ID needed)
  - onboarding: pick a few interests (common for video and news apps)
  - explore: a bandit over popular categories learns quickly which ones work
New ITEM (~100k a day; no clicks, no co-purchases)
  - content features in the item tower: title text, image, category, brand, price
    -> the item gets a vector on day one and can be retrieved
  - borrow: start from the average vector of similar items (same category and brand)
  - exploration slots: 1-2 of the 20 positions (or ~5% of traffic) for new items, picked
    by a bandit (Thompson sampling or UCB) until a few hundred impressions exist
  - a "new arrivals" candidate source with its own quota
New PLATFORM (no logs yet): rules, popularity and content similarity first; log everything.
Sparse data: 100M users x 10M items = 10^15 cells, ~10^10 interactions: ~0.001% filled.
  Pool signals (views, carts, purchases with weights); share statistics up the category tree.

FEEDBACK LOOPS: the model shapes the data it learns from
  popularity bias   shown more -> clicked more -> shown even more; the long tail starves
  position bias     slot 1 is clicked because it is slot 1, not because it is best
  exposure bias     never shown = never clicked = looks bad forever
Fixes
  - position as a training feature, one constant value at serving; or weight clicks by
    1 / P(seen at that slot) (inverse propensity), measured with a little randomisation
  - exploration traffic (epsilon-greedy, bandits), logging each item's chance of being
    shown so training can correct for it
  - popularity correction: logQ in two-tower training, cosine / lift for co-occurrence
  - diversity in re-ranking, MMR: repeatedly pick the item that maximises
      lambda x relevance - (1 - lambda) x (max similarity to the items already picked)
    or simple caps: at most 3 per category and 2 per seller in the top 20
  - freshness: boost new items, decay old counts (half-life of 7-30 days)
  - watch: coverage, exposure share of the top 1% of items, long-tail click share"""},
    {"id": "F", "label": "Real rounds and follow-ups with company and month, plus a drill", "expected": "",
     "catches": "Phase 6, around minutes 100-105, as a rapid-fire drill: ask each drill question aloud and let "
                "him answer in one or two sentences. Paste it earlier if he asks what interviewers actually "
                "asked.",
     "doc": """REAL ROUNDS AND WHAT THEY PROBED (LeetCode interview reports, Dec 2025 - Jun 2026)

Amazon SDE 2, system design round (loop Jan 2026, reported Mar 2026):
  - "Design 'People who bought this also bought that'", from order history.
  - Probed: associations from orders; order events -> aggregation -> recommendation store
    -> API; precomputation, caching, scalable storage (NoSQL / Elasticsearch).
  - His regret: jumped straight to FR/NFR without understanding the problem, then had no
    clear path and could not use the hints. Rejected.
eBay Data Science, managerial round (Jun 2026):
  - "How can you improve [the] recommendation system?" (with SQL and product questions)
  - Same loop: a round on evaluation metrics, A/B testing and guardrail metrics.
LinkedIn ML Engineer, AI system design round (Dec 2025):
  - "Cold-start recommender system": data preparation and pipelines, feature engineering,
    sparse / implicit data, model training, candidate generation.
LinkedIn ML Engineer, hiring manager round (Dec 2025):
  - behavioural + a project deep dive, then a recommendation and ranking system.
Meta IC6 MLE (Dec 2025): "Design a video recommendation system for Instagram."
Atlassian MLE P40 (Jan 2026): a recommendation design with many side questions on each
  component to test depth. Offer.
Related: Amazon SDE II (L5) HLD (Jun 2026): async backend for an "also bought" tracking
  platform (queue partitioning, Redis Cluster caching). Amazon SDE2 HLD (Jun 2026): Prime
  Video titles ordered by popularity and other rankings. LinkedIn feed ranker (Dec 2025):
  the candidate blamed his rejection on using a two-tower model as the ranker.

Drill: answer each in one or two sentences
   1. What exactly does "also bought" mean, and how do you compute it for 10M items?
   2. Why does raw co-occurrence put a phone charger under every product? The fix?
   3. A first-time visitor opens the home page: what do they see, how fast does it adapt?
   4. A product was listed an hour ago: how can it ever be recommended?
   5. Your labels are clicks: what goes wrong, and what do you use instead?
   6. Why two stages? Why not one big model over all items?
   7. Why is a two-tower model a retriever and not a ranker?
   8. How would you improve our existing recommender? Where do you look first?
   9. Offline NDCG is up 3%, the A/B test is flat: give three possible reasons.
  10. Instagram videos instead of products: what changes?"""},
    {"id": "X", "label": "3-minute recap and the 45-minute interview script", "expected": "",
     "catches": "Phase 7 (around minutes 108-115): after Rahil has presented his own three-minute recap. "
                "Compare with his version, then go through the 45-minute script and the 30-minute Amazon "
                "SDE version.",
     "doc": """3-MINUTE RECAP (say it in this order)

1. Goal and task: more purchases / GMV from the home and product pages; rank items by
   P(click) x P(purchase | click); implicit feedback; 100M users, 10M items, 35k req/s.
2. Metrics: offline recall@k (retrieval) and NDCG@20 / AUC / calibration (ranking); online
   purchases and GMV per user; guardrails latency, returns, total revenue, coverage.
3. Data: impression log joined to clicks and orders (24 h window); negatives = seen, not
   clicked; downsample + recalibrate; user / item / context / cross features; no leakage.
4. Baselines: best-sellers, then normalised co-occurrence ("also bought", cosine or lift).
5. Funnel: two-tower ANN + co-occurrence + trending + new -> ~1,000; GBDT, then a deep
   multi-head ranker -> top 100; re-rank for diversity, rules and exploration -> 20.
6. Training: logs -> label and point-in-time joins -> daily training -> validation gate ->
   registry -> shadow, canary, A/B. A feature store against training/serving skew.
7. Serving: ~100 ms (features 10, candidates 25, filter 5, hydrate 15, rank 35, re-rank 5,
   respond 5); "also bought" precomputed daily; fallbacks to cached lists, best-sellers.
8. Cold start: context, session, content features, exploration slots.
9. Evaluation and monitoring: time split, A/B by user with guardrails, interleaving;
   drift, calibration, per-segment metrics, feedback loops, daily retraining.

45-MINUTE INTERVIEW SCRIPT
  00-05  Clarify: surfaces, goal, users / items / traffic, feedback signals, latency, cold
         start. Say the business goal and the ML task in one sentence each.
  05-10  Metrics: offline per stage, online primary, guardrails.
  10-17  Data: sources, labels, negatives, imbalance, four feature groups, leakage.
  17-25  Baseline, then the funnel with numbers per stage; the model at each stage.
  25-32  Training pipeline, feature store, serving path and latency budget.
  32-40  Deep dives (let the interviewer pick): cold start; "also bought" at scale;
         ranking model and position bias; improving an existing system.
  40-43  Evaluation (offline, A/B, interleaving) and monitoring (drift, loops, retraining).
  43-45  Summary and your questions.

30-MINUTE SDE VERSION (the Amazon "also bought" round): define "also bought" 4, similarity
and baseline 6, pipeline and store 10, scale, freshness and caching 5, evaluation 3, wrap 2."""},
]

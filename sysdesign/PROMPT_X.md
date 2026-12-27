You are extracting SYSTEM DESIGN, LOW-LEVEL DESIGN, ML SYSTEM DESIGN and GenAI/LLM interview questions from LeetCode
Discuss interview-experience posts (last 6 months; companies such as Google, Amazon, Meta, Apple, Microsoft, Uber,
PhonePe, Flipkart, Atlassian, Salesforce, Adobe, LinkedIn, Walmart, Swiggy, Zomato, Razorpay, CRED, Stripe, Airbnb,
Databricks, Rippling, OpenAI, Anthropic).

INPUT FILE: <repo>/sysdesign/work/batch_x01.jsonl
One JSON object per line: {"id", "date", "companies", "title", "text"}. Read the WHOLE file with the view tool, using
view_range in chunks of about 10 lines (lines are long). Do not skip posts.

TASK: for EVERY post, list each distinct design or AI question the author says was asked in an interview round:
- HLD: high-level / distributed system design ("Design WhatsApp", "design a payment system", "scale X").
- LLD: low-level design, object-oriented design, machine coding ("design a parking lot", "implement Splitwise",
  "design classes for ...", "machine coding round: build ..."). Include design-pattern and concurrency design rounds.
- MLSD: machine learning system design ("design a recommendation system", "fraud detection model end to end").
- GenAI: LLM / GenAI system design ("design a RAG chatbot", "LLM serving at scale", "design an AI agent").
- Concepts: theory questions asked in those rounds that are worth learning (CAP theorem, consistent hashing, Kafka
  internals, database indexing, transformers/attention, embeddings, fine-tuning vs RAG). Group a post's concept
  questions of one area into one entry.
IMPORTANT: if the post is not a report of the author's own interview rounds (for example a preparation guide, a
list of questions to study, advice, or a summary of what companies "expect"), output an empty list for it.
SKIP: pure DSA/coding questions (unless the round was explicitly a machine-coding/LLD round), behavioural /
leadership-principles questions, recruiter/process/compensation talk, generic advice, things the author only studied.
A post with no design/AI question gets an empty list.

For each question output an object:
- "track": "HLD", "LLD", "MLSD", "GenAI" or "Concepts".
- "topic": a short canonical name. Use EXACTLY one of these when it fits, otherwise write a new short name in the same
  style ("Design <thing>"):
  HLD: Design a URL shortener | Design a rate limiter | Design a distributed cache | Design a key-value store |
  Design a unique ID generator | Design a notification system | Design a chat app (WhatsApp) | Design a news feed |
  Design search autocomplete | Design a web crawler | Design a search engine | Design video streaming (YouTube/Netflix) |
  Design music streaming (Spotify) | Design photo sharing (Instagram) | Design file storage and sync (Dropbox) |
  Design a collaborative editor (Google Docs) | Design ride hailing (Uber) | Design food delivery (Swiggy/Zomato) |
  Design an e-commerce platform (Amazon) | Design ticket booking (BookMyShow) | Design hotel booking (Airbnb) |
  Design a payment system | Design a digital wallet and ledger | Design UPI payments | Design a stock exchange |
  Design ad click aggregation | Design a metrics and logging system | Design a distributed job scheduler |
  Design a message queue (Kafka) | Design a leaderboard | Design proximity search (nearby places) |
  Design maps and ETA | Design top-K trending | Design a distributed counter (likes/views) | Design an email system |
  Design a calendar and meeting scheduler | Design an online judge (LeetCode) | Design an API gateway |
  Design authentication and SSO | Design a feature flag service | Design a CDN | Design a distributed lock |
  Design inventory management | Design delivery tracking | Design coupons and offers | Design live streaming |
  Design video conferencing | Design a price alert system | Design a parking system (HLD) | Design a URL/web cache
  LLD: Design a parking lot | Design an elevator system | Design Splitwise | Design snake and ladder |
  Design tic-tac-toe | Design chess | Design a vending machine | Design an ATM | Design movie ticket booking (LLD) |
  Design a library management system | Design a hotel management system | Design cab booking (LLD) |
  Design food ordering (LLD) | Design a shopping cart (LLD) | Design inventory management (LLD) |
  Design a rate limiter (LLD) | Design an LRU/LFU cache (LLD) | Design an in-memory key-value store with TTL |
  Design a logging framework | Design a pub-sub system (LLD) | Design a task scheduler (LLD) |
  Design a notification service (LLD) | Design an in-memory file system | Design a text editor with undo/redo |
  Design a meeting room booking system | Design a payment wallet (LLD) | Design an order book (LLD) |
  Design a card game | Design car rental | Design an online auction | Design a social network (LLD) |
  Design a rule engine | Design a workflow engine | Design a thread pool / blocking queue / producer-consumer
  MLSD: Design a recommendation system | Design search ranking | Design ads click-through prediction |
  Design fraud detection | Design spam and abuse detection | Design content moderation | Design ETA prediction |
  Design dynamic pricing | Design notification personalization | Design visual search | Design people you may know
  GenAI: Design a RAG document chatbot | Design a customer support AI agent | Design a coding assistant |
  Design LLM serving at scale | Design semantic search with embeddings | Design an AI agent with tools |
  Design an LLM evaluation system | Design LLM guardrails | Design a fine-tuning pipeline | Design an LLM gateway |
  Design text-to-SQL
  Concepts: Distributed systems concepts | Databases and storage concepts | Caching concepts | Messaging and
  streaming concepts | Networking and API concepts | Concurrency concepts | OOP and design pattern concepts |
  ML fundamentals | LLM and transformer concepts | RAG and retrieval concepts
- "q": one sentence (max 30 words) in your own words: what exactly was asked, with the company-specific twist
  (for example "Design PhonePe's UPI payment flow with retries and idempotency").
- "details": requirements, constraints or scale the interviewer gave (max 50 words), or null.
- "focus": up to 8 short phrases: what the interviewer probed or the author says mattered (for example "idempotency
  keys", "geohash", "sharding by user ID", "strategy pattern", "thread safety", "chunking strategy").
- "follow_ups": up to 5 short follow-up questions that were asked, or [].
- "company": the company that ACTUALLY asked it in that round, exactly as the post says, even if it is not in the post's
  "companies" list (for example Teradata, DE Shaw, eBay, Observe.ai, Tekion). These posts describe several companies:
  read carefully which round belonged to which company. Never guess; if the company of a round is unclear, use null.
- "level": the level/role as written (SDE2, L5, E4, SMTS, Senior, Staff, ML Engineer, ...) or null.
- "round": "screen", "onsite", "machine-coding" or "other".
- "difficulty": "E" (one service, classic), "M" (several components, moderate scale) or "H" (complex distributed,
  strict consistency or very large scale).

OUTPUT: write a JSON array to <repo>/sysdesign/work/result_x01.json with exactly one object
per input post, in input order: {"id": <id exactly as in input>, "questions": [ ... ]}.
Write it with a small python3 script or the create tool, then validate:
python3 -c "import json;d=json.load(open('<repo>/sysdesign/work/result_x01.json'));print(len(d))"
The printed count must equal the number of lines in the batch file (wc -l).
Rules: no internet or browser use; do not modify any other file. Final reply: just "posts=<n> questions=<m>".

# Design a rate limiter: study notes (sample)

Sample notes used by the automated tests · Day 1 of 30 (HLD) · about 60 of 120 minutes.

How this session worked: **a real-world scenario first → your opinion → then one point at a time, with simple examples.**

---

## The question

**Prompt.** Public REST APIs go through an API gateway that runs on many servers. Design a rate limiter for it.

- Limits differ by plan, API key and endpoint.
- Operators change limits without a redeploy.
- Throttled clients learn when they may retry.
- Scale: about 1M requests/s at peak, and 2-3x that when a big sale opens.

## The design, step by step

### Step 1. Requirements

- **Functional:** allow or reject each request; rules per key and endpoint; a `Retry-After` header on HTTP 429.
- **Non-functional:** adds under 1 ms per request; keeps working if the counter store is slow (fail open); counts are shared by every gateway.

### Step 2. Where the limiter sits

Inside the API gateway, before the request reaches any service. Example: the gateway checks `key=abc, endpoint=/search` and answers 429 itself, so the search service never sees the extra load.

### Step 3. Which algorithm

| Algorithm | How it counts | Good for | Watch out for |
|---|---|---|---|
| Fixed window | one counter per minute | simple dashboards | a burst at the window edge doubles the rate |
| Sliding window | weighted current + previous window | smooth limits | two counters per key |
| Token bucket | tokens refill at a steady rate | allowing short bursts | two values per key (tokens, last refill) |

We picked the **token bucket**: a sale opening is a short burst, and the bucket allows it up to its size.

### Step 4. One shared counter in Redis (board 1)

80 gateways each counting alone would let a user send 80 times the limit. All gateways update **one counter per key in Redis** with an atomic script, about 0.1 ms per call.

### Step 5. Where the rules live (board 2)

Rules (about 10k, a few MB) live in a database as the source of truth. Every gateway keeps a copy in memory and refreshes it when an operator changes a rule, so a lookup costs about 100 ns.

## Key concepts

- **Atomic increment:** read and update in one step, so two gateways never both see "one request left".
- **Fail open:** if Redis is slow, let requests through and alert, rather than take the whole API down.
- **Shard by key:** spread the counters over Redis nodes by hashing the API key.

## What went well

- Placed the limiter in the gateway and explained why services should not each count on their own.
- Compared the algorithms with a concrete example (a sale opening at 8 pm).

## What to review

- Why a token bucket needs two numbers per key, and how the refill is computed lazily.
- What happens to the counters when a Redis node fails.

## Flashcards

- **Q:** Why do 80 separate counters break the limit? **A:** each gateway allows the full limit, so a user gets 80x.
- **Q:** What does the client get when throttled? **A:** HTTP 429 with a `Retry-After` header.
- **Q:** Fail open or fail closed? **A:** usually open for a public API, with an alert.

## Next session

Continue with the token-bucket script in Redis, then the multi-region design.

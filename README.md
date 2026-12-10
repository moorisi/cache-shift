# CacheShift

**Find the exact return on cache refills using observed request demand.**

[![GenVM checks](https://github.com/moorisi/cache-shift/actions/workflows/checks.yml/badge.svg)](https://github.com/moorisi/cache-shift/actions/workflows/checks.yml)
[Contract](contracts/cache_shift.py) · [Direct tests](tests/direct) · [Submission](SUBMISSION.md)

CacheShift builds a four-day cache plan from Wikimedia's public pageview history. A cache starts empty and has a fixed number of equal-size slots. Loading a page costs one refill, including the first load. Residents may persist to the next day and evictions are free. The contract returns the full trade-off between refill cost and covered requests, with a schedule witnessing every point.

```mermaid
flowchart LR
    W[Wikimedia daily pageviews] --> L[Leader fetches and pairs pages with dates]
    W --> V[Validators independently fetch and compare]
    L --> D[Optimize schedules by cache contents and fills]
    V --> A{Exact traffic and schedule agreement}
    D --> A
    A --> S[Store refill frontier]
    S --> B[Query budget or hit target]
```

## Evidence and consensus

The leader and each validator make their own requests to Wikimedia's Analytics API. The contract checks the article, project, dates, granularity, and access and agent classes. Each requested day must appear exactly once with a nonnegative integer count. The validator recomputes the entire frontier and compares it and the normalized traffic exactly. [Wikimedia pageview API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html) · [GenLayer equivalence](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)

## Algorithm and reads

The dynamic program records the greatest covered traffic for each `(day, resident mask, cumulative fills)`. A transition pays for newly resident pages and adds that day's traffic for every resident page. Future transitions depend only on the resident mask and remaining fills, so a lower-scoring path to the same state can be discarded. An exact hit tie keeps the lexicographically smallest mask sequence. The stored frontier keeps only strict hit improvements as fills increase. As a result, a budget query selects the fewest fills among all schedules with its maximum hit count.

Choose two to four distinct pages from the contract's fixed catalog and between one and `page count − 1` slots. Page codes sort alphabetically and bit `i` refers to page `i` in that order. Each schedule has one mask per UTC date starting at the requested date. The model uses historical knowledge of all four days. Results are an offline benchmark for comparing cache policies.

| Method | Result |
| --- | --- |
| `record(start, pages, slots)` | Record the traffic and exact frontier for a selection, or return its existing record. |
| `get_plan(key)` | Read the complete inputs and the frontier. |
| `best_for_budget(key, fills)` | Maximize covered views with at most the given number of fills. |
| `least_fills(key, target_hits)` | Find the lowest feasible fill count and schedule, or return `null`. |

## StudioNet demonstration

The January 2–5, 2025 benchmark has two slots shared among Go, Python, Rust, and TypeScript.

| Fills | Covered views | Cache schedule |
| ---: | ---: | --- |
| 2 | 23,619 | Python and Rust throughout |
| 3 | 24,122 | Go and Python on day one, then Python and Rust |

One refill covers 503 additional views. The table can meet a 24,000-view target with three fills. The target of 24,123 is infeasible.

## Reproduce

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/cache_shift.py
python -m pytest tests/direct -q
npm ci
npm run preflight
```

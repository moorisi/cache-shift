# CacheShift

**Category** · Intelligent Contracts

CacheShift turns public demand data into a reusable cache benchmark. Given an initially empty cache, fixed capacity, and four daily observations per page, it computes the exact trade-off between refill count and covered traffic. Other contracts can query the best schedule for a budget or the fewest fills that meet a coverage target.

The leader and each validator independently fetch the underlying Wikimedia counts, bind every value to its article and exact date, and recompute the complete frontier. Equivalence includes the observed counts and every schedule. The proof tool exhaustively enumerates full schedules to check the contract's dynamic program.

For January 2–5, 2025, two fills cover 23,619 views. A third fill lets the cache switch from Go to Rust at the right time and cover 24,122. The result verifies that 24,000 views are possible with three fills and 24,123 are infeasible. [Source and model](README.md)

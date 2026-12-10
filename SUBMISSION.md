# CacheShift

**Category** · Intelligent Contracts

CacheShift turns public demand data into a reusable cache benchmark. Given an initially empty cache, fixed capacity, and four daily observations per page, it computes the exact trade-off between refill count and covered traffic. Other contracts can query the best schedule for a budget or the fewest fills that meet a coverage target.

The leader and each validator independently fetch the underlying Wikimedia counts, bind every value to its article and exact date, and recompute the complete frontier. Equivalence includes the observed counts and every schedule. The proof tool exhaustively enumerates full schedules to check the contract's dynamic program.

The finalized StudioNet example uses January 2–5, 2025. Two fills cover 23,619 views. A third fill replaces Go with Rust after the first day and covers 24,122. Contract queries confirm a 24,000-view target needs three fills and a 24,123-view target is infeasible. [StudioNet contract](https://explorer-studio.genlayer.com/address/0x3BFFC1E6E0C6C888f5440Cc7987d85f78E09F407) · [Finalized frontier](https://explorer-studio.genlayer.com/tx/0x74aea908073b70dad0c5d6a8a8dae683baf4233c478e2a8b7e0bdce1875e6289) · [Proof journal](proofs/studionet.json) · [Source and model](README.md)

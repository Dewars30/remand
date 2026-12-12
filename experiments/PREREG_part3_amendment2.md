# Pre-registration, part 3, amendment 2: DNS failures count as infrastructure errors

Committed on 2026-12-11 (PT), while `prereg3-E9` pass 1 was still running. No DNS failure had occurred in E9 at the time. Approved by T.

**The change.** E9's infrastructure filter in [`scripts/run_prereg3.sh`](../scripts/run_prereg3.sh) also matches `Transport error: [Errno 8] nodename nor servname provided, or not known`. That string comes from the DNS failure observed in `prereg2-E6`, quoted verbatim in [part 2 amendment 1](PREREG_part2_amendment1.md). The filter applies to every DNS failure in `prereg3-E9`, whatever the cell or arm. The retry policy is otherwise unchanged: at most 3 attempts per cell, and every attempt is reported.

**The chain change it needs.** The chain takes over from the running pass 1 without re-running it. It retries only cells whose latest attempt is an infrastructure error. It leaves SNAP_L234 cells that Snap rejected as over its limit to [amendment 1](PREREG_part3_amendment1.md)'s runner. It no longer re-runs a final cell, and it lists every failure that is not an infrastructure error for review instead of stopping on it. The prereg2/prereg3 circuit breaker described in [`docs/EXPERIMENT_LEDGER.md`](../docs/EXPERIMENT_LEDGER.md) still stops runs when errors pile up.

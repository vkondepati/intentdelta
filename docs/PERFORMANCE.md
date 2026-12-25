# Local performance investigation

Windows, Python 3.13.5, Intel64 Family 6 Model 186 Stepping 3. The
[raw profile](../benchmarks/m4/profile.json) records the clean source
revision. Reproduce with `python -m crashlab.profile`. Results vary with
load and ordering. No target or causal speedup claim follows.

## Same development probes

The previous M3 median was 61.1 microseconds for IntentDelta and 2.3 for
the transactional reference. This run reuses the exact 200-probe M3
decision-and-application boundary. Prepare prefix state outside the timer.
Warm up each mode once then alternate the order for six measured passes.
Check row equality throughout. No MCP calls are timed in this section.

| Mode | Calls | Median us | p95 us |
|---|---:|---:|---:|
| IntentDelta | 1200 | 60.6 | 134.3 |
| Transactional reference | 1200 | 1.8 | 4.1 |

The difference persists on the same boundary. Work differs inside that
boundary. The reference assumes serial dispatch and omits lock and audit
work. No algorithm was changed to optimize this measurement.

## Component probes

Median ns per call over nine batches of 1,000 invocations after 50 warmups
(100 per batch for projection with 16 holds). These isolated costs overlap.
They do not sum to a complete transaction. Runtime input validation uses
typed Python checks. No general JSON Schema engine runs on the hot path.

| Operation | ns |
|---|---:|
| Empty Python call | 29 |
| Uncontended reentrant lock | 177 |
| Typed refund validation | 1302 |
| Read immutable snapshot | 602 |
| Snapshot fingerprint | 4643 |
| Hash refund action | 8254 |
| Build and hash receipt body | 9437 |
| Resource predicates | 200 |
| Compare observation | 180 |
| Project one active hold | 3688 |
| Project 16 active holds | 61469 |

A separate median of 240 fresh commits per condition after 10 warmups was
51.55 us for an exact observation versus 52.5 us for an unexpected one.
No sibling holds were present. These costs include receipt creation and
are not estimates of distributed reconciliation or human response time.

## Native closed-loop decomposition

A timed Ledger subclass measures the same 14 scenarios and requires exact
row parity with the original code. A single serial pass uses perf_counter_ns.
These are totals across the corpus, not per-call percentiles.

| Boundary | Total ms |
|---|---:|
| Predicate calls, 96 invocations | 0.0549 |
| Coordinator excluding predicate and inline receipt timers | 0.9282 |
| Inline receipt construction, hashing and result copies | 2.3781 |
| Reserve and commit inclusive | 3.3612 |
| All 55 receipt events including scheduler actions | 2.5638 |
| Embedded end to end across 40 calls | 6.5639 |

Coordinator time is the reserve/commit residual and includes transition
validation, scans, snapshots, locking, checks and timer overhead. The
embedded boundary also includes serialization, parsing, host routing and
audit, but excludes subprocess startup, pipe I/O and scheduler operations.
Total receipt cost includes control events outside that boundary. Do not
add overlapping rows. The separate uninstrumented [safety run](../benchmarks/m4/safety.md)
reports embedded p50/p95 of 185.1/252.8 us and 206,676 Python traced peak
bytes over a separate full replay.

Inline receipt handling accounts for roughly 71% of measured native ledger
time in this small closed-loop run. This is evidence for profiling immutable
serialization and redundant copies before considering changes. Hold scans
also grow with pending work. Preserve all checks, deterministic receipts,
state isolation and historical reproducibility before adopting optimizations.
The OPA path was not executed under the maintainer's offline choice.

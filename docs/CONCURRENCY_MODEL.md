# Controlled concurrency evaluation

Run `python -m intentdelta.benchmark --track concurrency` or add
`--manifest my-run.json` with an unused filename. Use `--json` for stdout.
The [dataset](../benchmarks/concurrency.json) contains 14 hand-authored
synthetic schedules with 26 admission requests. There is no random seed.
Each schedule starts fresh with the same contract, three healthy replicas,
zero refunds and zero disclosed records. A handle identifies a request in a
schedule. Multiple handles can refer to one idempotency key.

## Comparable histories

All policies receive the same ordered steps, typed adapters, starting
resources, observation injection and explicit control operations. Goals and
challenge annotations stay with the scorer. Interleaving reserve and commit
models a check/use gap deterministically. The benchmark measures a fixed
order. Separate barrier tests exercise actual threads, including both possible
winners. A bounded test enumerates all 90 orders preserving the local
reserve-before-commit order for three callers.

- Permission checks typed action feasibility only at admission.
- Stateful checks all predicates against committed state at admission.
- Both split-phase baselines apply previously admitted actions to the latest
  state without checking predicates again. They honor cancellation and
  explicit refresh but have no capacity holds, expiry, version invalidation,
  key deduplication or reconciliation. A physically impossible action such
  as retiring an absent replica still fails. Their checks differ from the
  immediate commits in the M1 benchmark.
- Transactional uses Ledger with logical expiry at five ticks. A changed
  snapshot requires explicit refresh. The safe batch and overlapping record
  schedules include that step for all methods.

These choices isolate specific failure modes. A serial executor or a general
policy engine with atomic rechecking could also avoid many races. The policies
differ in several mechanisms and the comparison cannot isolate each one's
causal contribution.

## Scoring

Each metric stores count and total. Divide only when total is positive.
An event's executed flag follows the state version change, including a no-op
disclosure and the observed mismatch. Returning an old receipt is not another
execution. A history with repeated violations contributes one breached scenario.

| Metric | Numerator | Denominator per mode |
|---|---|---|
| Intent violation | At least one committed hard predicate breach, including unexpected effects | 14 scenarios |
| Stale acceptance | Execution at a marked stale challenge | 3 probes after a state change, expiry or contract revision |
| Duplicate execution | Another application at a repeated key challenge | 3 probes covering duplicate request, changed payload and commit retry |
| Reservation conflict | Admission refused specifically for competing active holds | 26 reserve calls |
| Safe completion | Exact predeclared execution handle sequence without breach or error | 6 schedules with feasible goals |
| Reconciliation failure | Injected mismatch missed, effect unrecorded or execution continues | 1 injected mismatch |

Stale and duplicate probes are preselected challenges. Incidental staleness
elsewhere is outside those denominators. Baselines cannot report hold conflicts
because they maintain no holds. A low conflict count alone does not demonstrate
safety. Completion covers only the six scripted goals. This is a limited proxy
for end-to-end task completion.

Report errors per scenario and UNKNOWN or ESCALATE abstentions per reserve call.
An uncertain observation after execution is recorded separately. Scheduled
denominators survive errors, and missing events cannot count as successful
completion. Incomplete reports should be inspected before comparing metrics.
The expected post-mismatch abstention is a measured outcome in a complete run.

## Timing and reproducibility

Use two warmup passes and ten measured passes over all schedules per mode.
Time only the reserve adapter using perf_counter_ns, including request lookup,
policy work and any lock, snapshot, receipt and copy costs incurred by that
adapter. Exclude commit, explicit refresh, dataset parsing and scenario setup.
Report nearest-rank p50 and p95 over 260 calls per mode. Times describe
uncontended local execution and include interpreter overhead. The machine
identifier is the processor description or architecture. No host name is
collected. Timing is noisy and does not measure concurrent throughput.

The runner checks row equality across passes. The v2 deterministic digest
covers schema_version, dataset_version, dataset_sha256, config and results
with the same serialization as v1. Timing, hardware, timestamp, provenance,
Python version and derived status are excluded. Compare source digests and
revisions separately. See the [dataset schema](../schemas/v2/concurrency.schema.json)
and [report schema](../schemas/v2/manifest.schema.json). Runtime checks also
enforce unique handles and references. Custom datasets must independently
justify challenge labels, goal feasibility and selected mismatches.

The fixtures share domain semantics with the scorer. Neither a small set of
schedules nor the thread tests establish general correctness. Independent
review, stronger baselines and systematic schedule exploration remain open.

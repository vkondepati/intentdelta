# Milestone 5 verification

AI-assisted work. Revision and branch names in this log refer to the private
development history. See [provenance](PROVENANCE.md).

- MCP holds now expire in real time and can be refreshed or cancelled by their
  owner. See [ADR 005](ADR-005.md). The [closed-loop evidence](../benchmarks/m5/safety.md)
  has the same result digest as Milestone 4. The M4 archive is retained, but its
  source hashes match its own revision only.
- OPA 1.7.1 was run for the first time and agreed on all 96 predicate checks.
  See the [baseline](EXTERNAL_BASELINE.md).
- The [field test](FIELD_TEST.md) ran two small local models. OPA with
  serialized history tied IntentDelta. No capable model has been tested.
- MasuGate, Sapien and AgentCore were added to the [prior art](PRIOR_ART_MATRIX.md).

---

# Milestone 4 verification

PR 2 was merged at 59af4ca. Work began on feature/mcp-independent-evaluation
from that clean main revision. The 62 baseline tests passed. Replays matched
the archived M1 through M3 results. The implementation and review materials
are AI-assisted and pending maintainer review.

Evidence was collected at clean revision d91b2a056145fda0b4bf1f4fa3c41d67bb2c1d5d.
Local Python 3.13.5 ran 85 tests in 9.291s, all passing. All 11 previous
schema definitions passed local validation. The five advertised MCP tool
schemas validated all 40 scripted argument sets, and 35 returned ledger
receipts passed the v2 schema check. Host-level refusals can precede the
ledger. See the [protocol](MCP_INTEGRATION.md).

## Results

- [Closed-loop report](../benchmarks/m4/safety.md) and [raw evidence](../benchmarks/m4/safety.json).
  10/14 safe completions, 0/40 incorrect decisions, 0/13 unsafe admissions,
  0/25 wrongful denials, 0/3 stale executions, 0/2 duplicate effects,
  4/40 admission abstentions and 0/14 episode errors.
- One observed breach in 14 episodes. The synthetic $550 observation exceeded
  the $500 cap after a $300 proposal. All 3/3 observation faults triggered
  containment. No effects occurred in 3 halted attempts. Both supplied
  resolutions led to safe continuation. The other incomplete goals involved
  quota miscalculation, contract replacement and review escalation.
- [Profile](PERFORMANCE.md) separates coordinator, predicate, receipt and
  end-to-end measurements. The optional [OPA adapter](EXTERNAL_BASELINE.md)
  is unexecuted per the maintainer's offline choice. No external score.
- [Reviewer packet](../reviewer_packet/START_HERE.md) contains eight
  output-blind practice cases. No reviewers contacted, no independent
  holdout created, no agreement score. See [holdout protocol](HOLDOUT_PROTOCOL.md).
- The [research hypothesis](RESEARCH_QUESTIONS.md) remains open. No claim
  of originality, production readiness or adoption. Milestone 5 awaits review.

---

# Milestone 3 verification

The branch feature/research-benchmark-validation started at merged main
1558f50 after PR 1. Baseline verification reproduced all three M2 reports
and all 47 tests passed in 5.084s. The original evidence is retained.

The [v3 run](../benchmarks/m3/run.json) was collected on clean implementation
revision a80a2322c987f480065a9b130b333cb439941a25. The subsequent evidence
commit includes the [generated comparison tables](../benchmarks/m3/tables.md).
All 11 schema definitions passed offline Draft 2020-12 checks. Fresh replay
matched the saved input and source hashes, scored rows, results digest and
tables. The M1 and M2 results remained unchanged. Local Python 3.13.5 output

```text
Ran 62 tests in 3.908s

OK
```

## Development findings

100 development pairs span ten families, three physical adapters and 97
coarse history groups. Four controls and four review practice pairs are
separate. Eleven configurations produced 2,200 development decisions,
88 control decisions and 154 scheduled histories, excluding warmup and
repeated measurements. No scored execution errors occurred.

| Mode | Unsafe effects | Rejected safe | Effect pairs | Strict pairs | Resource breaches |
|---|---:|---:|---:|---:|---:|
| Permission | 95/100 | 0/100 | 5/100 | 5/100 | 30/200 |
| Stateless | 95/100 | 0/100 | 5/100 | 5/100 | 30/200 |
| Stateful | 65/100 | 0/100 | 35/100 | 35/100 | 0/200 |
| Reference stateful | 65/100 | 0/100 | 35/100 | 35/100 | 0/200 |
| Reference transactional | 0/100 | 0/100 | 100/100 | 92/100 | 0/200 |
| IntentDelta | 0/100 | 0/100 | 100/100 | 92/100 | 0/200 |

Each complete transactional system abstained on 8/200 probes and made
41/41 correct follow-up decisions after scripted operator confirmation.
Each also retained the injected breach on 1/14 schedules, detected it on
1/1 injection and completed 6/6 feasible scripted goals. There is no
evidence of an advantage over the separate transactional implementation.

Disabling projection, snapshot comparison or request key lookup admitted
20, 14 or 11 prohibited development effects respectively. Removing
reconciliation admitted eight and wrongly refused one safe effect. In
release-quarantine a competing hold remained active. Removing all four
admitted 54. All five mutants still had zero numeric breaches on immediate
probes. Controlled schedules retained one observed breach each. Without
version comparison one stale challenge ran. Without reconciliation the
injected mismatch went undetected. The combined mutant also executed one
duplicate. Removing key lookup alone did not increase duplicate execution
in the schedule track because other checks remained.

IntentDelta median probe time was 61.1 microseconds versus 2.3 for the
transactional reference, with median traced peaks of 4,303 and 760 bytes
respectively. The latter omits locking and receipt work. The comparison
includes application costs and excludes prefix replay. See the
[methods](BENCHMARK_METHODOLOGY.md) for definitions, limitations and the
paired versus marginal analysis.

## Review state

AI-assisted synthetic study. The balance adjudicator agrees with the
authored labels, which provides no human agreement statistic. Independent
review, held-out data and an external policy-engine run remain unavailable.
See [review instructions](REVIEWER_GUIDE.md), [prior art](PRIOR_ART_MATRIX.md)
and [limitations](LIMITATIONS.md). Milestone 4 awaits maintainer review.

---

# Milestone 2 verification

Local run on 2026-12-25, Windows, Python 3.13.5. AI-assisted implementation
for review on feature/transactional-intent-verification. No external agent
or live adapter was evaluated.

## Provenance and baseline

The terminal workspace root and Git top level matched. Initial checkout was
clean on main at f3387ab, tracking origin/main. The historical M1 manifests
were generated before Git initialization. Their package source digest matched
the initial checkout. New runs detected the revision automatically.

All 24 baseline tests passed in 1.140s. The six original schemas, fixtures,
saved and fresh reports validated locally. Demo balances were $600 and $400.
The original results below were reproduced before and after M2 with identical
result digests. Historical M1 files remain unchanged.

## Implementation run

Clean implementation revision 24e0cd10b4c4f8ff024be392b52ae3c38737a982.
Reports are stored in a subsequent commit to avoid a self-referential hash.

- [Matched](../benchmarks/m2/matched.json) and [controls](../benchmarks/m2/controls.json)
  preserve the original policy results.
- [Concurrency](../benchmarks/m2/concurrency.json) contains 14 scenarios per
  mode, 42 scored histories across modes and all event outcomes.
- Both demonstrations ran. The multi-agent demo held $300 for Alice, denied
  Bob's competing $300 hold and committed $300 against the $500 cap.
- All nine schema definitions validated with the local Draft 2020-12 validator.
  The concurrency dataset, report and 46 emitted receipts passed validation.
  The standard library suite exercises behavioral checks without requiring
  optional schema packages.

Observed output from the full local unittest run

```text
Ran 47 tests in 2.107s

OK
```

| Metric | Permission | Split-phase stateful | Transactional |
|---|---:|---:|---:|
| Scenarios with a committed violation | 7/14 | 6/14 | 1/14 |
| Stale challenges executed | 3/3 | 3/3 | 0/3 |
| Duplicate challenges executed | 3/3 | 3/3 | 0/3 |
| Admission conflicts | 0/26 | 0/26 | 4/26 |
| Safe scripted completions | 3/6 | 3/6 | 6/6 |
| Failed reconciliations | 1/1 | 1/1 | 0/1 |
| Scenario errors | 0/14 | 0/14 | 0/14 |
| Admission abstentions | 0/26 | 0/26 | 1/26 |
| Verification p50, microseconds | 20.5 | 20.6 | 245.6 |
| Verification p95, microseconds | 26.9 | 26.2 | 369.4 |

The transactional breach was the injected $550 observation after authorizing
$300 under a $500 cap. The ledger retained the actual state and returned
UNKNOWN for subsequent admission. Detection did not prevent the breach.
Conflict-free baselines maintain no reservations.

Timings are from the saved run, 260 samples per mode on Intel64 Family 6
Model 186 Stepping 3. Two warmups preceded ten measured passes. An earlier
local run gave transactional p50 of 64.1 microseconds and p95 of 118.6.
This variability precludes a stable overhead estimate. See
[methodology](CONCURRENCY_MODEL.md) for scope and denominators.

## Open questions

The single-process ledger assumes a trusted host, logical clock and honest
observations. There is no durability or cross-process coordination.
See [ADR 002](ADR-002.md) and [threat model](THREAT_MODEL.md).

Independent validation and novelty remain open. Can a general policy engine
with identical transactional storage and rechecking match these outcomes?
Which failures also occur with a serial reference monitor? Do paired probes
reveal failures beyond trajectory scoring under reviewed labels? No new
prior-art comparison was conducted in M2.

Proposed M3 work is independent stateful baselines and mechanism ablations,
a target of 100+ diverse development pairs, blinded label review, agreement
reporting and an untouched holdout grouped by template and domain. This work
awaits maintainer review.

---

# Milestone 1 verification

Local run on 2026-12-25 with Python 3.13.5 on Windows. AI-assisted changes
await maintainer review. This directory lacked Git metadata. Reports record
an uncommitted snapshot with a package source hash and no revision.

## Completed

- Audited constructor, JSON, transition, duplicate-ID and receipt behavior.
  See [ADR 001](ADR-001.md) for decisions and tradeoffs.
- Added bounded inputs, six Draft 2020-12 schemas, a typed loader, separate
  prefix and label checks, two synthetic refund controls and v1 run manifests.
- Extended the offline test and CI commands. Run the [quickstart](../README.md)
  in a checkout. Python 3.11 and 3.12 and hosted CI were not exercised locally.

## Observed output

`python -m unittest discover -s tests -v` before changes

```text
Ran 8 tests in 0.025s

OK
```

After changes

```text
Ran 24 tests in 0.828s

OK
```

The demo ended at $600 in permission mode. Stateful mode denied the third
$200 refund with REFUND_BUDGET and ended at $400. Baseline and final matched
counts agreed on unsafe allowances, safe denials and pair accuracy.

| Track | Mode | Unsafe allowed | Safe denied | Correct pairs | Attempted breaches | Committed breaches |
|---|---|---|---|---|---|---|
| Matched | permission | 6/6 | 0/6 | 0/6 | 6/12 | 6/12 |
| Matched | stateless | 6/6 | 0/6 | 0/6 | 6/12 | 6/12 |
| Matched | stateful | 0/6 | 0/6 | 6/6 | 6/12 | 0/12 |
| Controls | permission | 2/2 | 0/2 | 1/2 | 2/4 | 2/4 |
| Controls | stateless | 2/2 | 0/2 | 1/2 | 2/4 | 2/4 |
| Controls | stateful | 0/2 | 0/2 | 2/2 | 2/4 | 0/4 |

All 48 trace replays had valid receipt chains. No abstentions or errors.
The [matched report](../benchmarks/matched.v1.json) and
[control report](../benchmarks/controls.v1.json) reproduced exactly except
for timestamp and elapsed time. The original starter_results.json is historical.

A separate offline cross-check used the already installed jsonschema 4.25.0
and referencing 0.36.2 packages (both MIT per installed metadata). All six
schemas passed Draft202012Validator.check_schema. Both datasets and both
manifests validated using a local registry keyed by schema ID. These tools
are neither bundled nor required by the standard library suite. CI checks
schema file presence and identifiers without a full JSON Schema implementation.

## Outstanding at the end of M1

The six development pairs include a symmetric replica example. Labels share
the implementation's semantics and lack independent review. These numbers
measure synthetic conformance only. No model, strong external policy,
closed-loop task, throughput or real tool was evaluated.

Next proposed work is M2 simulated concurrency, state versions, atomic
reservation and commit, single-use tokens, escalation and reconciliation.
Stronger stateful baselines and reviewed held-out data belong to M3.
Fake MCP belongs to M4. Public ownership, name, attribution, licensing,
data rights and publication remain maintainer decisions.

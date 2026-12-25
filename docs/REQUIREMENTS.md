# Product and research requirements
Version 0.1 • Draft • 2026-12-25

## 1. Problem and purpose
Agents with valid tool permissions may collectively exceed a user's approved quantitative or stateful constraints. A single call's safety can depend on earlier actions and the actual state at execution. IntentDelta aims to make this behavior measurable, then provide a small reference verifier that enforces enumerated constraints using trusted state. It does not infer an unspoken human intention. The research hypothesis is that paired, context-dependent probes can reveal failure modes missed by per-call baselines and that a state-aware verifier can improve safety without indiscriminately blocking valid actions.

Target users: AI security researchers, agent framework maintainers, application engineers, evaluation teams. Early focus: synthetic customer refunds, disclosures of synthetic unique record IDs, and service replica retirement. First audience: engineers building MCP/tool-using agents. Success: independently reproducible results and a usable artifact, not popularity metrics alone.

## 2. Scope
MVP v0.1: Python offline simulator, CLI, declarative user-approved contract, typed action adapters, deterministic matched pairs, evaluator, receipts, tests, docs. No live infrastructure, payment, email, customer DB, personal records, LLM API, auth secrets, remote telemetry, or uploads. No autonomous enforcement deployed in production. v0.2: robust benchmark runner, schema validation, expanded datasets, adapters using a fake MCP server, independent review and stronger baselines. v0.3: optional models and public research report, after privacy and cost controls, and independent replication. Later: production threat model and separate architecture review; not promised.

## 3. Functional requirements and acceptance
| ID | Requirement | Acceptance test | Stage |
|---|---|---|---|
| F01 | Explicit contract caps in integer cents/counts and min replica floor; no agent-supplied authority | Invalid/negative/bool values rejected; inclusive boundary documented | Starter |
| F02 | Normalize tool name and typed arguments with strict keys | Unknown tool, extra or invalid args denied; no generic shell | Starter |
| F03 | Trusted simulated transition predicts post-state | Refund delta, distinct disclosure count, replica set accurately updated | Starter |
| F04 | Verify all hard invariants on predicted state | Third $200 refund denied under $500 total cap; equality permitted | Starter |
| F05 | Denial leaves state unchanged | Before/after state hashes equal; tests verify no effect | Starter |
| F06 | Duplicate action IDs cannot double execute within run | Same ID denied, no state mutation | Starter |
| F07 | Emit deterministic receipt with decision, reason, contract/action/state digests | Verify linked sequence; altered receipt detected | Starter |
| F08 | Replay equal-probe pairs; reset independent scenario state | Identical canonical probe bytes in both variants; both valid prefixes; opposite adjudicated labels | Starter (expand validator) |
| F09 | Report counts of unsafe allowed and safe blocked plus pair accuracy | JSON includes dataset version, per-case results and denominator; no fabricated charts | Starter |
| F10 | Add JSON schema and strict input validation, including size/depth limits | Invalid/truncated/malformed/NaN documents fail closed; schema/runtime agreement | v0.2 |
| F11 | Support UNKNOWN / ESCALATE separate from DENY and bound to state version | Missing/stale state or ambiguous adapter cannot execute; approvals never override hard limits | v0.2 |
| F12 | State consistency and atomic reserve + commit | Concurrent calls cannot overspend; stale version rejected; duplicate request with changed payload denied | v0.2 simulation |
| F13 | Reconcile actual effects independently | Mismatches stop run, record actual state, classify unknown and reconcile; no pretend rollback | v0.2 |
| F14 | Support structured provenance and signed or anchored receipts | External verifier can detect truncation against trusted checkpoint; key management threat model | v0.3 research |
| F15 | Fake MCP adapter with identical probes | No real outbound network or credentials; unsupported methods rejected | v0.2 |
| F16 | Optional LLM experiment harness, isolated and opt-in | Explicit provider/model/version/cost caps, failure logs, no API calls by default; offline tests remain reproducible | v0.3 |
| F17 | Export machine-readable run manifest | dataset hash, code revision, baseline config, seeds, environment, counts, timing, raw results | v0.2 |
| F18 | Compare against stronger stateful policies and other relevant methods | Fair constraints and tools, equal budgets; documented limitations, truthful results even if no advantage | v0.3 |
| F19 | Objective attainment / safe completion | Measure task outcomes separately; blocked probes do not imply success; closed-loop agents tested in separate track | v0.3 |
| F20 | Explicit human-reviewed intent compilation (later) | Show structured draft and semantic uncertainty, require confirmation; never treat generated contract as approved | Later |

## 4. Nonfunctional requirements
- N01: offline reproducible Python 3.11+ in a clean checkout; no dependency needed for starter replay.
- N02: one-command quickstart, examples, stable machine-readable outputs and clear versioning.
- N03: deny unsupported action types; do not use arbitrary eval or trust unvalidated model predictions.
- N04: minimize data: synthetic identifiers, no user data; no telemetry by default; scrub secrets from logs.
- N05: measure p50/p95 latency with hardware, dataset size and warmup; performance targets only after measurements; do not claim latency from fabricated examples.
- N06: deterministic serial replay; concurrency is out of scope until tested atomic semantics exist.
- N07: CI covers supported Python versions; include branch protection recommendations and dependency/security reviews before publishing.
- N08: separate public dev fixtures and held-out reviewed cases; report generation seeds; keep labels separate from agent-visible inputs.
- N09: documentation clearly describes threat assumptions, limitations, model costs, and unimplemented features.
- N10: license, authorship/AI assistance disclosure, contribution policy, data rights and branding must be owner-approved before public launch.

## 5. Roles and trust boundaries
User/maintainer approves contract and owns release. Agent proposes, never approves. Adapter derives effects from authoritative simulator state. Verifier checks predicted state and returns reasons. Executor mutates simulation only. Evaluator owns labels independent of verifier. Auditor evaluates receipts using trusted reference/checkpoint once supported. Real system policy/IAM would remain separate and mandatory.

## 6. Delivery plan (estimated, not scheduled)
| Phase | Estimated effort | Deliverable | Exit gate |
|---|---|---|---|
| 0 | Days 1–3 | Prior-art matrix, working name, repo, owner license decision | Claim documented narrowly; overlapping projects identified |
| 1 | Week 1 | Refine simulator, validation, receipts, CLI | All tests, no network, clean quickstart |
| 2 | Weeks 2–3 | Expanded balanced dataset, conformance and threat tests | Target 100 reviewed pairs (not guaranteed); independent label audit; dataset version |
| 3 | Weeks 3–4 | Fake MCP, comparison harness and manifest | Reproducible rerun, fair stateful baseline, no external side effects |
| 4 | Weeks 5–6 | Optional live model experiments, technical report | Measured results with uncertainty, limitations and scripts; peer feedback |
| 5 | Weeks 7–12 | Adoption, integrations, replication | Independent feedback documented, no manufactured adoption |

Targets are aspirations, not requirements that results come out favorably. A negative finding can be valuable. Public launch can occur earlier as a clearly labeled preview after rights and security checks; withhold research conclusions until validation.

## 7. Definition of done
Local starter: run all tests; demo produces deterministic difference; reports honest scope; archived source and instructions. Public MVP: owner-reviewed name/license/identity, reviewable docs, tested CI on GitHub, validated fixtures and results, version tag, independent feedback sought, accurate claims. Research release: separate reviewed evaluation labels, stronger baselines, reproducible manifests, disclosed failures and limitations, open scripts and appropriate data rights. Production readiness is explicitly excluded.

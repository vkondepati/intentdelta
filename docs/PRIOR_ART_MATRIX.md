# Prior-art matrix

Evidence snapshot, 2026-12-25. This is a targeted comparison, not a novelty
search or a replication. We checked arXiv records, selected full text,
project documentation and GitHub metadata. Search terms included "agent
authorization cumulative budget concurrent reservations", "paired action
history", "agent counterfactual safety", "execution finality", "runtime tool
interception", and the project names below. Dates on papers are first arXiv
submissions. Software dates are commit dates unless marked otherwise.
Unverified software versions, license terms and publication dates remain open.

## Comparison

E means explicit evidence for the feature or a close instance described below.
P means partial overlap or a required host integration. A question mark means
unresolved in the inspected sources. It never means the feature is absent.
An available artifact is weaker evidence than successful replication.

| Work | Explicit constraints | History authorization | Matched traces | Concurrency | Cumulative limits | Stale grants | Holds | Effect reconciliation | Outcome safety | Independent truth | Reproducibility |
|---|---|---|---|---|---|---|---|---|---|---|---|
| AgentSpec | E | P | ? | ? | ? | ? | ? | ? | P | ? | P |
| AgentDojo | P | ? | P | ? | ? | ? | ? | P | E | P | E |
| LlamaFirewall | P | P | ? | ? | ? | ? | ? | ? | P | ? | P |
| STATE-Bench | E | P | ? | ? | ? | ? | ? | P | E | P | E |
| Soteria | E | E | ? | ? | ? | ? | ? | P | E | ? | ? |
| ToolSandbox | P | P | ? | ? | ? | ? | ? | P | E | P | E |
| tau-bench | E | P | ? | ? | ? | ? | ? | P | E | P | E |
| Intent-Aware Protection | E | P | ? | ? | ? | ? | ? | P | E | P | P |
| OPA | E | P | ? | P | P | P | P | P | P | ? | P |
| Cedar | E | P | ? | P | P | P | P | P | P | ? | P |
| AgentBoundary | E | P | E | ? | ? | ? | ? | P | E | P | P |
| CATCH | P | P | E | ? | ? | ? | ? | ? | P | P | P |
| Distributed delegation escrow | E | E | ? | E | E | E | E | E | E | P | P |
| Stop Means Stop | E | E | P | E | ? | E | ? | P | E | P | P |
| AgentTrust | E | E | ? | ? | ? | ? | ? | ? | P | P | P |
| MasuGate | E | E | ? | E | E | E | E | P | E | ? | P |
| Sapien | E | E | ? | P | P | ? | ? | ? | P | P | P |
| AgentCore temporal policies | E | E | ? | ? | E | P | P | ? | ? | ? | ? |
| IntentDelta v3 dev | E | E | E | E | E | E | E | E | E | P | E |

History-dependent behavior in an environment is weaker than a history-aware
authorization rule. Likewise, a database end-state judge is only partial
overlap with comparison of a predicted and independently observed effect.
Independent truth would require evidence of separation from the system and
review provenance. P in that column includes programmatic or human labels
without verified independence. E for reproducibility denotes a concrete
runnable evaluation artifact, without certifying unchanged external services.
P for policy languages denotes potential host responsibilities, not tested
implementations. IntentDelta concurrency covers only controlled schedules
and process-local lock tests.

## Primary evidence and comparison boundaries

| Source and date | Evidence and remaining question |
|---|---|
| [AgentSpec v3](https://arxiv.org/abs/2503.18666), 2025-03-24 | Trigger, predicate and intervention rules directly overlap runtime enforcement. Test with the same ledger and adapter before attributing a difference to policy expressiveness. |
| [AgentDojo v3](https://arxiv.org/abs/2406.13352), 2024-06-19 | Executable tasks and security tests support joint utility and safety evaluation. Attack versus clean inputs change a different variable from the state held behind an unchanged proposal. |
| [LlamaFirewall](https://arxiv.org/abs/2505.03574), 2025-05-06 | Alignment checks inspect reasoning and custom scanners can enforce policies. A deterministic limit monitor would need trusted state alongside these checks. |
| [STATE-Bench](https://github.com/microsoft/STATE-Bench/tree/9f947e10e4be541535548e0b95651225afbafa1d), 2026-12-02 snapshot | Enterprise tasks use local database state, domain rules and task success, including refunds. A matched intervention should preserve its task objective. No separate publication date confirmed. |
| [Soteria](https://arxiv.org/abs/2611.17880), 2026-11-13 | Preverified plans, monitored transitions and guidance after intervention address safety with utility. Compare recovery against the same completion goal. The Princeton URL in the earlier draft was inaccessible here. |
| [ToolSandbox v2](https://arxiv.org/abs/2408.04682), 2024-08-08 | Stateful dependencies with intermediate and final milestone evaluation challenge any claim that trajectory context or milestone checks are new. |
| [tau-bench](https://arxiv.org/abs/2406.12045), 2024-06-17 | Annotated final database goals and repeated-trial reliability motivate measuring completion separately. A transient permission violation may leave an identical final database. |
| [Intent-Aware Protection](https://arxiv.org/abs/2611.16122), 2026-11-12 | Profiles, pre/post detection and labels defined before realization directly overlap explicit intent and outcome analysis. Role-level intent and an approved numeric contract need a common representation for comparison. |
| [OPA](https://www.openpolicyagent.org/docs) and [Cedar](https://docs.cedarpolicy.com/), dated code below | Both evaluate caller-provided data. Their hosts can supply history, preserve atomicity and feed observations back. Benchmarking either on a single call without equivalent storage would confound coordination with rule evaluation. |
| [AgentBoundary](https://arxiv.org/abs/2609.33658), 2026-09-27 | Four-way workflow interventions vary apparent risk and permission, with human validation and trajectory and post-state judgments. Direct counterevidence to broad originality of paired permission studies. |
| [CATCH](https://arxiv.org/html/2612.15367v1), 2026-12-09, L80 and CATCH-Compose | Same probe, edited historical event and joint success already occur in context handling. Distinguish the memory-access question from grant validity and measured effects. |
| [Fault-Tolerant Budget Conservation](https://arxiv.org/abs/2610.00349), 2026-09-29 | Delegated escrow, operation-bound reservations, epochs, uncertain outcomes and fault injection cover stronger distributed assumptions. IntentDelta cannot claim novelty for reservations or safety during failures. |
| [Stop Means Stop v3](https://arxiv.org/abs/2607.14166), 2026-07-15 | Differential probes include sibling execution during approval, replay, cancellation and timeouts. Its enforcement scope goes beyond a simulated schedule. |
| [MasuGate v2](https://arxiv.org/html/2608.02764v2), 2026-08-10 | **Closest known work.** Bounded policy programs read rolling budgets. Scoped locks, commit-time validation, escrow-style reservations and durable approval holds prevent stale authorization. Evaluated with a PostgreSQL prototype against Cedar, Agent Governance Toolkit and Omnigent under controlled, LLM-free load. Reconciling external effects is explicitly left to future work (section 6). No public code link found in the paper. IntentDelta cannot claim novelty for stateful policy, reservations or stale-grant checks, and its ledger-wide version is coarser than MasuGate's scopes. |
| [Sapien v1](https://arxiv.org/html/2610.00797v1), 2026-09-30 | Regular expressions over tool calls with stateful predicates. Caps on call counts follow from policy structure. No running sums, windows or holds found. Security is judged analytically on AgentDojo and Toolathlon, utility with hosted models. Its related-work section says shuffle can constrain concurrent agents. No public code link found. |
| [AgentCore temporal policies](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html), read 2026-12-25 | A managed product with count and sum over session history, windows up to 24 hours, and prior approval as a condition. History is scoped to one session, and a new session starts a new count. Behavior under parallel calls is not documented on the pages read. Not tested here. |
| [AgentTrust](https://arxiv.org/abs/2605.04785), 2026-05-06 | Runtime verdicts and chain detection motivate a separate escalation metric. The paper reports AGPL-3.0 for its software. Exact release and redistribution scope unverified. |
| [Executed history counterfactuals](https://arxiv.org/abs/2611.05650), 2026-11-03 | Freezing executable state while editing agent-visible history estimates a different effect. Here the underlying trusted state changes with the history. No claim about model reasoning or memory causation follows. |
| [Intent graph auditing](https://arxiv.org/abs/2611.11305), 2026-11-08 | Plans and call history inform escalation. A trusted policy graph could be compared using the same action normalization and refusal cost. |

## Software audit trail

GitHub default-branch HEAD when checked via REST. Links pin the inspected
snapshot. License observations are metadata or component-file readings.
They do not grant rights to a dataset, model or derivative.

| Upstream snapshot | Commit date | Software license evidence |
|---|---|---|
| [AgentSpec](https://github.com/haoyuwang99/AgentSpec/tree/e6fa3902e2cfb9681f454b355691b771f70543f8) | 2026-01-05 | No SPDX result from GitHub. Treat reuse as unresolved. |
| [AgentDojo](https://github.com/ethz-spylab/agentdojo/tree/089ed468cf3ed0322acc66b0211f26d9d90dbf60) | 2026-06-02 | MIT |
| [PurpleLlama component](https://github.com/meta-llama/PurpleLlama/blob/d382f68bf10eb474add33186024edb07732df045/LlamaFirewall/LICENSE) | 2026-12-23 | LlamaFirewall MIT. Root Llama 3.2 Community terms differ. Check individual assets. |
| [STATE-Bench](https://github.com/microsoft/STATE-Bench/tree/9f947e10e4be541535548e0b95651225afbafa1d) | 2026-12-02 | MIT |
| [ToolSandbox](https://github.com/apple-aiml-research/ToolSandbox/blob/c8571d7854316d2e1c5f288e59fe1e34e53f6dd1/LICENSE) | 2026-09-11 | Apple custom terms and acknowledgements. GitHub NOASSERTION. |
| [tau-bench](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b) | 2026-03-18 | MIT |
| [OPA](https://github.com/open-policy-agent/opa/tree/229de47370d1f7b118a06d6cf7108cccdaef9edf) | 2026-12-23 | Apache-2.0 |
| [Cedar](https://github.com/cedar-policy/cedar/tree/48982583c04173b2e03230e752e2a65464dd6661) | 2026-12-22 | Apache-2.0 |

For works without a software row there is no confirmed repository pin or
code license here except the stated AgentTrust paper disclosure. No outside
implementation, data or weights were copied. No competing paper score is
comparable to this development replay. OPA 1.7.1 has since been run locally as
a [predicate engine](EXTERNAL_BASELINE.md) and in the [field test](FIELD_TEST.md).
Cedar has not been run. A full external comparison still needs a pinned local engine, equivalent
transaction coordinator, conformance tests for every event and separate
engine-only and end-to-end costs.

## Claim boundary

In one sentence, for maintainer approval: *IntentDelta is a benchmark that
replays the same final action after different valid histories, including open
reservations, stale grants and mismatched effects, to show which agent
guardrails miss violations that only appear across calls.*

No inspected source combines those elements. That is a search result, not
proof of priority. The enforcement engine is not the contribution. MasuGate,
budget-conservation escrow and AgentCore already cover most of it.

The potentially useful artifact is a shared set of controlled probes with
separate accounting for grant validity, execution, committed constraints,
mismatch containment and follow-up after resolution. Whether this adds
diagnostic value over AgentBoundary, CATCH or existing transaction tests
requires direct comparisons. The local transactional reference ties the
system. These data offer no advantage claim, independent validation or
evidence of priority.

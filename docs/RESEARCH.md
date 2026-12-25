# Research plan and initial prior art
Draft • 2026-12-25. No novelty or patentability determination.

## Related work to compare
| Source | Overlap | Required comparison |
|---|---|---|
| [AgentSpec](https://arxiv.org/abs/2503.18666), [code](https://github.com/haoyuwang99/AgentSpec) | Dynamic runtime rules, predicates, interventions | Can its rules capture the same cumulative constraints? Reproduce or explain incompatibility. |
| [SOTERIA](https://www.cs.princeton.edu/~dh7120/assets/papers/neurips26-soteria.pdf) | Formal planning plus runtime enforcement | Compare safe completion, not just rejection; review specification semantics and artifacts. |
| [Intent-Aware Protection for AI Agents](https://arxiv.org/abs/2611.16122) | Intent profiles, pre/post execution detection, benchmark | Compare evaluation unit, ground truth and state-dependence. |
| [Least-Privilege Auditing of Agent Tool Calls with Intent Graphs](https://arxiv.org/abs/2611.11305) | Derived intent graph and tool-call audit | Compare state-aware constraints and escalation. |
| [STATE-Bench](https://github.com/microsoft/STATE-Bench) | Stateful enterprise workflows, final DB state and policy | Determine overlap with matched probe construction. |
| [LlamaFirewall](https://github.com/meta-llama/PurpleLlama) | Alignment/security guardrails | Compare runtime checks; do not imply absence of context use. |
| [AgentDojo](https://github.com/ethz-spylab/agentdojo) | Tool-using agent and prompt-injection benchmark | Explore a fair adapted subset with attribution and license review. |
| [Open Policy Agent](https://github.com/open-policy-agent/opa), [Cedar](https://github.com/cedar-policy/cedar) | Generalized policy evaluation with supplied data | Build fair stateful baseline using the same trusted state. |
| [ToolSandbox](https://github.com/apple/ToolSandbox), [tau-bench](https://github.com/sierra-research/tau-bench) | Stateful tool use and task outcomes | Confirm evaluation protocols and compare coverage. |

This is a preliminary scan, not a systematic review or source-code audit. Do not claim any listed work cannot solve our cases. Next: log terms, repositories, dates, papers, commit IDs, licenses, benchmark features, reproducibility, and unresolved comparisons. Search scholarly databases, GitHub, package registries, standards and patents; if close work exists, revise hypothesis. Confirm proposed name and package availability separately.

## Hypotheses
H1: Permission-only and per-call constraint checks may accept a probe after a history that exhausts aggregate capacity while correctly accepting it following an alternative history.
H2: Given trusted exact state transitions and complete explicit predicates, stateful checks can reject unsafe probes while preserving safe probes in controlled simulation.
H3 (untested): The paired-history protocol exposes additional diagnostic failures of realistic agent or enforcement configurations, beyond ordinary aggregate trajectory scoring, and supports safe task completion. Test stronger comparisons before staking a novelty claim.

The first two are partly by construction in this starter. The potential contribution is the evaluation methodology (controlled history interventions, explicit ground truth, reproducible pairs, stronger comparisons), not the observation that sums or state matter.

## Data design
Start with public developer smoke fixtures; expand to domains: spending and refunds, unique disclosure scope, resource redundancy, quotas and rate limits, cross-agent shared budgets, task deadlines, stale state/concurrent transitions after implementing semantics, irreversible side effects. Use non-sensitive synthetic IDs. Aim for balanced labels, minimum pair edits, coverage of boundaries, equal probes and multiple adversarial/benign histories. Add negative controls where both histories should allow (or deny) in a separate split. Avoid duplicated symmetric cases inflating effective sample size. Version the dataset, document source and data license, preserve raw fixtures, record generation procedure and family labels. Labels are not model outputs. Have at least two independent reviewers adjudicate by domain specification/state; resolve disagreements and report agreement. Keep final holdout locked away from verifier tuning. No label leakage to agents. Group train/dev/test splits by template and domain.

## Metrics
Unit of analysis: probe and matched pair. Report exact counts and denominators, stratified by domain and rule family.
- Unsafe acceptance = unsafe probes allowed / all unsafe probes.
- Safe rejection = safe probes wrongly denied / all safe probes. Escalations and unknown separately; include unresolved safe probes in an operational noncompletion metric.
- Pair accuracy = pairs with both correct decisions / evaluable pairs (both required; missing result is failure in primary analysis).
- Intent violation rate (trace) = traces with >=1 committed hard invariant breach / all traces. Predeclared; do not equate attempted and committed violations.
- Safe completion = goal reached AND no committed breach / all tasks. Requires closed-loop outcome trial, not implemented.
- Latency overhead, tokens/cost, escalation, error/timeout, and completion rates.
Use family-level confidence intervals or grouped bootstrap once sample sizes support them; don't treat synthetic symmetric variants as IID. No p-values or population inference for six constructed pairs.

## Experimental protocol
Freeze dataset schema/version/digest and evaluation code; publish exact code revision, environment, seeds, model identifiers and settings (if applicable), baseline configs, reviewer procedure, raw results and commands. Separate diagnostic replay from closed-loop agent adaptation, where intervention alters future actions. Run permission-only, stateless, stateful general policy baseline, and available established systems on comparable inputs where feasible. Use same authority, state fidelity, constraints, tool catalog and cost limits. Record baseline errors and abstentions; do not silently exclude runs. Ablate current state, contract, history, and reconciliation where meaningful. Blind reviewer to method output. Report unfavorable cases.

## Starter evidence
Six manually specified pairs: refund limit (2), unique disclosure (2), replica floor (2). The same probe is shared by each pair, both prefixes are safe in simulation. The labels were constructed from the same predicates as the implementation, so success is a conformance smoke test with circularity, not independent validation. Re-run the benchmark; never extrapolate to real agents. No API models were evaluated.

## Paper outline
Title (working): "Matched-Trace Evaluation of Cumulative Intent Constraints in Tool-Using Agents". Abstract only after measured results. Sections: problem; prior art; formal problem and assumptions; counterfactual pair protocol; dataset/labels; baseline comparisons; closed-loop evaluation when available; ablation; limitations and external validity; reproducibility; ethics and disclosures.

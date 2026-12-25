# Milestone 3 limitations

- No human judgments, reviewer agreement, independent replication or locked
  evaluation data exist yet. AI-assisted authoring, implementation and testing
  occurred in one project. Separate code paths reduce implementation sharing
  but do not remove common assumptions or construction bias.
- Ten named families share three adapters, one small contract and related
  interventions. A different structural grouping could give another count.
  The raw number of pairs is not statistical power. No confidence intervals,
  hypothesis tests or prevalence estimates are supplied.
- Probes change the actual environment, sometimes by more than one step.
  Histories need not have equal lengths. No language model reads them.
  The study cannot identify model cognition or infer natural-language intent.
- Score differences from unlabelled end-state checks may reflect the richer
  specification. Perfect safe acceptance can make paired accuracy completely
  redundant with unsafe acceptance. Report both strict and execution scoring.
- The transactional monitor is an internal implementation over serialized
  commands. It is not an independently maintained policy product. OPA and
  Cedar remain unscored. No claim of superiority to established systems.
- One observation challenge cannot establish recovery reliability. Operator
  confirmation is supplied. Recovery after an irreversible hard breach is
  intentionally unavailable. There is no external effect, persistent log,
  live identity, distributed scheduler or verified production mediation.
- The mutants retain defense in depth. Version removal preserves expiry and
  contract cancellation. Removing key lookup preserves consumed tokens.
  Single-mechanism effects need not add up. Performance includes unequal
  receipt and logging work, excludes prefix construction and is machine-specific.
- Review practice cases are visible in the repository. Anyone who reads the
  source or report cannot claim a blind assessment of those examples.
  Independent reviewers must design and control future held-out cases.


## Milestone 4 limitations

The tools-only MCP integration was tested with its own client on stdio.
No claim of full conformance, third-party client compatibility, durable
authorization or control over external tools is made. The evaluation uses
embedded protocol dispatch, not process or network latency. A timeout is
logical expiry or a missing observation followed by supplied evidence.
No real network delay, crashed executor, unsolicited late write, durable
rollback, multi-host coordination or probabilistic agent is simulated.

The example quota uses a separate integer ledger. Independent sessions do
not share resources. Review is a terminal escalation. There is no external
identity, approval or notification channel. Expected outcomes and recovery
events are authored. Callback inputs exclude answers but trusted Python
code can inspect local files. The finite scripts only cover declared paths.
No reviewer was contacted and no final holdout or third-party adoption
evidence exists. OPA has been compared as a predicate engine only.
See [external status](EXTERNAL_BASELINE.md).

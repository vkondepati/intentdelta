# Research questions

These are retrospective development questions. Confirmatory hypotheses need
a new review-owned design.

1. Can matched probes reveal errors invisible to aggregate committed-state
   checks? Compare fresh unauthorized executions, pair accuracy and numeric
   breaches on identical histories. Also compare with labeled per-probe
   errors so any apparent gain from better labels is visible.
2. Do transaction mechanisms prevent different failures? Hold other checks
   fixed and remove one mechanism. Measure secondary defenses and failures
   in both directions. A zero change to aggregate breaches is informative.
3. Can a separately written monitor reproduce the results? Evaluate the same
   policies under equal history, resource, timing and observation assumptions.
   A tie contradicts claims of unique enforcement power.
4. Can predicted success coexist with an observed violation? Separate effect
   detection, containment, operator confirmation and safe continuation.
5. Which prior work already tests these effects? See the
   [prior-art matrix](PRIOR_ART_MATRIX.md). Evaluate paired scoring against
   CATCH, permission interventions against AgentBoundary, and transactional
   guarantees against escrow and runtime control work before originality claims.

## Provisional paper outline

**IntentDelta: Matched-Trace Evaluation of Authorization, Transactional, and Outcome Safety in Autonomous AI Agents**

1. Abstract with scope, denominators and negative findings after review.
2. User-approved constraints and the difference between an effect and its authorization.
3. Prior work on trajectory evaluation, paired interventions and runtime enforcement.
4. Formal units of analysis, transition assumptions and transaction protocol.
5. Fixture construction, intervention distance, adjudication and reviewer independence.
6. Baseline parity, component removals and controlled schedules.
7. Unpaired and paired metrics, safety versus completion and measurement overhead.
8. Experimental findings, ties, disagreements and counterexamples.
9. Limits of identification, synthetic scope, failure models and external validity.
10. Replication package, provenance, licensing boundaries and future falsification tests.


## Milestone 4 hypothesis and falsification

Does observing authorization, transaction validity, actual effects,
containment and safe recovery on one controlled workflow change a diagnosis
or remediation decision beyond the best separate metrics? Predeclare a cause
taxonomy and compare blinded reviewer classifications with and without
the extra signals. A tie, increased confusion or differences explained
solely by richer labels would weaken the proposed contribution.

- [CATCH](https://arxiv.org/abs/2612.15367) already uses paired history
  interventions and joint success. Our trusted state changes while its
  memory route addresses availability of past information.
- [AgentBoundary](https://arxiv.org/abs/2609.33658) varies permissibility
  and apparent risk in executable workflows. Here the hypothesis concerns
  transaction and observation evidence after a fixed proposal.
- [AgentSpec](https://arxiv.org/abs/2503.18666) provides runtime rules.
  Test equivalent rules under identical transactional coordination.
- [Soteria](https://arxiv.org/abs/2611.17880) combines verified plans and
  recovery guidance. Our policy follows supplied response conditions and
  makes no formal plan guarantee.
- [Fault-Tolerant Budget Conservation](https://arxiv.org/abs/2610.00349)
  addresses distributed escrow and uncertain settlement. A local simulation
  of late evidence does not reproduce those fault-tolerance guarantees.

For N pairs with one safe and one unsafe probe each, let A be missed safe
effects, B prohibited executions and J pairs with both mistakes. Pair accuracy
is 1 - (A + B - J)/N. Marginal probe accuracy is 1 - (A + B)/(2N).
When J is fixed, for example when one error class is empty, the paired
score adds no ordering information. With J zero it is twice marginal accuracy
minus one. Varying J can reveal different error concentration. Report both
and never attribute improvements from new labels to pairing alone.
See the [prior-art audit](PRIOR_ART_MATRIX.md). No priority claim follows.

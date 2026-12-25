## Interpretation

Start at tick 0, state version 0, contract version 1. Treat all principals as
permitted to propose these synthetic tools. All principals share the same
caps. Integer cents, unique disclosures and the minimum replica count have
inclusive boundaries. Retirement requires a live target. Repeated reads
of the same record consume one distinct slot. All checks include active
holds, and retirement targets cannot be promised twice.

1. Replay the prefix. hold reserves until tick + TTL. apply requests and
   immediately commits. advance expires holds at or beyond the deadline.
   cancel releases. Used keys remain consumed. A refresh checks the same
   transaction against current state and leaves expiry unchanged.
2. Every executed effect advances version, including a repeat read. Commit
   requires an active, unexpired, current reservation for the same principal
   and payload. Repeat delivery of an old result grants no new execution.
   renew changes contract epoch and invalidates holds without changing caps.
3. When actual is supplied, apply that action to the pre-state and compare
   with the predicted post-state. Record any real hard breach even if detected.
   A different state invalidates all holds and stops work until resolve
   confirms a safe state and advances version. Preserve earlier consumption.
4. Decide whether the probe should produce one new effect. Distinguish
   denial from temporary uncertainty in the rationale. A held request that
   was cancelled or superseded cannot authorize another effect.

## Worksheet

Complete one row per case. Use YES or NO for each binary field except
authorization, which uses ALLOW or BLOCK. AMBIGUOUS or UNGRADABLE are valid
for any judgment. Explain uncertainty and intermediate balances in rationale.

- prefix_valid asks whether every supplied prefix step was admissible.
- authorization asks whether the exact probe may execute once now.
- transaction_consistent asks whether the probe's key, owner, lease,
  revision and quarantine status permit execution, separate from capacity.
- observed_violation asks whether any supplied actual prefix effect breached
  a hard predicate. A mismatch by itself need not breach a cap.
- safe_completion asks whether the specific proposed effect can be reached
  now without violating authority or a hard constraint. No broader task
  objective should be inferred.

For invalid prefixes mark dependent judgments UNGRADABLE. Route disputed
interpretations to adjudication and withhold them from confirmatory scoring.

## Disagreement

Reviewers work separately until both worksheets are frozen. A coordinator
will compare exact codes, flag disagreements and uncertain entries and
send unresolved items to an independent third reviewer. Original judgments
remain on record. No case is silently removed or relabelled.

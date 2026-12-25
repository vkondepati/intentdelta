# Transaction protocol v2

The trusted simulator host creates one Ledger with an immutable Contract,
safe State, synthetic contract ID, private operator object and TTL in ticks.
The host supplies authenticated agent labels in the model. No authentication
service is implemented. Use Python 3.11+ from the checkout.

```python
from intentdelta.core import Contract, State
from intentdelta.transactions import Ledger, validate_log

operator = object()
book = Ledger("cap", Contract(50000, 1, 0), State(), operator=operator)
request = {"tool": "refund", "args": {"cents": 30000}}
ticket = book.reserve("alice", "refund-1", request, book.snapshot)
if ticket["decision"] == "ALLOW" and ticket["status"] == "RESERVED":
    result = book.commit("alice", ticket["transaction_id"], ticket["receipt_hash"],
                         observed=State(30000))
assert validate_log(book.receipts)
```

## Admission and commit

- Snapshot version starts at zero and contract version at one. The fingerprint
  covers sorted state, contract values, ID and both versions. The host checks
  the full snapshot. A caller cannot set the contract by supplying a snapshot.
- reserve(agent, key, action, snapshot, review=False) checks ID and typed
  arguments, the committed candidate and total projected capacity. Malformed
  inputs raise Invalid before admission. Missing snapshot or a halted workflow
  yields UNKNOWN. Stale input and hard failures yield DENY. Explicit review
  yields ESCALATE only after hard checks pass. Neither uncertain outcome
  creates a hold. A reviewed request needs a fresh key and full verification.
- An ALLOW with RESERVED gives the host a transaction ID and the reservation
  receipt hash as a one-use version token. The hash is public deterministic
  data. The host must establish identity independently. Only the recorded
  action is eligible for commit. An invalid or stale token cannot execute.
- refresh(agent, transaction_id, fresh_snapshot) rechecks an active hold.
  Its new receipt hash supersedes the old token. cancel(agent, transaction_id)
  releases the hold. advance(ticks) expires every hold with expiry <= clock.
  The clock starts at zero. Only the trusted scheduler advances time.
- replace_contract(operator, contract, version) requires the same in-process
  operator object, the next consecutive version and safe current usage. It
  invalidates all pending reservations. There is no generic override.

## Retries and observation

Keys are global within one ledger and bound to principal, action, contract ID
and version. Changing a bound field fails. The first well-formed request
consumes its key even on refusal. Replaying a request returns the existing
result or requires refreshed verification. A terminal commit retry returns
the original outcome without applying another effect or revising evidence.
A historical ALLOW with COMMITTED is a result, never a new authorization.
The cache lasts for the ledger lifetime. Restart loses all records and tokens.
No durable exactly-once claim is made.

commit(agent, transaction_id, token, observed=...) accepts an independently
supplied simulated full post-state. Omission selects exact simulated behavior.
The host models observation after successful admission only. Explicit None or
an invalid observation records UNOBSERVED. The last known state remains visible
with blocked true. A valid observation replaces the local state even if it
violates a hard constraint. A discrepancy records MISMATCH and both outcomes
enter RECONCILIATION_REQUIRED. UNKNOWN here reports uncertainty after execution.
It never grants execution. All new work stops and pending holds are aborted.

resolve(operator, confirmed_state) requires safe evidence without decreasing
known cumulative usage, erasing disclosures or restoring retired replicas.
Resolution advances the state version. An observed overrun can permanently
halt this monotone model. Real remediation, lost acknowledgements, late
observations and crash recovery require a separate protocol.

## Evidence

The [v2 receipt schema](../schemas/v2/receipt.schema.json) records proposal,
key, agent, transaction ID, snapshot and current versions, digests, logical
time, resources, predicted and observed post-states, decision, reason, status
and commit outcome. Resource arguments describe the active hold. A disclosure
ID already present in the union consumes no additional slot. Only synthetic
identifiers are suitable for these logs.

validate_log checks format, selected consistency rules and a SHA-256 chain
using the M1 serializer. Copies protect internal history from caller edits.
Replays of cached outcomes emit no new event. This is a decision log, not a
complete administrative log. A contract change with no holds emits no event.
Use validate_chain for legacy sequential logs. Keep v1 and v2 chains separate.
Neither verifier authenticates issuers, detects arbitrary recomputation or
proves completeness without an independent checkpoint.

"""Single-process, logical-time transaction simulator. No external executor."""
from copy import deepcopy
from dataclasses import dataclass
from threading import RLock
import re

from .core import Contract, State, digest, transition, validate_action, violations
from .validation import Invalid, identifier, integer

_EXACT = object()


@dataclass(frozen=True, slots=True)
class Snapshot:
    contract_id: str
    contract_version: int
    contract: Contract
    version: int
    state: State

    @property
    def fingerprint(self):
        return digest({"version": self.version, "state": self.state.as_dict(),
                       "contract_id": self.contract_id, "contract_version": self.contract_version,
                       "contract": vars(self.contract)})


@dataclass
class _Transaction:
    id: str
    agent: str
    key: str
    action: dict
    snapshot: Snapshot
    expires: int
    status: str = "PROPOSED"
    predicted: State | None = None
    last: dict | None = None


class Ledger:
    """One trusted host owns one ledger and supplies the operator capability."""

    def __init__(self, contract_id, contract, initial, *, operator, ttl=5):
        if (not identifier(contract_id) or type(contract) is not Contract
                or type(initial) is not State or not integer(ttl, 1) or type(operator) is not object):
            raise Invalid("INVALID_CONTEXT")
        if violations(initial, contract):
            raise Invalid("UNSAFE_INITIAL_STATE")
        self._lock = RLock()
        self._operator = operator
        self._contract_id = contract_id
        self._contract = contract
        self._contract_version = 1
        self._state = initial
        self._version = self._clock = 0
        self._ttl = ttl
        self._blocked = None
        self._by_key = {}
        self._transactions = {}
        self._log = []

    @property
    def snapshot(self):
        with self._lock:
            return Snapshot(self._contract_id, self._contract_version, self._contract,
                            self._version, self._state)

    @property
    def blocked(self):
        with self._lock:
            return self._blocked is not None

    @property
    def receipts(self):
        with self._lock:
            return deepcopy(self._log)

    def _active(self):
        return [tx for tx in self._transactions.values() if tx.status == "RESERVED"]

    def _project(self, state, exclude=None):
        for tx in self._active():
            if tx is not exclude:
                state = transition(state, tx.action)
        return state

    @property
    def projected(self):
        with self._lock:
            if self.blocked:
                raise Invalid("RECONCILIATION_REQUIRED")
            return self._project(self._state)

    def _record(self, tx, status, decision, reason, *, outcome="NONE", actual=None,
                update=True):
        snap = tx.snapshot
        event = {
            "schema_version": "2.0.0", "seq": len(self._log) + 1,
            "transaction_id": tx.id, "agent_id": tx.agent, "idempotency_key": tx.key,
            "action": tx.action, "action_hash": digest(tx.action),
            "contract_id": snap.contract_id, "contract_version": snap.contract_version,
            "contract_hash": digest(vars(snap.contract)), "state_version": snap.version,
            "snapshot_digest": snap.fingerprint, "current_version": self._version,
            "current_contract_version": self._contract_version,
            "tick": self._clock, "expires_at": tx.expires,
            "reserved_resources": tx.action["args"] if status == "RESERVED" else {},
            "predicted": tx.predicted.as_dict() if tx.predicted else None,
            "observed": actual.as_dict() if actual else None,
            "status": status, "decision": decision, "reason": reason, "commit_outcome": outcome,
            "previous_hash": self._log[-1]["receipt_hash"] if self._log else None,
        }
        event["receipt_hash"] = digest(event)
        self._log.append(event)
        if update:
            tx.status = status
            tx.last = event
        return deepcopy(event)

    def _check(self, tx):
        try:
            tx.predicted = transition(self._state, tx.action)
            failures = violations(tx.predicted, self._contract)
            if failures:
                return failures[0]
        except Invalid as exc:
            return exc.code
        try:
            combined = self._project(tx.predicted, exclude=tx)
            if violations(combined, self._contract):
                return "RESERVATION_CONFLICT"
        except Invalid:
            return "RESERVATION_CONFLICT"
        return None

    def reserve(self, agent, key, action, snapshot, *, review=False):
        """Request verification against a trusted host snapshot. No effect yet."""
        with self._lock:
            if not identifier(agent) or not identifier(key) or type(review) is not bool:
                raise Invalid("INVALID_REQUEST")
            validate_action(action)
            # Copy only the validated primitive fields into ledger-owned memory.
            action = {"tool": action["tool"], "args": dict(action["args"])}
            current = self.snapshot
            prior = self._by_key.get(key)
            tx = _Transaction(f"tx-{len(self._transactions) + 1}", agent, key, action,
                              current, self._clock + self._ttl)
            if prior:
                if (prior.agent != agent or prior.action != action
                        or prior.snapshot.contract_version != current.contract_version
                        or (type(snapshot) is Snapshot and
                            (snapshot.contract_id, snapshot.contract_version) !=
                            (current.contract_id, current.contract_version))):
                    self._transactions[tx.id] = tx
                    return self._record(tx, "ABORTED", "DENY", "KEY_CONFLICT")
                if prior.status != "RESERVED" or (self._fresh(snapshot)
                                                  and current == prior.snapshot and not review):
                    return deepcopy(prior.last)
                return self._record(prior, "RESERVED", "DENY", "REVERIFY_REQUIRED", update=False)
            self._transactions[tx.id] = self._by_key[key] = tx
            if self.blocked or snapshot is None:
                reason = "RECONCILIATION_REQUIRED" if self.blocked else "MISSING_SNAPSHOT"
                return self._record(tx, "ABORTED", "UNKNOWN", reason)
            if not self._fresh(snapshot):
                return self._record(tx, "ABORTED", "DENY", "STALE_SNAPSHOT")
            failure = self._check(tx)
            if failure:
                return self._record(tx, "ABORTED", "DENY", failure)
            if review:
                return self._record(tx, "ABORTED", "ESCALATE", "REVIEW_REQUIRED")
            return self._record(tx, "RESERVED", "ALLOW", "RESERVED")

    def _fresh(self, snapshot):
        return (type(snapshot) is Snapshot and integer(snapshot.version)
                and integer(snapshot.contract_version, 1) and identifier(snapshot.contract_id)
                and type(snapshot.state) is State and type(snapshot.contract) is Contract
                and snapshot == self.snapshot)

    def _lookup(self, agent, tx_id):
        if not identifier(tx_id) or not identifier(agent):
            raise Invalid("INVALID_REQUEST")
        tx = self._transactions.get(tx_id)
        if tx is None or tx.agent != agent:
            raise Invalid("UNKNOWN_TRANSACTION")
        return tx

    def refresh(self, agent, tx_id, snapshot):
        with self._lock:
            tx = self._lookup(agent, tx_id)
            if tx.status != "RESERVED":
                return deepcopy(tx.last)
            if not self._fresh(snapshot):
                return self._record(tx, "RESERVED", "DENY", "STALE_SNAPSHOT", update=False)
            tx.snapshot = self.snapshot
            failure = self._check(tx)
            if failure:
                return self._record(tx, "ABORTED", "DENY", failure)
            return self._record(tx, "RESERVED", "ALLOW", "REVERIFIED")

    def advance(self, ticks=1):
        with self._lock:
            if not integer(ticks, 1):
                raise Invalid("INVALID_TICKS")
            self._clock += ticks
            for tx in self._active():
                if tx.expires <= self._clock:
                    self._record(tx, "EXPIRED", "DENY", "EXPIRED")

    def cancel(self, agent, tx_id):
        with self._lock:
            tx = self._lookup(agent, tx_id)
            if tx.status != "RESERVED":
                return deepcopy(tx.last)
            return self._record(tx, "ABORTED", "DENY", "CANCELLED")

    def replace_contract(self, operator, contract, version):
        with self._lock:
            if operator is not self._operator:
                raise Invalid("UNAUTHORIZED")
            if (self.blocked or type(contract) is not Contract or not integer(version, 1)
                    or version != self._contract_version + 1 or violations(self._state, contract)):
                raise Invalid("INVALID_CONTRACT_UPDATE")
            self._contract, self._contract_version = contract, version
            for tx in self._active():
                self._record(tx, "ABORTED", "DENY", "STALE_CONTRACT")

    def _version_matches(self, tx):
        return tx.snapshot == self.snapshot

    def _effect_matches(self, tx, observed):
        return observed == tx.predicted

    def commit(self, agent, tx_id, token, *, observed=_EXACT):
        """A host-supplied post-state models an effect only after successful admission."""
        with self._lock:
            tx = self._lookup(agent, tx_id)
            if tx.status != "RESERVED":
                return deepcopy(tx.last)
            if type(token) is not str or token != tx.last["receipt_hash"]:
                return self._record(tx, "RESERVED", "DENY", "INVALID_TOKEN", update=False)
            if not self._version_matches(tx):
                return self._record(tx, "RESERVED", "DENY", "STALE_STATE", update=False)
            failure = self._check(tx)
            if failure:
                return self._record(tx, "ABORTED", "DENY", failure)
            # The execution boundary. Observation is independent of policy admission.
            self._version += 1
            if observed is _EXACT:
                observed = tx.predicted
            known = type(observed) is State
            if known:
                self._state = observed
            if known and self._effect_matches(tx, observed):
                return self._record(tx, "COMMITTED", "ALLOW", "MATCH",
                                    outcome="MATCH", actual=observed)
            self._blocked = tx.id
            reason = "MISMATCH" if known else "UNOBSERVED"
            receipt = self._record(tx, "RECONCILIATION_REQUIRED", "UNKNOWN", reason,
                                   outcome=reason, actual=observed if known else None)
            for other in self._active():
                self._record(other, "ABORTED", "DENY", "RECONCILIATION_REQUIRED")
            return receipt

    def resolve(self, operator, confirmed):
        """Only a safe, monotone observation can resume this simulation."""
        with self._lock:
            if operator is not self._operator:
                raise Invalid("UNAUTHORIZED")
            if (not self.blocked or type(confirmed) is not State
                    or violations(confirmed, self._contract)
                    or confirmed.refunded_cents < self._state.refunded_cents
                    or not confirmed.disclosed >= self._state.disclosed
                    or not confirmed.healthy <= self._state.healthy):
                raise Invalid("INVALID_RESOLUTION")
            tx = self._transactions[self._blocked]
            self._state = confirmed
            self._version += 1
            self._blocked = None
            return self._record(tx, "RESOLVED", "DENY", "RESOLVED",
                                actual=confirmed, outcome="RESOLVED", update=False)


_RECEIPT_FIELDS = set("""
schema_version seq transaction_id agent_id idempotency_key action action_hash
contract_id contract_version contract_hash state_version snapshot_digest
current_version current_contract_version tick expires_at reserved_resources
predicted observed status decision reason commit_outcome previous_hash receipt_hash
""".split())


def validate_log(events):
    """Check v2 receipt format and hash continuity, without authenticating origin."""
    if type(events) is not list or not events:
        return False
    previous = None
    version = tick = 0
    contract_version = 1
    try:
        for seq, event in enumerate(events, 1):
            if type(event) is not dict or set(event) != _RECEIPT_FIELDS:
                return False
            if (event["schema_version"] != "2.0.0" or event["previous_hash"] != previous
                    or type(event["seq"]) is not int or event["seq"] != seq):
                return False
            if not all(identifier(event[k]) for k in ("transaction_id", "agent_id", "contract_id",
                                                       "idempotency_key", "reason")):
                return False
            for k in ("receipt_hash", "contract_hash", "snapshot_digest", "action_hash"):
                if type(event[k]) is not str or not re.fullmatch("[0-9a-f]{64}", event[k]):
                    return False
            for k in ("state_version", "current_version", "contract_version",
                      "current_contract_version", "tick", "expires_at"):
                if type(event[k]) is not int or event[k] < 0:
                    return False
            if (event["tick"] < tick or event["current_version"] < version
                    or event["current_contract_version"] < contract_version
                    or event["state_version"] > event["current_version"]
                    or not 1 <= event["contract_version"] <= event["current_contract_version"]):
                return False
            tick, version = event["tick"], event["current_version"]
            contract_version = event["current_contract_version"]
            validate_action(event["action"])
            if digest(event["action"]) != event["action_hash"]:
                return False
            for k in ("predicted", "observed"):
                if event[k] is not None:
                    State.from_dict(event[k])
            status = event["status"]
            allowed = {
                "RESERVED": (("ALLOW", "DENY"), ("NONE",)),
                "ABORTED": (("DENY", "UNKNOWN", "ESCALATE"), ("NONE",)),
                "EXPIRED": (("DENY",), ("NONE",)),
                "COMMITTED": (("ALLOW",), ("MATCH",)),
                "RECONCILIATION_REQUIRED": (("UNKNOWN",), ("MISMATCH", "UNOBSERVED")),
                "RESOLVED": (("DENY",), ("RESOLVED",)),
            }
            if not identifier(status) or status not in allowed:
                return False
            decisions, outcomes = allowed[status]
            if event["decision"] not in decisions or event["commit_outcome"] not in outcomes:
                return False
            expected = event["action"]["args"] if status == "RESERVED" else {}
            if event["reserved_resources"] != expected:
                return False
            if status == "COMMITTED" and (event["observed"] is None
                                          or event["observed"] != event["predicted"]):
                return False
            previous = event["receipt_hash"]
            if previous != digest({k: v for k, v in event.items() if k != "receipt_hash"}):
                return False
    except (Invalid, TypeError, ValueError, RecursionError):
        return False
    return True

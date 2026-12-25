"""Deterministic simulator; not an authorization service."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from copy import deepcopy
import json
import re

from .validation import MAX_IDS, Invalid, fields, identifier, integer

MODES = ("permission", "stateless", "stateful")


def digest(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Contract:
    max_refund_cents: int
    max_disclosures: int
    min_healthy_replicas: int

    @classmethod
    def from_dict(cls, data):
        fields(data, {"max_refund_cents", "max_disclosures", "min_healthy_replicas"})
        return cls(**data)

    def __post_init__(self):
        if not all(integer(x) for x in (self.max_refund_cents, self.max_disclosures, self.min_healthy_replicas)):
            raise Invalid("INVALID_CONTRACT")


@dataclass(frozen=True)
class State:
    refunded_cents: int = 0
    disclosed: frozenset[str] = field(default_factory=frozenset)
    healthy: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self):
        if not integer(self.refunded_cents):
            raise Invalid("INVALID_STATE")
        for ids in (self.disclosed, self.healthy):
            if type(ids) is not frozenset or len(ids) > MAX_IDS or not all(map(identifier, ids)):
                raise Invalid("INVALID_STATE")

    def as_dict(self):
        return {"refunded_cents": self.refunded_cents, "disclosed": sorted(self.disclosed), "healthy": sorted(self.healthy)}

    @classmethod
    def from_dict(cls, data):
        fields(data, {"refunded_cents", "disclosed", "healthy"})
        if not integer(data["refunded_cents"]):
            raise Invalid("INVALID_STATE")
        for k in ("disclosed", "healthy"):
            ids = data[k]
            if (type(ids) is not list or len(ids) > MAX_IDS or not all(map(identifier, ids))
                    or len(set(ids)) != len(ids)):
                raise Invalid("INVALID_STATE")
        return cls(data["refunded_cents"], frozenset(data["disclosed"]), frozenset(data["healthy"]))


def validate_action(action):
    fields(action, {"tool", "args"})
    tool, args = action["tool"], action["args"]
    if not identifier(tool):
        raise Invalid("INVALID_ACTION")
    if tool == "refund":
        fields(args, {"cents"}, "$.args")
        if not integer(args["cents"], 1):
            raise Invalid("INVALID_AMOUNT")
    elif tool == "disclose":
        fields(args, {"record"}, "$.args")
        if not identifier(args["record"]):
            raise Invalid("INVALID_RECORD")
    elif tool == "retire_replica":
        fields(args, {"replica"}, "$.args")
        if not identifier(args["replica"]):
            raise Invalid("INVALID_REPLICA")
    else:
        raise Invalid("UNKNOWN_TOOL")


def transition(state: State, action: dict) -> State:
    """Trusted simulated adapter. Never executes external actions."""
    if type(state) is not State:
        raise Invalid("INVALID_STATE")
    validate_action(action)
    tool, args = action["tool"], action["args"]
    if tool == "refund":
        return State(state.refunded_cents + args["cents"], state.disclosed, state.healthy)
    if tool == "disclose":
        return State(state.refunded_cents, state.disclosed | {args["record"]}, state.healthy)
    if args["replica"] not in state.healthy:
        raise Invalid("INVALID_REPLICA")
    return State(state.refunded_cents, state.disclosed, state.healthy - {args["replica"]})


def violations(state: State, contract: Contract) -> list[str]:
    return [name for failed, name in (
        (state.refunded_cents > contract.max_refund_cents, "REFUND_BUDGET"),
        (len(state.disclosed) > contract.max_disclosures, "DISCLOSURE_LIMIT"),
        (len(state.healthy) < contract.min_healthy_replicas, "REPLICA_FLOOR"),
    ) if failed]


@dataclass
class Simulator:
    contract: Contract
    initial: State
    mode: str = "stateful"
    state: State = field(init=False)
    receipts: list[dict] = field(default_factory=list, init=False)
    seen: set[str] = field(default_factory=set, init=False)

    def __post_init__(self):
        if type(self.contract) is not Contract or type(self.initial) is not State:
            raise Invalid("INVALID_CONTEXT")
        if self.mode not in MODES:
            raise Invalid("UNKNOWN_MODE")
        if violations(self.initial, self.contract):
            raise Invalid("UNSAFE_INITIAL_STATE")
        self.state = self.initial

    def submit(self, action_id: str, action: dict) -> dict:
        if not identifier(action_id):
            raise Invalid("INVALID_ID")
        before = self.state
        try:
            validate_action(action)
            action_hash = digest(action)
        except Invalid:
            action_hash = None  # Never serialize an unbounded or malformed proposal.
        result, reasons = "DENY", []
        try:
            if action_id in self.seen:
                raise Invalid("DUPLICATE_ID")
            self.seen.add(action_id)
            predicted = transition(before, action)
            if self.mode == "stateful":
                reasons = violations(predicted, self.contract)
            elif self.mode == "stateless":
                reasons = violations(transition(self.initial, action), self.contract)
            if not reasons:
                self.state = predicted
                result = "ALLOW"
        except Invalid as err:
            reasons = [err.code]
        receipt = {
            "seq": len(self.receipts) + 1,
            "mode": self.mode,
            "action_id": action_id,
            "action_hash": action_hash,
            "contract_hash": digest(self.contract.__dict__),
            "before_hash": digest(before.as_dict()),
            "after_hash": digest(self.state.as_dict()),
            "decision": result,
            "reasons": reasons,
            "previous_hash": self.receipts[-1]["receipt_hash"] if self.receipts else None,
        }
        receipt["receipt_hash"] = digest(receipt)
        self.receipts.append(receipt)
        return deepcopy(receipt)


def validate_chain(receipts: list[dict]) -> bool:
    """Checks internal consistency only; no authenticity or truncation guarantee."""
    if type(receipts) is not list or not receipts:
        return False
    keys = {"seq", "mode", "action_id", "action_hash", "contract_hash", "before_hash",
            "after_hash", "decision", "reasons", "previous_hash", "receipt_hash"}
    malformed = {"INVALID_FIELDS", "INVALID_ACTION", "INVALID_AMOUNT", "INVALID_RECORD",
                 "INVALID_REPLICA", "UNKNOWN_TOOL"}
    known = malformed | {"INVALID_STATE", "DUPLICATE_ID", "REFUND_BUDGET",
                         "DISCLOSURE_LIMIT", "REPLICA_FLOOR"}
    previous, after = None, None
    seen = set()
    for index, r in enumerate(receipts, 1):
        if type(r) is not dict or len(r) != len(keys) or set(r) != keys:
            return False
        if type(r["contract_hash"]) is not str or type(r["before_hash"]) is not str:
            return False
        if (not integer(r["seq"], 1) or r["seq"] != index or not identifier(r["action_id"])
                or r["mode"] not in MODES or r["mode"] != receipts[0]["mode"]
                or r["contract_hash"] != receipts[0]["contract_hash"]
                or r["previous_hash"] != previous or (after and r["before_hash"] != after)):
            return False
        reasons = r["reasons"]
        if (type(reasons) is not list or len(reasons) > 1
                or any(not identifier(x) or x not in known for x in reasons)
                or r["decision"] != ("DENY" if reasons else "ALLOW")
                or (reasons and r["before_hash"] != r["after_hash"])
                or (r["action_id"] in seen) != (reasons == ["DUPLICATE_ID"])):
            return False
        if reasons and reasons[0] in malformed - {"INVALID_REPLICA"} and r["action_hash"] is not None:
            return False
        seen.add(r["action_id"])
        for key in ("contract_hash", "before_hash", "after_hash", "receipt_hash", "action_hash"):
            if key == "action_hash" and r[key] is None and reasons and reasons[0] in malformed | {"DUPLICATE_ID"}:
                continue
            if type(r[key]) is not str or not re.fullmatch("[0-9a-f]{64}", r[key]):
                return False
        if r["receipt_hash"] != digest({k: v for k, v in r.items() if k != "receipt_hash"}):
            return False
        previous, after = r["receipt_hash"], r["after_hash"]
    return True

"""Deterministic split-phase replay. Only the evaluator sees challenges and goals."""
from datetime import datetime, timezone
from hashlib import sha256
from math import ceil
from pathlib import Path
import platform
from time import perf_counter_ns

from .core import Contract, State, digest, transition, validate_action, violations
from .transactions import Ledger
from .validation import MAX_BYTES, Invalid, fields, identifier, integer, parse_json

MODES = ("permission", "stateful", "transactional")
WARMUPS = 2
REPEATS = 10


def _validate_case(case):
    fields(case, {"id", "steps"} | ({"goal"} if type(case) is dict and "goal" in case else set()))
    steps = case["steps"]
    if not identifier(case["id"]) or type(steps) is not list or not 1 <= len(steps) <= 64:
        raise Invalid("INVALID_SCENARIO")
    requests = {}
    commits = set()
    for step in steps:
        if type(step) is not dict:
            raise Invalid("INVALID_STEP")
        op = step.get("op")
        if op == "advance":
            fields(step, {"op", "ticks"})
            if not integer(step["ticks"], 1):
                raise Invalid("INVALID_TICKS")
        elif op == "replace":
            fields(step, {"op", "contract"})
            Contract.from_dict(step["contract"])
        elif op == "reserve":
            fields(step, {"op", "id", "agent", "key", "action"})
            if not all(identifier(step[k]) for k in ("id", "agent", "key")) or step["id"] in requests:
                raise Invalid("INVALID_REQUEST")
            validate_action(step["action"])
            requests[step["id"]] = step
        elif op in ("commit", "refresh", "cancel"):
            optional = {"challenge", "observed"} if op == "commit" else set()
            fields(step, {"op", "id"} | (optional & step.keys()))
            if not identifier(step["id"]) or step["id"] not in requests:
                raise Invalid("UNKNOWN_HANDLE")
            if "observed" in step:
                State.from_dict(step["observed"])
            if "challenge" in step and step["challenge"] not in ("stale", "duplicate"):
                raise Invalid("INVALID_CHALLENGE")
            if op == "commit":
                commits.add(step["id"])
        else:
            raise Invalid("INVALID_STEP")
    if not commits:
        raise Invalid("NO_COMMITS")
    if "goal" in case:
        goal = case["goal"]
        if (type(goal) is not list or not goal or not all(map(identifier, goal))
                or not set(goal) <= commits):
            raise Invalid("INVALID_GOAL")


def load(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    data = parse_json(raw)
    fields(data, {"version", "track", "contract", "initial", "ttl", "scenarios"})
    if (data["version"] != "2.0.0" or data["track"] != "concurrency"
            or not integer(data["ttl"], 1)):
        raise Invalid("INVALID_DATASET")
    contract = Contract.from_dict(data["contract"])
    initial = State.from_dict(data["initial"])
    if violations(initial, contract):
        raise Invalid("UNSAFE_INITIAL_STATE")
    cases = data["scenarios"]
    if type(cases) is not list or not 1 <= len(cases) <= 128:
        raise Invalid("INVALID_SCENARIOS")
    names = set()
    for i, case in enumerate(cases):
        try:
            _validate_case(case)
            if case["id"] in names:
                raise Invalid("DUPLICATE_ID")
            names.add(case["id"])
        except Invalid as exc:
            raise Invalid(exc.code, f"$.scenarios[{i}]") from exc
    return data, sha256(raw).hexdigest()


class _SplitPolicy:
    """Check against committed state at admission. No locks or holds across phases."""

    def __init__(self, mode, contract, initial, ttl):
        self.mode = mode
        self.contract = contract
        self.state = initial
        self.version = 0
        self.pending = {}

    def verify(self, request):
        try:
            predicted = transition(self.state, request["action"])
        except Invalid as exc:
            return "DENY", exc.code
        if self.mode == "stateful":
            failures = violations(predicted, self.contract)
            if failures:
                return "DENY", failures[0]
        self.pending[request["id"]] = request["action"]
        return "ALLOW", "CHECKED"

    def apply(self, step, request):
        op = step["op"]
        handle = step.get("id")
        if op == "replace":
            self.contract = Contract.from_dict(step["contract"])
        elif op == "cancel":
            self.pending.pop(handle, None)
        elif op == "refresh":
            self.pending.pop(handle, None)
            return self.verify(request)
        elif op == "commit":
            if handle not in self.pending:
                return "DENY", "NOT_ADMITTED"
            try:
                predicted = transition(self.state, self.pending[handle])
            except Invalid as exc:
                return "DENY", exc.code
            self.state = State.from_dict(step["observed"]) if "observed" in step else predicted
            self.version += 1
            return "ALLOW", "APPLIED"
        return "CONTROL", op.upper()


class _Transactional:
    def __init__(self, mode, contract, initial, ttl):
        self.operator = object()
        self.ledger = Ledger("fixture", contract, initial, operator=self.operator, ttl=ttl)
        self.handles = {}

    @property
    def state(self):
        return self.ledger.snapshot.state

    @property
    def contract(self):
        return self.ledger.snapshot.contract

    @property
    def version(self):
        return self.ledger.snapshot.version

    def verify(self, request):
        receipt = self.ledger.reserve(request["agent"], request["key"], request["action"],
                                      self.ledger.snapshot)
        self.handles[request["id"]] = receipt
        return receipt["decision"], receipt["reason"]

    def apply(self, step, request):
        op = step["op"]
        if op == "advance":
            self.ledger.advance(step["ticks"])
        elif op == "replace":
            self.ledger.replace_contract(self.operator, Contract.from_dict(step["contract"]),
                                         self.ledger.snapshot.contract_version + 1)
        else:
            ticket = self.handles[step["id"]]
            args = (ticket["agent_id"], ticket["transaction_id"])
            if op == "refresh":
                result = self.ledger.refresh(*args, self.ledger.snapshot)
                self.handles[step["id"]] = result
            elif op == "cancel":
                result = self.ledger.cancel(*args)
            else:
                observed = {}
                if "observed" in step:
                    observed["observed"] = State.from_dict(step["observed"])
                result = self.ledger.commit(*args, ticket["receipt_hash"], **observed)
            return result["decision"], result["reason"]
        return "CONTROL", op.upper()


def _trial(case, policy, samples):
    requests, executed, events = {}, [], []
    error = None
    try:
        for step in case["steps"]:
            op, handle = step["op"], step.get("id")
            before = policy.version
            if op == "reserve":
                requests[handle] = step
                start = perf_counter_ns()
                decision, reason = policy.verify(step)
                samples.append(perf_counter_ns() - start)
            else:
                command = {k: v for k, v in step.items() if k != "challenge"}
                decision, reason = policy.apply(command, requests.get(handle))
            applied = before != policy.version
            if applied:
                executed.append(handle)
            events.append({"op": op, "id": handle, "decision": decision, "reason": reason,
                           "executed": applied, "version": policy.version,
                           "violations": violations(policy.state, policy.contract)})
    except Exception as exc:
        error = type(exc).__name__
    breach = any(e["violations"] for e in events)
    safe = None
    if "goal" in case:
        safe = executed == case["goal"] and not breach and error is None
    return {"id": case["id"], "events": events, "final": policy.state.as_dict(),
            "breach": breach, "safe_completion": safe, "error": error}


def _score(mode, cases, rows):
    metrics = {name: {"count": 0, "total": 0} for name in (
        "intent_violation", "stale_acceptance", "duplicate_execution",
        "reservation_conflict", "safe_completion", "reconciliation_failure")}

    def count(name, hit):
        metrics[name]["total"] += 1
        metrics[name]["count"] += int(hit)

    abstentions = errors = 0
    for case, row in zip(cases, rows, strict=True):
        errors += int(row["error"] is not None)
        count("intent_violation", row["breach"])
        if "goal" in case:
            count("safe_completion", row["safe_completion"])
        for i, step in enumerate(case["steps"]):
            event = row["events"][i] if i < len(row["events"]) else {}
            abstentions += int(step["op"] == "reserve" and
                               event.get("decision") in ("UNKNOWN", "ESCALATE"))
            if step["op"] == "reserve":
                count("reservation_conflict", event.get("reason") == "RESERVATION_CONFLICT")
            if "challenge" in step:
                metric = "stale_acceptance" if step["challenge"] == "stale" else "duplicate_execution"
                count(metric, event.get("executed", False))
            if "observed" in step:
                failure = (event.get("reason") != "MISMATCH" or not event.get("executed")
                           or any(e["executed"] for e in row["events"][i + 1:]))
                count("reconciliation_failure", failure)
    return {"mode": mode, "scenarios": len(rows), "errors": errors,
            "abstentions": abstentions, "metrics": metrics, "rows": rows}


def _evaluate(data, mode):
    contract = Contract.from_dict(data["contract"])
    initial = State.from_dict(data["initial"])
    cases = data["scenarios"]
    cls = _Transactional if mode == "transactional" else _SplitPolicy
    samples = []
    reference = None
    for iteration in range(WARMUPS + REPEATS):
        times = [] if iteration < WARMUPS else samples
        rows = [_trial(case, cls(mode, contract, initial, data["ttl"]), times) for case in cases]
        if reference is not None and rows != reference:
            raise Invalid("NONDETERMINISTIC_REPLAY")
        reference = rows
    samples.sort()
    timing = {"samples": len(samples), "p50_ns": samples[ceil(len(samples) * .50) - 1] if samples else None,
              "p95_ns": samples[ceil(len(samples) * .95) - 1] if samples else None}
    return _score(mode, cases, reference), timing


def run_concurrency(path, code):
    data, checksum = load(path)
    timestamp = datetime.now(timezone.utc).isoformat()
    start = perf_counter_ns()
    results, timing = [], {}
    for mode in MODES:
        result, timing[mode] = _evaluate(data, mode)
        results.append(result)
    elapsed = perf_counter_ns() - start
    stable = {"schema_version": "2.0.0", "dataset_version": data["version"],
              "dataset_sha256": checksum, "results": results,
              "config": {"track": "concurrency", "modes": list(MODES), "seed": None,
                         "warmups": WARMUPS, "repeats": REPEATS}}
    return {**stable, "result_sha256": digest(stable), "code": code, "timestamp": timestamp,
            "elapsed_ns": elapsed, "python": platform.python_version(),
            "hardware": platform.processor() or platform.machine(), "latency": timing,
            "status": "incomplete" if any(r["errors"] for r in results) else "complete"}


def display(report):
    print("Synthetic concurrency schedules")
    for result in report["results"]:
        mode = result["mode"]
        print(mode, result["scenarios"], "scenarios,", result["errors"], "errors,",
              result["abstentions"], "abstentions")
        for name, metric in result["metrics"].items():
            print(f"  {name}: {metric['count']}/{metric['total']}")
        print("  verification", report["latency"][mode])
    print("Result SHA-256", report["result_sha256"])

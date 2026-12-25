"""Compare the same coordinator with two predicate engines on the closed-loop corpus."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from time import perf_counter_ns

from intentdelta.core import Contract, State, transition, violations
from intentdelta.transactions import Ledger
from intentdelta.validation import Invalid

from .evaluate import DATA, Script, evaluate, load, summarize

OPA_SHA = "205f87d0fd1e2673c3a6f9caf9d9655290e478a93eeb3ef9f211acdaa214a9ca"
POLICY = Path(__file__).with_name("limits.rego")


class Opa:
    def __init__(self, path):
        self.binary = path.resolve(strict=True)
        if sha256(self.binary.read_bytes()).hexdigest() != OPA_SHA:
            raise ValueError("Expected pinned OPA 1.7.1 Windows amd64 executable")
        version = subprocess.check_output([self.binary, "version"], timeout=10, text=True)
        if "Version: 1.7.1" not in version.splitlines():
            raise ValueError("Unexpected OPA version")
        self.query_ns = []

    def __call__(self, state, contract):
        payload = {"state": state.as_dict(), "contract": asdict(contract)}
        output = subprocess.check_output(
            [self.binary, "eval", "--metrics", "--fail", "--format=json", "--stdin-input",
             "--data", POLICY, "data.intentdelta.reasons"],
            input=json.dumps(payload).encode(), timeout=15)
        data = json.loads(output)
        reasons = data["result"][0]["expressions"][0]["value"]
        if type(reasons) is not list or any(code not in (
                "REFUND_BUDGET", "DISCLOSURE_LIMIT", "REPLICA_FLOOR") for code in reasons):
            raise ValueError("Invalid OPA result")
        self.query_ns.append(data["metrics"]["timer_rego_query_eval_ns"])
        return reasons


def measure(engine):
    """Serial measurements. Times include Python timer overhead."""
    costs = {"policy_ns": 0, "receipt_ns": 0, "policy_calls": 0, "receipt_events": 0}

    class Measured(Ledger):
        def _record(self, *args, **kwargs):
            t = perf_counter_ns()
            receipt = super()._record(*args, **kwargs)
            costs["receipt_ns"] += perf_counter_ns() - t
            costs["receipt_events"] += 1
            return receipt

        def _policy(self, candidate):
            t = perf_counter_ns()
            result = engine(candidate, self._contract)
            costs["policy_ns"] += perf_counter_ns() - t
            costs["policy_calls"] += 1
            return result

        def _check(self, tx):
            # Same candidate and active-claim transitions as Ledger._check.
            try:
                tx.predicted = transition(self._state, tx.action)
            except Invalid as exc:
                return exc.code
            failures = self._policy(tx.predicted)
            if failures:
                return failures[0]
            try:
                combined = self._project(tx.predicted, exclude=tx)
            except Invalid:
                return "RESERVATION_CONFLICT"
            return "RESERVATION_CONFLICT" if self._policy(combined) else None

        def _timed(self, method, *args, **kwargs):
            before = costs["receipt_ns"]
            t = perf_counter_ns()
            result = method(*args, **kwargs)
            costs["ledger_ns"] += perf_counter_ns() - t
            costs["inline_receipt_ns"] += costs["receipt_ns"] - before
            return result

        def reserve(self, *args, **kwargs):
            return self._timed(super().reserve, *args, **kwargs)

        def commit(self, *args, **kwargs):
            return self._timed(super().commit, *args, **kwargs)

    costs.update(ledger_ns=0, inline_receipt_ns=0, end_to_end_ns=0)
    data, checksum = load(DATA)
    rows = []
    for case in data["scenarios"]:
        row = evaluate(Contract.from_dict(data["contract"]), State.from_dict(data["initial"]),
                       data["tools"], case, Script(case["script"]), quota=data["quota"], factory=Measured)
        if row["errors"]:
            raise RuntimeError(f"Incomplete {case['id']} trial: {row['errors']}")
        for e in row["events"]:
            costs["end_to_end_ns"] += e.pop("elapsed_ns")
        rows.append(row)
    costs["coordinator_ns"] = costs["ledger_ns"] - costs["policy_ns"] - costs["inline_receipt_ns"]
    return {"dataset_sha256": checksum, "metrics": summarize(rows), "costs": costs}, rows


def compare(binary):
    native, expected = measure(violations)
    engine = Opa(binary)
    external, actual = measure(engine)
    if actual != expected:
        raise RuntimeError("Parity check failed. No performance comparison.")
    return {"native": native, "opa": external, "query_ns": engine.query_ns,
            "opa_version": "1.7.1", "binary_sha256": OPA_SHA,
            "policy_sha256": sha256(POLICY.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opa", required=True, type=Path)
    print(json.dumps(compare(parser.parse_args().opa), indent=2))

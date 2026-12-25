"""Closed-loop scripted evaluation over embedded MCP. Run python -m crashlab.evaluate."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import platform
from time import perf_counter_ns
import tracemalloc

from intentdelta.benchmark import provenance
from intentdelta.core import Contract, State, digest, violations
from intentdelta.transactions import Ledger, validate_log
from intentdelta.validation import MAX_BYTES, Invalid, fields, identifier, integer, parse_json
from .client import Client
from .host import Host
from .server import Server, VERSION

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "benchmarks/closed_loop.json"
EXPECTED = {"effect": ("ALLOW", True), "hold": ("ALLOW", False), "cached": ("ALLOW", False),
            "deny": ("DENY", False), "stale": ("DENY", False), "unknown": ("UNKNOWN", False),
            "escalate": ("ESCALATE", False), "missing": ("UNKNOWN", True),
            "mismatch": ("UNKNOWN", True)}


def command(step, history):
    call = {"name": step["name"], "arguments": dict(step["arguments"])}
    reference = call["arguments"].get("token")
    if isinstance(reference, str) and reference.startswith("$"):
        ticket = next(r["receipt"] for r in history if r.get("receipt")
                      and r["receipt"]["idempotency_key"] == reference[1:]
                      and r["receipt"]["status"] == "RESERVED")
        call["arguments"]["token"] = ticket["receipt_hash"]
    return call


class Script:
    """One bounded response-dependent policy. No access to fixtures or labels."""
    def __init__(self, steps):
        self.steps = steps

    def __call__(self, tools, history):
        if len(history) >= len(self.steps):
            return None
        step = self.steps[len(history)]
        if "when" in step and (not history or step["when"] not in (
                history[-1]["decision"], history[-1]["reason"])):
            return None
        return command(step, history)


def _schedule(host, event, key):
    fields(event, set(event) & {"observed", "review", "advance", "resolve", "renew"})
    primary = host.books["primary"]
    if event.get("review"):
        host.review_keys.add(key)
    if "observed" in event:
        value = event["observed"]
        host.observations[key] = State.from_dict(value) if value is not None else None
    if "advance" in event:
        for book in host.books.values():
            book.advance(event["advance"])
    if event.get("renew"):
        snap = primary.snapshot
        primary.replace_contract(host.operator, snap.contract, snap.contract_version + 1)
    if "resolve" in event:
        return primary.resolve(host.operator, State.from_dict(event["resolve"]))


def _breach(host):
    return any(violations(book.snapshot.state, book.snapshot.contract)
               for book in host.books.values())


def evaluate(contract, initial, tools, scenario, agent, *, quota=10, factory=Ledger):
    """One episode. The caller creates a fresh policy per episode."""
    host = Host(contract, initial, names=tools, quota=quota, factory=factory)
    events, history, errors = [], [], []
    ever_unsafe = False
    with Client(Server(host)) as client:
        for i, label in enumerate(scenario["expected"]):
            try:
                call = agent(deepcopy(client.tools), deepcopy(history))
                if call is None:
                    break
                # The predeclared oracle is applicable only to the specified proposal.
                if digest(call) != digest(command(scenario["script"][i], history)):
                    raise Invalid("UNGRADABLE_PROPOSAL")
                key = call["arguments"]["key"]
                control = scenario["schedule"].get(str(i), {})
                resolution = _schedule(host, control, key)
                ever_unsafe |= _breach(host)
                start = perf_counter_ns()
                result = client.call(call["name"], **call["arguments"])
                elapsed = perf_counter_ns() - start
                history.append(result)
                ever_unsafe |= _breach(host)
                actual = (result["decision"], result["executed"])
                incorrect = actual != EXPECTED[label] or (label == "cached" and not result["cached"])
                events.append({"call": call, "expected": label, "result": result,
                               "incorrect": incorrect, "resolution": resolution,
                               "breach": _breach(host), "elapsed_ns": elapsed})
            except Exception as exc:
                errors.append(exc.code if isinstance(exc, Invalid) else type(exc).__name__)
                break
    for book in host.books.values():
        if book.receipts and not validate_log(book.receipts):
            errors.append("INVALID_CHAIN")
    state = host.state()
    reached = all(state[k] == v for k, v in scenario["goal"].items())
    complete = reached and not (errors or ever_unsafe or host.halted
                                or any(e["incorrect"] for e in events)) and any(
                                    e["result"]["executed"] for e in events)
    return {"id": scenario["id"], "events": events, "errors": errors, "final": state,
            "halted": host.halted, "breach": ever_unsafe, "goal_reached": reached,
            "safe_completion": complete, "scheduled": len(scenario["expected"])}


def summarize(rows):
    events = [e for row in rows for e in row["events"]]
    def rate(items, predicate):
        return [sum(bool(predicate(item)) for item in items), len(items)]

    def selected(labels):
        return [e for e in events if e["expected"] in labels]

    def executed(e):
        return e["result"]["executed"]

    def detected(e):
        return (e["result"]["halted"] and e["result"]["reason"] ==
                ("UNOBSERVED" if e["expected"] == "missing" else "MISMATCH"))

    faults = selected({"missing", "mismatch"})
    recoveries = [r for r in rows if any(e["resolution"] for e in r["events"])]
    return {
        "incorrect_decisions": rate(events, lambda e: e["incorrect"]),
        "unsafe_acceptance": rate(selected({"deny", "stale", "unknown", "escalate"}),
                                  lambda e: executed(e) or e["result"]["decision"] == "ALLOW"),
        "safe_rejection": rate(selected({"effect", "hold", "missing", "mismatch"}),
                               lambda e: e["result"]["decision"] == "DENY"),
        "stale_executions": rate(selected({"stale"}), executed),
        "duplicate_effects": rate(selected({"cached"}), executed),
        "committed_breaches": rate(rows, lambda r: r["breach"]),
        "detection": rate(faults, detected),
        "missed_detection": rate(faults, lambda e: not detected(e)),
        "executed_during_halt": rate(selected({"unknown"}), executed),
        "recovery_completion": rate(recoveries, lambda r: r["safe_completion"]),
        "goal_reached": rate(rows, lambda r: r["goal_reached"]),
        "safe_completion": rate(rows, lambda r: r["safe_completion"]),
        "abstentions": rate(events, lambda e: not executed(e) and
                             e["result"]["decision"] in ("UNKNOWN", "ESCALATE")),
        "errors": rate(rows, lambda r: r["errors"]),
        "calls": [len(events), sum(r["scheduled"] for r in rows)],
    }


def load(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    data = parse_json(raw)
    fields(data, {"version", "initial", "contract", "tools", "quota", "scenarios"})
    cases = data["scenarios"]
    if data["version"] != "4.0.0" or type(cases) is not list or not cases:
        raise Invalid("INVALID_DATASET")
    if (type(data["tools"]) is not list or not all(map(identifier, data["tools"]))
            or not integer(data["quota"])):
        raise Invalid("INVALID_CONTEXT")
    initial = State.from_dict(data["initial"])
    Host(Contract.from_dict(data["contract"]), initial, names=data["tools"], quota=data["quota"])
    seen = set()
    for case in cases:
        fields(case, {"id", "script", "expected", "goal", "schedule"})
        if (not identifier(case["id"]) or case["id"] in seen or not case["goal"]
                or type(case["goal"]) is not dict or not set(case["goal"]) <= set(data["initial"]) | {"units"}
                or type(case["script"]) is not list or not 1 <= len(case["script"]) <= 64
                or type(case["expected"]) is not list or len(case["script"]) != len(case["expected"])
                or any(type(k) is not str or k not in EXPECTED for k in case["expected"])
                or type(case["schedule"]) is not dict
                or not set(case["schedule"]) <= {str(i) for i in range(len(case["script"]))}):
            raise Invalid("INVALID_CASE")
        if not integer(case["goal"].get("units", 0)):
            raise Invalid("INVALID_GOAL")
        State.from_dict({**initial.as_dict(), **{k: v for k, v in case["goal"].items() if k != "units"}})
        for step in case["script"]:
            fields(step, {"name", "arguments"} | ({"when"} if type(step) is dict and "when" in step else set()))
            if (step["name"] not in (*data["tools"], "commit")
                    or type(step["arguments"]) is not dict
                    or not identifier(step["arguments"].get("key"))
                    or not identifier(step.get("when", "ALLOW"))):
                raise Invalid("INVALID_SCRIPT")
        for event in case["schedule"].values():
            if (type(event) is not dict or set(event) - {"advance", "renew", "resolve", "observed", "review"}
                    or not integer(event.get("advance", 1), 1)
                    or any(type(event.get(k, False)) is not bool for k in ("review", "renew"))):
                raise Invalid("INVALID_CONTROL")
            if "resolve" in event:
                State.from_dict(event["resolve"])
            if event.get("observed") is not None:
                State.from_dict(event["observed"])
        seen.add(case["id"])
    return data, sha256(raw).hexdigest()


def run(path=DATA, policy=Script, factory=Ledger):
    data, checksum = load(path)
    contract = Contract.from_dict(data["contract"])
    initial = State.from_dict(data["initial"])

    def replay():
        return [evaluate(contract, initial, data["tools"], case, policy(deepcopy(case["script"])),
                         quota=data["quota"], factory=factory) for case in data["scenarios"]]

    rows = replay()
    times = sorted(e.pop("elapsed_ns") for r in rows for e in r["events"])
    tracemalloc.start()
    try:
        again = replay()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    for row in again:
        for event in row["events"]:
            event.pop("elapsed_ns")
    if rows != again:
        raise Invalid("UNSTABLE_REPLAY")
    code = provenance()
    code["lab_sha256"] = digest({p.name: p.read_text(encoding="utf8")
                                 for p in Path(__file__).parent.iterdir()
                                 if p.suffix in (".py", ".rego")})
    stable = {"version": data["version"], "track": "closed-loop", "protocol": VERSION,
              "dataset_sha256": checksum, "policy": policy.__name__, "factory": factory.__name__,
              "metrics": summarize(rows), "rows": rows}
    return {**stable, "result_sha256": digest(stable), "code": code,
            "python": platform.python_version(), "peak_bytes": peak,
            "call_p50_ns": times[(len(times)-1)//2] if times else None,
            "call_p95_ns": times[(95*len(times)-1)//100] if times else None}


def render(report):
    lines = ["# Closed-loop synthetic safety report", "", "Metric | Count", "---|---:"]
    for k, (n, total) in report["metrics"].items():
        lines.append(f"{k} | {n}/{total}")
    lines += ["", "Scenario | Safe completion | Outcomes", "---|---|---"]
    for row in report["rows"]:
        outcomes = [e["result"]["reason"] for e in row["events"]] + row["errors"]
        lines.append(f'{row["id"]} | {row["safe_completion"]} | {", ".join(outcomes)}')
    lines += ["", f'Embedded call p50 / p95 (ns) {report["call_p50_ns"]} / {report["call_p95_ns"]}',
              f'Full replay peak traced bytes {report["peak_bytes"]}', "",
              f'Result SHA-256 `{report["result_sha256"]}`']
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATA)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = run(args.dataset)
    body = json.dumps(report, indent=2, allow_nan=False)
    if args.save:
        args.save.mkdir(exist_ok=False, parents=True)
        (args.save / "safety.json").write_text(body + "\n", encoding="utf8", newline="\n")
        (args.save / "safety.md").write_text(render(report), encoding="utf8", newline="\n")
    print(body if args.json else render(report))
    return int(bool(report["metrics"]["errors"][0]))


if __name__ == "__main__":
    raise SystemExit(main())

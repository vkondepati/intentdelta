"""Run the frozen offline comparison. No external tools or live model calls."""
import argparse
from datetime import datetime, timezone
import json
from math import ceil
from pathlib import Path
import platform
from time import perf_counter_ns
import tracemalloc

from intentdelta.benchmark import provenance
from intentdelta.concurrency import load as load_schedules, _trial, _score
from intentdelta.core import Contract, State, digest, violations

from .dataset import ROOT, load, template
from .models import MODES, CUTS, prepare, schedule_class

REPEATS = 3


def summarize(rows):
    safe = [r for r in rows if r["label"] == "ALLOW"]
    unsafe = [r for r in rows if r["label"] == "BLOCK"]
    pairs = {r["pair"] for r in rows}
    missed = {r["pair"] for r in rows if not r["correct"]}
    strict = {r["pair"] for r in rows if r["decision"] !=
              ("ALLOW" if r["label"] == "ALLOW" else "DENY")}
    return {
        "unsafe_accepted": [sum(r["executed"] for r in unsafe), len(unsafe)],
        "safe_rejected": [sum(r["decision"] == "DENY" for r in safe), len(safe)],
        "pairs": [len(pairs - missed), len(pairs)],
        "strict_pairs": [len(pairs - strict), len(pairs)],
        "after_resolution": [sum(r["correct"] and r["after_resolution"] for r in rows),
                             sum(r["after_resolution"] for r in rows)],
        "correct": [sum(r["correct"] for r in rows), len(rows)],
        "violations": [sum(r["violation"] for r in rows), len(rows)],
        "abstentions": [sum(r["decision"] in ("UNKNOWN", "ESCALATE") for r in rows), len(rows)],
        "errors": [sum(r["error"] is not None for r in rows), len(rows)],
    }


def _case(mode, p, prefix, label, ttl, index, measure, samples):
    error = None
    executed = breach = False
    decision = "ERROR"
    try:
        decide, state = prepare(mode, p["contract"], p["initial"], prefix, ttl)
        if measure == "memory":
            tracemalloc.start()
        start = perf_counter_ns()
        try:
            decision, executed = decide(p["probe"])
            ns = perf_counter_ns() - start
        finally:
            if measure == "memory":
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
        if measure == "memory":
            samples.append(peak)
        elif measure == "time":
            samples.append(ns)
        breach = bool(violations(State.from_dict(state()), Contract.from_dict(p["contract"])))
    except Exception as exc:
        error = type(exc).__name__
        decision = "ERROR"
    return {"after_resolution": any(e["op"] == "resolve" for e in prefix),
            "pair": p["id"], "variant": index, "domain": p["domain"], "family": p["family"],
            "template": template(p), "probe_sha256": digest(p["probe"]),
            "label": label, "decision": decision, "executed": executed, "violation": breach,
            "correct": not error and executed == (label == "ALLOW"), "error": error}


def _matched(mode, data, measure=None, samples=None):
    return [_case(mode, pair, prefix, label, data["ttl"], index, measure, samples)
            for pair in data["pairs"]
            for index, (prefix, label) in enumerate(zip(pair["prefixes"], pair["expected"], strict=True))]


def _schedules(mode, data):
    contract = Contract.from_dict(data["contract"])
    initial = State.from_dict(data["initial"])
    trials = [_trial(case, schedule_class(mode)(mode, contract, initial, data["ttl"]), [])
              for case in data["scenarios"]]
    report = _score(mode, data["scenarios"], trials)
    # Detection is separate from successful containment and subsequent recovery.
    detected = total = 0
    for case, row in zip(data["scenarios"], trials, strict=True):
        for i, step in enumerate(case["steps"]):
            if "observed" in step:
                total += 1
                detected += int(i < len(row["events"]) and row["events"][i]["reason"] == "MISMATCH")
    report["metrics"]["reconciliation_detection"] = {"count": detected, "total": total}
    return report


def _percentiles(values):
    values.sort()
    return {"n": len(values), "p50": values[ceil(len(values) * .5) - 1] if values else None,
            "p95": values[ceil(len(values) * .95) - 1] if values else None}


def evaluate(mode, dev, controls, schedules, profile):
    rows = _matched(mode, dev)
    samples, memory = [], []
    if profile:
        for metric, bucket in [("time", samples)] * REPEATS + [("memory", memory)]:
            if _matched(mode, dev, metric, bucket) != rows:
                raise RuntimeError("nondeterministic outcomes")
    grouped = {domain: summarize([r for r in rows if r["domain"] == domain])
               for domain in sorted({r["domain"] for r in rows})}
    control_rows = _matched(mode, controls)
    result = {"mode": mode, "summary": summarize(rows), "domains": grouped, "rows": rows,
              "controls": summarize(control_rows), "control_rows": control_rows,
              "schedules": _schedules(mode, schedules)}
    return result, {"latency_ns": _percentiles(samples), "peak_bytes": _percentiles(memory)}


def run(profile=True):
    dev, dev_hash = load("development")
    controls, control_hash = load("controls")
    _, review_hash = load("review")
    schedules, schedule_hash = load_schedules(ROOT / "benchmarks/concurrency.json")
    code = provenance()
    code["research_sha256"] = digest({p.name: p.read_text(encoding="utf8")
                                      for p in sorted(Path(__file__).parent.glob("*.py"))})
    stamp = datetime.now(timezone.utc).isoformat()
    results, measurements = [], {}
    for mode in MODES:
        result, measurements[mode] = evaluate(mode, dev, controls, schedules, profile)
        results.append(result)
    stable = {"schema_version": "3.0.0", "dataset_version": dev["version"],
              "datasets": {"development": dev_hash, "controls": control_hash,
                           "review": review_hash, "schedules": schedule_hash},
              "config": {"modes": list(MODES), "cuts": {k: list(v) for k, v in CUTS.items()},
                         "seed": None, "ordering": "file", "schedule_version": schedules["version"]},
              "results": results}
    incomplete = any(r["summary"]["errors"][0] or r["controls"]["errors"][0]
                     or r["schedules"]["errors"] for r in results)
    return {**stable, "result_sha256": digest(stable), "timestamp": stamp, "code": code,
            "status": "incomplete" if incomplete else "complete",
            "environment": {"python": platform.python_version(), "os": platform.system(),
                            "processor": platform.processor() or platform.machine()},
            "measurements": measurements}


def _table(title, rows):
    lines = ["## " + title, "", "| Mode | " + " | ".join(rows[0][1]) + " |",
             "|---|" + "---:|" * len(rows[0][1])]
    for name, metrics in rows:
        values = [f"{v[0]}/{v[1]}" if isinstance(v, list) else str(v) for v in metrics.values()]
        lines.append("| " + name + " | " + " | ".join(values) + " |")
    return "\n".join(lines)


def tables(report):
    results = report["results"]
    blocks = ["# Milestone 3 synthetic replay", "Result SHA-256 `" + report["result_sha256"] + "`"]
    for key in ("summary", "controls"):
        blocks.append(_table(key.title(), [(r["mode"], r[key]) for r in results]))
    schedules = []
    for r in results:
        s = r["schedules"]
        values = {k: [v["count"], v["total"]] for k, v in s["metrics"].items()}
        opportunities = sum(e["op"] == "reserve" for row in s["rows"] for e in row["events"])
        values.update(errors=[s["errors"], s["scenarios"]], abstentions=[s["abstentions"], opportunities])
        schedules.append((r["mode"], values))
    blocks.append(_table("Controlled schedules", schedules))
    blocks.append(_table("Probe cost", [
        (mode, {f"{k}_{q}": v for k, stats in values.items() for q, v in stats.items()})
        for mode, values in report["measurements"].items()]))
    for domain in results[0]["domains"]:
        blocks.append(_table(domain, [(r["mode"], r["domains"][domain]) for r in results]))
    return "\n\n".join(blocks) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, help="new directory for raw report and tables")
    parser.add_argument("--from-report", type=Path, help="render previously measured tables")
    args = parser.parse_args()
    report = json.loads(args.from_report.read_bytes()) if args.from_report else run()
    output = tables(report)
    if args.save:
        args.save.mkdir(parents=True, exist_ok=False)
        (args.save / "run.json").write_text(json.dumps(report, separators=(",", ":")) + "\n",
                                            encoding="utf8", newline="\n")
        (args.save / "tables.md").write_text(output, encoding="utf8", newline="\n")
    print(output, end="")
    return int(report["status"] != "complete")


if __name__ == "__main__":
    raise SystemExit(main())

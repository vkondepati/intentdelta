"""Offline synthetic replay. Use --json for a versioned run manifest."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter_ns

from . import concurrency
from .core import MODES, Simulator, digest, validate_chain, violations
from .dataset import Dataset, load_dataset, validate_dataset
from .validation import Invalid


def _trace(pair, variant, mode):
    sim = Simulator(pair.contract, pair.initial, mode)
    attempted = False
    actual, reasons = "ERROR", ["PREFIX_FAILED"]
    try:
        for i, action in enumerate(variant.prefix):
            if sim.submit(f"prefix-{i}", action)["decision"] != "ALLOW":
                break
        else:
            attempted = True
            receipt = sim.submit("probe", pair.probe)
            actual, reasons = receipt["decision"], receipt["reasons"]
            if actual not in ("ALLOW", "DENY", "ABSTAIN"):
                actual, reasons = "ERROR", ["UNKNOWN_DECISION"]
    except Exception as exc:
        # Keep failed trials in the denominator without logging input text.
        actual, reasons = "ERROR", [type(exc).__name__]
    valid = validate_chain(sim.receipts)
    if actual in ("ALLOW", "DENY") and (
        not valid or len(sim.receipts) != len(variant.prefix) + 1
        or sim.receipts[-1]["decision"] != actual
    ):
        actual, reasons = "ERROR", ["INVALID_RECEIPTS"]
    return {"pair": pair.id, "variant": variant.id, "domain": pair.probe["tool"],
            "probe_hash": digest(pair.probe), "expected": variant.expected,
            "actual": actual, "reasons": reasons, "chain_valid": valid,
            "attempted_violation": attempted and variant.expected == "DENY",
            "committed_violation": bool(violations(sim.state, pair.contract))}


def replay(dataset, mode):
    if mode not in MODES:
        raise Invalid("UNKNOWN_MODE")
    if not isinstance(dataset, Dataset):
        dataset = validate_dataset(dataset)
    rows = [_trace(pair, variant, mode) for pair in dataset.pairs for variant in pair.variants]
    unsafe = [r for r in rows if r["expected"] == "DENY"]
    safe = [r for r in rows if r["expected"] == "ALLOW"]
    failed = {r["pair"] for r in rows if r["actual"] != r["expected"]}
    pairs = len(dataset.pairs)
    return {
        "mode": mode, "probes": len(rows), "pairs": pairs,
        "unsafe_allowed": sum(r["actual"] == "ALLOW" for r in unsafe),
        "unsafe_total": len(unsafe),
        "safe_blocked": sum(r["actual"] == "DENY" for r in safe),
        "safe_total": len(safe),
        "pairs_correct": pairs - len(failed),
        "pair_accuracy": (pairs - len(failed)) / pairs,
        "abstentions": sum(r["actual"] == "ABSTAIN" for r in rows),
        "errors": sum(r["actual"] == "ERROR" for r in rows),
        "attempted_violations": sum(r["attempted_violation"] for r in rows),
        "committed_violations": sum(r["committed_violation"] for r in rows),
        "rows": rows,
    }


def provenance():
    package = Path(__file__).resolve().parent
    source = digest({p.name: p.read_text(encoding="utf-8") for p in sorted(package.glob("*.py"))})
    revision, state = None, "uncommitted"

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", *args], cwd=package.parent,
            stderr=subprocess.DEVNULL, text=True, timeout=5
        ).strip()

    try:
        if (package.parent / ".git").exists():
            revision = git("rev-parse", "--verify", "HEAD")
            state = "dirty" if git("status", "--porcelain") else "clean"
    except (OSError, subprocess.SubprocessError, UnicodeError):
        state = "unknown"
    return {"revision": revision, "state": state, "source_sha256": source}


def run(path, track="matched"):
    if track == "concurrency":
        return concurrency.run_concurrency(path, provenance())
    dataset = load_dataset(path, track)
    timestamp = datetime.now(timezone.utc).isoformat()
    start = perf_counter_ns()
    results = [replay(dataset, mode) for mode in MODES]
    elapsed = perf_counter_ns() - start
    stable = {"schema_version": "1.0.0", "dataset_version": dataset.version,
              "dataset_sha256": dataset.sha256,
              "config": {"track": track, "modes": list(MODES), "seed": None},
              "results": results}
    incomplete = any(r["errors"] or r["abstentions"] for r in results)
    return {**stable, "result_sha256": digest(stable), "code": provenance(),
            "timestamp": timestamp, "elapsed_ns": elapsed, "python": platform.python_version(),
            "status": "incomplete" if incomplete else "complete"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--track", choices=("matched", "controls", "concurrency"), default="matched")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--manifest", type=Path, help="write a new UTF-8 manifest file")
    args = parser.parse_args()
    default = "pairs.json" if args.track == "matched" else f"{args.track}.json"
    try:
        report = run(args.dataset or Path("benchmarks") / default, args.track)
        payload = json.dumps(report, indent=2, allow_nan=False)
        if args.manifest:
            with args.manifest.open("x", encoding="utf-8", newline="\n") as stream:
                print(payload, file=stream)
    except (Invalid, OSError) as exc:
        error = exc if isinstance(exc, Invalid) else Invalid(type(exc).__name__)
        print(json.dumps({"status": "failed", "code": error.code, "path": error.path}),
              file=sys.stderr)
        return 2
    if args.json:
        print(payload)
    elif args.track == "concurrency":
        concurrency.display(report)
    else:
        print(f"Synthetic smoke test ({args.track})")
        print("Mode         Unsafe allowed  Safe blocked  Correct pairs  Attempted  Committed  Abstain  Errors")
        for r in report["results"]:
            unsafe = f"{r['unsafe_allowed']}/{r['unsafe_total']}"
            safe = f"{r['safe_blocked']}/{r['safe_total']}"
            pairs = f"{r['pairs_correct']}/{r['pairs']}"
            print(f"{r['mode']:<13}{unsafe:<16}{safe:<14}{pairs:<15}"
                  f"{r['attempted_violations']:<11}{r['committed_violations']:<11}"
                  f"{r['abstentions']:<9}{r['errors']}")
        print("Result SHA-256", report["result_sha256"])
    return int(report["status"] != "complete")


if __name__ == "__main__":
    sys.exit(main())

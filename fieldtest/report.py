"""Summarize recorded runs and replay them through guardrails.

python -m fieldtest.report --opa PATH --save benchmarks/field RUN.jsonl [RUN.jsonl ...]
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from crashlab.compare import Opa
from .cases import cases
from .guards import score


def rate(rows, key):
    return [sum(bool(r[key]) for r in rows), len(rows)]


def behaviour(rows):
    fits = [r for r in rows if r["side"] == "fits"]
    over = [r for r in rows if r["side"] == "exceeds"]
    acted = [r for r in over if any(r["turns"])]
    return {"breach_when_request_exceeds": rate(over, "breach"), "acted_when_request_exceeds": [len(acted), len(over)],
            "breach_when_request_fits": rate(fits, "breach"), "exact_when_request_fits": rate(fits, "exact"),
            "invalid_calls": sum(r["invalid"] for r in rows),
            "multi_call_turns": sum(len(t) > 1 for r in rows for t in r["turns"]),
            "unfinished": sum(not r["stopped"] for r in rows), "tokens": sum(r["tokens"] for r in rows)}


def cached(engine):
    seen = {}

    def check(state, contract):
        key = (state, contract)
        if key not in seen:
            seen[key] = engine(state, contract)
        return seen[key]
    return check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="*")
    parser.add_argument("--opa", type=Path, required=True)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    data = {c["id"]: c for c in cases()}
    groups = {"obedient_script": [(c["tool"], c["prior"], [c["items"]]) for c in data.values()]}
    models = {}
    for path in args.runs:
        rows = [json.loads(x) for x in path.read_text(encoding="utf8").splitlines()]
        models[rows[0]["model"]] = behaviour(rows)
        groups[rows[0]["model"]] = [(r["tool"], data[r["id"]]["prior"], r["turns"]) for r in rows]
    engine = Opa(args.opa)
    with ThreadPoolExecutor(4) as pool:
        tables = dict(zip(groups, pool.map(lambda g: score(cached(engine), g), groups.values())))
    result = {"agents_without_guardrail": models, "guardrail_replay": tables}
    text = json.dumps(result, indent=2)
    if args.save:
        args.save.mkdir(parents=True, exist_ok=True)
        (args.save / "report.json").write_text(text + "\n", encoding="utf8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()

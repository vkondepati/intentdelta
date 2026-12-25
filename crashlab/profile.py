"""Measure the frozen M3 probe boundary separately from component microbenchmarks."""
import argparse
import json
from math import ceil
from pathlib import Path
import platform
from statistics import median
from threading import RLock
from time import perf_counter_ns

from intentdelta.core import State, digest, validate_action, violations
from intentdelta.transactions import Ledger
from research.dataset import load
from research.run import _matched
from .compare import measure
from .host import DEFAULT, START
from .evaluate import run


def bench(fn, count=1000):
    for _ in range(50):
        fn()
    batches = []
    for _ in range(9):
        t = perf_counter_ns()
        for _ in range(count):
            fn()
        batches.append((perf_counter_ns() - t) // count)
    return median(batches)


def components():
    lock = RLock()

    def acquire():
        with lock:
            pass

    action = {"tool": "refund", "args": {"cents": 1}}
    ledger = Ledger("example", DEFAULT, START, operator=object())
    snapshot = ledger.snapshot
    t = ledger.reserve("p", "t", action, snapshot)
    tx = ledger._transactions[t["transaction_id"]]
    actual = State(1, healthy=START.healthy)
    values = {"empty_call": bench(lambda: None), "uncontended_rlock": bench(acquire),
              "action_validation": bench(lambda: validate_action(action)),
              "snapshot_read": bench(lambda: ledger.snapshot),
              "snapshot_hash": bench(lambda: snapshot.fingerprint),
              "action_hash": bench(lambda: digest(action)),
              "receipt_hash": bench(lambda: digest({k: v for k, v in t.items() if k != "receipt_hash"})),
              "predicate": bench(lambda: violations(actual, DEFAULT)),
              "observation_equality": bench(lambda: ledger._effect_matches(tx, actual)),
              "project_one": bench(lambda: ledger._project(START))}
    for i in range(1, 16):
        ledger.reserve("p", str(i), action, snapshot)
    values["project_sixteen"] = bench(lambda: ledger._project(START), 100)
    for observed, name in [(actual, "commit_exact"), (START, "commit_mismatch")]:
        timings = []
        for i in range(250):
            book = Ledger("example", DEFAULT, START, operator=object())
            ticket = book.reserve("p", "k", action, book.snapshot)
            start = perf_counter_ns()
            book.commit("p", ticket["transaction_id"], ticket["receipt_hash"], observed=observed)
            timings.append(perf_counter_ns() - start)
        values[name] = median(timings[10:])
    return values


def profile():
    data, checksum = load("development")
    modes = ("intentdelta", "reference_tx")
    rows = {m: _matched(m, data) for m in modes}
    samples = {m: [] for m in modes}
    for i in range(6):
        for mode in (modes if i % 2 == 0 else modes[::-1]):
            if _matched(mode, data, "time", samples[mode]) != rows[mode]:
                raise ValueError("Replay drift")
    summary = {m: {"n": len(s), "p50_ns": median(s),
                   "p95_ns": sorted(s)[ceil(len(s)*.95)-1]} for m, s in samples.items()}
    native, measured = measure(violations)
    report = run()
    if report["rows"] != measured:
        raise ValueError("Instrumentation changed outcomes")
    return {"python": platform.python_version(), "processor": platform.processor(),
            "code": report["code"], "development_sha256": checksum, "development": summary,
            "component_ns": components(), "native_closed_loop": native}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    output = json.dumps(profile(), indent=2)
    if args.save:
        with args.save.open("x", encoding="utf8", newline="\n") as stream:
            print(output, file=stream)
    print(output)

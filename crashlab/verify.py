"""Reproduce closed-loop evidence without requiring machine-specific timing matches."""
import argparse
import json
from pathlib import Path

from intentdelta.core import digest
from .evaluate import ROOT, render, run


def verify(saved, fresh):
    for key in ("version", "track", "protocol", "dataset_sha256", "policy", "factory",
                "metrics", "rows", "result_sha256"):
        if saved[key] != fresh[key]:
            raise ValueError("Replay drift in " + key)
    for key in ("source_sha256", "lab_sha256"):
        if saved["code"][key] != fresh["code"][key]:
            raise ValueError("Source mismatch in " + key)
    for row in saved["rows"]:
        previous = None
        for seq, event in enumerate(row["events"], 1):
            result = dict(event["result"])
            audit = dict(result.pop("audit"))
            checksum = audit.pop("hash")
            if (audit["seq"] != seq or audit["previous"] != previous or digest(audit) != checksum
                    or audit["tool"] != event["call"]["name"]
                    or audit["request_hash"] != digest(event["call"]["arguments"])
                    or audit["result_hash"] != digest(result)):
                raise ValueError("Audit mismatch")
            previous = checksum


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=ROOT / "benchmarks/m5")
    folder = parser.parse_args().directory
    archive = json.loads((folder / "safety.json").read_bytes())
    verify(archive, run())
    if (folder / "safety.md").read_text(encoding="utf8") != render(archive):
        raise ValueError("Safety table mismatch")
    print("Verified decisions, observations, audit links and report", archive["result_sha256"])

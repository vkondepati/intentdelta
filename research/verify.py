"""Compare archived v3 evidence with a fresh deterministic replay."""
import argparse
import json
from pathlib import Path

from intentdelta.core import digest
from .dataset import ROOT
from .run import run, tables


def verify(saved, fresh):
    if saved["status"] != "complete" or fresh["status"] != "complete":
        raise ValueError("Incomplete report")
    keys = ("schema_version", "dataset_version", "datasets", "config", "results")
    if saved["result_sha256"] != digest({k: saved[k] for k in keys}):
        raise ValueError("Archive digest mismatch")
    for key in (*keys, "result_sha256"):
        if saved[key] != fresh[key]:
            raise ValueError(f"Replay mismatch in {key}")
    for key in ("source_sha256", "research_sha256"):
        if saved["code"][key] != fresh["code"][key]:
            raise ValueError(f"Code mismatch in {key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=ROOT / "benchmarks/m3")
    directory = parser.parse_args().directory
    saved = json.loads((directory / "run.json").read_bytes())
    verify(saved, run(False))
    if (directory / "tables.md").read_text(encoding="utf8") != tables(saved):
        raise ValueError("Stored tables do not match report")
    print("Reproduced all rows, dataset and source digests and archived tables")
    print(saved["result_sha256"])


if __name__ == "__main__":
    main()

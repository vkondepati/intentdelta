"""Produce blank worksheets or compare two frozen independent reviews."""
import argparse
import csv
import json
from pathlib import Path
import sys

from .dataset import blind_packet

FIELDS = ("case", "prefix_valid", "authorization", "transaction_consistent",
          "observed_violation", "safe_completion", "rationale")


def export(directory):
    directory.mkdir(exist_ok=False, parents=True)
    tasks = blind_packet()
    (directory / "tasks.json").write_text(json.dumps(tasks, indent=2) + "\n", encoding="utf8")
    with (directory / "labels.csv").open("x", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows({"case": t["case"]} for t in tasks)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    ids = {t["case"] for t in blind_packet()}
    if len(rows) != len(ids) or {r["case"] for r in rows} != ids:
        raise ValueError("Missing, unknown or duplicated case")
    for row in rows:
        if set(row) != set(FIELDS) or not (row["rationale"] or "").strip():
            raise ValueError("Incomplete review")
        for field in FIELDS[1:-1]:
            values = ("ALLOW", "BLOCK") if field == "authorization" else ("YES", "NO")
            if row[field] not in (*values, "AMBIGUOUS", "UNGRADABLE"):
                raise ValueError(f"Invalid {field}")
    return {r["case"]: r for r in rows}


def compare(left, right):
    if left.samefile(right):
        raise ValueError("Supply two independently completed worksheets")
    a, b = read(left), read(right)
    report = {}
    for field in FIELDS[1:-1]:
        disputed = [k for k in a if a[k][field] != b[k][field]]
        uncertain = [k for k in a if {a[k][field], b[k][field]} & {"AMBIGUOUS", "UNGRADABLE"}]
        report[field] = {"agreements": len(a) - len(disputed), "total": len(a),
                         "disputed": disputed, "uncertain": uncertain}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", type=Path)
    group.add_argument("--compare", nargs=2, type=Path)
    args = parser.parse_args()
    if args.export:
        export(args.export)
    else:
        json.dump(compare(*args.compare), sys.stdout, indent=2)

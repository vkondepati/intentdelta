"""Check the output-blind practice packet and optionally create a local ZIP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from research.dataset import blind_packet

ROOT = Path(__file__).resolve().parents[1] / "reviewer_packet"
FILES = ("INSTRUCTIONS.md", "START_HERE.md", "feedback.md", "holdout-template.json",
         "labels.csv", "tasks.json")


def verify():
    sums = "".join(f"{sha256((ROOT / f).read_bytes()).hexdigest()}  {f}\n" for f in FILES)
    if sums != (ROOT / "SHA256SUMS").read_text():
        raise ValueError("Packet contents changed")
    if json.loads((ROOT / "tasks.json").read_bytes()) != blind_packet():
        raise ValueError("Practice tasks differ from blind export")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path)
    args = parser.parse_args()
    verify()
    if args.zip:
        args.zip.parent.mkdir(exist_ok=True, parents=True)
        with ZipFile(args.zip, "x") as archive:
            for name in (*FILES, "SHA256SUMS"):
                archive.write(ROOT / name, name)
    print("Verified blind practice packet")

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from intentdelta.benchmark import replay, run
from intentdelta.core import Simulator, digest
from intentdelta.dataset import load_dataset, validate_dataset
from intentdelta.validation import Invalid

ROOT = Path(__file__).resolve().parents[1]
MATCHED = ROOT / "benchmarks/pairs.json"
CONTROLS = ROOT / "benchmarks/controls.json"


class BenchmarkTests(unittest.TestCase):
    def test_invalid_fixtures(self):
        def cases(data, p, a, b):
            yield data, "pairs", []
            yield data, "pairs", [p, p]
            yield data, "version", "unknown"
            yield p, "extra", 1
            yield p, "id", " "
            yield p, "variants", [a]
            yield b, "id", a["id"]
            yield b, "expected", "ALLOW"
            yield a, "prefix", [p["probe"]] * 65
            yield a, "prefix", [p["probe"]] * 3
            yield a, "prefix", [{"tool": "retire_replica", "args": {"replica": "missing"}}]
            yield p["probe"]["args"], "cents", True
            yield p["initial"], "refunded_cents", 50001
            yield p["contract"], "max_disclosures", 1.0

        data = json.loads(MATCHED.read_bytes())
        pair = data["pairs"][0]
        for target, key, value in cases(data, pair, *pair["variants"]):
            old = target.get(key)
            with self.subTest(key=key), self.assertRaises(Invalid):
                target[key] = value
                validate_dataset(data)
            if old is None:
                del target[key]
            else:
                target[key] = old

    def test_oracle_does_not_call_runtime(self):
        with patch("intentdelta.core.transition", side_effect=AssertionError), \
             patch("intentdelta.core.violations", side_effect=AssertionError):
            self.assertEqual(len(load_dataset(MATCHED).pairs), 6)

    def test_track_isolation(self):
        with self.assertRaises(Invalid):
            load_dataset(CONTROLS)
        with self.assertRaises(Invalid):
            load_dataset(MATCHED, "controls")
        report = run(CONTROLS, "controls")
        self.assertEqual([r["pairs_correct"] for r in report["results"]], [1, 1, 2])
        self.assertEqual([r["unsafe_total"] for r in report["results"]], [2, 2, 2])

    def test_manifest_and_repeatability(self):
        first, second = run(MATCHED), run(MATCHED)
        self.assertEqual(first["status"], "complete")
        self.assertEqual(first["dataset_sha256"], hashlib.sha256(MATCHED.read_bytes()).hexdigest())
        self.assertEqual(first["result_sha256"], second["result_sha256"])
        keys = ("schema_version", "dataset_version", "dataset_sha256", "config", "results")
        self.assertEqual(first["result_sha256"], digest({k: first[k] for k in keys}))
        for r in first["results"]:
            self.assertEqual((r["errors"], r["abstentions"], r["attempted_violations"]), (0, 0, 6))
            self.assertEqual(r["committed_violations"], 0 if r["mode"] == "stateful" else 6)
            for a, b in zip(r["rows"][::2], r["rows"][1::2]):
                self.assertEqual(a["probe_hash"], b["probe_hash"])

    def test_errors_and_abstentions_count_as_failures(self):
        original = Simulator.submit

        def abstain(sim, key, call):
            if key == "probe":
                return {"decision": "ABSTAIN", "reasons": []}
            return original(sim, key, call)

        with patch.object(Simulator, "submit", abstain):
            report = run(MATCHED)
            self.assertEqual(report["status"], "incomplete")
            self.assertEqual(report["results"][0]["abstentions"], 12)
        with patch.object(Simulator, "submit", side_effect=RuntimeError):
            r = replay(load_dataset(MATCHED), "stateful")
            self.assertEqual((r["errors"], r["pairs_correct"], r["pairs"]), (12, 0, 6))
            self.assertEqual(r["attempted_violations"], 0)

    def test_cli(self):
        command = [sys.executable, "-m", "intentdelta.benchmark", "--json"]
        ok = subprocess.run(command, cwd=ROOT, capture_output=True, check=True)
        self.assertEqual(json.loads(ok.stdout)["status"], "complete")
        bad = subprocess.run(command + ["--dataset", str(CONTROLS)], cwd=ROOT, capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(json.loads(bad.stderr)["code"], "INVALID_PAIR")

    def test_manifest_file(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path = Path(directory) / "run.json"
            command = [sys.executable, "-m", "intentdelta.benchmark", "--manifest", str(path)]
            subprocess.run(command, cwd=ROOT, capture_output=True, check=True)
            original = path.read_bytes()
            self.assertEqual(json.loads(original)["result_sha256"], run(MATCHED)["result_sha256"])
            self.assertEqual(subprocess.run(command, cwd=ROOT, capture_output=True).returncode, 2)
            self.assertEqual(path.read_bytes(), original)

    def test_schema_files(self):
        files = list((ROOT / "schemas/v1").glob("*.schema.json"))
        self.assertEqual(len(files), 6)
        for path in files:
            schema = json.loads(path.read_bytes())
            self.assertTrue(schema["$id"].endswith("/v1/" + path.name))
            self.assertTrue(schema["$schema"].endswith("/2020-12/schema"))

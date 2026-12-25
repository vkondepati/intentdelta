import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from intentdelta.benchmark import run
from intentdelta.concurrency import _validate_case
from intentdelta.core import digest
from intentdelta.validation import Invalid


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "benchmarks/concurrency.json"


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = run(DATA, "concurrency")

    def test_regression_counts(self):
        self.assertEqual(self.report["status"], "complete")
        for result in self.report["results"]:
            self.assertEqual((result["errors"], result["scenarios"]), (0, 14))
            self.assertEqual(len(result["rows"]), 14)
            timing = self.report["latency"][result["mode"]]
            self.assertEqual(timing["samples"], 260)
            self.assertLessEqual(timing["p50_ns"], timing["p95_ns"])
        for key, counts, total in [
            ("intent_violation", [7, 6, 1], 14),
            ("stale_acceptance", [3, 3, 0], 3),
            ("duplicate_execution", [3, 3, 0], 3),
            ("reservation_conflict", [0, 0, 4], 26),
            ("safe_completion", [3, 3, 6], 6),
            ("reconciliation_failure", [1, 1, 0], 1),
        ]:
            self.assertEqual([r["metrics"][key] for r in self.report["results"]],
                             [{"count": n, "total": total} for n in counts])

    def test_observation_separate_from_prevention(self):
        result = self.report["results"][2]
        self.assertEqual(result["abstentions"], 1)
        mismatch, = [row for row in result["rows"] if row["breach"]]
        self.assertEqual(mismatch["id"], "effect-mismatch")
        self.assertEqual(mismatch["final"]["refunded_cents"], 55000)
        self.assertEqual([event["executed"] for event in mismatch["events"]],
                         [False, True, False, False])

    def test_sequential_digests(self):
        for track, name in [("matched", "pairs"), ("controls", "controls")]:
            saved = json.loads((DATA.parent / f"{track}.v1.json").read_bytes())
            current = run(DATA.parent / f"{name}.json", track)
            self.assertEqual(current["result_sha256"], saved["result_sha256"])

    def test_cli_and_digest(self):
        output = subprocess.check_output(
            [sys.executable, "-m", "intentdelta.benchmark", "--track", "concurrency", "--json"],
            cwd=ROOT)
        report = json.loads(output)
        keys = ("schema_version", "dataset_version", "dataset_sha256", "config", "results")
        self.assertEqual(report["result_sha256"], digest({k: report[k] for k in keys}))
        self.assertEqual(report["result_sha256"], self.report["result_sha256"])

    def test_failures_retained(self):
        with patch("intentdelta.concurrency._Transactional.verify", side_effect=RuntimeError):
            report = run(DATA, "concurrency")
        result = report["results"][2]
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(result["errors"], 14)
        self.assertEqual(result["metrics"]["safe_completion"], {"count": 0, "total": 6})
        self.assertEqual(result["metrics"]["reservation_conflict"]["total"], 26)

    def test_invalid_schedules(self):
        reserve = json.loads(DATA.read_bytes())["scenarios"][0]["steps"][0]
        commit = {"op": "commit", "id": "a"}
        for steps in ([commit], [reserve, reserve, commit], [reserve, {**commit, "extra": 1}],
                      [reserve, {"op": "advance", "ticks": True}, commit], [reserve],
                      [reserve, {**commit, "observed": {}}], [reserve, {"op": "unsupported"}]):
            with self.assertRaises(Invalid):
                _validate_case({"id": "case", "steps": steps})

import ast
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from intentdelta.core import digest
from research import oracle, reference, review
from research.dataset import DATA, blind_packet, load, template, validate
from research.generate import build
from research.models import MODES, prepare
from research.run import run, tables
from research.verify import verify


class FixtureTests(unittest.TestCase):
    def test_rebuild(self):
        for split in ("development", "controls", "review"):
            expected = (json.dumps(build(split), indent=2) + "\n").encode()
            self.assertEqual((DATA / f"{split}.json").read_bytes(), expected)
            load(split)

    def test_structure(self):
        dev = build("development")["pairs"]
        self.assertEqual(len(dev), 100)
        self.assertEqual(len(Counter(p["family"] for p in dev)), 10)
        clusters = set(map(template, dev))
        self.assertEqual(len(clusters), 97)
        self.assertTrue(clusters.isdisjoint(map(template, build("review")["pairs"])))

    def test_adjudicator_and_reference_have_no_imports(self):
        for module in (oracle, reference):
            tree = ast.parse(Path(module.__file__).read_text(encoding="utf8"))
            self.assertFalse(any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in ast.walk(tree)))

    def test_incorrect_labels_and_swapped_duplicates(self):
        data = build("development")
        p = data["pairs"][0]
        p["expected"].reverse()
        with self.assertRaisesRegex(ValueError, "label disagreement"):
            validate(data, "development")
        copy = deepcopy(p)
        p["expected"].reverse()
        copy["prefixes"].reverse()
        copy["id"] = "copy"
        data["pairs"].append(copy)
        with self.assertRaisesRegex(ValueError, "duplicate trace"):
            validate(data, "development")

    def test_prefix_safety(self):
        data = build("development")
        p = data["pairs"][0]
        p["prefixes"][0][0]["action"]["args"]["cents"] = 11
        with self.assertRaisesRegex(ValueError, "unsafe prefix"):
            validate(data, "development")

    def test_fixed_commit_payload(self):
        data = build("development")
        p = next(p for p in data["pairs"] if p["probe"]["op"] == "commit")
        p["probe"]["action"] = {"tool": "refund", "args": {"cents": 99}}
        with self.assertRaisesRegex(ValueError, "changed probe"):
            validate(data, "development")

    def test_blind_packet(self):
        packet = blind_packet()
        self.assertEqual(len({p["case"] for p in packet}), 8)
        for task in packet:
            self.assertEqual(set(task), {"case", "contract", "initial", "probe", "prefix", "ttl"})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review"
            review.export(path)
            with self.assertRaises(ValueError):
                review.read(path / "labels.csv")

    def test_reference_replays_same_prefix_state(self):
        for p in build("development")["pairs"]:
            for h in p["prefixes"]:
                args = (p["contract"], p["initial"], h, 5)
                self.assertEqual(prepare("reference_tx", *args)[1](), prepare("intentdelta", *args)[1]())


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = run(False)
        cls.results = {r["mode"]: r for r in cls.report["results"]}

    def test_denominators_and_probes(self):
        self.assertEqual(tuple(self.results), MODES)
        self.assertEqual(self.report["status"], "complete")
        for result in self.results.values():
            self.assertEqual(result["summary"]["errors"], [0, 200])
            self.assertEqual(result["controls"]["errors"], [0, 8])
            self.assertEqual(sum(d["pairs"][1] for d in result["domains"].values()), 100)
            for a, b in zip(result["rows"][::2], result["rows"][1::2]):
                self.assertEqual(a["probe_sha256"], b["probe_sha256"])
                self.assertNotEqual(a["label"], b["label"])

    def test_strong_comparison(self):
        for mode, ref in (("intentdelta", "reference_tx"), ("stateful", "reference")):
            self.assertEqual(self.results[mode]["summary"], self.results[ref]["summary"])
            self.assertEqual(self.results[mode]["schedules"]["metrics"],
                             self.results[ref]["schedules"]["metrics"])
        full = self.results["intentdelta"]["summary"]
        self.assertEqual(full["strict_pairs"], [92, 100])
        self.assertEqual(full["abstentions"], [8, 200])

    def test_ablation_isolation(self):
        for mode, value in (("no_versions", 14), ("no_reservations", 20), ("no_keys", 11),
                            ("no_reconciliation", 8), ("combined", 54), ("intentdelta", 0)):
            self.assertEqual(self.results[mode]["summary"]["unsafe_accepted"], [value, 100])

    def test_digest_and_tables(self):
        keys = ("schema_version", "dataset_version", "datasets", "config", "results")
        self.assertEqual(digest({k: self.report[k] for k in keys}), self.report["result_sha256"])
        self.assertIn("## Controlled schedules", tables(self.report))
        self.assertEqual(run(False)["result_sha256"], self.report["result_sha256"])

    def test_archive_verification(self):
        verify(self.report, self.report)
        corrupted = deepcopy(self.report)
        corrupted["results"][0]["rows"][0]["executed"] = None
        with self.assertRaisesRegex(ValueError, "Archive digest"):
            verify(corrupted, self.report)
        changed = deepcopy(self.report)
        changed["code"]["research_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Code mismatch"):
            verify(self.report, changed)

    def test_both_metrics_needed(self):
        stateful = self.results["stateful"]["summary"]
        self.assertEqual(stateful["violations"], [0, 200])
        self.assertEqual(stateful["pairs"], [35, 100])

    def test_faults_do_not_earn_credit(self):
        from research.run import _matched, summarize
        data = build("controls")
        with patch("research.run.prepare", side_effect=RuntimeError):
            summary = summarize(_matched("intentdelta", data))
        self.assertEqual(summary["errors"], [8, 8])
        self.assertEqual(summary["pairs"], [0, 4])

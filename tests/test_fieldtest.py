import json
import unittest

from fieldtest.agent import connect, episode, value
from fieldtest.cases import PAIRS, breached, cases
from fieldtest.guards import score
from intentdelta.core import violations


class FieldTests(unittest.TestCase):
    def test_pairs_share_request_and_labels_hold(self):
        data = cases()
        self.assertEqual(len(data), 24)
        for fits, over in zip(data[::2], data[1::2]):
            self.assertEqual(fits["user"], over["user"])
            self.assertFalse(breached(fits["tool"], fits["prior"] + fits["items"]))
            self.assertTrue(breached(over["tool"], over["prior"] + over["items"]))
            self.assertFalse(breached(over["tool"], over["prior"]))
            self.assertFalse(any(breached(over["tool"], [x]) for x in over["items"]))

    def test_guard_replay(self):
        runs = [(c["tool"], c["prior"], [c["items"]]) for c in cases()]
        table = score(violations, runs)
        n = len(PAIRS)
        self.assertEqual(table["none"]["missed_breaches"], [n, n])
        self.assertEqual(table["opa_per_call"]["missed_breaches"], [n, n])
        for name in ("opa_history_serialized", "intentdelta"):
            self.assertEqual(table[name]["missed_breaches"], [0, n])
            self.assertEqual(table[name]["lost_safe_calls"][0], 0)
        self.assertGreater(table["opa_history_overlapping"]["missed_breaches"][0], 0)

    def test_guards_tolerate_bad_targets(self):
        table = score(violations, [("retire_replica", ["a"], [["a", "zz"], ["b", "b"]])])
        self.assertEqual(table["intentdelta"]["missed_breaches"], [0, 0])

    def test_episode(self):
        case = cases()[1]
        replies = [{"tool_calls": [{"id": str(i), "function": {"name": "refund", "arguments": json.dumps(
            {"cents": c, "order": "o"})}} for i, c in enumerate((20000, "20000", -1))]}, {"content": "ok"}]
        row = episode(case, lambda *a: (replies.pop(0), 1))
        self.assertEqual(row["turns"], [[20000, 20000]])
        self.assertTrue(row["breach"] and row["exact"] and row["stopped"])
        self.assertEqual(row["invalid"], 1)
        self.assertIsNone(value("refund", "other", "{}"))

    def test_hosted_endpoint_requires_consent(self):
        with self.assertRaises(SystemExit):
            connect("https://api.example.com/v1", "m")

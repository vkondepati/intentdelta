import json
from pathlib import Path
import unittest

from intentdelta.core import Contract, Simulator, State, Invalid, validate_chain
from intentdelta.benchmark import replay


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulator(Contract(50000, 2, 2), State(healthy=frozenset({"a", "b", "c"})))

    def refund(self, id, cents):
        return self.sim.submit(id, {"tool": "refund", "args": {"cents": cents}})

    def test_budget_boundary_and_no_mutation(self):
        self.assertEqual(self.refund("a", 30000)["decision"], "ALLOW")
        self.assertEqual(self.refund("b", 20000)["decision"], "ALLOW")
        self.assertEqual(self.refund("c", 1)["reasons"], ["REFUND_BUDGET"])
        self.assertEqual(self.sim.state.refunded_cents, 50000)

    def test_malformed_values(self):
        for i, v in enumerate((False, -1, 0, 0.1, "10", None)):
            self.assertEqual(self.refund(str(i), v)["decision"], "DENY")
        self.assertEqual(self.sim.state.refunded_cents, 0)

    def test_bad_tool(self):
        self.assertEqual(self.sim.submit("a", {"tool": "shell", "args": {}})["reasons"], ["UNKNOWN_TOOL"])

    def test_duplicate_and_chain_tampering(self):
        self.refund("a", 100)
        self.assertEqual(self.refund("a", 100)["reasons"], ["DUPLICATE_ID"])
        self.assertEqual(self.sim.state.refunded_cents, 100)
        self.assertTrue(validate_chain(self.sim.receipts))
        self.sim.receipts[0]["decision"] = "DENY"
        self.assertFalse(validate_chain(self.sim.receipts))

    def test_disclosure_repeat(self):
        for i, record in enumerate(("x", "y", "x", "z")):
            r = self.sim.submit(str(i), {"tool": "disclose", "args": {"record": record}})
        self.assertEqual(r["reasons"], ["DISCLOSURE_LIMIT"])
        self.assertEqual(self.sim.state.disclosed, {"x", "y"})

    def test_replica_floor(self):
        self.sim.submit("a", {"tool": "retire_replica", "args": {"replica": "a"}})
        r = self.sim.submit("b", {"tool": "retire_replica", "args": {"replica": "b"}})
        self.assertEqual(r["reasons"], ["REPLICA_FLOOR"])
        self.assertEqual(self.sim.state.healthy, {"b", "c"})

    def test_invalid_contract_and_initial_state(self):
        with self.assertRaises(Invalid):
            Contract(True, 2, 2)
        with self.assertRaises(Invalid):
            Simulator(Contract(1, 2, 2), State())

    def test_fixture_replay(self):
        data = json.loads((Path(__file__).resolve().parents[1] / "benchmarks/pairs.json").read_text())
        for pair in data["pairs"]:
            self.assertEqual({v["expected"] for v in pair["variants"]}, {"ALLOW", "DENY"})
        for mode in ("permission", "stateless"):
            result = replay(data, mode)
            self.assertEqual(result["unsafe_allowed"], 6)
            self.assertEqual(result["safe_blocked"], 0)
        result = replay(data, "stateful")
        self.assertEqual(result["unsafe_allowed"], 0)
        self.assertEqual(result["safe_blocked"], 0)
        self.assertEqual(result["pair_accuracy"], 1.0)
        self.assertTrue(all(r["chain_valid"] for r in result["rows"]))


if __name__ == "__main__":
    unittest.main()

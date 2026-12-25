import unittest

from intentdelta.core import Contract, Simulator, State, digest, validate_chain
from intentdelta.validation import MAX_BYTES, MAX_INT, Invalid, parse_json


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulator(Contract(1, 1, 0), State())
        self.action = {"tool": "refund", "args": {"cents": 1}}

    def test_json_rejections(self):
        for raw in (b'{', b'{}{}', b'{"a":1,"a":2}', b'NaN', b'Infinity', b'-Infinity',
                    b'1.0', b'1e0', b'9' * 5000, b'\xff', b'"\\ud800"', b'[' * 2000 + b']' * 2000,
                    b'[' * 17 + b'0' + b']' * 17, b' ' * MAX_BYTES + b'0'):
            with self.subTest(raw=raw[:16]), self.assertRaises(Invalid) as err:
                parse_json(raw)
            self.assertTrue(err.exception.code)
            self.assertTrue(err.exception.path.startswith("$"))

    def test_json_boundaries(self):
        self.assertEqual(parse_json(b' ' * (MAX_BYTES - 1) + b'0'), 0)
        parse_json(b'[' * 16 + b'0' + b']' * 16)
        self.assertEqual(parse_json(str(MAX_INT).encode()), MAX_INT)

    def test_contract_and_state_types(self):
        for value in (True, False, 1.0, -1, None, MAX_INT + 1):
            with self.assertRaises(Invalid):
                State(value)
            with self.assertRaises(Invalid):
                Contract(1, value, 0)
        for value in (None, {}, [], {"refunded_cents": 0, "healthy": [], "disclosed": ["x", "x"]},
                      {**State().as_dict(), "unexpected": 1}):
            with self.assertRaises(Invalid):
                State.from_dict(value)
        with self.assertRaises(Invalid):
            Contract.from_dict({**vars(self.sim.contract), "extra": 0})
        with self.assertRaises(Invalid):
            State(healthy={"x"})
        with self.assertRaises(Invalid):
            Simulator(self.sim.contract, State(2))
        with self.assertRaises(Invalid):
            Simulator(self.sim.contract, State(disclosed=frozenset(("x", "y"))))

    def test_ids_and_limits(self):
        for value in ("", " ", "a\n", "a/b", "x" * 65, 0, True, [], None):
            with self.assertRaises(Invalid):
                self.sim.submit(value, self.action)
        self.assertEqual(self.sim.receipts, [])
        self.sim.submit("x" * 64, self.action)
        ids = frozenset(str(i) for i in range(1024))
        State(MAX_INT, ids)
        with self.assertRaises(Invalid):
            State(MAX_INT, ids | {"extra"})

    def test_malformed_denial_is_auditable(self):
        circular = {}
        circular["self"] = circular
        for i, action in enumerate((circular, None, [], {"tool": [], "args": {}},
                                    {**self.action, "contract": {}},
                                    {"tool": "refund", "args": {"cents": 1, "extra": 1}},
                                    {"tool": "refund", "args": {"cents": float("nan")}},
                                    {"tool": "disclose", "args": {"record": " "}},
                                    {"tool": "retire_replica", "args": {"replica": "x"}})):
            receipt = self.sim.submit(str(i), action)
            self.assertEqual(receipt["decision"], "DENY")
            self.assertEqual(receipt["before_hash"], receipt["after_hash"])
            self.assertIs(self.sim.state, self.sim.initial)
        self.assertEqual(self.sim.submit("0", self.action)["reasons"], ["DUPLICATE_ID"])
        self.assertTrue(validate_chain(self.sim.receipts))

    def test_duplicate_changed_payload_and_receipt_copy(self):
        first = self.sim.submit("a", self.action)
        first["decision"] = "DENY"
        second = self.sim.submit("a", {"tool": "disclose", "args": {"record": "x"}})
        self.assertEqual(second["reasons"], ["DUPLICATE_ID"])
        self.assertEqual(self.sim.state, State(1))
        self.assertTrue(validate_chain(self.sim.receipts))

    def test_malformed_and_rehashed_receipts(self):
        original = self.sim.submit("a", self.action)
        for chain in (None, [], {}, [None], [{}], [original, []]):
            self.assertFalse(validate_chain(chain))
        for change in (dict(seq=True), dict(extra=0), dict(decision="MAYBE"), dict(mode="other"),
                       dict(action_id=" "), dict(action_hash=None), dict(reasons=[{}]),
                       dict(decision="DENY", reasons=["REFUND_BUDGET"]), dict(before_hash="bad")):
            body = {**original, **change}
            del body["receipt_hash"]
            self.assertFalse(validate_chain([{**body, "receipt_hash": digest(body)}]))

    def test_overflow_and_zero_budget(self):
        for limit in (0, MAX_INT):
            sim = Simulator(Contract(limit, 0, 0), State(limit))
            self.assertEqual(sim.submit("a", self.action)["decision"], "DENY")
            self.assertEqual(sim.state, sim.initial)
            self.assertTrue(validate_chain(sim.receipts))

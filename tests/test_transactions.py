import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from itertools import permutations
from threading import Barrier

from intentdelta.core import Contract, State, digest, violations
from intentdelta.transactions import Ledger, validate_log
from intentdelta.validation import Invalid


def refund(amount):
    return {"tool": "refund", "args": {"cents": amount}}


def retire(name):
    return {"tool": "retire_replica", "args": {"replica": name}}


def disclose(name):
    return {"tool": "disclose", "args": {"record": name}}


def race(*calls):
    gate = Barrier(len(calls), timeout=10)

    def worker(call):
        gate.wait()
        return call()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(worker, calls))


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.operator = object()
        self.initial = State(healthy=frozenset("abc"))
        self.contract = Contract(50000, 1, 2)
        self.ledger = Ledger("cap", self.contract, self.initial, operator=self.operator)
        self.first = self.ledger.snapshot

    def reserve(self, name, action, key=None):
        return self.ledger.reserve(name, key or name, action, self.ledger.snapshot)

    def commit(self, ticket, **kwargs):
        return self.ledger.commit(ticket["agent_id"], ticket["transaction_id"],
                                  ticket["receipt_hash"], **kwargs)

    def tearDown(self):
        if self.ledger.receipts:
            self.assertTrue(validate_log(self.ledger.receipts))

    def test_atomic_shared_limits(self):
        for left, right in [(refund(30000), refund(30000)), (retire("a"), retire("b")),
                            (retire("a"), retire("a")), (disclose("x"), disclose("y"))]:
            with self.subTest(left=left, right=right):
                ledger = Ledger("cap", self.contract, self.initial, operator=self.operator)
                results = race(lambda: ledger.reserve("x", "x", left, self.first),
                               lambda: ledger.reserve("y", "y", right, self.first))
                self.assertCountEqual([r["decision"] for r in results], ["ALLOW", "DENY"])
                self.assertFalse(violations(ledger.projected, self.contract))
                for ticket in results:
                    ledger.commit(ticket["agent_id"], ticket["transaction_id"], ticket["receipt_hash"])
                self.assertEqual(ledger.snapshot.version, 1)
                self.assertTrue(validate_log(ledger.receipts))

    def test_compatible_holds_require_fresh_token(self):
        x, y = race(lambda: self.reserve("x", refund(30000)),
                    lambda: self.reserve("y", refund(20000)))
        self.assertEqual(self.ledger.projected.refunded_cents, 50000)
        self.commit(x)
        self.assertEqual(self.commit(y)["reason"], "STALE_STATE")
        fresh = self.ledger.refresh("y", y["transaction_id"], self.ledger.snapshot)
        self.assertEqual(self.commit(y)["reason"], "INVALID_TOKEN")
        self.assertEqual(self.commit(fresh)["status"], "COMMITTED")
        self.assertEqual(self.ledger.snapshot.version, 2)
        self.assertEqual(self.ledger.snapshot.state.refunded_cents, 50000)

    def test_concurrent_retries(self):
        tickets = race(*[lambda: self.reserve("a", refund(10000)) for _ in range(8)])
        self.assertEqual(len({r["transaction_id"] for r in tickets}), 1)
        results = race(*[lambda: self.commit(tickets[0]) for _ in range(8)])
        self.assertEqual(len({r["receipt_hash"] for r in results}), 1)
        self.assertEqual(self.ledger.snapshot.state.refunded_cents, 10000)
        self.assertEqual(len(self.ledger.receipts), 2)

    def test_concurrent_conflicting_payloads(self):
        tickets = race(lambda: self.reserve("a", refund(1)), lambda: self.reserve("a", refund(2)))
        self.assertCountEqual([t["reason"] for t in tickets], ["RESERVED", "KEY_CONFLICT"])
        for t in tickets:
            self.commit(t)
        self.assertEqual(self.ledger.snapshot.version, 1)

    def test_commit_cancel_linearization(self):
        t = self.reserve("x", refund(20000))
        a, b = race(lambda: self.commit(t), lambda: self.ledger.cancel("x", t["transaction_id"]))
        self.assertEqual(a, b)
        self.assertEqual(self.ledger.snapshot.state.refunded_cents,
                         20000 if a["status"] == "COMMITTED" else 0)

    def test_idempotency_principal_and_payload(self):
        ticket = self.reserve("a", refund(10))
        for other in (self.reserve("b", refund(10), "a"), self.reserve("a", refund(11))):
            self.assertEqual(other["reason"], "KEY_CONFLICT")
            self.assertEqual(self.commit(other)["decision"], "DENY")
        with self.assertRaises(Invalid):
            self.ledger.commit("b", ticket["transaction_id"], ticket["receipt_hash"])
        self.assertEqual(self.commit(ticket), self.reserve("a", refund(10)))

    def test_expiry_and_cancellation(self):
        a = self.reserve("a", refund(50000))
        denied = self.reserve("b", refund(1))
        self.ledger.advance(4)
        self.assertEqual(self.ledger.projected.refunded_cents, 50000)
        self.ledger.advance()
        self.assertEqual(self.commit(a)["status"], "EXPIRED")
        self.assertEqual(self.commit(denied)["status"], "ABORTED")
        c = self.reserve("c", refund(50000))
        self.ledger.cancel("c", c["transaction_id"])
        self.assertEqual(self.commit(c)["reason"], "CANCELLED")
        self.assertEqual(self.ledger.projected, self.initial)
        self.assertEqual(self.ledger.snapshot, self.first)

    def test_shared_record_remains_reserved(self):
        a = self.reserve("a", disclose("x"))
        b = self.reserve("b", disclose("x"))
        self.ledger.cancel("a", a["transaction_id"])
        self.assertEqual(self.reserve("c", disclose("y"))["decision"], "DENY")
        self.assertEqual(self.commit(b)["status"], "COMMITTED")

    def test_contract_change_and_key_binding(self):
        ticket = self.reserve("a", refund(200))
        updated = Contract(100, 1, 2)
        for authority, version in [(self.operator, 1), (object(), 2), (self.operator, True)]:
            with self.assertRaises(Invalid):
                self.ledger.replace_contract(authority, updated, version)
        self.ledger.replace_contract(self.operator, updated, 2)
        self.assertEqual(self.commit(ticket)["reason"], "STALE_CONTRACT")
        self.assertEqual(self.reserve("a", refund(200))["reason"], "KEY_CONFLICT")
        self.assertEqual(self.ledger.reserve("b", "b", refund(1), self.first)["decision"], "DENY")
        self.assertEqual(self.reserve("c", refund(101))["reason"], "REFUND_BUDGET")
        self.assertEqual(self.ledger.snapshot.state, self.initial)

    def test_unknown_escalate_and_hard_limit(self):
        for key, amount, snapshot, expected in [
                ("m", 1, None, "UNKNOWN"), ("r", 1, self.first, "ESCALATE"),
                ("h", 50001, self.first, "DENY")]:
            ticket = self.ledger.reserve("a", key, refund(amount), snapshot, review=True)
            self.assertEqual(ticket["decision"], expected)
            self.assertEqual(self.commit(ticket)["status"], "ABORTED")
        self.assertEqual(self.ledger.snapshot, self.first)
        self.assertEqual(self.ledger.projected, self.initial)

    def test_observed_breach_is_retained_and_halts(self):
        a = self.reserve("a", refund(1))
        b = self.reserve("b", refund(2))
        actual = replace(self.initial, refunded_cents=60000)
        outcome = self.commit(a, observed=actual)
        self.assertEqual(outcome["status"], "RECONCILIATION_REQUIRED")
        self.assertEqual(outcome["observed"], actual.as_dict())
        self.assertEqual(outcome["predicted"]["refunded_cents"], 1)
        self.assertEqual(self.commit(a), outcome)
        self.assertEqual(self.commit(b)["status"], "ABORTED")
        self.assertEqual(self.reserve("c", refund(1))["decision"], "UNKNOWN")
        self.assertEqual(self.ledger.snapshot.state, actual)
        for state in (actual, self.initial):
            with self.assertRaises(Invalid):
                self.ledger.resolve(self.operator, state)
        self.assertTrue(self.ledger.blocked)

    def test_unobserved_and_operator_resolution(self):
        ticket = self.reserve("a", disclose("x"))
        outcome = self.commit(ticket, observed=None)
        self.assertEqual(outcome["commit_outcome"], "UNOBSERVED")
        with self.assertRaises(Invalid):
            self.ledger.resolve(object(), self.initial)
        self.ledger.resolve(self.operator, self.initial)
        self.assertFalse(self.ledger.blocked)
        self.assertEqual(self.ledger.snapshot.version, 2)
        self.assertEqual(self.commit(ticket), outcome)
        self.assertEqual(self.reserve("b", refund(2))["decision"], "ALLOW")

    def test_safe_discrepancy_also_blocks(self):
        actual = replace(self.initial, disclosed=frozenset({"z"}))
        self.commit(self.reserve("a", disclose("x")), observed=actual)
        self.assertTrue(self.ledger.blocked)
        self.ledger.resolve(self.operator, actual)
        self.assertEqual(self.reserve("b", disclose("x"))["decision"], "DENY")

    def test_snapshot_and_receipt_isolation(self):
        with self.assertRaises(FrozenInstanceError):
            self.first.version = 5
        action = refund(100)
        t = self.reserve("a", action)
        action["args"]["cents"] = 200
        t["action"]["args"]["cents"] = 300
        self.commit(t)
        self.assertEqual(self.ledger.snapshot.state.refunded_cents, 100)
        self.assertEqual(self.first.state, self.initial)
        stale = self.ledger.reserve("b", "b", refund(1), self.first)
        self.assertEqual(stale["reason"], "STALE_SNAPSHOT")
        fake = replace(self.ledger.snapshot, version=True)
        self.assertEqual(self.ledger.reserve("c", "c", refund(1), fake)["decision"], "DENY")

    def test_receipt_integrity(self):
        self.commit(self.reserve("a", refund(1)))
        log = self.ledger.receipts
        log[0]["predicted"]["refunded_cents"] = 123
        self.assertFalse(validate_log(log))
        for change in ({"seq": True}, {"decision": "UNKNOWN"}, {"extra": 1}, {"action_hash": "0"*64}):
            log = self.ledger.receipts
            log[-1].update(change)
            del log[-1]["receipt_hash"]
            log[-1]["receipt_hash"] = digest(log[-1])
            self.assertFalse(validate_log(log))

    def test_serial_interleavings(self):
        schedules = 0
        for order in permutations("aAbBcC"):
            if any(order.index(k) > order.index(k.upper()) for k in "abc"):
                continue
            schedules += 1
            ledger = Ledger("cap", self.contract, self.initial, operator=self.operator)
            pending = {}
            for op in order:
                if op.islower():
                    pending[op] = ledger.reserve(op, op, refund(20000), ledger.snapshot)
                else:
                    t = pending[op.lower()]
                    ledger.commit(op.lower(), t["transaction_id"], t["receipt_hash"])
                self.assertLessEqual(ledger.projected.refunded_cents, 50000)
                self.assertLessEqual(ledger.snapshot.state.refunded_cents, ledger.projected.refunded_cents)
        self.assertEqual(schedules, 90)

    def test_invalid_ingress(self):
        for bad in (0, True, -1, 1.0):
            with self.assertRaises(Invalid):
                self.ledger.advance(bad)
        for name, action in [(" ", refund(1)), ("x", refund(True)), ("x", {"tool": "unknown"})]:
            with self.assertRaises(Invalid):
                self.reserve(name, action)
        self.assertEqual(self.ledger.receipts, [])

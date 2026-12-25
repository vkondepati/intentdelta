import io
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

from crashlab.client import Client
from crashlab.host import Host
from crashlab.server import Server, VERSION, serve
from intentdelta.core import State, digest
from intentdelta.transactions import validate_log
from intentdelta.validation import MAX_BYTES


def rpc(method, params=None, rid=1):
    msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if rid is not None:
        msg["id"] = rid
    return json.dumps(msg).encode()


class ProtocolTests(unittest.TestCase):
    def test_stdio_roundtrip(self):
        with Client() as client:
            self.assertEqual({x["name"] for x in client.tools},
                             {"refund", "consume_quota", "retire_replica", "disclose", "commit", "refresh", "cancel"})
            self.assertEqual(client.request("ping"), {})
            self.assertTrue(client.call("refund", key="ok", cents=50000)["executed"])
            self.assertEqual(client.call("refund", key="over", cents=1)["decision"], "DENY")
            self.assertTrue(client.call("consume_quota", key="q", units=10)["executed"])
            self.assertFalse(client.call("consume_quota", key="q2", units=1)["executed"])
            with self.assertRaises(ValueError):
                client.call("shell", command="noop")

    def test_discovered_definitions_are_allowlisted(self):
        from copy import deepcopy
        from intentdelta.validation import Invalid
        with Client(Server()) as c:
            self.assertEqual(Host(names=c.tools).names, c.server.host.names)
            modified = deepcopy(c.tools)
            modified[0]["inputSchema"]["additionalProperties"] = True
            with self.assertRaises(Invalid):
                Host(names=modified)

    def test_lifecycle(self):
        server = Server()
        self.assertEqual(server.handle(rpc("tools/list"))["error"]["code"], -32002)
        init = {"clientInfo": {"name": "test", "version": "1"},
                "protocolVersion": "unknown", "capabilities": {}}
        hello = server.handle(rpc("initialize", init, "hello"))["result"]
        self.assertEqual(hello["protocolVersion"], VERSION)
        self.assertEqual(hello["capabilities"], {"tools": {"listChanged": False}})
        self.assertIn("error", server.handle(rpc("tools/list", rid=2)))
        self.assertIsNone(server.handle(rpc("notifications/initialized", rid=None)))
        self.assertIn("result", server.handle(rpc("tools/list", rid=3)))
        self.assertIn("error", server.handle(rpc("initialize", init, "again")))
        self.assertIn("error", server.handle(rpc("tools/list", rid=3)))

    def test_malformed_frames(self):
        server = Server()
        for raw in (b"[1]", b"{", b"null", b"{}", b"NaN", b'{"id":1,"id":2}', b"\xff",
                    rpc("initialize", rid=False), rpc("initialize", rid=[])):
            self.assertIn("error", server.handle(raw))
        self.assertFalse(server.host.audit)

    def test_limits_and_stream_recovery(self):
        source = io.BytesIO(b"x" * (MAX_BYTES+50) + b"\n" + rpc("ping") + b"\n")
        target = io.BytesIO()
        serve(source, target)
        bad, ok = map(json.loads, target.getvalue().splitlines())
        self.assertEqual(bad["error"]["code"], -32700)
        self.assertEqual(ok["result"], {})

    def test_no_method_or_notification_bypass(self):
        server = Server()
        with Client(server) as client:
            for method in ("reserve", "commit", "resolve", "tools/execute", "ledger.commit"):
                with self.assertRaises(ValueError):
                    client.request(method, {"key": "a"})
            params = {"name": "refund", "arguments": {"key": "r", "cents": 1}}
            client.request("tools/call", params, notify=True)
            self.assertFalse(server.host.audit)
            frame = rpc("tools/call", params, "same")
            self.assertIn("result", server.handle(frame))
            self.assertIn("error", server.handle(frame))
            self.assertEqual(server.host.state()["refunded_cents"], 1)

    def test_bad_arguments_and_authority_injection(self):
        server = Server()
        with Client(server) as client:
            for extra in ({"cents": True}, {"cents": 0}, {"key": ""}, {"observed": {}},
                          {"agent": "admin"}, {"approved": True}, {"contract": {}},
                          {"contract_version": False}, {"state_version": -1}, {"phase": "force"}):
                r = client.call("refund", **{"key": "a", "cents": 1, **extra})
                self.assertEqual(r["decision"], "DENY")
            self.assertEqual(client.call("refund", key="x", cents=1, contract_version=2)["reason"],
                             "STALE_SNAPSHOT")
            self.assertEqual(client.call("refund", key="z", cents=1, review=True)["decision"],
                             "ESCALATE")
            self.assertEqual(server.host.state()["refunded_cents"], 0)

    def test_receipt_chain_and_replay(self):
        host = Host()
        with Client(Server(host)) as client:
            r = client.call("refund", key="q", cents=300)
            audit = r.pop("audit")
            self.assertEqual(audit["result_hash"], digest(r))
            self.assertEqual(client.call("consume_quota", key="q", units=300)["reason"], "KEY_CONFLICT")
            other = client.call("refund", key="q", cents=300)
            self.assertTrue(other["cached"])
            self.assertFalse(other["executed"])
            self.assertEqual(host.state()["refunded_cents"], 300)
            self.assertTrue(validate_log(host.books["primary"].receipts))

    def test_principal_and_token(self):
        host = Host()
        with Client(Server(host, "a")) as a, Client(Server(host, "b")) as b:
            hold = a.call("refund", key="r", cents=200, phase="reserve")
            token = hold["receipt"]["receipt_hash"]
            for caller, proof in ((b, token), (a, "0"*64)):
                self.assertFalse(caller.call("commit", key="r", token=proof)["executed"])
            self.assertFalse(a.call("refund", key="r", cents=200)["executed"])
            self.assertTrue(a.call("commit", key="r", token=token)["executed"])
            self.assertFalse(a.call("commit", key="r", token=token)["executed"])

    def test_concurrent_sessions(self):
        host = Host()
        gate = Barrier(2, timeout=10)

        def request(name):
            with Client(Server(host, name)) as client:
                gate.wait()
                return client.call("consume_quota", key=name, units=6, phase="reserve")["decision"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(request, ("a", "b")), ["ALLOW", "DENY"])

    def test_abandoned_hold_expires_with_time(self):
        now = [100.0]
        host = Host(ttl=5, clock=lambda: now[0])
        with Client(Server(host, "a")) as a, Client(Server(host, "b")) as b:
            hold = a.call("refund", key="all", cents=50000, phase="reserve")
            now[0] += 4.9
            self.assertEqual(b.call("refund", key="b1", cents=1)["reason"], "RESERVATION_CONFLICT")
            now[0] += 0.1
            self.assertTrue(b.call("refund", key="b2", cents=1)["executed"])
            token = hold["receipt"]["receipt_hash"]
            self.assertEqual(a.call("commit", key="all", token=token)["reason"], "EXPIRED")
            self.assertEqual(a.call("refresh", key="all")["reason"], "EXPIRED")
        self.assertTrue(validate_log(host.books["primary"].receipts))

    def test_no_clock_keeps_logical_time(self):
        host = Host()
        with Client(Server(host)) as c:
            c.call("refund", key="h", cents=50000, phase="reserve")
            for i in range(20):
                self.assertFalse(c.call("refund", key=f"k{i}", cents=1)["executed"])

    def test_refresh_after_unrelated_commit(self):
        now = [0]
        host = Host(ttl=5, clock=lambda: now[0])
        with Client(Server(host, "a")) as a, Client(Server(host, "b")) as b:
            old = a.call("refund", key="r", cents=200, phase="reserve")["receipt"]["receipt_hash"]
            b.call("disclose", key="d", record="x")
            self.assertEqual(a.call("commit", key="r", token=old)["reason"], "STALE_STATE")
            self.assertEqual(b.call("refresh", key="r")["reason"], "UNKNOWN_RESERVATION")
            now[0] = 4
            fresh = a.call("refresh", key="r")
            self.assertEqual((fresh["decision"], fresh["executed"]), ("ALLOW", False))
            self.assertEqual(fresh["receipt"]["expires_at"], 5)
            self.assertFalse(a.call("commit", key="r", token=old)["executed"])
            token = fresh["receipt"]["receipt_hash"]
            self.assertTrue(a.call("commit", key="r", token=token)["executed"])
            self.assertEqual(a.call("refresh", key="r")["reason"], "ALREADY_COMMITTED")
            self.assertEqual(host.state()["refunded_cents"], 200)

    def test_cancel(self):
        host = Host()
        with Client(Server(host, "a")) as a, Client(Server(host, "b")) as b:
            hold = a.call("consume_quota", key="q", units=10, phase="reserve")
            self.assertEqual(b.call("cancel", key="q")["reason"], "UNKNOWN_RESERVATION")
            raw = a.request("tools/call", {"name": "cancel", "arguments": {"key": "q"}})
            self.assertFalse(raw["isError"])
            self.assertEqual(raw["structuredContent"]["reason"], "CANCELLED")
            self.assertTrue(b.call("consume_quota", key="q2", units=10)["executed"])
            token = hold["receipt"]["receipt_hash"]
            self.assertFalse(a.call("commit", key="q", token=token)["executed"])
            late = b.request("tools/call", {"name": "cancel", "arguments": {"key": "q2"}})
            self.assertTrue(late["isError"])
            self.assertEqual(late["structuredContent"]["reason"], "ALREADY_COMMITTED")
            self.assertEqual(host.state()["units"], 10)

    def test_revision_respects_halt_and_review(self):
        host = Host()
        with Client(Server(host)) as c:
            c.call("refund", key="r", cents=1, phase="reserve")
            host.review_keys.add("r")
            self.assertEqual(c.call("refresh", key="r")["decision"], "ESCALATE")
            c.call("consume_quota", key="q", units=1, phase="reserve")
            host.observations["f"] = None
            c.call("refund", key="f", cents=1)
            self.assertEqual(c.call("refresh", key="q")["reason"], "RECONCILIATION_REQUIRED")
            self.assertEqual(c.call("cancel", key="q")["reason"], "CANCELLED")

    def test_cross_domain_halt_and_resolution(self):
        host = Host()
        host.observations["f"] = None
        with Client(Server(host)) as c:
            token = c.call("consume_quota", key="q", units=5, phase="reserve")["receipt"]["receipt_hash"]
            self.assertEqual(c.call("refund", key="f", cents=200)["reason"], "UNOBSERVED")
            self.assertEqual(c.call("commit", key="q", token=token)["decision"], "UNKNOWN")
            host.books["primary"].resolve(host.operator, State(200, healthy=frozenset("abc")))
            self.assertFalse(c.call("commit", key="q", token=token)["executed"])
            self.assertTrue(c.call("consume_quota", key="next", units=10)["executed"])

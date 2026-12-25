"""The only effect boundary in the MCP simulator is Ledger.commit."""
from threading import RLock

from intentdelta.core import Contract, State, digest, validate_action
from intentdelta.transactions import Ledger
from intentdelta.validation import MAX_INT, Invalid, fields, identifier, integer

DEFAULT = Contract(50000, 2, 2)
START = State(healthy=frozenset("abc"))
PARAMS = {"refund": "cents", "disclose": "record", "retire_replica": "replica",
          "consume_quota": "units"}
ID = {"type": "string", "maxLength": 64, "pattern": "^[A-Za-z0-9][A-Za-z0-9_.-]*$"}
LIFECYCLE = ("commit", "refresh", "cancel")
POSITIVE = {"type": "integer", "minimum": 1, "maximum": MAX_INT}


def catalog(names):
    tools = []
    for name in names:
        param = PARAMS[name]
        properties = {"key": ID, param: POSITIVE if param in ("units", "cents") else ID,
                      "phase": {"enum": ["apply", "reserve"]}, "review": {"type": "boolean"},
                      "state_version": {"type": "integer", "minimum": 0, "maximum": MAX_INT},
                      "contract_version": POSITIVE}
        tools.append({"name": name, "description": f"Simulated {name}. Default phase is apply.",
                      "inputSchema": {"type": "object", "properties": properties,
                                      "required": ["key", param], "additionalProperties": False}})
    tools.append({"name": "commit", "description": "Commit a reservation with its receipt hash.",
                  "inputSchema": {"type": "object", "properties": {"key": ID, "token": {
                      "type": "string", "pattern": "^[0-9a-f]{64}$", "maxLength": 64}},
                      "required": ["key", "token"], "additionalProperties": False}})
    for name, text in (("refresh", "Recheck your reservation and get a new receipt hash. Keeps its expiry."),
                       ("cancel", "Release your reservation without an effect.")):
        tools.append({"name": name, "description": text,
                      "inputSchema": {"type": "object", "properties": {"key": ID},
                                      "required": ["key"], "additionalProperties": False}})
    return tools


class Host:
    def __init__(self, contract=DEFAULT, initial=START, *, quota=10, names=tuple(PARAMS),
                 factory=Ledger, ttl=5, clock=None):
        """clock returns seconds. One tick is one second. None leaves time to the scheduler."""
        supplied = tuple(names)
        if supplied and all(type(item) is dict for item in supplied):
            self.names = tuple(item.get("name") for item in supplied
                               if item.get("name") not in LIFECYCLE)
            if (not all(identifier(n) and n in PARAMS for n in self.names)
                    or list(supplied) != catalog(self.names)):
                raise Invalid("UNTRUSTED_DEFINITION")
        else:
            self.names = supplied
        if (not self.names or not all(map(identifier, self.names)) or not set(self.names) <= PARAMS.keys()
                or len(set(self.names)) != len(self.names)):
            raise Invalid("INVALID_CATALOG")
        self.lock = RLock()
        self.operator = object()
        self.books = {
            "primary": factory("primary", contract, initial, operator=self.operator, ttl=ttl),
            "quota": factory("quota", Contract(quota, 0, 0), State(), operator=self.operator, ttl=ttl),
        }
        self.tickets = {}
        self.observations = {}
        self.review_keys = set()
        self.audit = []
        self.clock = clock
        self.started = clock() if clock else 0
        self.elapsed = 0

    @property
    def halted(self):
        return any(book.blocked for book in self.books.values())

    def state(self):
        with self.lock:
            return {**self.books["primary"].snapshot.state.as_dict(),
                    "units": self.books["quota"].snapshot.state.refunded_cents}

    def _tick(self):
        """Expire holds from elapsed time before any request is considered."""
        if self.clock is None:
            return
        ticks = int(self.clock() - self.started) - self.elapsed
        if ticks > 0:
            self.elapsed += ticks
            for book in self.books.values():
                book.advance(ticks)

    def invoke(self, agent, name, args):
        with self.lock:
            self._tick()
            result = self._dispatch(agent, name, args)
            event = {"seq": len(self.audit) + 1, "agent": agent, "tool": name,
                     "request_hash": digest(args), "result_hash": digest(result),
                     "previous": self.audit[-1]["hash"] if self.audit else None}
            event["hash"] = digest(event)
            self.audit.append(event)
            return {**result, "audit": dict(event)}

    def _dispatch(self, agent, name, args):
        if not identifier(agent) or type(args) is not dict or not identifier(args.get("key")):
            raise Invalid("INVALID_REQUEST")
        key = args["key"]
        if name == "commit":
            fields(args, {"key", "token"})
            token = args["token"]
            if (type(token) is not str or len(token) != 64
                    or any(c not in "0123456789abcdef" for c in token)):
                raise Invalid("INVALID_TOKEN")
            if key not in self.tickets or self.tickets[key][0] != agent:
                raise Invalid("UNKNOWN_RESERVATION")
            _, tool, _, ticket = self.tickets[key]
            return self._commit(agent, tool, ticket, token)
        if name in ("refresh", "cancel"):
            fields(args, {"key"})
            if key not in self.tickets or self.tickets[key][0] != agent:
                raise Invalid("UNKNOWN_RESERVATION")
            return self._revise(agent, name, key)
        if name not in self.names:
            raise Invalid("UNKNOWN_TOOL")
        param = PARAMS[name]
        optional = {"phase", "state_version", "contract_version", "review"}
        fields(args, {"key", param} | (optional & args.keys()))
        if (args.get("phase", "apply") not in ("reserve", "apply")
                or type(args.get("review", False)) is not bool
                or not integer(args.get("state_version", 0))
                or not integer(args.get("contract_version", 1), 1)):
            raise Invalid("INVALID_ARGUMENT")
        action = {"tool": name, "args": {param: args[param]}}
        if name == "consume_quota":
            action = {"tool": "refund", "args": {"cents": args["units"]}}
        validate_action(action)
        book = self._book(name)
        before = book.snapshot
        previous = self.tickets.get(key)
        if previous and previous[:3] != (agent, name, action):
            return self._refuse("KEY_CONFLICT")
        if self.halted:
            return self._refuse("RECONCILIATION_REQUIRED", "UNKNOWN")
        if (args.get("state_version", before.version) != before.version
                or args.get("contract_version", before.contract_version) != before.contract_version):
            return self._refuse("STALE_SNAPSHOT")
        if previous:
            # A repeated proposal cannot implicitly commit a previously held ticket.
            result = book.reserve(agent, key, action, before,
                                  review=key in self.review_keys or args.get("review", False))
            return self._result(result, False, cached=True)
        ticket = book.reserve(agent, key, action, before,
                              review=key in self.review_keys or args.get("review", False))
        self.tickets[key] = (agent, name, action, ticket)
        if ticket["decision"] != "ALLOW" or args.get("phase") == "reserve":
            return self._result(ticket, False)
        return self._commit(agent, name, ticket, ticket["receipt_hash"])

    def _revise(self, agent, operation, key):
        _, tool, action, ticket = self.tickets[key]
        book = self._book(tool)
        if operation == "refresh":
            if self.halted:
                return self._refuse("RECONCILIATION_REQUIRED", "UNKNOWN")
            if key in self.review_keys:
                return self._refuse("REVIEW_REQUIRED", "ESCALATE")
            result = book.refresh(agent, ticket["transaction_id"], book.snapshot)
        else:
            result = book.cancel(agent, ticket["transaction_id"])
        self.tickets[key] = (agent, tool, action, result)
        if result["status"] == "COMMITTED":
            # A historical ALLOW must not read as a successful cancel or a fresh grant.
            return self._refuse("ALREADY_COMMITTED")
        return self._result(result, False)

    def _book(self, tool):
        return self.books["quota" if tool == "consume_quota" else "primary"]

    def _commit(self, agent, name, ticket, token):
        if self.halted:
            return self._refuse("RECONCILIATION_REQUIRED", "UNKNOWN")
        key = ticket["idempotency_key"]
        book = self._book(name)
        before = book.snapshot.version
        observation = {"observed": self.observations[key]} if key in self.observations else {}
        result = book.commit(agent, ticket["transaction_id"], token, **observation)
        executed = book.snapshot.version != before
        if result["status"] != "RESERVED":
            self.tickets[key] = (agent, name, ticket["action"], result)
        if executed and self.halted:
            for owner, tool, _, other in list(self.tickets.values()):
                if other["status"] == "RESERVED" and self._book(tool) is not book:
                    self._book(tool).cancel(owner, other["transaction_id"])
        return self._result(result, executed, cached=not executed and result["status"] == "COMMITTED")

    def _result(self, receipt, executed, cached=False):
        return {"decision": receipt["decision"], "reason": receipt["reason"],
                "executed": executed, "cached": cached, "receipt": receipt,
                "halted": self.halted, "state": self.state()}

    def _refuse(self, reason, decision="DENY"):
        return {"decision": decision, "reason": reason, "executed": False, "cached": False,
                "receipt": None, "halted": self.halted, "state": self.state()}

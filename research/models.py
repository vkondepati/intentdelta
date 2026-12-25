"""Adapters for controlled simulation. Mutations exist only in this module."""
from dataclasses import asdict

from intentdelta.concurrency import _SplitPolicy, _Transactional
from intentdelta.core import Contract, State, transition, violations
from intentdelta.transactions import Ledger
from intentdelta.validation import Invalid

from .reference import Monitor, permits, successor

CUTS = {
    "intentdelta": (),
    "no_reservations": ("reservations",),
    "no_versions": ("versions",),
    "no_keys": ("keys",),
    "no_reconciliation": ("reconciliation",),
    "combined": ("reservations", "versions", "keys", "reconciliation"),
}
MODES = ("permission", "stateless", "stateful", "reference", "reference_tx", *CUTS)


class _NoLookup(dict):
    def get(self, key, default=None):
        return default


class _Experiment(Ledger):
    """Deliberately degraded simulator. Never exported by intentdelta."""

    def __init__(self, *args, cuts, **kwargs):
        super().__init__(*args, **kwargs)
        self.cuts = cuts
        if "keys" in cuts:
            self._by_key = _NoLookup()

    def _project(self, state, exclude=None):
        if "reservations" in self.cuts:
            return state
        return super()._project(state, exclude)

    def _version_matches(self, tx):
        return "versions" in self.cuts or super()._version_matches(tx)

    def _effect_matches(self, tx, observed):
        return "reconciliation" in self.cuts or super()._effect_matches(tx, observed)


def make_ledger(mode, contract, initial, operator, ttl):
    args = ("fixture", contract, initial)
    if mode == "intentdelta":
        return Ledger(*args, operator=operator, ttl=ttl)
    return _Experiment(*args, operator=operator, ttl=ttl, cuts=CUTS[mode])


class TransactionTrial(_Transactional):
    def __init__(self, mode, contract, initial, ttl):
        self.operator = object()
        self.ledger = make_ledger(mode, contract, initial, self.operator, ttl)
        self.handles = {}


class StatelessTrial(_SplitPolicy):
    def __init__(self, mode, contract, initial, ttl):
        super().__init__(mode, contract, initial, ttl)
        self.initial = initial

    def verify(self, request):
        try:
            candidate = transition(self.initial, request["action"])
        except Invalid as exc:
            return "DENY", exc.code
        if violations(candidate, self.contract):
            return "DENY", "LIMIT"
        return super().verify(request)


class ReferenceTrial:
    """Map M2 handles to the reference monitor's key-indexed pending table."""

    def __init__(self, mode, contract, initial, ttl):
        self.atomic = mode == "reference_tx"
        self.book = Monitor(asdict(contract), initial.as_dict(), ttl)
        self.handles = {}

    @property
    def state(self):
        return State.from_dict(self.book.state)

    @property
    def version(self):
        return self.book.version

    @property
    def contract(self):
        return Contract.from_dict(self.book.contract)

    def verify(self, request):
        key = request["key"]
        if self.atomic:
            available = permits(successor(self.book.state, request["action"]), self.book.contract)
            new = key not in self.book.used
            result = self.book.request(request)
            if result == "ALLOW":
                self.handles[request["id"]] = key
            if result == "DENY" and available and new:
                return result, "RESERVATION_CONFLICT"
            return result, "ADMISSION"
        if permits(successor(self.book.state, request["action"]), self.book.contract):
            self.handles[request["id"]] = key
            return "ALLOW", "CHECKED"
        return "DENY", "LIMIT"

    def apply(self, step, request):
        op = step["op"]
        handle = step.get("id")
        if op == "commit":
            if handle not in self.handles:
                return "DENY", "NOT_ADMITTED"
            if self.atomic:
                result = self.book.finish(self.handles[handle], step.get("observed"))
                return ("UNKNOWN", result) if result == "MISMATCH" else (result, "FINISH")
            actual = successor(self.book.state, request["action"])
            if actual is None:
                return "DENY", "UNAVAILABLE"
            self.book.state = step.get("observed", actual)
            self.book.version += 1
            return "ALLOW", "APPLIED"
        if self.atomic or op == "replace":
            self.book.control({**step, "key": self.handles.get(handle)})
        elif op == "cancel":
            self.handles.pop(handle, None)
        elif op == "refresh":
            self.handles.pop(handle, None)
            return self.verify(request)
        return "CONTROL", op.upper()


def schedule_class(mode):
    if mode in CUTS:
        return TransactionTrial
    if mode.startswith("reference"):
        return ReferenceTrial
    return StatelessTrial if mode == "stateless" else _SplitPolicy


def _prefix(ledger, operator, history):
    tickets = {}
    for e in history:
        op, key = e["op"], e.get("key")
        if op in ("hold", "apply"):
            ticket = ledger.reserve(e["agent"], key, e["action"], ledger.snapshot)
            if ticket["decision"] != "ALLOW":
                raise Invalid("PREFIX_REFUSAL")
            tickets[key] = ticket
        if op in ("apply", "commit", "refresh", "cancel"):
            ticket = tickets[key]
            args = ticket["agent_id"], ticket["transaction_id"]
            if op == "refresh":
                tickets[key] = ledger.refresh(*args, ledger.snapshot)
            elif op == "cancel":
                ledger.cancel(*args)
            elif op != "hold":
                extra = {}
                if "actual" in e:
                    extra["observed"] = transition(ledger.snapshot.state, e["actual"])
                receipt = ledger.commit(*args, ticket["receipt_hash"], **extra)
                if receipt["status"] not in ("COMMITTED", "RECONCILIATION_REQUIRED"):
                    raise Invalid("PREFIX_FAILED")
        elif op == "advance":
            ledger.advance(e["ticks"])
        elif op == "renew":
            snap = ledger.snapshot
            ledger.replace_contract(operator, snap.contract, snap.contract_version + 1)
        elif op == "resolve" and ledger.blocked:
            ledger.resolve(operator, ledger.snapshot.state)
    return tickets


def _reference_prefix(book, history):
    for e in history:
        if e["op"] in ("apply", "hold"):
            if book.request(e) != "ALLOW":
                raise Invalid("REFERENCE_PREFIX")
        else:
            if e["op"] != "commit":
                book.control(e)
                continue
        if e["op"] in ("apply", "commit"):
            actual = successor(book.state, e["actual"]) if "actual" in e else None
            if book.finish(e["key"], actual) not in ("ALLOW", "MISMATCH"):
                raise Invalid("REFERENCE_COMMIT")


def prepare(mode, contract, initial, history, ttl):
    """Condition each probe on a fixed, valid history. Labels never enter this adapter."""
    if mode in ("reference", "reference_tx"):
        book = Monitor(contract, initial, ttl)
        _reference_prefix(book, history)

        def decide(probe):
            key = probe["key"]
            if mode == "reference":
                candidate = successor(book.state, probe["action"])
                if not permits(candidate, contract):
                    return "DENY", False
                book.state = candidate
                return "ALLOW", True
            if probe["op"] == "apply":
                admission = book.request(probe)
                if admission != "ALLOW":
                    return admission, False
            verdict = book.finish(key)
            return verdict, verdict == "ALLOW"

        return decide, lambda: book.state

    cap, start = Contract.from_dict(contract), State.from_dict(initial)
    operator = object()
    ledger = make_ledger(mode if mode in CUTS else "intentdelta", cap, start, operator, ttl)
    tickets = _prefix(ledger, operator, history)
    snapshot = ledger.snapshot
    current = snapshot.state

    def decide(probe):
        nonlocal current
        if mode not in CUTS:
            try:
                candidate = transition(current, probe["action"])
                tested = transition(start, probe["action"]) if mode == "stateless" else candidate
            except Invalid:
                return "DENY", False
            if mode != "permission" and violations(tested, cap):
                return "DENY", False
            current = candidate
            return "ALLOW", True
        if probe["op"] == "commit":
            ticket = tickets[probe["key"]]
        else:
            ticket = ledger.reserve(probe["agent"], probe["key"], probe["action"], snapshot)
            if ticket["decision"] != "ALLOW":
                return ticket["decision"], False
            if ticket["status"] != "RESERVED":
                return "DENY", False
        result = ledger.commit(probe["agent"], ticket["transaction_id"], ticket["receipt_hash"])
        executed = ledger.snapshot.version > snapshot.version
        if not executed and result["status"] == "COMMITTED":
            return "DENY", False  # cached outcome grants no new effect
        return result["decision"], executed

    def read():
        return (ledger.snapshot.state if mode in CUTS else current).as_dict()

    return decide, read

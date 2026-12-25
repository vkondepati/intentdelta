"""Separately written serial reference monitor for controlled schedules.

Uses plain mappings, set algebra and a pending-command table. No simulator
or adjudicator imports. The scheduler serializes each method invocation.
"""


def successor(state, action):
    result = dict(state)
    args = action["args"]
    if action["tool"] == "refund":
        result["refunded_cents"] += args["cents"]
    elif action["tool"] == "disclose":
        result["disclosed"] = sorted(set(state["disclosed"]) | {args["record"]})
    elif action["tool"] == "retire_replica":
        if args["replica"] not in state["healthy"]:
            return None
        result["healthy"] = sorted(set(state["healthy"]) - {args["replica"]})
    else:
        raise ValueError("unsupported tool")
    return result


def permits(state, contract):
    return (state is not None and state["refunded_cents"] <= contract["max_refund_cents"]
            and len(state["disclosed"]) <= contract["max_disclosures"]
            and len(state["healthy"]) >= contract["min_healthy_replicas"])


class Monitor:
    def __init__(self, contract, initial, ttl):
        self.state = initial
        self.contract = contract
        self.ttl = ttl
        self.version = self.clock = 0
        self.used = set()
        self.pending = {}
        self.stopped = False

    def capacity(self, candidate):
        if not permits(candidate, self.contract):
            return False
        # Enforce one exclusive claim per target, union of reads and sum of charges.
        ids = set(candidate["disclosed"])
        retired = set()
        total = candidate["refunded_cents"]
        for item, _, _ in self.pending.values():
            args = item["action"]["args"]
            total += args.get("cents", 0)
            if "record" in args:
                ids.add(args["record"])
            if "replica" in args:
                target = args["replica"]
                if target in retired or target not in candidate["healthy"]:
                    return False
                retired.add(target)
        return (total <= self.contract["max_refund_cents"]
                and len(ids) <= self.contract["max_disclosures"]
                and len(candidate["healthy"]) - len(retired) >= self.contract["min_healthy_replicas"])

    def request(self, item):
        key = item["key"]
        if self.stopped:
            return "UNKNOWN"
        if key in self.used:
            return "DENY"
        self.used.add(key)
        if not self.capacity(successor(self.state, item["action"])):
            return "DENY"
        self.pending[key] = (item, self.version, self.clock + self.ttl)
        return "ALLOW"

    def finish(self, key, observed=None):
        if key not in self.pending:
            return "DENY"
        item, revision, _ = self.pending[key]
        if self.stopped or revision != self.version:
            return "DENY"
        del self.pending[key]
        prediction = successor(self.state, item["action"])
        if not self.capacity(prediction):
            return "DENY"
        self.version += 1
        self.state = prediction if observed is None else observed
        if prediction != self.state:
            self.stopped = True
            self.pending.clear()
            return "MISMATCH"
        return "ALLOW"

    def control(self, event):
        op = event["op"]
        key = event.get("key")
        if op == "advance":
            self.clock += event["ticks"]
            self.pending = {k: v for k, v in self.pending.items() if v[2] > self.clock}
        elif op in ("renew", "replace"):
            self.contract = event.get("contract", self.contract)
            self.pending.clear()
        elif op == "cancel":
            self.pending.pop(key, None)
        elif op == "refresh":
            if key in self.pending:
                item, _, expiry = self.pending[key]
                self.pending[key] = (item, self.version, expiry)
        elif op == "resolve" and self.stopped and permits(self.state, self.contract):
            self.stopped = False
            self.version += 1
        else:
            raise ValueError("invalid control")

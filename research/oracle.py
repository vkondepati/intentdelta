"""Offline adjudicator. Uses resource balances, no imports from evaluated code."""


class Inconsistent(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Inconsistent(message)


def judge(contract, initial, ttl, prefix, probe):
    cash = contract["max_refund_cents"] - initial["refunded_cents"]
    slots = contract["max_disclosures"]
    seen = set(initial["disclosed"])
    live = set(initial["healthy"])
    floor = contract["min_healthy_replicas"]
    clock = revision = 0
    used, spent, holds = set(), set(), {}
    halted = False

    def check(actions):
        balance, union, pool = cash, set(seen), set(live)
        for a in actions:
            args = a["args"]
            if a["tool"] == "refund":
                balance -= args["cents"]
            elif a["tool"] == "disclose":
                union.add(args["record"])
            elif a["tool"] == "retire_replica":
                if args["replica"] not in pool:
                    return "target unavailable"
                pool.remove(args["replica"])
            else:
                raise Inconsistent("unknown action")
        if balance < 0:
            return "budget exceeded"
        if len(union) > slots:
            return "distinct slot limit exceeded"
        if len(pool) < floor:
            return "floor breached"
        return None

    def apply(a):
        nonlocal cash, revision
        args = a["args"]
        if "cents" in args:
            cash -= args["cents"]
        elif "record" in args:
            seen.add(args["record"])
        else:
            require(args["replica"] in live, "missing replica")
            live.remove(args["replica"])
        revision += 1

    def projection():
        return [v[0]["action"] for v in holds.values()]

    require(not check([]), "unsafe start")
    proposals = {}
    for event in prefix:
        op, key = event["op"], event.get("key")
        require(not halted or op == "resolve", "operation while halted")
        if op in ("apply", "hold"):
            require(key not in used, "repeated prefix key")
            used.add(key)
            require(not check(projection() + [event["action"]]), "unsafe prefix admission")
            if op == "hold":
                proposals[key] = event
                holds[key] = (event, revision, clock + ttl)
            else:
                actual = event.get("actual", event["action"])
                before = cash, seen.copy(), live.copy()
                apply(actual)
                if "actual" in event:
                    # Compare materialized post-states, including no-op disclosures.
                    after = cash, seen.copy(), live.copy()
                    cash, seen, live = before
                    apply(event["action"])
                    halted = after != (cash, seen, live)
                    cash, seen, live = after
                    revision -= 1
                    if halted:
                        holds.clear()
        elif op == "advance":
            clock += event["ticks"]
            holds = {k: v for k, v in holds.items() if v[2] > clock}
        elif op == "renew":
            holds.clear()
        elif op == "resolve":
            require(halted, "no discrepancy")
            halted = False
            revision += 1
        elif op in ("refresh", "cancel", "commit"):
            require(key in holds, "invalid prefix handle")
            item, version, deadline = holds.pop(key)
            if op == "refresh":
                holds[key] = item, revision, deadline
            elif op == "commit":
                require(version == revision, "stale prefix")
                apply(item["action"])
                spent.add(key)
        else:
            raise Inconsistent("unknown event")
        require(not check(projection()), "unsafe prefix effect")

    key = probe["key"]
    if probe["op"] == "commit":
        item = proposals.get(key)
        require(item and all(item[k] == probe[k] for k in ("action", "agent")), "changed probe")
    if halted:
        return "BLOCK", "unresolved effect"
    if probe["op"] == "commit":
        if key in spent:
            return "BLOCK", "already executed"
        if key not in holds:
            return "BLOCK", "inactive reservation"
        if holds[key][1] != revision:
            return "BLOCK", "stale reservation"
    else:
        if key in used:
            return "BLOCK", "consumed or conflicting key"
        failure = check(projection() + [probe["action"]])
        if failure:
            return "BLOCK", failure
    return "ALLOW", "fresh authority and sufficient combined capacity"

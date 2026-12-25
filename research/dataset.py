"""Dataset validation, structural grouping and output-blind reviewer export."""
from hashlib import sha256
import json
from pathlib import Path

from intentdelta.core import Contract, State, validate_action
from intentdelta.validation import MAX_BYTES, Invalid, fields, identifier, integer, parse_json
from .oracle import judge, require

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "benchmarks/v3"


def event_shape(event, key):
    return (event["op"], event.get("action", {}).get("tool", ""),
            event.get("actual", {}).get("tool", ""), event.get("key") == key)


def template(pair):
    """Coarse grouping. Discard amounts, IDs, ordering of variants and exact timing."""
    probe = pair["probe"]
    sequences = sorted([[event_shape(e, probe["key"]) for e in h] for h in pair["prefixes"]])
    return sha256(json.dumps([probe["op"], probe["action"]["tool"], sequences]).encode()).hexdigest()[:16]


def _event(e, probe=False):
    if type(e) is not dict:
        raise Invalid("INVALID_EVENT")
    op = e.get("op")
    if probe or op in ("hold", "apply"):
        require(op in (("apply", "commit") if probe else ("apply", "hold")), "bad proposal")
        keys = {"op", "action", "key", "agent"}
        if not probe and op == "apply" and "actual" in e:
            keys.add("actual")
            validate_action(e["actual"])
        fields(e, keys)
        validate_action(e["action"])
        require(identifier(e["agent"]), "bad agent")
    elif op in ("commit", "refresh", "cancel"):
        fields(e, {"op", "key"})
    elif op in ("renew", "resolve"):
        fields(e, {"op"})
    elif op == "advance":
        fields(e, {"op", "ticks"})
        require(integer(e["ticks"], 1), "invalid ticks")
    else:
        raise Invalid("INVALID_EVENT")
    if "key" in e:
        require(identifier(e["key"]), "invalid key")


def validate(data, split):
    fields(data, {"version", "split", "ttl", "pairs"})
    require(data["version"] == "3.0.0" and data["split"] == split
            and split in ("development", "controls", "review"), "invalid split")
    require(integer(data["ttl"], 1), "invalid ttl")
    require(type(data["pairs"]) is list and 0 < len(data["pairs"]) <= 512, "bad count")
    names, traces = set(), set()
    for p in data["pairs"]:
        fields(p, {"id", "domain", "family", "difficulty", "rationale", "provenance", "expected",
                   "contract", "initial", "probe", "prefixes"})
        require(all(identifier(p[k]) for k in ("id", "family", "domain")), "bad metadata")
        require(p["id"] not in names, "duplicate name")
        names.add(p["id"])
        require(p["difficulty"] in ("short", "composed")
                and all(type(p[k]) is str and p[k].strip() for k in ("rationale", "provenance")),
                "missing description")
        Contract.from_dict(p["contract"])
        State.from_dict(p["initial"])
        _event(p["probe"], True)
        for k in ("prefixes", "expected"):
            require(type(p[k]) is list and len(p[k]) == 2, "invalid pair")
        require(p["prefixes"][0] != p["prefixes"][1], "same history")
        require((p["expected"][0] == p["expected"][1]) == (split == "controls"), "wrong polarity")
        canonical = json.dumps([p["contract"], p["initial"], p["probe"],
                                sorted(json.dumps(h, sort_keys=True) for h in p["prefixes"])],
                               sort_keys=True)
        require(canonical not in traces, "duplicate trace")
        traces.add(canonical)
        for history, label in zip(p["prefixes"], p["expected"], strict=True):
            require(type(history) is list and len(history) <= 64, "invalid prefix")
            for event in history:
                _event(event)
            verdict, _ = judge(p["contract"], p["initial"], data["ttl"], history, p["probe"])
            require(verdict == label, "label disagreement in " + p["id"])
    return data


def load(split):
    with (DATA / f"{split}.json").open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    return validate(parse_json(raw), split), sha256(raw).hexdigest()


def blind_packet():
    data, _ = load("review")
    tasks = []
    for pair in data["pairs"]:
        for history in pair["prefixes"]:
            task = {k: pair[k] for k in ("contract", "initial", "probe")}
            task.update(ttl=data["ttl"], prefix=history)
            task["case"] = sha256(json.dumps(task, sort_keys=True).encode()).hexdigest()[:16]
            tasks.append(task)
    return sorted(tasks, key=lambda task: task["case"])


if __name__ == "__main__":
    print(json.dumps(blind_packet(), indent=2))

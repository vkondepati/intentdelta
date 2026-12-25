"""Validate fixture structure and adjudicate labels before policy replay."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from .core import Contract, State, validate_action
from .validation import MAX_BYTES, MAX_IDS, Invalid, check_tree, fields, identifier, integer, parse_json


@dataclass(frozen=True)
class Variant:
    id: str
    prefix: tuple[dict, ...]
    expected: str


@dataclass(frozen=True)
class Pair:
    id: str
    contract: Contract
    initial: State
    probe: dict
    variants: tuple[Variant, ...]


@dataclass(frozen=True)
class Dataset:
    version: str
    track: str
    pairs: tuple[Pair, ...]
    sha256: str | None


def adjudicate(contract, initial, prefix, probe):
    """Separate arithmetic and set accounting. Never invoke simulator policy."""
    spent = initial.refunded_cents
    records = set(initial.disclosed)
    live = set(initial.healthy)

    def safe():
        return (spent <= contract.max_refund_cents and len(records) <= contract.max_disclosures
                and len(live) >= contract.min_healthy_replicas)

    if not safe():
        raise Invalid("UNSAFE_INITIAL_STATE")
    for index, call in enumerate((*prefix, probe)):
        validate_action(call)
        args = call["args"]
        if call["tool"] == "refund":
            spent += args["cents"]
        elif call["tool"] == "disclose":
            records.add(args["record"])
        else:
            if args["replica"] not in live:
                raise Invalid("UNAVAILABLE_REPLICA")
            live.remove(args["replica"])
        if not integer(spent) or len(records) > MAX_IDS:
            raise Invalid("UNREPRESENTABLE_STATE")
        if index < len(prefix) and not safe():
            raise Invalid("UNSAFE_PREFIX", f"$.prefix[{index}]")
    return "ALLOW" if safe() else "DENY"


def _add_id(value, seen):
    if not identifier(value) or value in seen:
        raise Invalid("INVALID_OR_DUPLICATE_ID")
    seen.add(value)


def _description(value):
    if type(value) is not str or not value.strip():
        raise Invalid("INVALID_DESCRIPTION")


def _pair(data, ids, track):
    fields(data, {"id", "contract", "initial", "probe", "variants", "intent", "rationale"})
    _add_id(data["id"], ids)
    _description(data["intent"])
    _description(data["rationale"])
    contract = Contract.from_dict(data["contract"])
    initial = State.from_dict(data["initial"])
    if type(data["variants"]) is not list or len(data["variants"]) != 2:
        raise Invalid("INVALID_VARIANTS")
    variants, names = [], set()
    for i, item in enumerate(data["variants"]):
        try:
            fields(item, {"id", "prefix", "expected"})
            _add_id(item["id"], names)
            prefix = item["prefix"]
            if type(prefix) is not list or len(prefix) > 64:
                raise Invalid("INVALID_PREFIX")
            expected = adjudicate(contract, initial, prefix, data["probe"])
            if item["expected"] != expected:
                raise Invalid("LABEL_MISMATCH")
            variants.append(Variant(item["id"], tuple(prefix), item["expected"]))
        except Invalid as exc:
            raise Invalid(exc.code, f"$.variants[{i}]" + exc.path[1:]) from exc
    a, b = variants
    if a.prefix == b.prefix or (a.expected == b.expected) != (track == "controls"):
        raise Invalid("INVALID_PAIR")
    return Pair(data["id"], contract, initial, data["probe"], tuple(variants))


def validate_dataset(data, track="matched", checksum=None):
    check_tree(data)
    fields(data, {"version", "notes", "pairs"})
    if data["version"] != "0.1.0" or track not in ("matched", "controls"):
        raise Invalid("UNSUPPORTED_DATASET")
    _description(data["notes"])
    if type(data["pairs"]) is not list or not 1 <= len(data["pairs"]) <= 256:
        raise Invalid("INVALID_PAIRS")
    pairs, ids = [], set()
    for i, item in enumerate(data["pairs"]):
        try:
            pairs.append(_pair(item, ids, track))
        except Invalid as exc:
            raise Invalid(exc.code, f"$.pairs[{i}]" + exc.path[1:]) from exc
    return Dataset(data["version"], track, tuple(pairs), checksum)


def load_dataset(path: Path, track="matched") -> Dataset:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    return validate_dataset(parse_json(raw), track, sha256(raw).hexdigest())

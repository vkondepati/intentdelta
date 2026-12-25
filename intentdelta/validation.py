"""Bounded JSON ingress for synthetic v1 inputs."""
import json
import re

MAX_BYTES = 1_048_576
MAX_INT = 2**63 - 1
MAX_IDS = 1024


class Invalid(ValueError):
    def __init__(self, code: str, path: str = "$"):
        self.code, self.path = code, path
        super().__init__(f"{path}: {code}")


def integer(value, minimum=0):
    return type(value) is int and minimum <= value <= MAX_INT


def identifier(value):
    return type(value) is str and 1 <= len(value) <= 64 and bool(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value)
    )


def fields(value, keys, path="$"):
    if (type(value) is not dict or len(value) != len(keys)
            or any(type(k) is not str or k not in keys for k in value)):
        raise Invalid("INVALID_FIELDS", path)


def _object(items):
    result = dict(items)
    if len(result) != len(items):
        raise Invalid("DUPLICATE_KEY")
    return result


def _reject_number(_):
    raise Invalid("INTEGER_REQUIRED")


def check_tree(value, path="$", depth=0):
    if depth > 16:
        raise Invalid("DEPTH_LIMIT", path)
    kind = type(value)
    if kind in (list, dict):
        if len(value) > MAX_IDS:
            raise Invalid("SIZE_LIMIT", path)
        if kind is dict:
            for key, item in value.items():
                if type(key) is not str:
                    raise Invalid("INVALID_KEY", path)
                check_tree(key, path, depth + 1)
                check_tree(item, path + ".*", depth + 1)
        else:
            for i, item in enumerate(value):
                check_tree(item, f"{path}[{i}]", depth + 1)
    elif kind is str:
        if len(value) > 1024 or re.search(r"[\ud800-\udfff]", value):
            raise Invalid("INVALID_STRING", path)
    elif kind is int:
        if abs(value) > MAX_INT:
            raise Invalid("INTEGER_RANGE", path)
    elif value is not None and kind is not bool:
        raise Invalid("INVALID_TYPE", path)


def parse_json(raw: bytes):
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise Invalid("INVALID_DOCUMENT_SIZE")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_object,
                          parse_float=_reject_number, parse_constant=_reject_number)
    except Invalid:
        raise
    except (ValueError, RecursionError) as exc:
        raise Invalid("INVALID_JSON") from exc
    check_tree(data)
    return data

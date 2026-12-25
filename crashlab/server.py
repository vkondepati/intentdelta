"""Run the local MCP tools server with python -m crashlab.server."""
import argparse
import json
import sys
from time import monotonic

from intentdelta.validation import Invalid, MAX_BYTES, parse_json
from .host import LIFECYCLE, Host, catalog

VERSION = "2025-11-25"
HOLD_SECONDS = 60


def error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


class Server:
    def __init__(self, host=None, agent="local"):
        self.host = host or Host()
        self.agent = agent
        self.phase = "new"
        self.ids = set()

    def handle(self, raw):
        try:
            msg = parse_json(raw)
        except Invalid as exc:
            if exc.code == "INVALID_JSON":
                return error(None, -32700, "Parse error")
            return error(None, -32600, "Unsupported or ambiguous JSON input")
        if (type(msg) is not dict or msg.get("jsonrpc") != "2.0"
                or type(msg.get("method")) is not str
                or set(msg) - {"jsonrpc", "method", "id", "params"}):
            return error(None, -32600, "Invalid request")
        method, params = msg["method"], msg.get("params", {})
        if "id" not in msg:
            if (method == "notifications/initialized" and self.phase == "initializing"
                    and type(params) is dict and not set(params) - {"_meta"}):
                self.phase = "ready"
            return None
        rid = msg["id"]
        if type(rid) not in (str, int) or rid in self.ids:
            return error(rid if type(rid) in (str, int) else None, -32600, "Invalid request ID")
        self.ids.add(rid)
        if type(params) is not dict or type(params.get("_meta", {})) is not dict:
            return error(rid, -32602, "Invalid params")
        params.pop("_meta", None)
        if method == "ping" and not params:
            result = {}
        elif method == "initialize" and self.phase == "new":
            info = params.get("clientInfo")
            if (set(params) != {"clientInfo", "protocolVersion", "capabilities"}
                    or type(info) is not dict or type(params["capabilities"]) is not dict
                    or type(params["protocolVersion"]) is not str
                    or not all(type(info.get(k)) is str and info[k] for k in ("name", "version"))):
                return error(rid, -32602, "Invalid initialization")
            self.phase = "initializing"
            result = {"protocolVersion": VERSION, "capabilities": {"tools": {"listChanged": False}},
                      "serverInfo": {"name": "intentdelta-simulation", "version": "0.4.0-dev"}}
        elif self.phase != "ready":
            return error(rid, -32002, "Initialization incomplete")
        elif method == "tools/list":
            if params:
                return error(rid, -32602, "No pagination")
            result = {"tools": catalog(self.host.names)}
        elif method == "tools/call":
            name = params.get("name")
            if set(params) - {"name", "arguments"} or name not in (*self.host.names, *LIFECYCLE):
                return error(rid, -32602, "Unknown tool or invalid params")
            try:
                data = self.host.invoke(self.agent, name, params.get("arguments", {}))
            except Invalid as exc:
                data = {"decision": "DENY", "reason": exc.code, "executed": False,
                        "receipt": None, "cached": False, "halted": self.host.halted}
            result = {"structuredContent": data, "isError": data["decision"] != "ALLOW" and not (
                          name == "cancel" and data["reason"] == "CANCELLED"),
                      "content": [{"type": "text", "text": json.dumps(data, separators=(",", ":"))}]}
        else:
            return error(rid, -32601, "Method not found")
        return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve(source, target, hold_seconds=HOLD_SECONDS):
    server = Server(Host(ttl=hold_seconds, clock=monotonic))
    while raw := source.readline(MAX_BYTES + 1):
        if len(raw) > MAX_BYTES:
            while raw and not raw.endswith(b"\n"):
                raw = source.readline(MAX_BYTES + 1)
            response = error(None, -32700, "Frame too large")
        else:
            response = server.handle(raw)
        if response is not None:
            target.write(json.dumps(response, separators=(",", ":")).encode() + b"\n")
            target.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hold-seconds", type=int, default=HOLD_SECONDS)
    serve(sys.stdin.buffer, sys.stdout.buffer, parser.parse_args().hold_seconds)

"""Synchronous stdio client. The embedded test transport uses the same JSON handler."""
import json
from pathlib import Path
import subprocess
import sys

from .server import VERSION


class Client:
    def __init__(self, server=None):
        self.server = server
        self.serial = 0
        self.process = None

    def __enter__(self):
        if self.server is None:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "crashlab.server"], cwd=Path(__file__).resolve().parents[1],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            hello = self.request("initialize", {"protocolVersion": VERSION, "capabilities": {},
                                               "clientInfo": {"name": "intentdelta", "version": "1"}})
            if hello["protocolVersion"] != VERSION or "tools" not in hello["capabilities"]:
                raise ValueError("Unsupported MCP server")
            self.request("notifications/initialized", notify=True)
            self.tools = self.request("tools/list")["tools"]
            return self
        except Exception:
            self.close()
            raise

    def request(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            self.serial += 1
            msg["id"] = self.serial
        raw = json.dumps(msg, allow_nan=False).encode() + b"\n"
        if self.server is not None:
            reply = self.server.handle(raw)
        else:
            self.process.stdin.write(raw)
            self.process.stdin.flush()
            if not notify:
                reply = json.loads(self.process.stdout.readline(1048577))
        if notify:
            return
        if reply.get("jsonrpc") != "2.0" or reply.get("id") != self.serial:
            raise ValueError("Mismatched response")
        if "error" in reply:
            raise ValueError(reply["error"]["message"])
        return reply["result"]

    def call(self, name, **arguments):
        return self.request("tools/call", {"name": name, "arguments": arguments})["structuredContent"]

    def close(self):
        if self.process:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process.stdout.close()
            self.process = None

    def __exit__(self, *exc):
        self.close()

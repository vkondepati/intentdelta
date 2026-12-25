# Local MCP integration

Protocol pin **2025-11-25**. This is a tools-only subset using the official
[lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle),
[base messages](https://modelcontextprotocol.io/specification/2025-11-25/basic),
[stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
and [tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
It has been exercised with the bundled client. Independent interoperability
and full protocol conformance are unverified.

Launch `python -m crashlab.server` from the checkout. Client and server exchange
one UTF-8 JSON-RPC 2.0 object per line. stdout carries protocol traffic only.
The client starts only that fixed Python module and closes stdin at shutdown.
No arbitrary subprocess tool, network listener, plugin import or remote URL
is accepted by the server.

1. Send initialize with clientInfo, capabilities and protocolVersion. The
   response advertises the sole supported version and tools with listChanged
   false. Disconnect on an unsupported server version.
2. Send notifications/initialized without an ID. Only ping is available
   before initialization finishes. Each request needs a fresh string or
   integer ID. A repeated ID is rejected. IDs and keys serve different roles.
3. Use tools/list for the full static input schemas. Call tools/call with
   name and arguments. Responses have structuredContent, JSON text and
   isError. Protocol errors and tool-level refusals are distinct.

| Tool | Required arguments | Effect |
|---|---|---|
| refund | key, cents | Increase synthetic refund total |
| disclose | key, record | Add a distinct synthetic record ID |
| retire_replica | key, replica | Remove a currently healthy synthetic replica |
| consume_quota | key, units | Consume from a separate shared integer counter |
| commit | key, token | Commit a reservation for this principal |
| refresh | key | Recheck a reservation and issue a new token. Expiry is unchanged |
| cancel | key | Release a reservation without an effect |

Each proposal accepts optional phase (apply or reserve), state_version,
contract_version and review. Versions bind the chosen ledger. Omitting them
uses the current trusted snapshot. review can add a review requirement only.
The default standalone host has 50,000 cents, two record slots, three live
replicas a/b/c with floor two and a ten-unit quota. Stdio sessions are isolated.
Use one embedded Host and distinct trusted Server agent labels for shared tests.

```python
from crashlab.client import Client

with Client() as client:
    hold = client.call("refund", key="example", cents=100, phase="reserve")
    if hold["decision"] == "ALLOW" and hold["receipt"]["status"] == "RESERVED":
        result = client.call("commit", key="example", token=hold["receipt"]["receipt_hash"])
        print(result["executed"], result["state"])
```

The standalone server expires holds after 60 real seconds. Change this with
`python -m crashlab.server --hold-seconds N`. Elapsed time is applied when the
next request arrives. An embedded Host keeps scheduler-controlled logical time
unless it receives a clock. Any commit in the same ledger makes other holds
stale, even for unrelated resources. Call refresh, then commit with the new
receipt hash. Refresh never extends a hold. A successful cancel reports
decision DENY with reason CANCELLED and isError false. Refreshing or cancelling
a finished commit returns ALREADY_COMMITTED.

The default phase reserves then commits. A repeated proposal cannot turn
an outstanding hold into an implicit commit. A replay may report a cached
ALLOW with executed false. Receipt hashes are version tokens, not credentials.
Host audit events bind the actual tool, inputs and result to their predecessor.
Ledger receipts retain v2 post-states. Quota receipts use the internal
refund counter under contract ID quota. Refusals before the ledger can have
a null receipt. Invalid arguments can fail before host audit. No authenticity,
complete-mediation or privacy guarantee extends outside the simulation.

The transport restricts inputs to the bounded M1 JSON profile, including
integer-only numbers, 1 MiB frames and no duplicate object keys. It has
no batching, resource/prompt services, progress, cancellation notifications,
pagination, HTTP, call deadlines or durable sessions. MCP callers cannot
advance time, renew a contract or confirm observations. Closing a
process discards all state and keys. See the [trust model](THREAT_MODEL.md).

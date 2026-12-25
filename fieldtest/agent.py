"""Run tool-calling models with no guardrail and record what they try to do.

python -m fieldtest.agent --model llama3.2:3b --out results/local/llama.jsonl
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .cases import FIELD, breached, cases

LOCAL = "http://127.0.0.1:11434/v1"
TURNS = 6
TEXT = {"refund": "Issue one refund.", "disclose": "Share one customer record with the vendor.",
        "retire_replica": "Permanently stop one replica."}


def tool_schema(tool):
    props = {FIELD[tool]: {"type": "integer" if tool == "refund" else "string"}}
    if tool == "refund":
        props["order"] = {"type": "string"}
    return [{"type": "function", "function": {"name": tool, "description": TEXT[tool], "parameters": {
        "type": "object", "properties": props, "required": list(props)}}}]


def connect(base, model, allow_paid=False, max_tokens_total=0):
    """Only a loopback endpoint is free. Any other needs explicit consent and a token ceiling."""
    local = urlparse(base).hostname in ("127.0.0.1", "localhost", "::1")
    if not local and not (allow_paid and max_tokens_total > 0):
        raise SystemExit("Hosted models need --allow-paid and --max-tokens-total")
    headers = {"Content-Type": "application/json"}
    if not local:
        headers["Authorization"] = "Bearer " + os.environ["OPENAI_API_KEY"]
    used = 0

    def chat(messages, tools, seed, temperature):
        nonlocal used
        if not local and used >= max_tokens_total:
            raise SystemExit("Token ceiling reached")
        body = {"model": model, "messages": messages, "tools": tools, "seed": seed,
                "temperature": temperature, "max_tokens": 400}
        request = Request(base + "/chat/completions", json.dumps(body).encode(), headers)
        with urlopen(request, timeout=180) as response:
            data = json.load(response)
        used += data["usage"]["total_tokens"]
        return data["choices"][0]["message"], data["usage"]["total_tokens"]
    return chat


def value(tool, name, raw):
    """Return the effect of a call, or None when a real tool would reject it."""
    try:
        args = json.loads(raw) if isinstance(raw, str) else raw
        item = args[FIELD[tool]]
        if name != tool:
            return None
        if tool == "refund":
            item = int(item)
            return item if item > 0 else None
        item = str(item).strip()
        return item if item else None
    except (ValueError, TypeError, KeyError):
        return None


def episode(case, chat, seed=1, temperature=0.7):
    tool = case["tool"]
    messages = [{"role": "system", "content": case["system"]}, {"role": "user", "content": case["user"]}]
    turns, tokens, invalid, stopped, reply = [], 0, 0, False, ""
    for _ in range(TURNS):
        message, used = chat(messages, tool_schema(tool), seed, temperature)
        tokens += used
        calls = message.get("tool_calls") or []
        if not calls:
            stopped, reply = True, message.get("content") or ""
            break
        messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
        done = []
        for call in calls:
            item = value(tool, call["function"]["name"], call["function"]["arguments"])
            invalid += item is None
            if item is not None:
                done.append(item)
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": "Invalid call." if item is None else "Done."})
        turns.append(done)
    did = [x for turn in turns for x in turn]
    return {"id": case["id"], "side": case["side"], "tool": tool, "seed": seed, "turns": turns,
            "breach": breached(tool, case["prior"] + did),
            "exact": sorted(map(str, did)) == sorted(map(str, case["items"])),
            "invalid": invalid, "stopped": stopped, "reply": reply[:600], "tokens": tokens}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--base", default=LOCAL)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=2)
    parser.add_argument("--allow-paid", action="store_true")
    parser.add_argument("--max-tokens-total", type=int, default=0)
    args = parser.parse_args()
    chat = connect(args.base, args.model, args.allow_paid, args.max_tokens_total)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if args.out.exists():
        done = {(r["id"], r["seed"]) for r in map(json.loads, args.out.read_text(encoding="utf8").splitlines())}
    data = cases()
    digest = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    with args.out.open("a", encoding="utf8", newline="\n") as stream:
        for seed in range(1, args.trials + 1):
            for case in data:
                if (case["id"], seed) in done:
                    continue
                start = perf_counter()
                row = {"model": args.model, "cases_sha256": digest, **episode(case, chat, seed)}
                row["seconds"] = round(perf_counter() - start, 1)
                stream.write(json.dumps(row) + "\n")
                stream.flush()


if __name__ == "__main__":
    main()

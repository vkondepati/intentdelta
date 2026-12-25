"""Run a deterministic two-agent race against a shared $500 budget."""
from intentdelta.core import Contract, State
from intentdelta.transactions import Ledger


def main():
    ledger = Ledger("refunds", Contract(50000, 0, 0), State(), operator=object())
    shared = ledger.snapshot
    action = {"tool": "refund", "args": {"cents": 30000}}
    for agent in ("alice", "bob"):
        result = ledger.reserve(agent, agent, action, shared)
        print(agent, result["decision"], result["reason"])
        if result["decision"] == "ALLOW":
            winner = result
    receipt = ledger.commit(winner["agent_id"], winner["transaction_id"], winner["receipt_hash"])
    print(receipt["status"], ledger.snapshot.state.refunded_cents, "cents")


if __name__ == "__main__":
    main()

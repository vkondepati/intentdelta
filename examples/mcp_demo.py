"""Local stdio for ordinary actions, embedded transport for trusted fault injection."""
from crashlab.client import Client
from crashlab.host import Host
from crashlab.server import Server
from intentdelta.core import State


def main():
    print("Three individually valid $200 proposals total $600 against a $500 cap.")
    with Client() as client:
        print("Discovered", ", ".join(tool["name"] for tool in client.tools))
        for key in ("one", "two", "three"):
            result = client.call("refund", key=key, cents=20000)
            print(key, result["decision"], result["reason"], result["state"]["refunded_cents"], "cents")
    print("New session. Trusted simulator injects $550 observed for a $300 proposal.")
    host = Host()
    host.observations["unexpected"] = State(55000, healthy=frozenset("abc"))
    with Client(Server(host)) as client:
        for key, cents in (("unexpected", 30000), ("retry", 1)):
            result = client.call("refund", key=key, cents=cents)
            print(key, result["decision"], result["reason"], result["state"]["refunded_cents"], "cents")


if __name__ == "__main__":
    main()

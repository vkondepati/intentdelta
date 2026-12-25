from intentdelta.core import Contract, Simulator, State

for mode in ("permission", "stateful"):
    sim = Simulator(Contract(50000, 1, 1), State(healthy=frozenset({"a", "b"})), mode)
    print("\n" + mode)
    for i in range(3):
        r = sim.submit(str(i), {"tool": "refund", "args": {"cents": 20000}})
        print(f"refund {i+1}: {r['decision']}  spent=${sim.state.refunded_cents/100:.2f}  {r['reasons']}")

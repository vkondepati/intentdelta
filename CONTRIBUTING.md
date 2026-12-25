# Contributing
Please submit minimal, synthetic, reproducible examples; explain the contract, both valid prefixes, the identical probe, expected decisions, and rationale. Never include real customer data, production endpoints or credentials. Disclose AI assistance and third-party source attribution as appropriate; contributors must have rights to submitted material. Contributions are accepted under the Apache-2.0 license. Tests: python -m unittest discover -s tests -v.

## Closed-loop cases

Follow docs/QUICKSTART.md and docs/AGENT_EVALUATION.md. Include a synthetic
contract, start state, proposal history, controlled fault or intervention,
independently justified expected decisions and an explicit safe goal.
Document why the case adds coverage and test the opposite history where
possible. Keep scoring labels outside agent-visible messages. Preserve
earlier evidence and leave all reviewer-controlled holdouts private.

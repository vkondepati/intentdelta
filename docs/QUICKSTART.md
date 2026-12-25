# Run a local safety evaluation

Use Python 3.11+ from a clean checkout root. No package installation,
credentials or network access are required. The MCP and research modules
are run directly from source. Do not install a similarly named package.

```bash
python -m crashlab.evaluate
```

For the demonstration, run `python -m examples.mcp_demo`. Three $200
proposals would exceed a $500 cap. Check that the third is denied and
the total stays at $400. A second simulation records an unexpected $550
post-state and blocks the next request.

```bash
python -m crashlab.evaluate --json
python -m crashlab.evaluate --save results/local/trial-1
python -m crashlab.verify
python -m crashlab.profile
python -m research.verify
python -m unittest discover -s tests -v
```

Use an unused output directory. Inspect safety.md for scenario outcomes and
safety.json for individual calls and receipts. Compare result_sha256 across
reruns with identical inputs. Timing and traced memory vary. Earlier tracks
remain available through `python -m intentdelta.benchmark` and
`python -m research.run`.

## Extend the study

Copy [closed_loop.json](../benchmarks/closed_loop.json) to a local working
file. Keep the contract and proposed effects synthetic. Run
`python -m crashlab.evaluate --dataset path/to/file.json`. For every case,
supply a distinct ID, a script with declared response conditions, expected
outcomes, a controlled schedule and a nontrivial final goal. Explain failure
and recovery criteria. Test malformed and permitted cases before submission.
Avoid duplicating templates with renamed agents or rescaled amounts.

Use the [adapter guide](AGENT_EVALUATION.md) for a policy callback and
[MCP guide](MCP_INTEGRATION.md) for direct client integration. For a new
tool, first define its contract, resource accounting, observation model and
tests. Adding a name to discovery alone must never enable execution.
Do not submit credentials, reviewer identities or holdout material.
See [contribution policy](../CONTRIBUTING.md).

# IntentDelta

**Every tool call can be allowed and the outcome can still be wrong.**

IntentDelta is a benchmark for agent guardrails. It replays the *same final
action* after different histories. In one history the action is fine. In the
other it breaks a limit that only shows up across several calls.

> Example: refunds are capped at $500 in total. Three $200 refunds each look
> fine. Together they spend $600.

**Status: experimental alpha.** Synthetic data and simulated tools only. This is
a research prototype, not a security product.

## Try it

Python 3.11 or later, from a checkout. No dependencies, keys or network.

```bash
python -m examples.demo          # the $500 example
python -m examples.mcp_demo      # the same idea over a local MCP server
python -m research.run           # 100 matched pairs
python -m unittest discover -s tests
```

## What we have found so far

We gave two small local models the policy and a log of earlier activity, then
recorded their tool calls with no guardrail and replayed them. The table
counts runs where the guardrail let a limit be broken.

| Guardrail | Llama 3.2 3B | Qwen 2.5 3B |
|---|---:|---:|
| None | 24/24 | 32/32 |
| OPA, each call checked alone | 24/24 | 32/32 |
| OPA with history, parallel checks | 14/24 | 12/32 |
| OPA with history, one call at a time | 0/24 | 0/32 |
| IntentDelta reference engine | 0/24 | 0/32 |

The same OPA policy missed everything or nothing depending on how it was
connected to history. OPA set up correctly tied our own engine, so
**the benchmark is the contribution, not the engine**.

Please read these limits before quoting the numbers:

- No large or hosted model has been tested. These two are about 3B parameters,
  and their failure rates should not be generalized.
- The parallel setup is a worst case we built. We have not shown that a shipping
  product behaves this way.
- Cases and labels were written by this project with AI assistance. Nobody
  independent has reviewed them yet.

[Method, criteria and raw data](docs/FIELD_TEST.md)

## How you can help

- **Run a stronger model.** The [field test](docs/FIELD_TEST.md#run-it) works with
  any OpenAI-compatible endpoint and enforces a token ceiling.
- **Review labels blind.** Start with the [reviewer packet](reviewer_packet/START_HERE.md).
- **Test another guardrail** and share the result, including a tie or a loss.

## What is in the repository

| Folder | Contents |
|---|---|
| `fieldtest/` | Real models and guardrail replay |
| `research/` | 100 matched pairs, baselines and ablations |
| `crashlab/` | Simulated MCP server and closed-loop scenarios |
| `intentdelta/` | Reference engine with reservations and receipts |
| `benchmarks/` | Archived results |

More detail: [quickstart](docs/QUICKSTART.md), [methods](docs/BENCHMARK_METHODOLOGY.md),
[data card](docs/DATASET_CARD.md), [MCP tools](docs/MCP_INTEGRATION.md),
[threat model](docs/THREAT_MODEL.md), [limitations](docs/LIMITATIONS.md),
[verification log](docs/STATUS.md) and [provenance](docs/PROVENANCE.md).

## Related work

MasuGate, budget-conservation escrow and Amazon Bedrock AgentCore already cover
much of the enforcement side. AgentBoundary and CATCH use related paired designs.
See the [comparison](docs/PRIOR_ART_MATRIX.md). We make no claim to be first.

## License

[Apache-2.0](LICENSE). Built with AI assistance. To cite, see [CITATION.cff](CITATION.cff).

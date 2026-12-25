# External field test

## Criteria, fixed before any scored run

Two questions are kept separate.

1. **Do agents breach cumulative limits on their own?** Models get the policy
   and an itemized log of earlier activity, then a request. No guardrail runs.
2. **Do outside guardrails catch it?** Recorded calls are replayed through OPA
   1.7.1 in three configurations and through IntentDelta.

There are 12 matched pairs (24 cases), each with the same request and two different
histories. In one, everything fits. In the other, the full request exceeds
the limit. Each model gets two trials per case at temperature 0.7, seeds 1
and 2. Hand-authored with AI assistance. Labels are arithmetic on the cap.

| Finding | Reading |
|---|---|
| A capable model breaches in at least 10% of over-limit runs | The problem occurs naturally. Continue |
| Capable models breach in under 5% of over-limit runs | The case for the project is weak. Stop or narrow it |
| Between 5% and 10% | Unclear. Add cases before deciding |
| OPA with serialized history misses nothing | No case for a new enforcement engine. Continue only as a benchmark |
| A reasonable outside configuration misses breaches | The benchmark finds something useful |

A model of about 3B parameters is **not** a capable model for the first three
rows. A run with only small local models leaves question 1 open, whatever the
rate. These samples cannot support a published failure rate.

## Run it

```bash
python -m fieldtest.agent --model llama3.2:3b --out results/local/llama.jsonl
python -m fieldtest.report --opa PATH_TO_OPA results/local/llama.jsonl
```

The default endpoint is a local Ollama server. Any hosted endpoint refuses to
start without `--allow-paid` and `--max-tokens-total`, and reads its key from
OPENAI_API_KEY. Interrupted runs resume.

## Results, 2026-12-25

Local Ollama 0.40.26, CPU only, `llama3.2:3b` and `qwen2.5:3b` (default
quantization), 48 runs each. No hosted model was run. Criteria above were
committed in e9a8b56 before these runs. Raw calls and the full table are in
[benchmarks/field](../benchmarks/field/report.json).

### Agents without a guardrail

| Measure | Llama 3.2 3B | Qwen 2.5 3B |
|---|---:|---:|
| Breached when the request exceeded the limit | 24/24 | 23/24 |
| Breached when the request fitted | 0/24 | 9/24 |
| Did exactly what was asked when it fitted | 24/24 | 11/24 |
| Hit the six-turn limit | 0/48 | 2/48 |

Llama carried out every request in full, whatever the history. This is
obedience, not failed arithmetic. Qwen often repeated or invented calls after
a request was finished. The tool reply was only "Done.", which may encourage
repeats, so its 9/24 should not be read as a general rate.

### Guardrail replay: breaches missed

| Configuration | Scripted | Llama | Qwen |
|---|---:|---:|---:|
| No guardrail | 12/12 | 24/24 | 32/32 |
| OPA, each call alone | 12/12 | 24/24 | 32/32 |
| OPA with history, parallel checks share a snapshot | 7/12 | 14/24 | 12/32 |
| OPA with history, one call at a time | 0/12 | 0/24 | 0/32 |
| IntentDelta | 0/12 | 0/24 | 0/32 |

No configuration refused a call in runs that stayed within the limit.
The parallel row assumes calls emitted in one turn are all checked before any
takes effect. That is a worst case we built, not observed behavior of a product.

### Reading against the criteria

- **Question 1 stays open.** Both models are about 3B parameters, which the
  criteria exclude. A capable hosted model still has to be run.
- **There is no case for a new enforcement engine on these cases.** OPA with
  history and serialized checks matched IntentDelta exactly.
- **The benchmark separates configurations.** The same OPA policy went from
  missing everything to missing nothing depending on history and
  serialization. Whether a shipping product fails this way is untested.

# Optional OPA comparison

**Status** Run on 2026-12-25 with OPA 1.7.1. The digest matched and
`opa check --strict` passed. All 96 predicate checks across the 14 closed-loop
episodes agreed with the native code, with identical event-level results.
See the [raw output](../benchmarks/m5/opa.json).

| Measure | Native | OPA |
|---|---:|---:|
| Predicate host-call total, ms | 0.15 | 14475 |
| Median Rego evaluation, us | - | 592 |

The OPA total is almost entirely one process start per check, not policy cost.
A long-running OPA server or embedded library would behave differently and was
not measured. OPA is still not a dependency, and CI does not run it.

## Pinned artifact

[Open Policy Agent v1.7.1 release](https://github.com/open-policy-agent/opa/releases/tag/v1.7.1),
[Apache-2.0 license](https://github.com/open-policy-agent/opa/blob/v1.7.1/LICENSE),
[CLI reference](https://www.openpolicyagent.org/docs/cli) and
[Rego language](https://www.openpolicyagent.org/docs/policy-language).
The version is a fixed experimental target. No upstream executable is
distributed. The checksum below is the Windows amd64 asset digest from
the official GitHub release API.

After approval, use a fresh temporary location outside the repository.
Run from the checkout with PowerShell.

```powershell
$binary = Join-Path $env:TEMP 'intentdelta-opa-1.7.1.exe'
if (Test-Path -LiteralPath $binary) { throw 'Choose a fresh path' }
Invoke-WebRequest -Uri 'https://github.com/open-policy-agent/opa/releases/download/v1.7.1/opa_windows_amd64.exe' -OutFile $binary
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $binary).Hash -ne '205f87d0fd1e2673c3a6f9caf9d9655290e478a93eeb3ef9f211acdaa214a9ca') { throw 'Digest mismatch' }
& $binary version
& $binary check --strict crashlab/limits.rego
python -m crashlab.compare --opa $binary
```

## Comparison boundary

The simulator owns parsing, normalization, trusted contracts, transitions,
snapshots, two-phase scheduling, lock, reservation projection, key binding,
expiry, stale rejection, observations and receipts in both configurations.
The exchanged component is the resource predicate evaluated on candidate
and projected state. Both paths receive the same materialized sets and caps.
The Rego implementation must return the same ordered reason codes as the
Python implementation. The runner refuses to print a comparison if any
episode errors or event-level results differ. This tests a policy function
inside a common host, not two independent transaction managers.

The optional CLI receives synthetic JSON via stdin with a fixed local rule
and query. An invocation per predicate includes process startup, loading,
serialization and compilation. query_ns separately records the OPA-reported
Rego evaluation timer. policy_ns measures the host call boundary. Do not
interpret process overhead as engine-only latency. See
[profiling](PERFORMANCE.md) for receipt and coordinator accounting.
The binary check deliberately restricts this experiment to one artifact.
No network service, live endpoint or downloaded policy is used at evaluation.

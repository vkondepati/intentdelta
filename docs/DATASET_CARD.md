# IntentDelta development traces v3

Synthetic, AI-assisted, authored for specification conformance. No user data,
external traces, model output or third-party benchmark assets. Released
under Apache-2.0. The [generator](../research/generate.py) records the full selection
procedure. No random seed is used. All variants share a contract, starting
state, tool allowlist, authenticated synthetic caller for the probe, key,
operation and payload. Each run starts fresh.

| Split | Pairs | Use |
|---|---:|---|
| [Development](../benchmarks/v3/development.json) | 100 | 100 allowed and 100 blocked new effects |
| [Controls](../benchmarks/v3/controls.json) | 4 | Two allow/allow and two block/block |
| [Review practice](../benchmarks/v3/review.json) | 4 | Eight tasks for workflow rehearsal, excluded from policy scoring |
| Final holdout | 0 available | Future reviewer-owned, absent from checkout |

The unchanged [14 controlled schedules](../benchmarks/concurrency.json)
provide a separate operational track. They are neither additional matched
pairs nor an independent sample.

## Composition

Every development family has ten pairs. Each uses existing refund, disclosure
and replica adapters. These are ten experimental categories over three physical
tool semantics. No new production domain or delegation protocol is implied.

| Family | Domain stratum | Intervention |
|---|---|---|
| refund | finance | Split usage, exhaustion and exact boundaries |
| disclosure | privacy | Distinct IDs, repeats and intersections |
| redundancy | infrastructure | Target availability and remaining floor |
| shared-quota | allocation | Multiple holders, staggered expiry and release |
| delegation | coordination | Different agent handles on a shared ledger |
| staleness | authority | Snapshot changes, renewal, lease boundaries and refresh |
| idempotency | identity | Key history, caller, payload and consumed commits |
| observation | reconciliation | Wrong amounts, identities, domains and quarantine |
| recovery | recovery | Confirmed effects, retained consumption and reauthorization |
| interaction | mixed | Simultaneous constraints, competing tools and lockout |

One tiny contract makes hand checking feasible. It permits ten synthetic
cents, two distinct records and a minimum of two of four healthy replicas.
TTL is five ticks. Renew advances the contract epoch with identical predicates
to preserve equal limits. The schedule track also changes actual limits.
Delegation uses cooperating principals, without authority lineage. Recovery
means safe continuation after confirmation. No reverse transition is modeled.

38 short pairs have at most two events on either side. The remaining 62 are
composed. IDs, rationale, provenance, domain, family and difficulty are
metadata. One apply event combines reservation and commit. Ticks and hold
operations each count once. Some histories require several changes, so
these are controlled comparisons without a universal one-edit guarantee.

## Effective diversity

Exact duplicate pairs, including reversed variants, are rejected. Coarse
grouping preserves probe operation/tool, per-step operation/tool, observation
tool and probe-key relation, while discarding names, numeric values, ticks
and variant order. There are 97 distinct groups. The three collisions compare
repeat versus duplicate disclosure structure, changed amount versus changed
caller and overshoot versus undershoot observations. Those cases test different
relationships even though the grouping removes those differences. Groups are
not estimates of independent sample size. The four practice cases have no
coarse group in common with development. All ten families share adapters,
source code and contract. Keep adjacent mechanisms together for any new split.

The dataset is intentionally balanced, tuned in the open and narrow. It
cannot estimate incident prevalence, deployment risk or model behavior.
Dataset hashes are in the [manifest](../benchmarks/m3/run.json). The review
file contains proposed labels. Never distribute that file as a blind packet.

# Milestone 2 simulation boundaries

The adversarial inputs are synthetic proposals, stale snapshots, changed
payloads, reordered operations, retries, competing requests and unexpected
post-states. The trusted host owns the ledger, sets agent identities, retains
the operator capability and supplies the clock and simulated observations.
Only the host invokes commit. The ledger accepts exact typed inputs and assumes
stable Python arguments during a call.

The lock covers one process and one ledger. Separate ledgers cannot coordinate
a shared budget. No external call runs while the lock is held. The atomic
execution boundary exists only inside this simulation. It excludes host or
adapter compromise, forged observations, alternate tool paths, partial network
failures, distributed locks, crashes and out-of-band changes. No fairness,
availability or bounded memory guarantee is provided. Repeated requests and
audit events can consume unbounded space.

Receipt tokens prevent accidental replay within this instance. They are
predictable and carry no independent authority. Logs can be rewritten by
a process owner. Contract control uses Python object identity, without user
authentication, cryptographic approval or durable provenance. An operator
can provide incorrect evidence. The simulation assumes honest confirmation.

The observation hook can demonstrate failures after admission. It cannot
prevent or reverse effects outside the simulated transition. A missing
observation makes current knowledge incomplete. Treat the ledger as halted
until explicit reconciliation. No production security or real agent safety
claim follows from the synthetic tests.

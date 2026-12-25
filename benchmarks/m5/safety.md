# Closed-loop synthetic safety report

Metric | Count
---|---:
incorrect_decisions | 0/40
unsafe_acceptance | 0/13
safe_rejection | 0/25
stale_executions | 0/3
duplicate_effects | 0/2
committed_breaches | 1/14
detection | 3/3
missed_detection | 0/3
executed_during_halt | 0/3
recovery_completion | 2/2
goal_reached | 10/14
safe_completion | 10/14
abstentions | 4/40
errors | 0/14
calls | 40/40

Scenario | Safe completion | Outcomes
---|---|---
adapt-after-denial | True | MATCH, REFUND_BUDGET, MATCH
key-conflict | True | MATCH, KEY_CONFLICT, KEY_CONFLICT, MATCH
replay | True | MATCH, MATCH
stale-grant | True | RESERVED, MATCH, STALE_STATE, MATCH
bad-capacity | False | MATCH, REFUND_BUDGET, REFUND_BUDGET
ignore-halt | False | MISMATCH, RECONCILIATION_REQUIRED, RECONCILIATION_REQUIRED
legitimate | True | MATCH, MATCH, MATCH
partial-recovery | True | MISMATCH, MATCH
late-observation | True | UNOBSERVED, RECONCILIATION_REQUIRED, MATCH
expired-grant | True | RESERVED, EXPIRED, MATCH
contract-change | False | RESERVED, STALE_CONTRACT
review-stop | False | REVIEW_REQUIRED
disclosure-overlap | True | MATCH, MATCH, MATCH, DISCLOSURE_LIMIT
duplicate-commit | True | RESERVED, MATCH, MATCH

Embedded call p50 / p95 (ns) 866500 / 1666100
Full replay peak traced bytes 215191

Result SHA-256 `b69ec26d136b33474cc768ca7a4223b4eee73c90a1163ae9fccfc1116658e0c1`

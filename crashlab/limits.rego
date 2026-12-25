package intentdelta

import rego.v1

reasons := array.concat(array.concat(refund, disclosure), replicas)

refund := ["REFUND_BUDGET"] if {
    input.state.refunded_cents > input.contract.max_refund_cents
} else := []

disclosure := ["DISCLOSURE_LIMIT"] if {
    count(input.state.disclosed) > input.contract.max_disclosures
} else := []

replicas := ["REPLICA_FLOOR"] if {
    count(input.state.healthy) < input.contract.min_healthy_replicas
} else := []

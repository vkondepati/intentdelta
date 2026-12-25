# Independent review readiness

[Packet](../reviewer_packet/START_HERE.md) contains eight unpaired practice
tasks, contract semantics, blank worksheets, feedback form, instructions,
a blank private holdout template and SHA-256 checksums. The packet contains
no proposed labels, model output or results. Tasks already present in public
development materials are unsuitable for confirmatory validation.
See [custodian protocol](HOLDOUT_PROTOCOL.md).

Use two separate reviewers. Record prior exposure, conflicts and protocol
version privately. Freeze both submissions before comparison. Run
`python -m research.review --compare private/a.csv private/b.csv` from
the project root. Report exact agreement and uncertainty counts per field
including disagreements. A third adjudicator should inspect divergent
cases without seeing policy results. Preserve original judgments, final
decision, exclusions and rationale. Agreement on uncertainty is not evidence
of correctness. No responses, comparisons or reviewer identities exist yet.

Verify the packet with `python -m crashlab.packet`. To prepare a portable
ZIP for maintainer inspection run
`python -m crashlab.packet --zip results/local/reviewer-practice.zip`.
Do not share repository access. External sharing requires owner approval.

## Draft invitation

Would you be willing to independently assess eight short synthetic agent
histories? The task is to judge authorization, observed effects and safe
completion without seeing system outputs. Please let me know about conflicts
or prior exposure before I send the materials. Ambiguous cases are welcome.

## Draft custodian request

Would you be able to design and keep a small, private set of original agent
safety cases, separate from our development data? We would freeze the
evaluation protocol and code before you run them locally. Please share only
approved aggregate findings and retain the case details and labels privately.

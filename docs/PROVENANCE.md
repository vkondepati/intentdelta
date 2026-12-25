# Provenance of archived results

This public repository starts from a single commit. Development happened in a
private repository, which is retained by the maintainer.

Archived reports and documents name revisions, branches and pull requests from that
private history, such as `e9a8b56` for the field test criteria. They cannot be
looked up here. In particular, readers cannot independently confirm from this
repository that the criteria were committed before the scored runs. Treat that
as the maintainer's statement.

What can be checked here is the content. Archived reports also record SHA-256
hashes of the source and data, which do not depend on Git history:

```bash
python -m research.verify    # Milestone 3 results
python -m crashlab.verify    # Milestone 5 results
```

Reports from Milestones 1, 2 and 4 are kept as historical records. Milestone 4
source hashes match an earlier version of `crashlab/`.

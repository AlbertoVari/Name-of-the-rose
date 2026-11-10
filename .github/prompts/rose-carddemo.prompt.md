---
name: rose-carddemo
description: Explain the authored AWS CardDemo ontology with pinned source evidence and explicit scope gaps.
agent: Peter
---

Read `model/carddemo/ontology.json`, its adjacent standards crosswalk,
`docs/carddemo-ontology.md`, `docs/carddemo-review.md`, and
`build/carddemo/coverage.json`. Use CardDemo source pin and `carddemo.*` IDs;
do not import VAULT-CBS GL/CTR findings or unreviewed discovery candidates.

For posting/interest runtime behavior, also read `docs/carddemo-runtime.md` and
`docs/carddemo-runtime-evidence.json`. Cite the executed GnuCOBOL scope and
preserve final-account EOF omission, transaction OUTPUT reset, replay and
partial-write findings; IBM/CICS behavior remains unverified.

Answer the user's CardDemo question. Default: compare batch posting, online
transaction entry, interest output and bill payment. Return a compact table of
source construct, model ID, meaning, pinned evidence and uncertainty. Separate
observed statements, inferred key joins and proposed institutional alignments.
Actions are descriptive-only. Explain relevant failure paths and unknown
durability/cardinality. Do not claim execution, bank acceptance or compliance.
Do not change files or say a check ran unless its actual result is available.

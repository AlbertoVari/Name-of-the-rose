# CardDemo ontology candidates — Python only

This command generates **unreviewed candidate concepts** from AWS CardDemo
copybooks after running the Python-only [CardDemo ingestion](carddemo.md).

```sh
python3 -m rose.carddemo --source ../aws-carddemo --output build/carddemo
python3 -m rose.carddemo_ontology \
  --evidence build/carddemo/evidence.json \
  --output build/carddemo/ontology-candidates.json
python3 -m unittest discover -s tests -v
```

The generator intentionally selects six copybooks as **candidate** concepts:
Account (`CVACT01Y`), Card (`CVACT02Y`), Account-card cross-reference
(`CVACT03Y`), Customer (`CVCUS01Y`), Online transaction (`CVTRA05Y`),
and Daily transaction (`CVTRA06Y`).

For each present copybook the output includes indexed field names, COBOL PIC,
usage and original-byte source evidence links/hashes. Missing or unsupported
copybooks and partially normalized continuations produce explicit review gaps.

**No reviewed business meaning is implied by the labels.** The output contains
empty `links`, `actions`, and `rules` arrays, and each object is marked
`epistemic_status: proposed` and `review_status: needs-domain-review`.
Field-level `structural-observation` refers only to lexical declarations.

The result is *not* the validated VAULT-CBS ontology format. In particular,
do not pass it to `rose validate` or point `rose query` at it as if it
contained reviewed evidence. To promote candidates into a CardDemo model,
have a reviewer verify field meanings, boundaries, relationships, statements
and source links, then add a separately versioned ontology with its own
verification and acceptance checks. Never treat copybook identity as proof
of runtime behavior or compliance.

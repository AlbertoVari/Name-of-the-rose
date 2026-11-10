# AWS CardDemo posting evidence (Python only)

After [CardDemo ingestion](carddemo.md) and [ontology candidates](carddemo-ontology.md),
inspect exact statements in the batch posting program `CBTRN02C`:

```sh
python3 -m rose.carddemo --source ../aws-carddemo --output build/carddemo
python3 -m rose.carddemo_posting \
  --source ../aws-carddemo \
  --evidence build/carddemo/evidence.json \
  --output build/carddemo/posting-observations.json
python3 -m unittest discover -s tests -v
```

This code only requires Python 3.10+ and Git. No Colab, AWS account, COBOL compiler,
or mainframe is necessary.

The extractor looks for nine exact lexical statements, including mappings
between daily transaction/card reference/account keys, a credit-limit
comparison, transaction amount mapping, account and cycle balance ADD
operations, and account/transaction file updates.

**Evidence contract:** The local CardDemo HEAD commit must equal the indexed
commit, the original posting source SHA-256 must match the index, and every
found statement is linked to a precise original source line with its original
excerpt hash. Missing statements are explicit review gaps. Near unsupported
continuations, matches are flagged and require manual review.

**Interpretation:** These records are `lexical-observation`, not accepted
business rules. They do not establish execution order, successful update,
transaction atomicity, credit-limit policy semantics, signed amount conventions,
or end-to-end accounting behavior. The output intentionally leaves
`verified_business_rules`, `runtime_tests`, and
`candidate_relationships` empty. A separate domain review and runtime test
are required before promoting claims to operational findings.

The existing VAULT-CBS model is unchanged.

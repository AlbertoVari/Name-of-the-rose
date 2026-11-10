# AWS CardDemo source ingestion (Python only)

For the authored, hash-locked CardDemo semantic POC, start with
[the ontology guide](carddemo-ontology.md). This page describes the separate
discovery adapter. Discovery now requires clean `app/cbl`, `app/cpy` and
`app/jcl` source directories, including no untracked source files.

This optional adapter lets **Name-of-the-rose** produce a lexical evidence index
from [AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo)
in a regular Python environment. **Google Colab is not required.**

## Requirements

- Python 3.10+ and Git
- A local checkout of this repository
- A separate checkout of AWS CardDemo (no source is redistributed here)
- No cloud account, mainframe runtime, API keys, database, or pip dependencies

## Run

From the Name-of-the-rose repository root:

```sh
git clone https://github.com/aws-samples/aws-mainframe-modernization-carddemo.git ../aws-carddemo
python3 -m rose.carddemo --source ../aws-carddemo --output build/carddemo
python3 -m unittest discover -s tests -v
```

Optional comparison with an existing inventory (CSV columns `program`,
`lines`, `EXEC_CICS`, `EXEC_SQL`, `COPY_count`, `CALL_count`):

```sh
python3 -m rose.carddemo --source ../aws-carddemo \
  --inventory /path/to/cobol_inventory.csv --output build/carddemo
```

Generated files:

- `build/carddemo/evidence.json` — lexical COBOL evidence with original-byte
  SHA-256 and Git blob hashes, source commit, and original GitHub line links.
- `build/carddemo/summary.csv` — counts and optional inventory comparison.

## What is and is not supported

The adapter maps fixed-format columns 8–72 into a line-preserving lexical view,
then reuses `rose.extract.parse_source`. A line in the normalized view corresponds
to the same physical line in the original file; excerpt hashes and GitHub links
are reanchored to the original bytes.

Column-7 comment and debug lines are skipped; continuation lines cannot yet be
reconstructed and are **explicitly marked partial**. Unsupported parsing is
reported per file. COPY expansion, CICS/SQL preprocessing, COBOL compilation,
complete control flow, VSAM execution, and real financial business-rule inference
are not supported.

The original VAULT-CBS ontology, source lock, and CLI remain unchanged.
`rose query` still searches that **reviewed VAULT-CBS model**; this adapter
does not claim CardDemo ontology annotations or compliance conclusions.

For reproducibility, checkout and record a known CardDemo commit. This adapter
indexes the selected source bytes from the current checkout and does not assert
that they match the upstream repository or a separately reviewed source lock.

Run the adapter's tests with:

```sh
python3 -m unittest tests.test_carddemo -v
```


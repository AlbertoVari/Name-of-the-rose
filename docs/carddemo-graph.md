# AWS CardDemo cross-program dependency graph

Use **Python 3.10+** and a local checkout of the
[AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo)
repository. This is entirely offline after checkout and requires no cloud,
Colab, COBOL compiler, CICS, Graphviz installation, or third-party Python package.

```sh
python3 -m rose.carddemo --source ../aws-carddemo --output build/carddemo
python3 -m rose.carddemo_graph \
  --source ../aws-carddemo \
  --evidence build/carddemo/evidence.json \
  --output build/carddemo/graph
python3 -m unittest discover -s tests -v
```

Exports:

- `graph.json` – typed nodes and evidence-linked edges, review gaps, commit.
- `edges.csv` – flat, filterable links with original GitHub source line URLs.
- `graph.dot` – optional Graphviz visualization; render with
  `dot -Tsvg build/carddemo/graph/graph.dot -o graph.svg` if Graphviz is installed.

Observed edge types:

- `copies`: COBOL program references a COPY member (COPY is **not** expanded).
- `literal-call`: COBOL program has a literal CALL target.
- `literal-cics-link`: supported *single-line* `EXEC CICS LINK/XCTL PROGRAM('...')`.
- `executes-program`: JCL has a literal `//step EXEC PGM=...`.
- `declares-dd`: JCL declares a DDNAME.
- `mentions-dataset`: JCL line mentions a literal DSN; **not** a proven DD-to-dataset association.

Unknown referenced programs and copybooks remain `unresolved` nodes. Links
are source-text observations, not dynamic execution paths, and all evidence
uses original-line hashes and a pinned Git commit. The CLI rejects a changed
checkout HEAD or changed indexed COBOL bytes. The JCL is not normalized into
a complete parser: PROC execution, continued EXEC statements, symbolic DSNs,
multi-line DD semantics, dynamic CALL, CICS program naming and application
relationships require further analysis.

The graph **does not** infer account-to-card or payment-to-transaction business
semantics, determine execution order, or certify financial correctness. It
does not alter the existing reviewed VAULT-CBS ontology or CardDemo candidate
ontology. Use this as a navigable evidence index and a starting point for
independent domain review.

# The Name of the Rose

**An evidence-linked Python analysis toolkit for COBOL banking source, with six GitHub Copilot agent profiles.**

The project keeps *source observations*, *reviewed semantic interpretations*, and *proposed modernization* separate. It does not execute financial transactions, run a mainframe, or certify compliance.

There are two distinct analysis paths:

| Source system | Available analysis | Evidence status |
| --- | --- | --- |
| [VAULT-CBS](https://github.com/NSEvent/cobol-banking-system) | Reviewed sample ontology, relationships, descriptive actions, rules, and source-to-model validation | Reviewed static annotations over 15 exact pinned files; not COBOL runtime verification |
| [AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo) | Fixed-format COBOL evidence indexing, proposed ontology candidates, transaction-posting statement observations, and COBOL/JCL dependency graph | Source-linked lexical observations and **unreviewed** candidates; not validated banking rules |

The VAULT-CBS source is pinned at `03ea874c84b5c00b11b78c6ca1498ec1a9cb7bb4`. CardDemo commands inspect a **separate local Git checkout** and record its current commit; retain that commit for reproducibility.

**Historical v0.1.0 POC baseline:** 12 objects, 98 properties, 16 links, 8 descriptive actions, 22 rules, 15 VAULT-CBS source files, and **five agent profiles at that release**. See the [v0.1.0 release](https://github.com/AlbertoVari/Name-of-the-rose/releases/tag/v0.1.0) and its [hosted validation run](https://github.com/AlbertoVari/Name-of-the-rose/actions/runs/39421953635). The working repository now includes a sixth agent, Hegel, and the separately developed CardDemo modules. A live Copilot smoke test remains a separate delivery gate.

## Quick start: reviewed VAULT-CBS model

Use **Python 3.10+** and Git. Python analysis uses the standard library; no API key, cloud account, mainframe runtime, COBOL compiler, or database is necessary.

```sh
git clone https://github.com/AlbertoVari/Name-of-the-rose.git
cd Name-of-the-rose

python3 -m rose query 'double entry'
python3 -m rose query 'CTR'
python3 -m rose query 'ACCT-AVAIL-BAL'
```

These queries search **reviewed VAULT-CBS annotations only** and return pinned evidence links; they do not synthesize answers or search CardDemo. See the [demonstration](docs/demo.md).

To reproduce VAULT-CBS source verification and deterministic artifacts:

```sh
python3 scripts/fetch_source.py --dest .upstream
python3 -m rose validate --source .upstream
python3 -m rose build --source .upstream --output build --check
make test
```

For a network-restricted environment with an existing checkout:

```sh
python3 scripts/fetch_source.py --dest .upstream --from-checkout ../upstream
```

The fetcher rejects source-hash drift. To intentionally regenerate exports after a reviewed model change, omit `--check`, inspect the diff, and rerun checks. The VAULT-CBS source is not bundled; the pinned upstream commit has no license file (see [NOTICE.md](NOTICE.md)).

## AWS CardDemo: Python-only source analysis

From the Name-of-the-rose repository root, clone CardDemo **beside** this repository and run the four modules in sequence:

```sh
git clone https://github.com/aws-samples/aws-mainframe-modernization-carddemo.git ../aws-carddemo

# 1. Fixed-format COBOL and copybook lexical evidence
python3 -m rose.carddemo \
  --source ../aws-carddemo \
  --output build/carddemo

# 2. Unreviewed candidate concepts based on selected copybooks
python3 -m rose.carddemo_ontology \
  --evidence build/carddemo/evidence.json \
  --output build/carddemo/ontology-candidates.json

# 3. Exact statement observations in CBTRN02C transaction posting
python3 -m rose.carddemo_posting \
  --source ../aws-carddemo \
  --evidence build/carddemo/evidence.json \
  --output build/carddemo/posting-observations.json

# 4. Static COBOL/COPY/CALL and JCL dependency graph
python3 -m rose.carddemo_graph \
  --source ../aws-carddemo \
  --evidence build/carddemo/evidence.json \
  --output build/carddemo/graph
```

Outputs include:

| Output | What it contains |
| --- | --- |
| `build/carddemo/evidence.json`, `summary.csv` | Source-indexed programs, copybooks, references, hashes, and an inventory summary |
| `build/carddemo/ontology-candidates.json` | Proposed Account, Card, account/card cross-reference, Customer, and transaction concepts with lexical field evidence and review gaps |
| `build/carddemo/posting-observations.json` | Matches to specific lookup, credit-limit comparison, balance-update, and record-write statements; **not** proof of successful posting |
| `build/carddemo/graph/graph.json`, `edges.csv`, `graph.dot` | Static source references among COBOL programs, copybooks, JCL steps, DD names, and literal dataset mentions |

See [CardDemo ingestion](docs/carddemo.md), [ontology candidates](docs/carddemo-ontology.md), [posting observations](docs/carddemo-posting.md), and [dependency graph](docs/carddemo-graph.md) for options, report details, and limitations.

**Integrity and limitations:** The CardDemo index records the Git commit and original-byte hashes. Downstream posting and graph commands require the checkout to match the recorded commit and indexed source bytes. Fixed-format continuation statements are not fully reconstructed; affected files are marked partial. COPY expansion, CICS/SQL preprocessing, dynamic calls, complete JCL resolution, and end-to-end control-flow or runtime verification are not provided. The source-linked outputs must not be presented as reviewed banking business rules or as compliance findings.

## Six GitHub Copilot agent profiles

Open this repository in a Copilot-enabled IDE and select a custom agent. Profiles are configuration and guidance; their presence does **not** prove live delegation.

| Agent | Responsibility | First useful question |
| --- | --- | --- |
| Umberto | Semiotic reading and ambiguity | Which meanings of “posted” and “filed” are justified by executable code? |
| Peter | Operational ontology | Map Account, Transaction, GL Instruction and Cash Assessment with evidence. |
| Satya | Bounded orchestration and shared evidence ledger | Which review cycle can be run and what delegations actually occurred? |
| Boris | Extraction, validation, and implementation | Validate the source pin and explain unsupported parser constructs. |
| Eric | Scope, acceptance, and release checks | Which findings and Italian-alignment gaps are accepted? |
| Hegel | Read-only philosophy and ontology governance | Which proposed classifications need clearer epistemic boundaries? |

Satya's configured delegation allowlist is **Umberto, Peter, Boris, and Eric**; Hegel is a separate read-only advisory profile, not automatically added to that delegation list. Automatic delegation depends on host capabilities. Manual profile selection and context packets are the fallback. See the [Copilot guide](docs/copilot.md), [workflow](orchestration/workflow.md), and `.github/agents/`.

## Selected VAULT-CBS static findings

- `TXNPOST0` returns a GL instruction; it does not call `GLPOST0`.
- `GLPOST0` changes one supplied account per POST call. Double-entry commitment and full-ledger reconciliation remain caller responsibilities.
- US CTR assessment uses customer/day directional aggregates and a strict greater-than comparison; it is not an Italian reporting rule.
- `CTRFIL0 FILE` changes local state rather than transmitting a regulatory report; `AUDTLOG0` prepares a record without durable logging.

These are reviewed **static source findings**, not executed COBOL results. The [findings register](docs/findings.md) discusses reversal mutation, status ambiguity, absent currency, and incomplete integration.

## Deliverables and verification

| Path | Purpose |
| --- | --- |
| `model/ontology.json` | Reviewed VAULT-CBS ontology and rule annotations |
| `model/standards-crosswalk.json` | Proposed standards and regulatory mappings with gaps |
| `build/ontology.jsonld`, `build/mappings.csv`, `build/mappings.md` | VAULT-CBS semantic exports and evidence traceability |
| `build/evidence.json`, `source-lock.json` | VAULT-CBS lexical index and immutable source hashes |
| `rose/carddemo*.py` | AWS CardDemo Python ingestion, candidates, posting observations, dependency graph |
| `build/carddemo/` | Generated CardDemo evidence and reports (not reviewed VAULT-CBS ontology artifacts) |
| `.github/agents/`, `.github/skills/`, `.github/prompts/` | Copilot profiles, trace skill, and prompts |
| `orchestration/` | Shared context, run schema, acceptance checks, and tests |

Run repository tests with:

```sh
make test
```

Run the full **VAULT-CBS** evidence validation after fetching its exact source with:

```sh
make check SOURCE=.upstream
```

GitHub Actions runs configured regression, orchestration, and pinned-source checks. Those checks do **not** mean the full external CardDemo checkout was executed or that financial transactions were tested on a mainframe. The extractors are lexical, not full COBOL compilers or complete control-flow analyzers.

For architectural and domain context, see [architecture](docs/architecture.md), [ontology](docs/ontology.md), [semiotics](docs/semiotics.md), and [Italian alignment](docs/compliance-italy.md). US CTR must not be conflated with Italian SOS or OGG; no ISO/CBI/SEPA schema conformance is claimed. See [release instructions](RELEASING.md), [release notes](CHANGELOG.md), and the [acceptance record](docs/acceptance.md) for release scope.

**License:** MIT for original project materials; third-party rights remain separate.

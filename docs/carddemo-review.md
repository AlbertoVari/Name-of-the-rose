# CardDemo completion review

Review date: **2026-11-10**. Repository baseline:
[`0111d471d7d4407cef40fdc8a57739d57f17c448`](https://github.com/AlbertoVari/Name-of-the-rose/commit/0111d471d7d4407cef40fdc8a57739d57f17c448).
AWS source pin: `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`.

The static baseline below is supplemented by
[executed GnuCOBOL batch characterization](carddemo-runtime.md). Twenty
scenarios now document the selected batch behavior and reveal EOF/output/
replay/partial-write defects. Remaining runtime gates concern IBM/CICS parity,
concurrency, injected account-write failures and crash recovery.

The review inspected the repository tree, ingestion/model/posting/graph modules,
tests, agent routing, workflow and documentation. CardDemo source was acquired
separately and checked against upstream Git blobs; raw source and instance data
are not included. VAULT-CBS remains an independent dataset.

## Findings and fixes

| Priority | Baseline finding | Implemented resolution |
| --- | --- | --- |
| P1 | Only six proposed object seeds; links/actions/rules empty | Authored model with 11 objects, 83 properties, 15 links, 7 actions and 20 rules |
| P1 | Discovery could attribute locally edited/untracked source to Git HEAD | Reject dirty source directories; authored validation checks SHA-256 and Git blob SHA for 101 files |
| P1 | CI tested synthetic fixtures without reproducing a model from locked CardDemo | Add locked acquisition, actual source/model validation and export drift checks |
| P2 | Candidate index accepted arbitrary nonempty commit strings | Require a full 40-character source commit |
| P2 | Shared Copilot routing named only VAULT-CBS | Add source/model routing, CardDemo prompt and explicit query commands |
| P2 | A deposit/CTR crosswalk would misrepresent a card application | Add separate proposed BIAN Credit Card/ISO card alignments and Italian integration gaps |
| P2 | Support claims did not distinguish inventory from semantic review | Per-file coverage and explicit optional-extension/parser exclusions |

Semantic annotations cover CVACT01Y/02Y/03Y, CVCUS01Y, CVTRA01Y–06Y,
CSUSR01Y, CBTRN02C, CBACT04C, COTRN02C, COBIL00C, COSGN00C,
POSTTRAN and INTCALC. Other base files are inventoried and hash-verified;
their full business rules are not claimed as reviewed.

## Verification

- **55 toolkit tests + 16 orchestration/configuration tests passed locally.**
- All **101 original source files** matched SHA-256 and Git blob hashes.
- Model structure, declarations/PIC, key references, rule/action references and
  nested source hashes/permalinks passed validation.
- All **six proposed crosswalk entries** passed reference/gap validation.
- JSON-LD, CSV/Markdown mappings and coverage were regenerated and checked
  byte-for-byte. VAULT-CBS source validation and its four exports also passed.

Reproduction: `make test`, `make check SOURCE=.upstream`, and
`make carddemo-check CARDDEMO_SOURCE=.carddemo`. See the
[ontology guide](carddemo-ontology.md) for source acquisition.
Hosted CI status is external evidence on the pull request; it is not inferred
from this document or from the workflow's presence.

## Acceptance boundary and next gates

**Complete for the authored base CardDemo semantic POC:** queryable concepts,
source-traceable links/actions/rules, portable exports, Italian/EU gaps,
Copilot entry point and reproducibility checks. This is a static engineering
review by Codex, not bank-domain or human compliance approval.

| Open gate | Evidence needed |
| --- | --- |
| Bank-domain acceptance | Sign/rate/lifecycle interpretation, funding flow, identities and instance cardinality |
| COBOL/CICS behavior and resilience | Failed-write/reconciliation tests, ID concurrency, EOF/empty-input handling, restart/idempotency and commit boundaries |
| Live Copilot usability | Actual host/version, prompt, answer and source-link review |
| Complete application semantics | Inventory-only programs, statements, BMS/CSD, scheduler and optional IMS/DB2/MQ extensions |
| Institutional implementation | Exact authorized profiles/versions, XSD/scheme tests and qualified compliance review |
| Runtime lineage | Event/record identities, actor, durable audit, retention and recovery controls |

`CBSTM03A.CBL` has unsupported continued-literal syntax at line 157, recorded
in coverage. This does not block the authored slice and does block claims of
complete application extraction. No Colab mainframe emulator is implemented.

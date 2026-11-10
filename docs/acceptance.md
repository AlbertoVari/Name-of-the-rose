# MVP acceptance

**Status: v0.1.0 technical package accepted on 2026-10-18; GitHub release
published and verified on 2026-10-20.** A live Copilot smoke test remains deferred.
Eric reviewed the package artifacts and executed the checks recorded below.
Eric is an AI product-owner role; this decision cannot certify banking compliance
or substitute for a bank's accountable human review.

## Review basis

- Source: `https://github.com/NSEvent/cobol-banking-system`.
- Pinned commit: `03ea874c84b5c00b11b78c6ca1498ec1a9cb7bb4`.
- Slice: account posting, returned GL intent, standalone GL posting, and the US
  BSA/CTR path, with adjacent integration/audit evidence needed to explain gaps.
- Value criterion: a developer can inspect an object or action, find its source
  evidence, distinguish executable behavior from a comment or interpretation,
  and identify the work an Italian-bank adaptation would still require.

## Acceptance matrix

| Gate | Pass condition | Evidence to inspect | State |
| --- | --- | --- | --- |
| A1 — Source fidelity | Inputs are commit-pinned, hashes and line anchors validate, and absent integrations remain absent. | `source-lock.json`, source validator, generated evidence hashes/links, no-invented-CALL regression. | Reviewed; pass |
| A2 — Semantic model | Objects, properties, links, actions, rules, copybook fields, and control flows cover the agreed slice. | 12 objects, 98 properties, 16 links, 8 actions, 22 rules; JSON-LD and source mapping exports; `docs/ontology.md`. | Reviewed; pass |
| A3 — Interpretive precision | Observed code, comments, inferred meaning, and proposed adaptation are distinguished; ambiguities are preserved. | `docs/semiotics.md`, `docs/findings.md`, `model/ontology.json` uncertainty records. | Reviewed; pass |
| A4 — Operational truth | Returned GL intent is not described as an atomic posted journal; CTR status mutation is not described as regulator submission. | Separate GLInstruction/GL Entry objects; rules for one-sided posting and local CTR state; findings F01/F02/F08/F09. | Reviewed; pass |
| A5 — Italian alignment | BIAN / ISO 20022 / CBI / SEPA / UIF / lineage / resilience references are sourced and classified as conceptual, gap, or future work. | `docs/compliance-italy.md`; eight proposed mappings and ten references in `model/standards-crosswalk.json`; explicit US/Italy and version/profile gaps. | Reviewed; pass for conceptual alignment |
| A6 — Copilot kit | All five agents, a reusable skill, example prompts, and bounded orchestration are documented and internally consistent. | `.github/agents/`, `.github/skills/`, `.github/prompts/`, `docs/copilot.md`, `orchestration/`; 16 configuration/ledger tests. | Reviewed; pass for offline kit |
| A7 — Reproducibility | Documented commands run; automated checks cover meaningful failure cases and output determinism. | 25 extractor/model/export/crosswalk tests; 16 orchestration tests; four generated artifacts verified byte-for-byte. | Reviewed; pass |
| A8 — Demonstrated value | A source-linked example answers business questions and exposes at least one consequential integration/regulatory gap. | `docs/demo.md`, actual saved CLI/check outputs, reproducible queries, and explicit Copilot prompts; empty run template accurately labeled. | Reviewed; pass for local demonstration |
| A9 — Release hygiene | Original work is licensed, upstream provenance is retained, source redistribution is avoided, and usage/limitations are clear. | README, MIT license, third-party notice, release instructions, release file inventory, and valid local documentation links. | Reviewed; pass for package |
| A10 — Honest claims | Documentation says exactly which local checks were executed and does not claim a live Copilot run, executed COBOL behavior, or certified compliance without evidence. | README, demo labels, saved test outputs, release notes, and separate, evidence-backed publication gate. | Reviewed; pass |

**Separate delivery gate — GitHub publication: passed on 2026-10-20.**

- Repository: https://github.com/AlbertoVari/Name-of-the-rose
- Release: https://github.com/AlbertoVari/Name-of-the-rose/releases/tag/v0.1.0 (published, not draft).
- Tag `v0.1.0` resolves to `5c49334872b4cd99d3a3df3b38b18888fe3cd4d6`.
- Hosted validation and release workflow: https://github.com/AlbertoVari/Name-of-the-rose/actions/runs/39421953635 — success.
- All 55 uploaded file blob hashes were checked against the prepared content.

The earlier 2026-10-18 package recorded a publication blocker. The user supplied
an initialized writable repository on 2026-10-20. Source was committed through
the GitHub connector; a validation-dependent Actions job created the release.
These later facts supersede the historical blocker in the original source archive.
Live Copilot and COBOL execution remain outside the verified evidence.

## Required demonstration questions

1. What does posting a transaction change, and what does its GL result actually
   authorize a caller to do?
2. Does the source prove that both GL legs are posted atomically? Where does the
   caller's responsibility begin?
3. Which cash threshold and aggregation rules are implemented? How can one flag
   or status carry multiple meanings in the US reporting path?
4. Does `CTRFIL0 FILE` transmit a report, or change a caller-supplied record?
5. Which parts conceptually resemble BIAN/ISO 20022 concepts, and why does that
   leave Italian CBI/SEPA profile conformance and UIF suspicious-transaction
   reporting unresolved?

## Evidence record

The local review commands, from the repository root with the separately acquired
pinned source at `../upstream`, are:

```sh
python -m unittest discover -s tests -v
python -m rose validate --source ../upstream
python -m rose build --source ../upstream --output build
python -m rose build --source ../upstream --output build --check
python -m rose query 'double entry'
python orchestration/check.py orchestration/run.example.json
python -m unittest discover -s orchestration -p 'test_*.py' -v
```

Actual outcomes are recorded below. Local semantic-analysis checks are separate
from execution of the upstream COBOL programs or the GitHub Copilot service.
The coordinator also recorded a full `make check SOURCE=.upstream` execution
against the same verified source bytes in [demo-output/checks.txt](demo-output/checks.txt).

| Executed review | Observed result | Limit |
| --- | --- | --- |
| `python -m rose validate --source ../upstream` | Passed: 15 exact source files, 58 semantic records, and eight proposed standards mappings. | Static evidence and schema checks, not COBOL execution. |
| `python -m unittest discover -s tests -v` | Passed: 25 tests. | Lexical extraction, evidence/model/crosswalk invariants, failure cases, and deterministic export; no COBOL runtime. |
| `python -m rose build --source ../upstream --output build --check` | Passed: four deterministic artifacts match exact regenerated output. | Supported slice only; no whole-program equivalence claim. |
| `make demo` | Passed: all three configured queries returned annotations; no empty-query notices. | Local CLI demonstration only. |
| `python -m rose query 'double entry' --limit 2` | Returned `rule.gl_normal_side` and `rule.workflow_integration_boundaries` with absolute commit-pinned source links. | Deterministic token search over reviewed annotations, not a generated natural-language answer. |
| `python orchestration/check.py orchestration/run.example.json` | Passed: ledger shape and review invariants; template has no fabricated history. | Does not launch agents or attest source/execution truth. |
| `python -m unittest discover -s orchestration -p 'test_*.py' -v` | Passed: 16 tests. | Role configuration, evidence references, gate reopening, conflict handling, bounded iterations, append-only history, and live-transcript requirements. |
| Manual source/model review | Model and semiotic notes preserve returned GL intent, the standalone GL caller contract, operation-specific cash flags, and local-only filing/audit. | The review is bounded to the pinned slice. |
| Standards/crosswalk review | All eight crosswalk entries resolve model/reference IDs, retain proposed status, and name missing evidence. Official BIAN, EPC, UIF SOS and OGG pages were reopened to confirm the cited distinctions and review-date version statements. | Conceptual mapping only; no restricted CBI specifications, message conformance tests, or institutional compliance review. |
| Release documentation and file inventory review | README, architecture, demonstration, release instructions, license/notice, and local documentation links were inspected. Source/caches are excluded from the package inventory. | Package review precedes creation of the local release commit/tag; no remote publication or hosted Actions execution was verified. |

Review identified and resolved an initial discoverability issue: the phrase
`double entry` now matches the relevant GL annotations after the conventional
term was added without changing source semantics. Source-link formatting was
also inspected; current query output contains absolute commit-pinned GitHub URLs.

## Product-owner decision

**Accept the bounded v0.1.0 package.** The demonstrated value is a developer's
ability to move from a banking question to a precise source claim, understand
where a plausible interpretation would be false, and identify the data and
controls needed for an Italian-bank adaptation. All ten technical package gates
above pass within their stated limits. The 41 automated tests, source validation,
deterministic artifact comparison, and reviewed demonstration support this scope.

The approved cuts in [backlog.md](backlog.md) remain visible. `PUB-01` is now
complete. The next validation step is the separately documented live Copilot
smoke test; only an actual host transcript can close that gate.

No local test result or model mapping establishes production readiness, legal
compliance, regulator acceptance, complete banking accounting, or operational
resilience. These are product boundaries, not claims that those properties were
tested and failed.

## CardDemo authored-model increment — 2026-11-10

The original decision above concerns the VAULT-CBS v0.1.0 baseline. CardDemo
now has a separately pinned, source-reviewed POC: 11 objects, 83 properties,
15 links, 7 descriptive actions, 20 rules and six proposed standards mappings.
All 101 selected base files are hash-verified; semantic coverage is narrower
and explicit. Local validation passed 55 toolkit and 16 orchestration tests,
source checks and deterministic export comparisons for both datasets.

The [CardDemo review](carddemo-review.md) records findings, implemented fixes,
scope and open gates. This increment was reviewed statically by Codex;
bank-domain acceptance, runtime tests and live Copilot usability remain pending.
It does not claim that the named Copilot agents ran or that a new release
was published.

## CardDemo batch characterization — 2026-11-10

The [executed GnuCOBOL suite](carddemo-runtime.md) now supplies 20 passing
characterization scenarios over the unchanged posting/interest programs.
The [evidence summary](carddemo-runtime-evidence.json) records the exact tested
commit, original-source hashes, compiler/BDB backend and record observations.
Local tooling checks now total 58 toolkit plus 16 orchestration/configuration
tests. Model validation also rejects stale runtime pins, program hashes and
case references.

This partially closes the earlier runtime gate for the specified GNU/Linux
batch subset. It exposes defects rather than approving the application:
ordinary EOF omits final-account interest updates; posting OUTPUT resets prior
transaction output; replay reapplies balances; duplicate IDs within one batch
can leave earlier balance writes in place. The ontology and exports now record
these interpretations. No upstream banking code was changed.

IBM VSAM/CICS parity, crash recovery, concurrency, account-rewrite fault
injection, live Copilot and bank-domain/compliance acceptance remain open.

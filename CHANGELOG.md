# Release notes

## Unreleased — Databricks package installation timeout

- Replace the broad Databricks OpenAI integration with the standard OpenAI client
  and core Databricks SDK authentication. Preserve endpoint/Gateway routing,
  service-principal OAuth, bounded calls and direct OpenAI support on Streamlit.
- Remove the unused Unity Catalog tools, MCP, MLflow and plotting dependency
  chain implicated in deployment resolver backtracking and source builds.
- Install runtime wheels only and add a timed CI resolution check, dependency
  report and real SDK transport coverage for fresh authentication headers.

## Unreleased — OpenAI answers on Streamlit Cloud

- Add direct OpenAI Responses API execution for all six repository profiles,
  configured with root-level Streamlit Secrets. Keep Databricks authentication
  and existing model bindings available.
- Show provider-specific setup, usage and errors; keep API keys server-side and
  out of prompts, model settings and downloads. Disable SDK retries and request
  `store=false` for OpenAI responses.
- Cover provider selection, Streamlit secret loading, real SDK HTTP transport,
  error/empty responses and explicit UI submission without live credentials.

## Unreleased — Databricks agent execution

- Run the selected repository agent profile on a configurable Databricks chat
  endpoint or Unity Gateway model service using app service-principal authentication.
- Add explicit submission, bounded evidence retrieval, session-isolated answers,
  checked citation IDs, safe errors and downloadable model-run records.
- Bind a Model resource and document permissions, quotas, SDK integration tests
  and the separate live-workspace acceptance gate.
- Preserve the read-only runtime: no banking actions, shell/editing tools,
  recursive delegation or fabricated GitHub Copilot execution.

## Unreleased — Databricks Apps explorer

- Rewrite the entry experience as a Streamlit app with eight exploration screens
  over independently pinned CardDemo and VAULT-CBS datasets.
- Add app runtime/health configuration, a port-aware launcher, pinned dependencies,
  an allowlisted source package and Declarative Automation Bundle targets.
- Retain the CLI, Copilot profiles, source checks and GnuCOBOL characterization;
  expose recorded defects and institutional gaps without executing banking actions.
- Test dataset isolation, package integrity, UI interactions, bundle schema and
  packaged HTTP/browser behavior. No cloud resources are created by CI.

## Unreleased — authored AWS CardDemo ontology

- Execute 20 GnuCOBOL scenarios against unchanged CardDemo posting/interest
  programs; preserve source/compiler/process/snapshot evidence in CI.
- Correct ontology interpretations for omitted final-account interest updates,
  transaction OUTPUT reset, replay balance effects and late duplicate-write
  partial persistence. No upstream financial logic is rewritten.

- Add a separately pinned model: 11 objects, 83 properties, 15 links,
  7 descriptive actions and 20 source-reviewed rules, with six proposed
  institutional alignments/gaps and explicit acceptance boundaries.
- Verify 101 base files; export deterministic JSON-LD, mappings and coverage;
  validate against actual CardDemo source in CI.
- Add CardDemo Copilot routing and nine regression tests; reject dirty discovery
  source and abbreviated candidate pins. Discovery remains separate.

This increment is not a new published release. See `docs/carddemo-review.md`.

## v0.1.0 — The first reading

- Source-grounded transaction/GL/CTR ontology with 12 objects, 98 properties,
  16 links, 8 descriptive actions and 22 business rules.
- Hash-locked lexical extraction, evidence validation, deterministic JSON-LD and
  mapping exports, plus offline annotation search.
- Umberto, Peter, Satya, Boris and Eric Copilot profiles, reusable skill, prompts,
  bounded orchestration protocol, validated ledger schema and gate checker.
- Italian institutional crosswalk with ten primary references and explicit gaps.
- Regression tests, GitHub Actions workflow, worked demo, backlog and MIT license.

The POC exposes missing integration rather than rewriting COBOL. It does not
execute banking actions, submit reports, validate proprietary CBI profiles,
certify compliance or claim a live Copilot run. Original COBOL is not bundled.
Publication status is recorded in docs/acceptance.md; this file is release-note
content, not evidence that a GitHub release exists.

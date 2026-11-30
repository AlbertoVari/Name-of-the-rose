# Databricks Apps architecture

The browser presents the existing source-reviewed semantic datasets through a
read-only Python service layer. The deployment target changes; the banking
evidence and its acceptance boundaries do not.

| Layer | Implementation | Responsibility |
| --- | --- | --- |
| UI | `app.py`, `rose_app/ui.py` | Exploration, explicit agent requests, session-isolated answers and exports |
| Agent runtime | `rose_app/agents.py` | Load the selected profile, build bounded context, invoke a Databricks model and check reference IDs |
| Semantic service | `rose_app/catalog.py` | Allowlisted dataset selection, source pin/reference checks, deterministic search, graph generation and context packets |
| Reviewed assets | `model/`, selected `build/` files and runtime evidence | Preserve observed/inferred/proposed claims, provenance and scoped execution results |
| App packaging | `scripts/package_app.py` | Copy an explicit source/data allowlist, produce SHA-256 manifest, refuse accidental overwrites |
| Databricks runtime | `app.yaml`, `launch.py` | Port-aware startup, data/package preflight and HTTP readiness |
| Deployment | `databricks.yml` | Manage an Apps resource, staged source and access to an existing Unity Gateway model service |

The UI neither writes repository files nor runs the GnuCOBOL suite. Dataset
caching shares only immutable packaged analysis; questions and answers remain
in their own Streamlit session until downloaded. Explicit agent requests use the
app service principal through the Databricks model API. Answers are not globally
cached, and selecting a profile or rerendering does not call the model.
Streamlit usage telemetry is disabled in the app configuration.

The app currently reads packaged files. It is not a Unity Catalog-backed data
service, live GitHub Copilot host or general COBOL upload/execution environment.
The selected role's Markdown instructions become an LLM system prompt. This
runtime has no tool execution, delegation or write-back loop. Completed answers
record a Databricks LLM profile invocation; preparation packets still mark the
agent as not invoked. See [agent setup and execution](databricks-agents.md).

The source package contains both datasets; app access therefore authorizes
viewing both. A future bank-specific deployment should decide dataset-level
access and whether annotations belong in a governed table/service before adding
real customer information or data connectors. No production banking data is
introduced by this migration.

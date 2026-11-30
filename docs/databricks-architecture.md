# Databricks Apps architecture

The browser presents the existing source-reviewed semantic datasets through a
read-only Python service layer. The deployment target changes; the banking
evidence and its acceptance boundaries do not.

| Layer | Implementation | Responsibility |
| --- | --- | --- |
| UI | `app.py`, `rose_app/ui.py` | Streamlit navigation, concept/graph/rule exploration, recorded evidence, exports and Copilot context preparation |
| Semantic service | `rose_app/catalog.py` | Allowlisted dataset selection, source pin/reference checks, deterministic search, graph generation and context packets |
| Reviewed assets | `model/`, selected `build/` files and runtime evidence | Preserve observed/inferred/proposed claims, provenance and scoped execution results |
| App packaging | `scripts/package_app.py` | Copy an explicit source/data allowlist, produce SHA-256 manifest, refuse accidental overwrites |
| Databricks runtime | `app.yaml`, `launch.py` | Port-aware startup, data/package preflight and HTTP readiness |
| Deployment | `databricks.yml` | Manage an Apps resource and staged source through an authenticated bundle target |

The UI neither writes repository files nor runs the GnuCOBOL suite. Dataset
caching shares only immutable packaged analysis; user questions and prepared
context remain in their Streamlit session until downloaded. No external model
or analytics calls are made by the application logic. Streamlit usage telemetry
is disabled in the app configuration.

The app currently reads packaged files. It is not a Unity Catalog-backed data
service, Databricks Model Serving agent, live Copilot host or general COBOL
upload/execution environment. Six role profiles remain repository instructions;
the Copilot screen exports a traceable context packet and accurately marks the
agent as not invoked.

The source package contains both datasets; app access therefore authorizes
viewing both. A future bank-specific deployment should decide dataset-level
access and whether annotations belong in a governed table/service before adding
real customer information or data connectors. No production banking data is
introduced by this migration.

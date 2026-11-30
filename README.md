# The Name of the Rose · Comberto App

**Comberto's interactive explorer for the meaning expressed in COBOL banking code.**

Browse domain concepts, source fields, relationships, business rules and actions.
Follow annotations to pinned COBOL evidence, inspect institutional alignment gaps
and review recorded GnuCOBOL findings from a browser.

The project runs on **Streamlit Community Cloud or Databricks Apps**. Its Python CLI, six Copilot
profiles, source locks and batch characterization remain available.
The Copilot workspace can run the selected repository profile on a configured
Databricks LLM or the OpenAI API and return a source-linked answer.

## Run locally

Use Python **3.11+**:

```sh
git clone https://github.com/AlbertoVari/Name-of-the-rose.git
cd Name-of-the-rose
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
make app
```

Open the URL printed by Streamlit. The reviewed assets are bundled in the
repository. Browsing needs no SQL warehouse, model endpoint, API key,
upstream-source download or COBOL compiler.

## Deploy to Streamlit Community Cloud with OpenAI

Connect this repository, branch **main**, entrypoint **app.py**, Python **3.11**.
In **App settings → Secrets**, save the following root-level TOML with your own
API key, then reboot the app:

```toml
ROSE_PROVIDER = "openai"
OPENAI_API_KEY = "replace-with-your-api-key"
OPENAI_MODEL = "gpt-4.1-mini"
```

Keep the key out of GitHub and chat. Open **Copilot workspace**, select a profile
and concepts, and click **Ask selected agent**. Existing Streamlit apps receive
updates from `main`; reboot if the old setup message remains. See the
[Streamlit deployment guide](docs/streamlit-deployment.md) for updates, testing,
quotas and troubleshooting. Databricks resources are not needed for this route.

## Deploy to Databricks Apps

With an authenticated Databricks CLI and an Apps-enabled workspace:

```sh
make app-package
databricks auth login --host https://YOUR-WORKSPACE --profile ROSE
databricks bundle validate -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle deploy -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle run rose -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle summary -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
```

`app.yaml` starts `launch.py`, which uses the Databricks-assigned port. A health
check waits for Streamlit's HTTP endpoint. The bundle does not create SQL
warehouses, model endpoints or storage services. It binds an existing Unity
Gateway chat model service named by `model_name`.

**For an existing app deployed from Git:** add a Model in **Settings → Resources**
with resource key **`model`**, choose **Can execute** (Unity Gateway) or
**Can query** (Serving Endpoint), and redeploy `main`. Use **Ask selected agent**
to run your chosen profile. See [agent setup](docs/databricks-agents.md) for
permissions, configurable limits and a live test.

See the [deployment guide](docs/databricks-deployment.md) for prerequisites,
production naming, direct Git deployment for this private repository,
permissions and rollback. Repository CI does not create cloud resources.

## Explore the app

| Screen | Purpose |
| --- | --- |
| Overview | Dataset scope, counts, source pin and starting questions |
| Concept explorer | Objects, original COBOL field types, identity and evidence |
| Relationship graph | Focused/complete graphs and epistemic-status filters |
| Rules & actions | Guards, expressions, source steps and failure paths |
| Institutional alignment | Proposed mappings, gaps and required evidence |
| Runtime evidence | Recorded synthetic GnuCOBOL runs and observed records |
| Copilot workspace | Run a selected profile on OpenAI or Databricks, review evidence and download run records |
| Downloads | Ontology JSON/JSON-LD, mappings, source lock, crosswalk and runtime evidence |

Agent requests load the selected `.github/agents/*.agent.md` instructions and
bounded ontology evidence, then make one explicit model call using
the configured provider's credentials and quota. No GitHub Copilot session, shell, repository editing
or multi-agent delegation runs in this host. Without a configured model, context
downloads and the explorer remain available. Runtime evidence displays recorded
executions; the web app does not run banking actions.

## Reviewed datasets

| Source | Semantic scope | Evidence boundary |
| --- | --- | --- |
| AWS CardDemo | 11 objects, 83 properties, 15 links, 7 actions, 20 rules | 101 locked base files; narrower annotations are explicit; 20 recorded GnuCOBOL scenarios |
| VAULT-CBS | 12 objects, 98 properties, 16 links, 8 actions, 22 rules | Static annotations over 15 locked files; no bundled executed runtime evidence |

CardDemo characterization exposed omitted final-account interest updates,
transaction OUTPUT initialization, replay balance effects and partial writes.
The app preserves these findings. Institutional mappings remain proposals;
bank-domain acceptance, message conformity and IBM VSAM/CICS parity are open.

Read the [CardDemo ontology](docs/carddemo-ontology.md),
[execution findings](docs/carddemo-runtime.md), [VAULT-CBS demo](docs/demo.md)
and [Italian alignment](docs/compliance-italy.md).

## Development and verification

```sh
python3 -m pip install -r requirements-dev.txt
make test
make app-test
make app-package
```

App CI tests the standalone package, all screens on both sources, the bundle
schema, packaged HTTP startup and desktop/mobile browser views. Workspace
authentication, permissions and actual deployment require a live workspace.

Existing semantic and GnuCOBOL workflows remain active. See the
[CLI guide](docs/cli-guide.md) and [app architecture](docs/databricks-architecture.md).

MIT for original project materials; third-party rights are separate in
[NOTICE.md](NOTICE.md). Raw upstream COBOL and live banking data are not bundled.

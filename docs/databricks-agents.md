# Run repository agents on a Databricks LLM

The **Copilot workspace** screen invokes the selected Umberto, Peter, Satya,
Boris, Eric or Hegel profile on an existing Databricks chat model. Each explicit
**Ask selected agent** click sends one request and displays its answer. The
Markdown profile is loaded from `.github/agents/`; it is not a canned answer.

This is a Databricks LLM profile invocation, not a GitHub Copilot session. This
host supplies no shell, editing, browsing, banking or delegation tools. Boris
returns implementation proposals; Satya returns a coordination proposal or next
packet. Neither changes the repository or invokes other agents from this UI.

## Configure an existing Databricks app

**Using Streamlit Community Cloud with an OpenAI API key?** Follow
[Streamlit deployment](streamlit-deployment.md) instead. The Databricks resource
settings below apply only to apps hosted on Databricks.

1. Open **Databricks Apps → your app → Settings → Resources → Add resource → Model**.
2. Select an existing **chat** model:
   - **Unity Gateway:** choose a model service available to your workspace, such
     as one listed under `system.ai`. Choose **Can execute**.
   - **Serving Endpoints:** choose a ready chat-completions endpoint. Choose
     **Can query**. An embeddings-only endpoint cannot answer these questions.
3. Set the resource key to **`model`**. `app.yaml` resolves `ROSE_MODEL` from
   `valueFrom: model`; there is no hardcoded model choice.
4. Save, deploy the new Git revision from `main`, and open **Copilot workspace**.
5. Select an agent and concepts, enter a question, and click **Ask selected agent**.

**Add the Model resource before redeploying this revision.** Databricks cannot
resolve `valueFrom: model` when that resource is missing. Browsing locally or on
another Streamlit host still works without a model; the agent button then stays
disabled and explains both provider options. Direct OpenAI calls use Streamlit
Secrets and do not require a Databricks Model resource.

The app uses its automatically provided Databricks service-principal identity
through the Databricks SDK's unified authentication and the standard OpenAI client.
The SDK supplies fresh authentication headers for each HTTP request, including
OAuth refresh when required. No personal access token or OpenAI API key belongs in
the code, browser, context packet or repository. Access in AI Playground does not
by itself grant the app service principal permission to use the same model.

A Unity Gateway resource needs `USE CATALOG`, `USE SCHEMA`, and `EXECUTE` on the
model service. Databricks grants these through resource setup when the configuring
identity has sufficient privileges. A serving endpoint needs `CAN_QUERY`. Model
availability and Free Edition quotas depend on the workspace. The app does not
provision a model.

## Administrator configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `ROSE_MODEL` | From the `model` app resource | Endpoint name or three-part Unity Gateway model service name |
| `ROSE_MODEL_API` | `auto` | `gateway` for a three-part name, otherwise `serving`; can be overridden |
| `ROSE_MAX_OUTPUT_TOKENS` | `1536` | Output cap, range 128–4096 |
| `ROSE_MODEL_TIMEOUT_SECONDS` | `90` | Request timeout, range 5–120 seconds |
| `ROSE_LLM_COOLDOWN_SECONDS` | `5` | Minimum interval between attempts in one browser session, range 0–300 |

These are deployment settings, not viewer-editable endpoint URLs. An endpoint
whose name resembles a three-part model service can use `ROSE_MODEL_API=serving`.
Gateway calls use the workspace's `/ai-gateway/mlflow/v1` chat-completions route;
serving calls use `/serving-endpoints`. The app does not call an external model
provider directly.

Use a model with sufficient input context (at least 32K tokens is recommended for
longer profiles/evidence selections). The app bounds context and output; select
fewer concepts if the model rejects the prompt size. The model must support
system/user messages and the chat-completions `max_tokens` parameter.

## Bundle deployment

The bundle binds an **existing Unity Gateway model service**. Supply its full name:

```sh
make app-package
databricks auth login --host https://YOUR-WORKSPACE --profile ROSE
databricks bundle validate -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle deploy -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle run rose -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
```

To use a classic serving endpoint through the bundle, replace its `uc_securable`
block with this resource block; `model_name` then denotes the existing endpoint:

```yaml
resources:
  apps:
    rose:
      resources:
        - name: model
          serving_endpoint:
            name: ${var.model_name}
            permission: CAN_QUERY
```

The UI resource picker supports both types without editing bundle YAML. Keep
the resource type consistent when subsequently managing the same app by bundle.

## Evidence, output and execution boundaries

Each request contains the selected profile's Markdown body, shared repository
instructions, the collaboration protocol with host capability limits, the
question, and bounded evidence from **one** pinned dataset. Deterministic retrieval
includes selected concepts, relevant annotations, properties, actions, relations,
proposed alignments and applicable historical runtime cases. Raw upstream COBOL,
API credentials and other users' questions are excluded. The host does not fetch
referenced source files or external research. Missing source inspection remains
an explicit limitation.

The model is asked for JSON with an answer, classified claims, evidence IDs and
unknowns, plus its profile-specific fields. The runtime checks that cited IDs
belong to supplied annotations and links only recognized IDs. This checks
reference integrity, not claim correctness. Invented IDs, unsupported
observed/inferred claims, unstructured text and output truncation are flagged.
Answers cannot execute tools or render HTML, remote images or model-supplied links.

Answers persist only in the current Streamlit session and are hidden when the
profile, model, question or source context changes. **Download agent run** exports
question, answer, context, source pin, profile hash, timestamps, response ID,
reported token usage and `execution_mode: databricks-llm-profile`.
`live_copilot` remains false because GitHub Copilot was not called. **Download
context packet** remains a preparation artifact and does not attest a model run.

Application logs contain request metadata, not question text, answers, secrets
or provider error bodies. Workspace model/audit logging policies still apply.
There is no shared answer cache or persistent conversation store. Authorized app
users consume the app service principal's model permissions and workspace quota.
Configure sharing and platform model quotas for the intended audience. The UI
cooldown is per session, not a platform-wide spending control.

## Verify the live deployment

1. Confirm the intended model name appears above the question button.
2. Choose **Eric**, attach **Account**, and ask: "Review the evidence for this
   account concept. Which conclusions are supported and what remains unknown?"
3. After clicking once, confirm **Eric · generated answer** appears. Open its
   evidence links and review claims against the supplied records.
4. Download the run and check the model name, source commit, profile hash,
   response ID and token usage when the endpoint reports them.
5. Switch to Hegel or VAULT-CBS. The preceding answer should disappear. Selection
   changes and page rerenders must not automatically call the model again.

CI tests all six profiles and both datasets, installed SDK requests over a mock
HTTP transport, permission/quota failures and actual UI clicks. CI consumes no
model quota. A real authenticated response in the deployed workspace remains the
separate live acceptance gate.

The runtime uses `openai`, `httpx` and the core `databricks-sdk` package. It does
not install the broader `databricks-openai` integration or its unused Unity
Catalog tools, MCP, MLflow and plotting dependencies. The Databricks route is
`/serving-endpoints/chat/completions` or
`/ai-gateway/mlflow/v1/chat/completions`, with the same model resource and permissions.
Runtime requirements are pinned and install wheels only. CI resolves the runtime
from scratch, rejects source builds and the unused integration dependencies,
imports the table runtime, and tests installed SDK requests before browser QA.
Arrow remains pinned to the previously tested 25.0.1 release.

The app explains failures: 403 means missing model permission; 404 indicates a
missing model or incorrect API route; 429 indicates quota/rate limits. A timeout
suggests checking readiness or narrowing the question. SDK retries are disabled;
another explicit click is required.

## Official references

Checked 2026-11-30:

- [Query a chat model](https://docs.databricks.com/aws/en/machine-learning/model-serving/query-chat-models)
- [Model serving app resource](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/model-serving)
- [Unity Gateway app resource](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/unity-gateway)
- [App resource environment variables](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/environment-variables)
- [App resource authorization](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/resources)

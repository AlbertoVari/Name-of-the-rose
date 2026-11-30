# Deploy and update Streamlit Cloud with OpenAI

This route uses your OpenAI API key directly. It needs no Databricks workspace,
Model resource or Databricks login. All six repository profiles are available.

## Update your existing app

1. In [Streamlit Community Cloud](https://share.streamlit.io/), open your app's
   settings. Confirm repository `AlbertoVari/Name-of-the-rose`, branch `main`,
   main file `app.py` and Python 3.11. Authenticate GitHub access if requested
   because this repository is private.
2. Under **Secrets**, paste this TOML, replacing the placeholder with your key:

   ```toml
   ROSE_PROVIDER = "openai"
   OPENAI_API_KEY = "replace-with-your-api-key"
   OPENAI_MODEL = "gpt-4.1-mini"
   ```

   Keep these entries at the root, above any `[section]` headers. Save them in
   Streamlit settings, never in a GitHub file, chat message or app question.
3. Save and reboot the app from its management menu. Cloud normally rebuilds
   automatically when `main` changes; reboot also reloads Secrets and dependencies.
4. Open **Copilot workspace**. The caption should say
   **OpenAI model · gpt-4.1-mini**, and **Ask selected agent** should be enabled
   once a question and concept are selected.

For a new deployment, choose **Create app**, connect the same repository/branch,
set `app.py` as the entrypoint and Python 3.11 in advanced settings, add Secrets,
and deploy. Community Cloud runs `app.py`; it does not use Databricks `app.yaml`.
Use the complete repository, which includes the agent profiles and datasets.

## Test one real answer

1. Select **AWS CardDemo**, **Copilot workspace**, **Eric**, and **Account**.
2. Ask: `Explain Account, cite the supplied evidence, and list remaining uncertainties.`
3. Click **Ask selected agent** once. Confirm an answer appears under
   **Eric · generated answer**, with an **OpenAI LLM profile invocation** caption.
4. Open **Referenced evidence**, then **Download agent run**. The JSON identifies
   `provider: openai`, the selected model/profile, source pin, usage and request
   ID. It contains no credential. Reference validation checks supplied IDs;
   generated claim correctness still needs review.
5. Change the agent or source. The previous answer should be hidden until you
   submit again. Navigation and context downloads make no model requests.

The runtime makes one bounded Responses API request per accepted click, with no
SDK retries, tools or repository/banking actions. It supplies the selected
profile's instructions and a bounded evidence packet. `store=false` disables
response storage for later API retrieval; it does not promise zero provider
retention. A downloadable context packet alone is not a generated agent run.

## Optional settings

| Secret / environment variable | Default | Meaning |
| --- | --- | --- |
| `ROSE_PROVIDER` | `auto` | Set `openai` explicitly for Streamlit; `databricks` for platform models |
| `OPENAI_API_KEY` | Required for OpenAI | Server-side API key for the OpenAI project |
| `OPENAI_MODEL` | `gpt-4.1-mini` | Model ID supporting Responses; change to a model your project can access |
| `ROSE_MAX_OUTPUT_TOKENS` | `1536` | Output cap, 128–4096; reasoning models may consume this budget before producing text |
| `ROSE_MODEL_TIMEOUT_SECONDS` | `90` | Request timeout, 5–120 seconds |
| `ROSE_LLM_COOLDOWN_SECONDS` | `5` | Delay between submissions within one session, 0–300 seconds |

Auto selection preserves an existing `ROSE_MODEL` Databricks binding. Otherwise,
an OpenAI key/model setting selects OpenAI. Explicit `ROSE_PROVIDER="openai"`
avoids ambiguity. Databricks `app.yaml` explicitly selects Databricks.
`OPENAI_BASE_URL` is not supported: direct OpenAI requests use api.openai.com.

For local use, set these environment variables or create an untracked
`.streamlit/secrets.toml`, then run `make app`. The real secrets file is ignored
by Git and excluded from the allowlisted app package.

## Access, usage and failures

Public app visitors use the app owner's API key through the server. They do not
need their own OpenAI or Databricks login. Set app visibility in Streamlit's
sharing settings; repository visibility and app visibility are separate.
Each submission consumes your API project's quota. Configure project usage
limits before sharing widely. The session cooldown is not a global budget or
authentication control, and multiple visitors can submit independently.

- **Databricks setup message persists:** verify the app tracks `main` and `app.py`,
  reboot, and inspect deployment logs for dependency errors. The new version's
  unconfigured message describes both Streamlit and Databricks.
- **Missing key:** save root-level Secrets and reboot. Never paste a key into the UI.
- **Authentication failed (401):** correct the API key in Secrets and reboot.
- **Model access (403/404):** choose a model available to the key's project.
- **Quota (429):** check API billing, credits and rate limits. A ChatGPT subscription
  is separate from API billing.
- **Empty/truncated answer:** narrow the question or increase the bounded output
  cap; reasoning models can exhaust the cap before returning answer text.

Automated checks use the installed OpenAI SDK with a mock HTTP transport,
Streamlit's real Secrets loader and UI tests. They use no real API key and do
not establish live model access. Complete the explicit answer test above after
configuring your key.

Official references:

- [Streamlit Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- [Updating an app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/edit-your-app)
- [Rebooting an app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/reboot-your-app)
- [OpenAI Responses quickstart](https://developers.openai.com/api/docs/quickstart)
- [GPT-4.1 mini model](https://developers.openai.com/api/docs/models/gpt-4.1-mini)

# Deploy The Name of the Rose to Databricks Apps

This guide prepares an authenticated workspace deployment. The repository-only
delivery does not create a workspace, app, service principal grant or paid resource.

## Prerequisites

- Python 3.11+ for local application development.
- An Apps-enabled Databricks workspace and permission to create/manage an app.
- Databricks CLI; the bundle declares a minimum of 1.28.0 and CI uses 1.28.0
  for offline schema checking.
- An authenticated CLI profile or CI service-principal identity. Keep credentials
  outside this repository and the application source package.

The explorer reads packaged semantic JSON/CSV and requires no SQL warehouse.
Agent answers require an existing Databricks chat model attached with resource
key `model`. Add this before redeploying: [agent setup](databricks-agents.md).
Databricks Apps compute itself is subject to your workspace's billing/policies.

## Workspace-source bundle deployment

Run from the cloned repository:

```sh
python3 scripts/package_app.py
databricks auth login --host https://YOUR-WORKSPACE --profile ROSE
databricks bundle validate -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle deploy -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle run rose -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
databricks bundle summary -t dev -p ROSE --var model_name=CATALOG.SCHEMA.MODEL_SERVICE
```

The source directory is `dist/databricks-app`, generated from an explicit
allowlist. It contains the app, reusable Python logic, reviewed data, profiles
and notices. It excludes raw upstream trees, runtime executables/test records,
test/browser dependencies, environment files and credentials.

The package command refuses a nonempty output directory. To regenerate a
previous package, preserve any evidence you need, then remove only the generated
`dist/databricks-app` directory and run the command again.

The default app name is `name-of-the-rose-dev`; use `--var app_name=YOUR-UNIQUE-NAME`
on the bundle commands if needed. The `prod` target defaults to
`name-of-the-rose`. Select your intended authenticated production identity before
using `-t prod`; review the target and permissions with `bundle validate` first.

Bundle deployment manages the resource and source files; `bundle run rose`
starts/deploys the app's code to Apps compute. Keep both steps in the runbook.
The app's root `app.yaml` launches `python launch.py`, with health checking at
`/_stcore/health`. The launcher reads `DATABRICKS_APP_PORT` without a shell and
checks source assets/package hashes before starting Streamlit.

## Direct Git deployment

For an existing app, the Databricks Apps deployment UI can select this Git
repository and a reviewed branch, tag or exact commit, using the repository root
as the app source directory. That root includes `app.yaml` and `requirements.txt`.
Attach a Model resource with key `model` and query/execute permission before
redeploying. The app resolves its model name from that resource automatically.

**This GitHub repository is private.** Configure the app service principal's
Git credential using Databricks' supported private-repository setup. GitHub
access granted to ChatGPT is not a credential for Databricks. Do not put a Git
token in `app.yaml`, the app code, a context packet or a source ZIP.

A workspace with a Git-only Apps policy requires the direct Git route. The
workspace-source bundle route can be blocked by that policy. Refer to the
workspace administrator and the official Git deployment instructions.

## Access and extension boundaries

Databricks provides the platform authentication boundary. The bundle does not
grant `CAN_USE` to a broad group; grant access only to the intended workspace
users/groups. All authorized app viewers can read both packaged datasets and
download the displayed semantic assets.

No separate login or secret-bearing settings page is implemented. Local
development binds to `127.0.0.1` via `make app`; do not expose it as an unauthenticated
public service. Agent requests use the app's identity and model quota. They do
not grant SQL access, repository tools or financial execution. See the
[agent runtime boundaries](databricks-agents.md).

## Verification and rollback

Repository CI validates the staged app using Streamlit AppTest, both datasets,
offline Databricks bundle JSON schema, an HTTP health check and real browser
screenshots at desktop/mobile sizes. Existing semantic/source/runtime checks
remain separate. These do not validate workspace identity, egress, Git credential,
regional availability or real cloud permissions.

After deployment, open the app URL reported by Databricks and verify both sources,
the graph, a pinned source link, a runtime scenario and one download with the
intended viewer identity. Then perform the [live agent acceptance check](databricks-agents.md#verify-the-live-deployment).
Inspect deployment logs if health checking fails.

### Package installation exceeds the startup deadline

If the deployment ends with `App process did not start within 15 minutes`, inspect
**Logs → Build** before changing the model resource. Repeated messages such as
`pip is looking at multiple versions`, Unity Catalog/MCP package versions, or
`contourpy-1.0.1.tar.gz` show dependency resolution/source builds before the app
process starts. Changing the HTTP health-check timeout cannot shorten this phase.

The startup fix replaces `databricks-openai` with the lightweight core
`databricks-sdk`, `openai` and `httpx` clients. The model resource key remains
`model`; authentication still uses the app's own Databricks service principal.
`requirements.txt` installs binary wheels only, so an unsupported dependency
fails explicitly instead of compiling during the timed deployment.

1. Deploy the latest `main` from the **repository root**, including its updated
   `requirements.txt`, `app.yaml` and `launch.py`. A new deployment installs the
   updated requirements; restarting an old deployment does not update its code.
2. Keep the attached Model resource key `model` and its query/execute permission.
3. Confirm Build logs complete package installation, then App logs start Streamlit
   and `/_stcore/health` succeeds. Submit the live agent test after startup.

If this is a workspace-source deployment, update the source folder or regenerate
the allowlisted package before deploying. Do not reuse an older generated
`dist/databricks-app`. If installation still stalls, save the Build logs and
check package-repository/network access with the workspace administrator. Avoid
stopping compute until the diagnostic logs have been copied.

For rollback, redeploy a previously reviewed source revision/package and inspect
deployment history; preserve the app name and workspace target.

## Official references

Checked 2026-11-30:

- [Databricks Apps product](https://www.databricks.com/it/product/databricks-apps)
- [App execution configuration](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/app-runtime)
- [Dependency management](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/dependencies)
- [Bundle app deployment](https://docs.databricks.com/aws/en/dev-tools/bundles/apps-tutorial)
- [Workspace/Git app deployment](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/deploy)

These are the AWS documentation URLs; the app code/bundle contain no AWS account,
Azure subscription, GCP project or workspace host assumption. Use the equivalent
documentation and policies for your selected Databricks cloud/workspace.

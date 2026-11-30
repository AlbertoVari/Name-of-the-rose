"""Streamlit semantic explorer for Databricks Apps and Community Cloud."""
from __future__ import annotations

import json
import time
import streamlit as st

from .catalog import (AGENTS, DATASETS, agent_profile, context_packet, downloads,
                      graph_dot, load_dataset, property_rows, public_reference,
                      related_links, search, source_url)
from .agents import AgentError, model_settings, prepare_request, run_agent

SECTIONS = ["Overview", "Concept explorer", "Relationship graph", "Rules & actions",
            "Institutional alignment", "Runtime evidence", "Copilot workspace", "Downloads"]

CSS = """<style>
:root { --rose-green:#1f6855; }
.stApp { background:#f6f7f3; }
[data-testid="stSidebar"] { background:#142f27; }
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3, [data-testid="stSidebar"] p,
[data-testid="stSidebar"] label { color:#eef4ee; }
[data-testid="stSidebarCollapseButton"] button { color:#eef4ee; }
.block-container { padding-top:2.5rem; max-width:1440px; }
h1,h2,h3 { font-family:Georgia,serif; letter-spacing:-0.035em; color:#153b2d; }
h1 { font-size:3rem!important; line-height:1.08!important; }
[data-testid="stMetric"] { background:white; border:1px solid #e0e7df; padding:1.2rem; border-radius:10px; }
[data-testid="stMetricValue"] { color:#1f6855; }
.rose-kicker { color:#65806b; font-size:.72rem; letter-spacing:.18em; font-weight:700; margin-bottom:1rem; }
.rose-brand { font-family:Georgia,serif; font-size:1.5rem; color:#eef4ee; line-height:1.2; margin:0 0 1.7rem; }
.rose-brand small { display:block; font-family:Arial,sans-serif; font-size:.65rem; letter-spacing:.2em; color:#c9b38a; margin-top:.6rem; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-color:#dfe7dc!important; background:#fff; border-radius:10px; }
</style>"""


@st.cache_data(show_spinner=False)
def dataset(key):
    return load_dataset(key)


def go(section, **values):
    st.session_state["section"] = section
    st.session_state.update(values)


def evidence(ds, refs, scope):
    for i, ref in enumerate(refs):
        label = f"{ref['path']} · lines {ref['start_line']}–{ref['end_line']}"
        st.link_button(label, source_url(ds, ref), key=f"evidence_{ds.key}_{scope}_{i}")
        if ref.get("excerpt_sha256"):
            st.caption("Excerpt SHA-256 · " + ref["excerpt_sha256"])


def overview(ds):
    st.markdown('<div class="rose-kicker">COMBERTO · SEMANTIC INTELLIGENCE</div>', unsafe_allow_html=True)
    st.title("Understand what your banking code does.")
    st.write("Follow concepts, rules and actions back to the COBOL evidence that defines them.")
    metrics = [("Domain objects", "objects"), ("Field properties", "properties"), ("Relationships", "links"), ("Business rules", "rules")]
    for col, (label, key) in zip(st.columns(4), metrics):
        col.metric(label, ds.counts[key])
    st.markdown("")
    left, right = st.columns([1.5, 1], gap="large")
    with left, st.container(border=True):
        st.subheader("A traceable reading of the source")
        st.write(f"{ds.label} · {ds.counts['source_files']} locked source files · {ds.counts['actions']} descriptive actions")
        st.code(ds.model["source"]["commit"], language=None)
        st.caption(ds.model["source"]["repository"])
        st.button("Explore the concepts →", on_click=go, args=("Concept explorer",), type="primary")
    with right, st.container(border=True):
        st.subheader("Evidence before interpretation")
        st.markdown("**Observed** · declarations and source operations\n\n**Inferred** · reviewed semantic readings\n\n**Proposed** · target design and institutional alignments")
    st.subheader("Start with a concrete question")
    if ds.key == "carddemo":
        cols = st.columns(2)
        with cols[0], st.container(border=True):
            st.markdown("**Why is the final account missing interest?**")
            st.write("Executed batch tests revealed an EOF boundary defect. Follow the record observations and source lines.")
            st.button("Review the runtime evidence", on_click=go, args=("Runtime evidence",))
        with cols[1], st.container(border=True):
            st.markdown("**What happens if posting runs twice?**")
            st.write("Inspect OUTPUT initialization, repeated balance additions and the limits of atomic posting.")
            st.button("Read the posting rule", on_click=go, args=("Rules & actions",), kwargs={"rule_search": "posting_order"})
    else:
        with st.container(border=True):
            st.markdown("**Does posting actually commit both GL sides?**")
            st.write("Explore the distinction between a returned GL instruction, a supplied account update and caller-owned double-entry commitment.")
            st.button("Explore GL annotations", on_click=go, args=("Rules & actions",), kwargs={"rule_search": "GL"})
    st.caption("This app presents reviewed annotations and recorded evidence. It does not run COBOL, move funds or certify compliance.")


def concepts(ds):
    st.title("Concept explorer")
    term = st.text_input("Search concepts or COBOL fields", placeholder="Account, TRAN-AMT, cycle balance…", key="concept_search")
    matches = search(ds, term, ("object",))
    if not matches:
        st.info("No concepts match. Try a shorter phrase or a source field name.")
        return
    by_id = {r["id"]: r for r in matches}
    selected = st.selectbox("Concept", list(by_id), format_func=lambda i: by_id[i]["label"], key=f"object_{ds.key}_{term}")
    record = by_id[selected]
    st.subheader(record["label"])
    st.write(record["description"])
    st.caption(f"{record['id']} · {record['epistemic_status']}")
    if record.get("key_fields"):
        st.markdown("**Identity fields:** " + ", ".join(f"`{k}`" for k in record["key_fields"]))
    st.dataframe(property_rows(ds, record), hide_index=True, width="stretch",
                 column_config={"Evidence": st.column_config.LinkColumn("Source evidence", display_text="Open declaration")})
    rels = related_links(ds, selected)
    st.subheader("Relationships")
    if rels:
        st.dataframe([{"Relationship": r["label"], "From": ds.by_id[r["from"]]["label"],
                       "To": ds.by_id[r["to"]]["label"], "Status": r["epistemic_status"],
                       "Cardinality": r.get("cardinality", "See source annotation")} for r in rels], hide_index=True, width="stretch")
    else:
        st.caption("No reviewed relationships are attached to this concept.")
    with st.expander("Source provenance"):
        evidence(ds, record["evidence"], "concept_" + selected)


def graph(ds):
    st.title("Relationship graph")
    st.write("Choose a concept to inspect its immediate relationships, or view the complete model.")
    obj = {o["id"]: o for o in ds.model["objects"]}
    show_all = st.checkbox("Show the complete graph", value=False)
    focus = st.selectbox("Focus concept", list(obj), format_func=lambda i: obj[i]["label"], disabled=show_all, key=f"graph_{ds.key}")
    statuses = st.multiselect("Relationship status", ["observed", "inferred", "proposed"], default=["observed", "inferred", "proposed"])
    st.graphviz_chart(graph_dot(ds, None if show_all else focus, statuses), width="stretch", height=600)
    st.caption("Green solid edges: source observations. Dashed edges: inferred or proposed readings. Instance cardinality is not established by this visualization.")
    st.write(obj[focus]["description"])


def rules_actions(ds):
    st.title("Rules & actions")
    term = st.text_input("Find a rule or action", placeholder="interest_account, posting_order, CTR…", key="rule_search")
    kind = st.radio("Annotation type", ["Rules", "Actions"], horizontal=True, label_visibility="collapsed")
    matches = search(ds, term, ("rule" if kind == "Rules" else "action",))
    if not matches:
        st.info("No annotations match. Try a shorter term.")
        return
    by_id = {r["id"]: r for r in matches}
    selected = st.selectbox("Annotation", list(by_id), format_func=lambda i: by_id[i]["label"], key=f"annotation_{ds.key}_{kind}_{term}")
    r = by_id[selected]
    st.subheader(r["label"])
    st.write(r["description"])
    st.caption(f"{r['id']} · {r['epistemic_status']}")
    if r.get("expression"):
        st.code(r["expression"], language=None)
    if r.get("failure_code"):
        st.write("Failure code: " + r["failure_code"])
    if kind == "Actions":
        st.info("Descriptive action: this interface does not execute financial operations.")
        cols = st.columns(2)
        cols[0].markdown("**Inputs**\n\n" + ", ".join(ds.by_id[i]["label"] for i in r["inputs"]))
        cols[1].markdown("**Outputs**\n\n" + (", ".join(ds.by_id[i]["label"] for i in r["outputs"]) or "No output object in this bounded catalogue"))
        for n, step in enumerate(r.get("steps", []), 1):
            with st.expander(f"{n:02d} · {step['operation']}"):
                evidence(ds, step["evidence"], f"{selected}_step_{n}")
        if r["rule_ids"]:
            st.markdown("**Related rules**")
            for identifier in r["rule_ids"]:
                st.write("• " + ds.by_id[identifier]["label"])
    if r.get("runtime_case_ids"):
        st.markdown("**Recorded GnuCOBOL scenarios**")
        st.code("\n".join(r["runtime_case_ids"]), language=None)
    with st.expander("Source provenance", expanded=True):
        evidence(ds, r["evidence"], "annotation_" + selected)


def alignment(ds):
    st.title("Institutional alignment")
    st.write("Inspect proposed banking concepts, the assumptions behind them and the evidence still needed.")
    st.info("All mappings remain proposed. They do not establish BIAN implementation, message conformance or regulatory approval.")
    mappings = {m["id"]: m for m in ds.crosswalk["mappings"]}
    selected = st.selectbox("Alignment or gap", list(mappings), format_func=lambda i: mappings[i]["target_concept"], key=f"alignment_{ds.key}")
    m = mappings[selected]
    st.subheader(m["target_concept"])
    st.caption(f"{m['id']} · {m['relation']} · reviewed {ds.crosswalk['reviewed_on']}")
    st.write(m["gap"])
    st.markdown("**Required evidence**")
    for item in m["required_evidence"]:
        st.write("• " + item)
    st.markdown("**Connected annotations**")
    for identifier in m["model_ids"]:
        st.write(ds.by_id[identifier]["label"] + " · " + identifier)
    references = {r["id"]: r for r in ds.crosswalk["references"]}
    st.markdown("**Institutional references**")
    for identifier in m["reference_ids"]:
        ref = references[identifier]
        url = public_reference(ref["url"])
        if url:
            st.link_button(ref["title"], url)
        st.caption(ref["version_scope"])


def runtime(ds):
    st.title("Runtime evidence")
    if not ds.runtime:
        st.info("No executed runtime evidence is bundled for VAULT-CBS. Its annotations are based on static source review.")
        return
    r = ds.runtime
    cols = st.columns(3)
    cols[0].metric("Recorded scenarios", r["total"])
    cols[1].metric("Characterized as expected", r["passed"])
    cols[2].metric("Source files verified", r["verified_source_files"])
    st.caption(r["compiler"] + " · " + r["indexed_backend"] + " indexed backend · recorded " + r["generated_at"][:10])
    st.warning("A passing characterization can document a defect. These records are previous GnuCOBOL executions on synthetic files, not live tests or IBM VSAM/CICS validation.")
    st.link_button("Open the recorded CI execution", r["workflow_run_url"])
    term = st.text_input("Filter scenarios", placeholder="interest, replay, duplicate…")
    cases = {c["id"]: c for c in r["cases"] if term.casefold() in c["id"].casefold()}
    if not cases:
        st.info("No scenarios match this filter.")
        return
    selected = st.selectbox("Scenario", list(cases))
    case = cases[selected]
    st.caption(case["program"] + " · " + case["status"] + " · process return codes " + str(case["observed_return_codes"]))
    observed = case["observed"]
    st.subheader("Observed account records")
    st.dataframe([{"Account": i, **values} for i, values in observed["accounts"].items()], hide_index=True, width="stretch")
    st.subheader("Observed transaction output")
    if observed["transactions"]:
        st.dataframe(observed["transactions"], hide_index=True, width="stretch")
    else:
        st.caption("No transaction records in this scenario's observed output.")
    with st.expander("Full scenario observation"):
        st.json(case)
    with st.expander("Scope and limitations"):
        for item in r["limitations"]:
            st.write("• " + item)


def configured_model():
    # Loading root-level Streamlit Secrets exports them to the server environment.
    # Keep credentials out of ModelSettings, session state and download records.
    try:
        st.secrets.get("ROSE_PROVIDER")
    except FileNotFoundError:
        pass  # Databricks and local environment-only deployments need no file.
    except Exception:
        raise AgentError("configuration", "Streamlit Secrets could not be loaded. Check their TOML format in App settings → Secrets, save and reboot.") from None
    return model_settings()


def copilot(ds):
    st.title("Copilot workspace")
    st.write("Ask a repository agent using your configured model and source-linked ontology evidence.")
    role = st.selectbox("Agent profile", list(AGENTS), index=1, key="agent_role")
    objects = {o["id"]: o for o in ds.model["objects"]}
    selected = st.multiselect("Attach concepts", list(objects), default=list(objects)[:1], format_func=lambda i: objects[i]["label"], key=f"context_{ds.key}")
    question = st.text_area("Question", value="Explain the selected concepts, their source rules and the remaining uncertainties.", max_chars=4000, key="agent_question")
    packet = context_packet(ds, question, selected, role)
    settings = request = None
    try:
        settings = configured_model()
        if settings:
            provider = "OpenAI" if settings.provider == "openai" else "Databricks"
            st.caption(f"{provider} model · {settings.model}")
            request = prepare_request(ds, question, selected, role, settings)
            st.caption(f"{len(request['context']['annotations'])} evidence annotations · {ds.label} · source {ds.model['source']['commit'][:12]}")
            st.info(f"Ask selected agent sends this question and the attached evidence to {provider}. Each click uses the configured account's model quota. The agent can explain and propose changes; no banking operations or repository tools run here.")
            with st.expander("Preview model context"):
                st.json(request["context"])
        else:
            st.info("Configure a model to enable agent answers. On Streamlit Cloud, add OPENAI_API_KEY and OPENAI_MODEL in App settings → Secrets. On Databricks, add a Model resource with key model, grant Can query (endpoint) or Can execute (Unity Gateway), and redeploy. Context downloads remain available.")
            with st.expander("Streamlit Cloud setup"):
                st.write("In your app's settings, save these root-level Secrets with your own API key, then reboot. Keep the key out of GitHub and chat.")
                st.code('ROSE_PROVIDER = "openai"\nOPENAI_API_KEY = "replace-with-your-api-key"\nOPENAI_MODEL = "gpt-4.1-mini"', language="toml")
    except (AgentError, ValueError) as exc:
        st.warning(str(exc))
    if st.button("Ask selected agent", type="primary", key="ask_agent", disabled=request is None):
        now = time.monotonic()
        last = st.session_state.get("agent_last_attempt")
        if last is not None and now - last < settings.cooldown_seconds:
            st.warning("Please wait a few seconds before sending another model request.")
        else:
            st.session_state["agent_last_attempt"] = now
            st.session_state.pop("agent_result", None)
            try:
                with st.spinner(f"{role} is reviewing the supplied evidence…"):
                    st.session_state["agent_result"] = run_agent(request, settings)
            except AgentError as exc:
                st.error(str(exc))
    result = st.session_state.get("agent_result")
    if result and request and result["fingerprint"] == request["fingerprint"]:
        st.subheader(f"{result['agent']} · generated answer")
        provider = "OpenAI" if result["provider"] == "openai" else "Databricks"
        st.caption(f"{provider} LLM profile invocation · generated analysis requires review · reference IDs are checked, claim correctness is not certified")
        # Render the model's prose as text: output cannot inject remote images,
        # HTML or arbitrary hyperlinks into this evidence-focused interface.
        st.text(result["answer"])
        for warning in result["warnings"]:
            st.warning(warning)
        if result["valid_evidence_refs"]:
            st.markdown("**Referenced evidence**")
            for identifier in result["valid_evidence_refs"]:
                with st.expander(ds.by_id[identifier]["label"] + " · " + identifier):
                    st.write(ds.by_id[identifier]["description"])
                    evidence(ds, ds.by_id[identifier]["evidence"], "agent_" + identifier)
        st.download_button("Download agent run", json.dumps(result, indent=2), file_name=f"rose-{ds.key}-{role.lower()}-agent-run.json", mime="application/json", key="download_agent_run")
        with st.expander("Run details and structured response"):
            st.json({k: v for k, v in result.items() if k not in {"context", "raw_response", "answer"}})
    elif result:
        st.caption("The previous answer is hidden because the agent, question, model or source context changed. Ask again to generate a matching answer.")
    st.download_button("Download context packet", json.dumps(packet, indent=2), file_name=f"rose-{ds.key}-{role.lower()}-context.json", mime="application/json")
    with st.expander("Preview the packet"):
        st.json(packet)
    with st.expander(f"{role} repository instructions"):
        st.code(agent_profile(role), language="markdown")


def export(ds):
    st.title("Downloads")
    st.write("Use these reviewed assets in your graph tools, documentation or modernization workflow.")
    for label, path in downloads(ds).items():
        with st.container(border=True):
            left, right = st.columns([3, 1])
            left.markdown("**" + label + "**")
            left.caption(path.relative_to(ds.root).as_posix())
            suffix = ".json" if path.suffix == ".jsonld" else path.suffix
            right.download_button("Download", path.read_bytes(), file_name=f"rose-{ds.key}-{path.name}",
                                  mime="text/csv" if suffix == ".csv" else "application/ld+json" if path.suffix == ".jsonld" else "application/json", key=label)
    st.caption("Source links and hashes identify evidence. Raw upstream COBOL and live banking data are not bundled.")


def main():
    st.set_page_config(page_title="The Name of the Rose · Comberto", page_icon="🌹", layout="wide", initial_sidebar_state="auto")
    st.markdown(CSS, unsafe_allow_html=True)
    with st.sidebar:
        st.markdown('<div class="rose-brand">The Name<br>of the Rose<small>COMBERTO / ONTOLOGY EXPLORER</small></div>', unsafe_allow_html=True)
        source = st.selectbox("Source system", list(DATASETS), format_func=lambda k: DATASETS[k]["label"], key="source_system")
        section = st.radio("Explore", SECTIONS, key="section", label_visibility="collapsed")
        st.divider()
        st.caption("Source evidence → domain meaning → informed decisions")
    try:
        ds = dataset(source)
    except (OSError, ValueError, KeyError) as exc:
        st.error("The packaged semantic dataset could not be loaded. Verify the app's source assets.")
        st.code(str(exc))
        st.stop()
    if section != "Overview":
        st.markdown(f'<div class="rose-kicker">THE NAME OF THE ROSE · {ds.label.upper()}</div>', unsafe_allow_html=True)
    {"Overview": overview, "Concept explorer": concepts, "Relationship graph": graph,
     "Rules & actions": rules_actions, "Institutional alignment": alignment,
     "Runtime evidence": runtime, "Copilot workspace": copilot, "Downloads": export}[section](ds)

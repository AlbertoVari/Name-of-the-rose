"""Read-only, allowlisted access to reviewed semantic assets.

No upload handling, network calls, SQL, credentials or financial execution.
"""
from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

from rose.artifacts import query
from rose.extract import permalink
from rose.model import read_json, records, validate_crosswalk

ROOT = Path(__file__).resolve().parents[1]
DATASETS = {
    "carddemo": {"label": "AWS CardDemo", "model": "model/carddemo/ontology.json",
                 "crosswalk": "model/carddemo/standards-crosswalk.json",
                 "lock": "source-lock-carddemo.json", "build": "build/carddemo",
                 "coverage": "build/carddemo/coverage.json", "runtime": "docs/carddemo-runtime-evidence.json"},
    "vault": {"label": "VAULT-CBS", "model": "model/ontology.json",
              "crosswalk": "model/standards-crosswalk.json", "lock": "source-lock.json", "build": "build"},
}
AGENTS = {name: f".github/agents/{name.lower()}.agent.md" for name in ("Umberto", "Peter", "Satya", "Boris", "Eric", "Hegel")}


def verify_package(root: Path = ROOT) -> None:
    """Check generated source-package integrity when a manifest is present."""
    manifest = root / "app-manifest.json"
    if not manifest.exists():
        return  # A direct Git deployment is pinned by its Git revision.
    seen = set()
    for entry in read_json(manifest)["files"]:
        path = entry["path"]
        if path in seen or hashlib.sha256(_asset(root, path).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("Application package integrity failure: " + path)
        seen.add(path)


@dataclass
class Dataset:
    key: str
    label: str
    model: dict
    crosswalk: dict
    lock: dict
    coverage: dict | None
    runtime: dict | None
    root: Path

    @property
    def by_id(self):
        return {record["id"]: record for _, record in records(self.model)}

    @property
    def counts(self):
        result = {k: len(self.model[k]) for k in ("objects", "links", "actions", "rules")}
        result["properties"] = sum(len(o["properties"]) for o in self.model["objects"])
        result["source_files"] = len(self.lock["files"])
        return result


def _asset(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Asset path leaves the application directory")
    return path


def load_dataset(key: str, root: Path = ROOT) -> Dataset:
    if key not in DATASETS:
        raise ValueError("Unknown source system")
    config = DATASETS[key]
    model, lock, crosswalk = (read_json(_asset(root, config[k])) for k in ("model", "lock", "crosswalk"))
    if model["source"] != {"repository": lock["repository"], "commit": lock["commit"]}:
        raise ValueError("Model and source lock disagree")
    validate_crosswalk(crosswalk, model)
    ids = [r["id"] for _, r in records(model)]
    objects = {o["id"] for o in model["objects"]}
    if len(ids) != len(set(ids)) or any(link[side] not in objects for link in model["links"] for side in ("from", "to")):
        raise ValueError("The semantic dataset contains inconsistent references")
    coverage = read_json(_asset(root, config["coverage"])) if "coverage" in config else None
    runtime = read_json(_asset(root, config["runtime"])) if "runtime" in config else None
    if runtime:
        from rose.carddemo_model import validate_runtime_evidence
        validate_runtime_evidence(model, lock, runtime)
    # Missing export files fail startup, rather than presenting broken download buttons.
    for suffix in ("ontology.jsonld", "mappings.csv"):
        _asset(root, f"{config['build']}/{suffix}").read_bytes()
    return Dataset(key, config["label"], model, crosswalk, lock, coverage, runtime, root)


def search(dataset: Dataset, phrase: str, kinds: tuple[str, ...] = ("object", "link", "action", "rule")) -> list[dict]:
    if not phrase.strip():
        return [{**deepcopy(r), "kind": k[:-1]} for k, r in records(dataset.model) if k[:-1] in kinds]
    return [r for r in query(dataset.model, phrase.strip()[:500], limit=500) if r["kind"] in kinds]


def source_url(dataset: Dataset, reference: dict) -> str:
    source = dataset.model["source"]
    return permalink(source["repository"], source["commit"], reference["path"], reference["start_line"], reference["end_line"])


def public_reference(url: str) -> str | None:
    parsed = urlparse(url)
    return url if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password else None


def property_rows(dataset: Dataset, record: dict) -> list[dict]:
    return [{"Field": p.get("source_field", p["name"]), "Type": p["datatype"],
             "Meaning": p["description"], "Evidence": source_url(dataset, p["evidence"][0]) if p.get("evidence") else ""}
            for p in record.get("properties", [])]


def related_links(dataset: Dataset, identifier: str) -> list[dict]:
    return [r for r in dataset.model["links"] if identifier in (r["from"], r["to"])]


def graph_dot(dataset: Dataset, focus: str | None, statuses: list[str]) -> str:
    objects = {o["id"]: o for o in dataset.model["objects"]}
    if focus is not None and focus not in objects:
        raise ValueError("Unknown graph focus")
    links = [r for r in dataset.model["links"] if r["epistemic_status"] in statuses
             and (focus is None or focus in (r["from"], r["to"]))]
    visible = {focus} if focus else set(objects)
    visible.update(r[side] for r in links for side in ("from", "to"))
    q = json.dumps
    lines = ['digraph Rose {', 'rankdir=LR;', 'bgcolor="transparent";',
             'graph [pad="0.3", nodesep="0.55", ranksep="1.2"];',
             'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=12, margin="0.2,0.15", color="#d6ded8"];',
             'edge [fontname="Helvetica", fontsize=9, arrowsize=0.6];']
    for identifier in sorted(visible):
        selected = identifier == focus
        lines.append(f'{q(identifier)} [label={q(objects[identifier]["label"])}, fillcolor="{"#1f6855" if selected else "#eef4ef"}", fontcolor="{"#ffffff" if selected else "#18392e"}"];')
    colors = {"observed": "#1f6855", "inferred": "#9d7440", "proposed": "#687682"}
    for link in links:
        status = link["epistemic_status"]
        lines.append(f'{q(link["from"])} -> {q(link["to"])} [label={q(link["label"])}, color={q(colors[status])}, style={q("solid" if status == "observed" else "dashed")}];')
    return "\n".join(lines + ['}'])


def downloads(dataset: Dataset) -> dict[str, Path]:
    c = DATASETS[dataset.key]
    names = {"Ontology JSON": c["model"], "Ontology JSON-LD": c["build"] + "/ontology.jsonld",
             "Source mappings CSV": c["build"] + "/mappings.csv", "Institutional crosswalk": c["crosswalk"], "Source lock": c["lock"]}
    if dataset.runtime:
        names["Runtime evidence"] = c["runtime"]
    return {label: _asset(dataset.root, relative) for label, relative in names.items()}


def agent_profile(name: str, root: Path = ROOT) -> str:
    if name not in AGENTS:
        raise ValueError("Unknown agent profile")
    return _asset(root, AGENTS[name]).read_text(encoding="utf-8")


def context_packet(dataset: Dataset, question: str, selected: list[str], role: str) -> dict:
    if role not in AGENTS:
        raise ValueError("Unknown agent profile")
    if len(question) > 4000 or any(i not in dataset.by_id for i in selected):
        raise ValueError("Invalid question or semantic selection")
    wanted = list(dict.fromkeys(selected))
    for action in dataset.model["actions"]:
        if set(selected).intersection(action["inputs"] + action["outputs"]):
            wanted.append(action["id"])
            wanted.extend(action["rule_ids"])
    wanted = list(dict.fromkeys(wanted))[:16]
    annotations = []
    for identifier in wanted:
        record = dataset.by_id[identifier]
        annotations.append({"id": identifier, "label": record["label"], "description": record["description"],
                            "epistemic_status": record["epistemic_status"],
                            "evidence": [{**e, "permalink": source_url(dataset, e)} for e in record["evidence"]]})
    return {"kind": "rose-exploration-context", "source": dataset.model["source"], "role": role,
            "question": question, "execution_status": "context-prepared; agent-not-invoked",
            "annotations": annotations,
            "instructions": ["Preserve observed, inferred, proposed and unknown distinctions.",
                             "Cite the pinned source evidence; expose uncertainties.",
                             "Actions are descriptive; do not execute financial changes.",
                             "Keep GnuCOBOL characterization separate from IBM/CICS and bank acceptance."]}

"""Evidence-linked CardDemo dependency graph: static source references only.

Python 3.10+, stdlib only. No mainframe execution or inferred business behavior.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

from .carddemo import REPOSITORY, _commit, normalize_fixed
from .extract import digest, evidence_ref

JCL_EXTENSIONS = {".jcl"}
NAME = re.compile(r"^[A-Z][A-Z0-9-]*$", re.I)
EXEC_PGM = re.compile(r"^//[A-Z0-9#$@]{1,8}\s+EXEC\s+.*?\bPGM\s*=\s*([A-Z0-9#$@]+)", re.I)
DD_DEF = re.compile(r"^//([A-Z0-9#$@]{1,8})\s+DD\s+", re.I)
DSN = re.compile(r"\bDSN\s*=\s*([^,\s]+)", re.I)
# CICS extraction limited to single-line literal references, not expanded expressions.
CICS_LINK = re.compile(r"\bEXEC\s+CICS\s+(?:LINK|XCTL)\s+PROGRAM\s*\(\s*['\"]([A-Z0-9-]+)['\"]\s*\)", re.I)


def _graph_id(kind: str, name: str) -> str:
    return kind + ":" + name.upper()


def build_graph(index: dict, checkout: Path) -> dict:
    source = index.get("source", {})
    commit = source.get("commit")
    if source.get("repository") != REPOSITORY or not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Expected pinned AWS CardDemo evidence index")
    checkout = checkout.resolve()
    if _commit(checkout) != commit:
        raise ValueError("Local Git HEAD differs from the indexed source commit")
    files = index.get("files")
    if not isinstance(files, list):
        raise ValueError("Expected evidence files list")
    nodes: dict[str, dict] = {}
    edges = []
    gaps = []
    seen_edges = set()

    def node(kind: str, name: str, *, path: str | None = None, status: str = "unresolved") -> str:
        key = _graph_id(kind, name)
        existing = nodes.get(key)
        if existing is None:
            existing = {"id": key, "type": kind, "label": name.upper(), "status": status}
            nodes[key] = existing
        if path is not None:
            existing.update(path=path, status=status)
        return key

    def edge(src: str, target: str, relation: str, evidence: dict) -> None:
        identity = (src, target, relation, evidence["path"], evidence["start_line"], evidence["end_line"])
        if identity not in seen_edges:
            edges.append({
                "source": src, "target": target, "relation": relation,
                "epistemic_status": "lexical-observation", "evidence": evidence,
            })
            seen_edges.add(identity)

    # Register known programs and copybooks before resolving references.
    for f in files:
        path = f.get("path", "")
        stem = Path(path).stem
        if path.lower().startswith("app/cbl/"):
            node("program", f.get("program_id") or stem, path=path, status=f.get("status", "unknown"))
        elif path.lower().startswith("app/cpy/"):
            node("copybook", stem, path=path, status=f.get("status", "unknown"))

    for f in files:
        path = f.get("path", "")
        if not path.lower().startswith("app/cbl/") or f.get("status") == "unsupported":
            continue
        original = (checkout / path).read_bytes()
        if digest(original) != f.get("sha256"):
            raise ValueError("Source drift for " + path)
        src = node("program", f.get("program_id") or Path(path).stem)
        for copy in f.get("copy_references", []):
            name = str(copy.get("name", "")).upper()
            if not NAME.fullmatch(name):
                continue
            evidence = copy.get("evidence", {})
            if evidence.get("path") != path:
                raise ValueError("Invalid COPY evidence path in index: " + path)
            target = node("copybook", name)
            edge(src, target, "copies", evidence)
        for call in f.get("control_references", []):
            if call.get("kind") != "call" or call.get("resolution") != "literal-program":
                continue
            name = str(call.get("target", "")).upper()
            if not NAME.fullmatch(name):
                continue
            evidence = call.get("evidence", {})
            if evidence.get("path") != path:
                raise ValueError("Invalid CALL evidence path in index: " + path)
            edge(src, node("program", name), "literal-call", evidence)
        normalized, warnings = normalize_fixed(original)
        normalized_lines = normalized.decode("utf-8").splitlines()
        for lineno, line in enumerate(normalized_lines, 1):
            match = CICS_LINK.search(line)
            if match:
                edge(src, node("program", match.group(1)), "literal-cics-link",
                     evidence_ref(path, lineno, lineno, original, REPOSITORY, commit))
        if f.get("status") == "partial":
            gaps.append({"path": path, "reason": "fixed-format-continuations-unsupported"})
        gaps.extend({"path": path, "line": w["line"], "reason": "continuation-unsupported"}
                    for w in warnings if w["code"] == "continuation-unsupported")

    # JCL statements are physical line observations only. Do not expand PROCs,
    # symbolics, multiline parameter values, or dynamic execution.
    jcl = checkout / "app/jcl"
    if jcl.is_dir():
        for file in sorted(jcl.iterdir()):
            if not file.is_file() or file.suffix.lower() not in JCL_EXTENSIONS:
                continue
            path = file.relative_to(checkout).as_posix()
            raw = file.read_bytes()
            job = node("jcl", file.stem, path=path, status="indexed")
            lines = raw.decode("utf-8").splitlines()
            for n, line in enumerate(lines, 1):
                if line.startswith("//*"):
                    continue
                match = EXEC_PGM.search(line)
                if match:
                    edge(job, node("program", match.group(1)), "executes-program",
                         evidence_ref(path, n, n, raw, REPOSITORY, commit))
                match = DD_DEF.search(line)
                if match:
                    dd = node("ddname", match.group(1))
                    edge(job, dd, "declares-dd",
                         evidence_ref(path, n, n, raw, REPOSITORY, commit))
            # JCL DSN data-set names can be on a continued line. They are
            # recorded as literal tokens only, not attached to a DD or file.
            # This avoids inventing linkage when continuation semantics differ.
            for n, line in enumerate(lines, 1):
                if line.startswith("//*") or not line.startswith("//"):
                    continue
                for match in DSN.finditer(line):
                    value = match.group(1).strip(chr(39) + chr(34) + ").")
                    if not value or "&" in value:
                        gaps.append({"path": path, "line": n, "reason": "symbolic-dataset-not-resolved"})
                        continue
                    edge(job, node("dataset", value), "mentions-dataset",
                         evidence_ref(path, n, n, raw, REPOSITORY, commit))
    else:
        gaps.append({"path": "app/jcl", "reason": "jcl-directory-missing"})

    return {
        "schema_version": "0.1",
        "kind": "carddemo-static-dependency-graph",
        "source": {"repository": REPOSITORY, "commit": commit},
        "nodes": [nodes[k] for k in sorted(nodes)],
        "edges": sorted(edges, key=lambda e: (e["source"], e["relation"], e["target"], e["evidence"]["path"], e["evidence"]["start_line"])),
        "review_gaps": gaps,
        "limitations": [
            "Static lexical references only, not runtime call paths or executed jobs.",
            "CICS links are detected only for single-line literal PROGRAM arguments.",
            "JCL PROC, DD continuation, and symbolic parameter resolution are not implemented.",
            "A DDNAME or dataset node does not prove correspondence to a COBOL file.",
            "No inferred account/card/transaction business relationships or CICS transaction registrations.",
        ],
    }


def write_graph(graph: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "graph.json").write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (output / "edges.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "source", "relation", "target", "path", "line", "url", "status",
        ])
        writer.writeheader()
        for e in graph["edges"]:
            writer.writerow({
                "source": e["source"], "relation": e["relation"], "target": e["target"],
                "path": e["evidence"]["path"], "line": e["evidence"]["start_line"],
                "url": e["evidence"]["permalink"], "status": e["epistemic_status"],
            })
    def quoted(text: str) -> str:
        return json.dumps(text, ensure_ascii=False)
    lines = ["digraph CardDemo {", "  rankdir=LR;"]
    for node in graph["nodes"]:
        lines.append(f'  {quoted(node["id"])} [label={quoted(node["label"])}];')
    for e in graph["edges"]:
        lines.append(f'  {quoted(e["source"])} -> {quoted(e["target"])} [label={quoted(e["relation"])}];')
    lines.append("}")
    (output / "graph.dot").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build evidence-linked AWS CardDemo static dependency graph")
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        index = json.loads(args.evidence.read_text(encoding="utf-8"))
        graph = build_graph(index, args.source)
        write_graph(graph, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(1, f"carddemo-graph: {exc}\n")
    print(f"Graph: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges, {len(graph['review_gaps'])} gaps")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

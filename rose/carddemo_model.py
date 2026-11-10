"""Validate and export the authored CardDemo ontology against locked source bytes.

Unlike carddemo_ontology (discovery candidates), this reads explicit static
annotations. Checks establish trace integrity, never business or runtime truth.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .artifacts import json_text, render_artifacts, write_artifacts
from .carddemo import REPOSITORY, analyze_file
from .extract import evidence_ref, safe_path, verify_source
from .model import read_json, records, validate_crosswalk, validate_model

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "model/carddemo/ontology.json"
LOCK = ROOT / "source-lock-carddemo.json"


def validate_runtime_evidence(model: dict, lock: dict, summary: dict) -> None:
    """Keep historical execution evidence tied to its actual source pin."""
    errors = []
    runtime = model["review"]["runtime_characterization"]
    cases = summary.get("cases", [])
    if summary.get("source") != model["source"]:
        errors.append("runtime evidence source pin differs from the model")
    if summary.get("status") != "passed" or not cases or any(c.get("status") != "passed" for c in cases):
        errors.append("runtime summary must contain completed passing characterization cases")
    if summary.get("passed") != len(cases) or summary.get("total") != len(cases) or runtime.get("executed_scenarios") != len(cases):
        errors.append("runtime evidence case totals are inconsistent")
    if summary.get("workflow_run_url") != runtime.get("workflow_run_url"):
        errors.append("runtime workflow reference differs from the model")
    case_ids = [c.get("id") for c in cases]
    if any(not isinstance(i, str) or not i for i in case_ids) or len(set(case_ids)) != len(case_ids):
        errors.append("runtime case IDs must be unique nonempty strings")
    locked = {f["path"]: f for f in lock["files"]}
    tested = summary.get("tested_program_hashes", {})
    expected = {"app/cbl/CBTRN02C.cbl", "app/cbl/CBACT04C.cbl"}
    if set(tested) != expected:
        errors.append("runtime summary must identify the two characterized programs")
    for path, hashes in tested.items():
        if path not in locked or any(hashes.get(k) != locked[path].get(k) for k in ("sha256", "git_blob_sha")):
            errors.append("runtime tested-program hash mismatch: " + path)
    rule_ids = {r["id"] for r in model["rules"]}
    for case in cases:
        if any(r not in rule_ids for r in case.get("rule_ids", [])):
            errors.append("runtime case points to an unknown ontology rule")
    for _, record in records(model):
        if any(i not in case_ids for i in record.get("runtime_case_ids", [])):
            errors.append(record["id"] + ": unknown runtime case reference")
    if errors:
        raise ValueError("CardDemo runtime evidence validation failed:\n" + "\n".join(errors))


def validate_carddemo(model: dict, lock: dict, contents: dict[str, bytes], index: dict) -> None:
    if lock.get("repository") != REPOSITORY:
        raise ValueError("Expected AWS CardDemo source lock")
    validate_model(model, lock, contents, index)
    objects = {o["id"]: o for o in model["objects"]}
    errors = []

    def fields(obj_id: str, names: list, context: str) -> None:
        available = {p["name"] for p in objects.get(obj_id, {}).get("properties", [])}
        if not isinstance(names, list) or not names or any(n not in available for n in names):
            errors.append(context + ": undeclared or empty property references")

    for obj in objects.values():
        fields(obj["id"], obj.get("key_fields"), obj["id"] + ".key_fields")
    for link in model["links"]:
        fields(link["from"], link.get("from_properties"), link["id"])
        fields(link["to"], link.get("to_properties"), link["id"])
        if len(link.get("from_properties", [])) != len(link.get("to_properties", [])):
            errors.append(link["id"] + ": mismatched composite key arity")
        if link.get("cardinality") != "unvalidated":
            errors.append(link["id"] + ": instance cardinality must remain unvalidated")
    # Check every nested source reference, including step-level flow annotations.
    def walk(value):
        if isinstance(value, dict):
            if {"path", "start_line", "end_line"} <= value.keys():
                path, start, end = value["path"], value["start_line"], value["end_line"]
                if path not in contents or type(start) is not int or type(end) is not int or not 1 <= start <= end <= len(contents.get(path, b"").splitlines()):
                    errors.append("Invalid nested evidence range: " + str(path))
                else:
                    expected = evidence_ref(path, start, end, contents[path], lock["repository"], lock["commit"])
                    if value != expected:
                        errors.append("Nested evidence hash/permalink mismatch: " + path)
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(model)
    for action in model["actions"]:
        if action.get("execution_mode") != "descriptive-only":
            errors.append(action["id"] + ": actions must be descriptive-only")
        steps = action.get("steps")
        if not isinstance(steps, list) or not steps or any(not s.get("operation") or not s.get("evidence") for s in steps):
            errors.append(action["id"] + ": source-linked steps required")
    if errors:
        raise ValueError("CardDemo validation failed:\n" + "\n".join(errors))


def prepare(source: Path, model_path: Path = MODEL, lock_path: Path = LOCK):
    lock, model = read_json(lock_path), read_json(model_path)
    contents = verify_source(lock, source)
    files = [analyze_file(p, data, lock["commit"]) for p, data in sorted(contents.items())
             if Path(p).suffix.lower() in {".cpy", ".cbl", ".cob"}]
    index = {"schema_version": "1.0", "source": model["source"], "files": files}
    validate_carddemo(model, lock, contents, index)
    validate_crosswalk(read_json(model_path.parent / "standards-crosswalk.json"), model)
    runtime = model.get("review", {}).get("runtime_characterization")
    if runtime:
        summary_path = safe_path(ROOT, runtime["evidence_summary"])
        validate_runtime_evidence(model, lock, read_json(summary_path))
    return model, lock, contents, index


def render(model: dict, lock: dict, contents: dict[str, bytes], index: dict) -> dict[str, str]:
    artifacts = render_artifacts(model, lock, contents, index)
    # Full lexical evidence can be regenerated with discovery tooling. Keep the
    # release small: include only the reviewed assertion exports and coverage.
    del artifacts["evidence.json"]
    semantic_paths = {ev["path"] for _, r in records(model) for ev in r["evidence"]}
    by_path = {f["path"]: f for f in index["files"]}
    coverage = []
    for entry in lock["files"]:
        path = entry["path"]
        parsed = by_path.get(path)
        coverage.append({
            **entry,
            "semantic_coverage": "annotated" if path in semantic_paths else "inventory-only",
            "lexical_status": parsed["status"] if parsed else "not-cobol",
            "warning_count": len(parsed.get("warnings", [])) if parsed else 0,
        })
    artifacts["coverage.json"] = json_text({
        "source": model["source"], "scope": lock["scope"], "files": coverage,
        "annotation_review": model["review"],
        "limitations": model["limitations"],
    })
    return artifacts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "build"))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--lock", type=Path, default=LOCK)
    parser.add_argument("--output", type=Path, default=ROOT / "build/carddemo")
    parser.add_argument("--check", action="store_true", help="compare exports without writing")
    args = parser.parse_args(argv)
    if args.command == "validate" and args.check:
        parser.error("--check applies only to build")
    try:
        model, lock, contents, index = prepare(args.source, args.model, args.lock)
        if args.command == "build":
            write_artifacts(args.output, render(model, lock, contents, index), args.check)
        counts = ", ".join(f"{len(model[k])} {k}" for k in ("objects", "links", "actions", "rules"))
        print(f"CardDemo: {len(contents)} locked files; {counts}. Static checks passed.")
        return 0
    except (OSError, ValueError, KeyError, TypeError, UnicodeDecodeError) as exc:
        print(f"carddemo-model: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

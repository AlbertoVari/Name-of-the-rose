"""Generate evidence-linked *candidate* CardDemo concepts from COBOL copybooks.

This is structural discovery, not a reviewed ontology, rule inference, COBOL
execution, or regulatory certification. No third-party source is bundled.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# Explicit candidate selection, not automatically asserted business semantics.
# Every label and pairing requires domain review before promotion to "observed".
SEEDS = (
    ("account", "Account", "CVACT01Y.cpy"),
    ("card", "Card", "CVACT02Y.cpy"),
    ("account_card_cross_reference", "Account-card cross-reference", "CVACT03Y.cpy"),
    ("customer", "Customer", "CVCUS01Y.cpy"),
    ("online_transaction", "Online transaction", "CVTRA05Y.cpy"),
    ("daily_transaction", "Daily transaction", "CVTRA06Y.cpy"),
)


def candidate_model(index: dict) -> dict:
    source = index.get("source")
    if not isinstance(source, dict) or not isinstance(source.get("commit"), str) or not re.fullmatch(r"[0-9a-f]{40}", source["commit"]):
        raise ValueError("Expected CardDemo evidence index with a pinned source commit")
    if source.get("repository") != "aws-samples/aws-mainframe-modernization-carddemo":
        raise ValueError("Expected the AWS CardDemo evidence index")
    files = index.get("files")
    if not isinstance(files, list):
        raise ValueError("Index must contain a files array")
    by_path = {entry["path"].lower(): entry for entry in files if isinstance(entry, dict) and "path" in entry}
    objects = []
    gaps = []
    for key, label, basename in SEEDS:
        path = "app/cpy/" + basename
        record = by_path.get(path.lower())
        if record is None or record.get("status") == "unsupported":
            gaps.append({"candidate": key, "path": path, "reason": "source-missing-or-unsupported"})
            continue
        fields = []
        seen = set()
        for item in record.get("data_items", []):
            if not isinstance(item, dict) or not item.get("picture"):
                continue
            name = item.get("name", "").upper()
            if not name or name == "FILLER":
                continue
            evidence = item.get("evidence")
            if not isinstance(evidence, dict) or not evidence.get("excerpt_sha256"):
                continue
            qualified = item.get("qualified_name") or name
            if qualified in seen:
                continue
            seen.add(qualified)
            fields.append({
                "source_field": name,
                "qualified_name": qualified,
                "picture": item["picture"],
                "usage": item.get("usage"),
                "evidence": evidence,
                "epistemic_status": "structural-observation",
            })
        objects.append({
            "id": "candidate.carddemo." + key,
            "label": label,
            "epistemic_status": "proposed",
            "review_status": "needs-domain-review",
            "source_file": record["path"],
            "source_status": record.get("status", "unknown"),
            "source_sha256": record.get("sha256"),
            "properties": fields,
            "warnings": record.get("warnings", []),
        })
        if record.get("status") == "partial":
            gaps.append({"candidate": key, "path": path, "reason": "continuation-partial"})
        if not fields:
            gaps.append({"candidate": key, "path": path, "reason": "no-extracted-properties"})
    return {
        "schema_version": "0.1",
        "kind": "unreviewed-carddemo-ontology-candidates",
        "source": dict(source),
        "method": "explicit copybook-to-concept seeds plus lexical field indexing",
        "objects": objects,
        "links": [],
        "actions": [],
        "rules": [],
        "review_gaps": gaps,
        "limitations": [
            "Object labels are proposed mappings, not verified business meanings.",
            "Field declarations are lexical observations, not runtime semantics.",
            "No data joins, control-flow claims or business rules are inferred.",
            "Partial fixed-format continuations can omit or distort fields.",
            "Not compatible with the reviewed VAULT-CBS ontology schema without review.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build unreviewed CardDemo ontology candidates")
    parser.add_argument("--evidence", type=Path, required=True, help="rose.carddemo evidence.json")
    parser.add_argument("--output", type=Path, required=True, help="candidate ontology JSON")
    args = parser.parse_args(argv)
    try:
        index = json.loads(args.evidence.read_text(encoding="utf-8"))
        model = candidate_model(index)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(model, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"carddemo-ontology: {exc}\n")
    print(f"Generated {len(model['objects'])} unreviewed candidates; {len(model['review_gaps'])} gaps")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


#!/usr/bin/env python3
"""Build an allowlisted Databricks Apps source directory, without credentials or raw source."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def app_files(root: Path) -> list[str]:
    fixed = ["app.py", "launch.py", "app.yaml", "requirements.txt", ".streamlit/config.toml", "LICENSE", "NOTICE.md",
             "source-lock.json", "source-lock-carddemo.json", "docs/carddemo-runtime-evidence.json",
             ".github/copilot-instructions.md", "orchestration/workflow.md",
             "build/ontology.jsonld", "build/mappings.csv", "build/carddemo/ontology.jsonld",
             "build/carddemo/mappings.csv", "build/carddemo/coverage.json"]
    selected = fixed + [p.relative_to(root).as_posix() for folder, pattern in
                       (("rose", "*.py"), ("rose_app", "*.py"), ("model", "**/*.json"), (".github/agents", "*.agent.md"))
                       for p in sorted((root / folder).glob(pattern))]
    if len(selected) != len(set(selected)):
        raise ValueError("Duplicate application asset")
    for name in selected:
        p = root / name
        if not p.resolve().is_relative_to(root.resolve()) or not p.is_file():
            raise ValueError("Missing or unsafe application asset: " + name)
    return sorted(selected)


def package(output: Path, root: Path = ROOT) -> dict:
    output, root = output.resolve(), root.resolve()
    if output == root or output in root.parents:
        raise ValueError("Package output must not replace the source directory")
    if output.exists() and any(output.iterdir()):
        raise ValueError("Package output must be new or empty; remove the previous generated package explicitly")
    names = app_files(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix="rose-app-stage-") as temporary:
        stage = Path(temporary)
        manifest = {"kind": "rose-databricks-app-source", "schema_version": "1.0", "files": []}
        for name in names:
            raw = (root / name).read_bytes()
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            manifest["files"].append({"path": name, "sha256": hashlib.sha256(raw).hexdigest()})
        (stage / "app-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        if output.exists():
            output.rmdir()  # Only an empty directory can be replaced.
        shutil.copytree(stage, output)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/databricks-app")
    args = parser.parse_args()
    try:
        manifest = package(args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"package-app: {exc}\n")
    print(f"Packaged {len(manifest['files'])} allowlisted application assets → {args.output}")

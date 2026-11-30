#!/usr/bin/env python3
"""Validate bundle YAML against a CLI-provided JSON schema, without workspace access."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import yaml

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--schema", type=Path, required=True)
parser.add_argument("--bundle", type=Path, default=Path("databricks.yml"))
parser.add_argument("--node-modules", type=Path, default=Path("dist/bundle-validator/node_modules"))
args = parser.parse_args()
bundle = yaml.safe_load(args.bundle.read_text())
# The official CLI schema uses ECMAScript Unicode property escapes (\p{L}),
# which Python's re/jsonschema engine cannot interpret. Validate with AJV.
with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8") as temporary:
    json.dump(bundle, temporary); temporary.flush()
    subprocess.run(["node", str(Path(__file__).with_suffix(".cjs")), str(args.schema.resolve()),
                    temporary.name, str(args.node_modules.resolve())], check=True)
source = Path(bundle["resources"]["apps"]["rose"]["source_code_path"])
assert (source / "app.yaml").is_file(), "Run make app-package before bundle validation"
assert (source / "app-manifest.json").is_file()
print("Bundle schema and packaged app layout passed. Workspace authentication/deployment were not attempted.")

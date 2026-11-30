#!/usr/bin/env python3
"""Validate bundle YAML against a CLI-provided JSON schema, without workspace access."""
import argparse
import json
from pathlib import Path

import jsonschema
import yaml

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--schema", type=Path, required=True)
parser.add_argument("--bundle", type=Path, default=Path("databricks.yml"))
args = parser.parse_args()
schema = json.loads(args.schema.read_text())
bundle = yaml.safe_load(args.bundle.read_text())
jsonschema.validate(bundle, schema)
source = Path(bundle["resources"]["apps"]["rose"]["source_code_path"])
assert (source / "app.yaml").is_file(), "Run make app-package before bundle validation"
assert (source / "app-manifest.json").is_file()
print("Bundle schema and packaged app layout passed. Workspace authentication/deployment were not attempted.")

#!/usr/bin/env python3
"""Check a pip install report for source builds and unused AI tool dependencies."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def check(report):
    forbidden = {"databricks-openai", "databricks-connect", "unitycatalog-openai",
                 "unitycatalog-ai", "mcp", "sse-starlette", "mlflow", "mlflow-skinny",
                 "pyspark", "matplotlib", "contourpy"}
    names = set()
    for item in report["install"]:
        name = re.sub(r"[-_.]+", "-", item["metadata"]["name"]).lower()
        names.add(name)
        url = item["download_info"]["url"]
        if not urlsplit(url).path.endswith(".whl"):
            raise ValueError("Runtime dependency would require a source build: " + name)
    if unexpected := names.intersection(forbidden):
        raise ValueError("Unused runtime dependency chain returned: " + ", ".join(sorted(unexpected)))
    return names


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    names = check(json.loads(args.report.read_text()))
    print(f"Runtime dependency resolution passed: {len(names)} wheel packages; no unused AI tool integrations.")

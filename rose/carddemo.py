"""Fixed-format AWS CardDemo ingestion for the Rose lexical evidence model.

Python-only static analysis. Original source is not modified or redistributed.
This does not compile COBOL, execute CICS, or infer reviewed business rules.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
from pathlib import Path

from .extract import blob_sha, digest, evidence_ref, parse_source

REPOSITORY = "aws-samples/aws-mainframe-modernization-carddemo"
EXTENSIONS = {".cbl", ".cob", ".cobol", ".cpy"}
SOURCE_DIRS = ("app/cbl", "app/cpy")
INDICATORS = " */-Dd"


def normalize_fixed(source: bytes) -> tuple[bytes, list[dict]]:
    """One output line per input line, retaining physical line numbers.

    Columns 1-6 are sequence numbers; column 7 is the indicator; 8-72
    contain code. Lines with unsupported continuations are omitted and
    explicitly flagged as partial, never silently interpreted as complete.
    """
    lines = source.decode("utf-8").splitlines()
    normalized = []
    notices = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            normalized.append("")
        elif len(line) >= 7 and (
            not line[:6].strip() or line[:6].isdigit()
        ) and line[6] in INDICATORS:
            indicator = line[6]
            if indicator in "*/":
                normalized.append("")
            elif indicator in "Dd":
                normalized.append("")
                notices.append({"line": number, "code": "debug-line-skipped"})
            elif indicator == "-":
                normalized.append("")
                notices.append({"line": number, "code": "continuation-unsupported"})
            else:
                normalized.append(line[7:72].rstrip())
        else:
            normalized.append(line.rstrip())
            notices.append({"line": number, "code": "non-fixed-line-preserved"})
    return ("\n".join(normalized) + "\n").encode("utf-8"), notices


def _reanchor(node: object, path: str, original: bytes, commit: str) -> None:
    """Make all evidence hashes refer to unchanged original source bytes."""
    if isinstance(node, dict):
        evidence = node.get("evidence")
        if isinstance(evidence, dict) and {"start_line", "end_line"} <= evidence.keys():
            evidence.update(evidence_ref(
                path, evidence["start_line"], evidence["end_line"],
                original, REPOSITORY, commit,
            ))
        for value in node.values():
            _reanchor(value, path, original, commit)
    elif isinstance(node, list):
        for value in node:
            _reanchor(value, path, original, commit)


def analyze_file(path: str, original: bytes, commit: str) -> dict:
    normalized, notices = normalize_fixed(original)
    meta = {
        "path": path, "sha256": digest(original),
        "git_blob_sha": blob_sha(original),
        "normalized_sha256": digest(normalized),
        "line_count": len(original.splitlines()),
        "normalization_warnings": notices,
        "status": "partial" if any(
            n["code"] == "continuation-unsupported" for n in notices
        ) else "indexed",
    }
    try:
        parsed = parse_source(path, normalized, REPOSITORY, commit)
        _reanchor(parsed, path, original, commit)
        parsed.update(meta)
        parsed["warnings"] = parsed.get("warnings", []) + notices
        return parsed
    except (ValueError, UnicodeDecodeError) as exc:
        meta.update({
            "status": "unsupported", "error": str(exc),
            "data_items": [], "copy_references": [],
            "paragraphs": [], "control_references": [],
            "warnings": notices,
        })
        return meta


def _commit(root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    )
    sha = result.stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("CardDemo checkout must be pinned to a Git commit")
    status = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all",
         "--", "app/cbl", "app/cpy", "app/jcl"],
        check=True, capture_output=True, text=True,
    )
    if status.stdout.strip():
        raise ValueError("CardDemo source directories contain local changes or untracked files; use a clean pinned checkout")
    return sha


def analyze_checkout(root: Path) -> dict:
    root = root.resolve()
    if not all((root / d).is_dir() for d in SOURCE_DIRS):
        raise ValueError("Expected CardDemo app/cbl and app/cpy directories")
    commit = _commit(root)
    records = []
    for folder in SOURCE_DIRS:
        for file in sorted((root / folder).iterdir()):
            if file.is_file() and file.suffix.lower() in EXTENSIONS:
                relative = file.relative_to(root).as_posix()
                records.append(analyze_file(relative, file.read_bytes(), commit))
    return {
        "schema_version": "1.0",
        "source": {"repository": REPOSITORY, "commit": commit},
        "method": "fixed-format normalization and lexical indexing; no execution",
        "limitations": [
            "Column-7 continuations are not reconstructed; affected files are partial.",
            "COPY expansion, CICS/SQL preprocessing and full control flow are unsupported.",
            "Extracted references are not reviewed business semantics or compliance claims.",
        ],
        "files": records,
    }


def _load_inventory(path: Path | None) -> dict:
    if path is None:
        return {}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        expected = {"program", "lines", "EXEC_CICS", "EXEC_SQL", "COPY_count", "CALL_count"}
        if not expected <= set(reader.fieldnames or []):
            raise ValueError("Inventory is missing expected columns: " + ", ".join(sorted(expected)))
        return {row["program"].casefold(): row for row in reader}


def write_reports(index: dict, output: Path, inventory: Path | None = None) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "evidence.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    rows = []
    expected = _load_inventory(inventory)
    for item in index["files"]:
        name = Path(item["path"]).name
        prior = expected.get(name.casefold(), {})
        rows.append({
            "file": item["path"], "status": item["status"],
            "program_id": item.get("program_id") or "",
            "lines": item["line_count"],
            "copy_references": len(item.get("copy_references", [])),
            "control_references": len(item.get("control_references", [])),
            "inventory_lines": prior.get("lines", ""),
            "inventory_copy_count": prior.get("COPY_count", ""),
            "inventory_call_count": prior.get("CALL_count", ""),
        })
    with (output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "file", "status", "program_id", "lines",
            "copy_references", "control_references",
            "inventory_lines", "inventory_copy_count", "inventory_call_count",
        ])
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Index AWS CardDemo COBOL using Python only")
    parser.add_argument("--source", type=Path, required=True, help="existing AWS CardDemo Git checkout")
    parser.add_argument("--output", type=Path, required=True, help="directory for evidence.json and summary.csv")
    parser.add_argument("--inventory", type=Path, help="optional external inventory CSV")
    args = parser.parse_args(argv)
    try:
        index = analyze_checkout(args.source)
        write_reports(index, args.output, args.inventory)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"carddemo: {exc}\n")
    indexed = sum(f["status"] == "indexed" for f in index["files"])
    partial = sum(f["status"] == "partial" for f in index["files"])
    unsupported = sum(f["status"] == "unsupported" for f in index["files"])
    print(f"CardDemo: {indexed} indexed, {partial} partial, {unsupported} unsupported")
    print(f"Reports written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


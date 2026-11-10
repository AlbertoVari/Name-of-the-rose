"""CardDemo transaction-posting source observations, never runtime conclusions.

Uses fixed-format source normalized solely for matching. Every observation
is anchored to original bytes, an exact local commit, and a matched statement.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from .carddemo import REPOSITORY, _commit, normalize_fixed
from .extract import digest, evidence_ref

POSTING_PATH = "app/cbl/CBTRN02C.cbl"

# Exact, case-insensitive source statements. These are syntax observations,
# not inferred business rules or proof that execution reaches the statement.
PATTERNS = (
    ("xref_lookup_key", "MOVE DALYTRAN-CARD-NUM TO FD-XREF-CARD-NUM"),
    ("account_lookup_key", "MOVE XREF-ACCT-ID TO FD-ACCT-ID"),
    ("credit_limit_comparison", "IF ACCT-CREDIT-LIMIT >= WS-TEMP-BAL"),
    ("transaction_amount_copy", "MOVE DALYTRAN-AMT TO TRAN-AMT"),
    ("account_balance_add", "ADD DALYTRAN-AMT TO ACCT-CURR-BAL"),
    ("credit_cycle_add", "ADD DALYTRAN-AMT TO ACCT-CURR-CYC-CREDIT"),
    ("debit_cycle_add", "ADD DALYTRAN-AMT TO ACCT-CURR-CYC-DEBIT"),
    ("account_record_rewrite", "REWRITE FD-ACCTFILE-REC FROM ACCOUNT-RECORD"),
    ("transaction_record_write", "WRITE FD-TRANFILE-REC FROM TRAN-RECORD"),
)


def posting_observations(index: dict, checkout: Path) -> dict:
    source = index.get("source", {})
    if source.get("repository") != REPOSITORY:
        raise ValueError("Expected an AWS CardDemo evidence index")
    commit = source.get("commit")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Index must contain an exact commit")
    if _commit(checkout) != commit:
        raise ValueError("Checkout commit does not match the indexed commit")
    indexed = next(
        (item for item in index.get("files", [])
         if item.get("path", "").lower() == POSTING_PATH.lower()),
        None,
    )
    if not indexed or indexed.get("status") == "unsupported":
        raise ValueError("Posting source is missing or unsupported in the evidence index")
    original = (checkout / POSTING_PATH).read_bytes()
    if digest(original) != indexed.get("sha256"):
        raise ValueError("Posting source bytes differ from indexed SHA-256")
    normalized, warnings = normalize_fixed(original)
    lines = normalized.decode("utf-8").splitlines()
    continuation_lines = {
        w["line"] for w in warnings if w["code"] == "continuation-unsupported"
    }
    observations = []
    gaps = []
    for key, statement in PATTERNS:
        regex = re.compile(r"^\s*" + r"\s+".join(re.escape(word) for word in statement.split()) + r"\s*\.?\s*$", re.I)
        matched = [n for n, line in enumerate(lines, 1) if regex.fullmatch(line)]
        if not matched:
            gaps.append({"id": key, "reason": "exact-statement-not-found"})
            continue
        for n in matched:
            close_continuation = any(abs(n - c) <= 2 for c in continuation_lines)
            observations.append({
                "id": f"posting.{key}.{n}",
                "operation": key,
                "statement": statement,
                "epistemic_status": "lexical-observation",
                "review_status": "requires-control-flow-review",
                "source_integrity": "verified-against-index",
                "continuation_nearby": close_continuation,
                "evidence": evidence_ref(POSTING_PATH, n, n, original, REPOSITORY, commit),
            })
            if close_continuation:
                gaps.append({"id": key, "line": n, "reason": "near-unsupported-continuation"})
    if indexed.get("status") == "partial":
        gaps.append({"id": "posting-source", "reason": "source-has-unsupported-continuations"})
    return {
        "schema_version": "0.1",
        "kind": "carddemo-posting-source-observations",
        "source": source,
        "program": "CBTRN02C",
        "observations": observations,
        "candidate_relationships": [],
        "verified_business_rules": [],
        "runtime_tests": [],
        "review_gaps": gaps,
        "limitations": [
            "Matched statements do not prove execution, atomic posting or successful commit.",
            "No signed amount interpretation, balance invariant or transaction direction is inferred.",
            "CICS, VSAM, JCL, runtime errors and control flow are not evaluated.",
            "Candidate account/card relationships require independent data and flow review.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Inspect CardDemo posting statements with source evidence")
    p.add_argument("--source", type=Path, required=True, help="CardDemo checkout at indexed commit")
    p.add_argument("--evidence", type=Path, required=True, help="rose.carddemo evidence.json")
    p.add_argument("--output", type=Path, required=True, help="JSON report destination")
    args = p.parse_args(argv)
    try:
        index = json.loads(args.evidence.read_text(encoding="utf-8"))
        report = posting_observations(index, args.source.resolve())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(1, f"carddemo-posting: {exc}\n")
    print(f"Source-backed observations: {len(report['observations'])}; review gaps: {len(report['review_gaps'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

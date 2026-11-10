"""Validate execution-evidence provenance and preserve prior reports.

These are tooling checks; actual COBOL execution is a separate required job.
"""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rose.carddemo_model import ROOT, validate_runtime_evidence
from rose.model import read_json


class RuntimeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.model = read_json(ROOT / "model/carddemo/ontology.json")
        self.lock = read_json(ROOT / "source-lock-carddemo.json")
        self.summary = read_json(ROOT / "docs/carddemo-runtime-evidence.json")

    def test_actual_summary_matches_source_and_ontology_cases(self):
        validate_runtime_evidence(self.model, self.lock, self.summary)
        self.assertEqual({"posting", "interest"}, {c["program"] for c in self.summary["cases"]})
        self.assertTrue(all(c["observed_return_codes"] for c in self.summary["cases"]))

    def test_stale_source_hash_missing_case_or_failed_run_is_rejected(self):
        for change in ("pin", "hash", "case", "status"):
            summary = deepcopy(self.summary)
            if change == "pin": summary["source"]["commit"] = "0" * 40
            if change == "hash": summary["tested_program_hashes"]["app/cbl/CBTRN02C.cbl"]["sha256"] = "0" * 64
            if change == "case": summary["cases"].pop()
            if change == "status": summary["status"] = "failed"
            with self.assertRaises(ValueError, msg=change):
                validate_runtime_evidence(self.model, self.lock, summary)

    def test_cli_refuses_to_overwrite_existing_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = root / "report.json"
            original = b'{"previous":"evidence must survive"}\n'
            report.write_bytes(original)
            result = subprocess.run([
                sys.executable, str(ROOT / "runtime/carddemo/run.py"),
                "--source", str(root / "unused-source"), "--work", str(root / "work"),
                "--report", str(report), "--cobc", "definitely-not-installed-rose-cobc",
            ], capture_output=True, text=True, timeout=10)
            self.assertNotEqual(0, result.returncode)
            self.assertIn("Report already exists", result.stderr)
            self.assertEqual(original, report.read_bytes())
            self.assertFalse((root / "work").exists())


if __name__ == "__main__":
    unittest.main()

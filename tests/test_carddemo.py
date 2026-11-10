"""Regression tests for the Python-only AWS CardDemo adapter."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rose.carddemo import analyze_checkout, analyze_file, normalize_fixed, write_reports
from rose.extract import digest


class CardDemoTests(unittest.TestCase):
    COMMIT = "a" * 40

    def test_fixed_columns_and_physical_lines(self):
        raw = (
            b"000100* Heading\n"
            b"000200 IDENTIFICATION DIVISION.\n"
            b"000300 PROGRAM-ID. HELLO.\n"
            b"000400 PROCEDURE DIVISION.\n"
            b"000500 MAIN.\n"
            b"000600     DISPLAY 'HELLO'.\n"
        )
        normalized, warnings = normalize_fixed(raw)
        self.assertEqual(6, len(normalized.splitlines()))
        self.assertEqual("", normalized.decode().splitlines()[0])
        self.assertFalse(warnings)
        parsed = analyze_file("app/cbl/HELLO.cbl", raw, self.COMMIT)
        self.assertEqual("indexed", parsed["status"])
        self.assertEqual("HELLO", parsed["program_id"])
        paragraph = next(p for p in parsed["paragraphs"] if p["name"] == "MAIN")
        evidence = paragraph["evidence"]
        self.assertEqual(5, evidence["start_line"])
        self.assertEqual(
            digest(b"".join(raw.splitlines(keepends=True)[4:])),
            evidence["excerpt_sha256"],
        )
        self.assertIn("/blob/" + self.COMMIT + "/", evidence["permalink"])

    def test_continuation_marks_partial(self):
        raw = b"000100 IDENTIFICATION DIVISION.\n000200- continued\n000300 PROCEDURE DIVISION.\n"
        result = analyze_file("app/cbl/TEST.cbl", raw, self.COMMIT)
        self.assertEqual("partial", result["status"])
        self.assertTrue(any(
            n["code"] == "continuation-unsupported"
            for n in result["normalization_warnings"]
        ))

    def test_copybook_field_and_original_hash(self):
        raw = (
            b"      * comment\n"
            b"       01 ACCOUNT-RECORD.\n"
            b"          05 ACCT-ID PIC 9(11).\n"
        )
        parsed = analyze_file("app/cpy/CVACT01Y.cpy", raw, self.COMMIT)
        self.assertEqual("indexed", parsed["status"])
        item = next(i for i in parsed["data_items"] if i["name"] == "ACCT-ID")
        self.assertEqual("9(11)", item["picture"])
        self.assertEqual(3, item["evidence"]["start_line"])
        self.assertEqual(digest(raw), parsed["sha256"])

    def test_checkout_reports_and_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"
            (root / "app/cbl").mkdir(parents=True)
            (root / "app/cpy").mkdir(parents=True)
            (root / "app/cbl/A.cbl").write_bytes(
                b"000100 IDENTIFICATION DIVISION.\n000200 PROGRAM-ID. A.\n000300 PROCEDURE DIVISION.\n"
            )
            with patch("rose.carddemo._commit", return_value=self.COMMIT):
                index = analyze_checkout(root)
            self.assertEqual(1, len(index["files"]))
            out = Path(tmp) / "results"
            inv = Path(tmp) / "inventory.csv"
            inv.write_text(
                "program,lines,EXEC_CICS,EXEC_SQL,COPY_count,CALL_count\n"
                "A.cbl,3,False,False,0,0\n"
            )
            write_reports(index, out, inv)
            self.assertTrue((out / "summary.csv").exists())
            self.assertEqual(self.COMMIT, json.loads(
                (out / "evidence.json").read_text()
            )["source"]["commit"])

    def test_non_fixed_lines_get_warning(self):
        normalized, notices = normalize_fixed(b"IDENTIFICATION DIVISION.\n")
        self.assertEqual("IDENTIFICATION DIVISION.\n", normalized.decode())
        self.assertEqual("non-fixed-line-preserved", notices[0]["code"])


if __name__ == "__main__":
    unittest.main()

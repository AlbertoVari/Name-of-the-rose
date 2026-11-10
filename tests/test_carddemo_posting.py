"""Source verification and epistemic guardrails for CardDemo posting extraction."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rose.carddemo import analyze_file
from rose.carddemo_posting import POSTING_PATH, posting_observations


class PostingTests(unittest.TestCase):
    SHA = "a" * 40

    def fixture(self, text=None):
        if text is None:
            text = (
                "000100 IDENTIFICATION DIVISION.\n"
                "000200 PROGRAM-ID. CBTRN02C.\n"
                "000300 PROCEDURE DIVISION.\n"
                "000400 MAIN.\n"
                "000500     MOVE DALYTRAN-CARD-NUM TO FD-XREF-CARD-NUM\n"
                "000600     MOVE XREF-ACCT-ID TO FD-ACCT-ID\n"
                "000700     IF ACCT-CREDIT-LIMIT >= WS-TEMP-BAL\n"
                "000800       MOVE DALYTRAN-AMT TO TRAN-AMT\n"
                "000900       ADD DALYTRAN-AMT TO ACCT-CURR-BAL\n"
                "001000       ADD DALYTRAN-AMT TO ACCT-CURR-CYC-CREDIT\n"
                "001100       ADD DALYTRAN-AMT TO ACCT-CURR-CYC-DEBIT\n"
                "001200       REWRITE FD-ACCTFILE-REC FROM ACCOUNT-RECORD\n"
                "001300       WRITE FD-TRANFILE-REC FROM TRAN-RECORD\n"
            )
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            (checkout / "app/cbl").mkdir(parents=True)
            raw = text.encode("utf-8")
            (checkout / POSTING_PATH).write_bytes(raw)
            item = analyze_file(POSTING_PATH, raw, self.SHA)
            index = {
                "source": {
                    "repository": "aws-samples/aws-mainframe-modernization-carddemo",
                    "commit": self.SHA,
                },
                "files": [item],
            }
            with patch("rose.carddemo_posting._commit", return_value=self.SHA):
                yield_index = posting_observations(index, checkout)
            return yield_index

    def test_observations_are_not_verified_business_rules(self):
        report = self.fixture()
        self.assertEqual(9, len(report["observations"]))
        self.assertEqual([], report["verified_business_rules"])
        self.assertEqual([], report["runtime_tests"])
        self.assertEqual([], report["candidate_relationships"])
        self.assertEqual([], report["review_gaps"])
        balance = next(x for x in report["observations"] if x["operation"] == "account_balance_add")
        self.assertEqual("lexical-observation", balance["epistemic_status"])
        self.assertEqual("requires-control-flow-review", balance["review_status"])
        self.assertEqual(9, balance["evidence"]["start_line"])
        self.assertTrue(balance["evidence"]["excerpt_sha256"])
        self.assertIn("/blob/" + self.SHA + "/", balance["evidence"]["permalink"])

    def test_no_hallucinated_operations(self):
        report = self.fixture("000100 IDENTIFICATION DIVISION.\n000200 PROGRAM-ID. CBTRN02C.\n")
        self.assertEqual([], report["observations"])
        self.assertEqual(9, len(report["review_gaps"]))
        self.assertTrue(all(x["reason"] == "exact-statement-not-found" for x in report["review_gaps"]))

    def test_source_drift_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            (checkout / "app/cbl").mkdir(parents=True)
            raw = b"000100 IDENTIFICATION DIVISION.\n"
            (checkout / POSTING_PATH).write_bytes(raw + b"changed")
            index = {
                "source": {"repository": "aws-samples/aws-mainframe-modernization-carddemo", "commit": self.SHA},
                "files": [analyze_file(POSTING_PATH, raw, self.SHA)],
            }
            with patch("rose.carddemo_posting._commit", return_value=self.SHA):
                with self.assertRaisesRegex(ValueError, "bytes differ"):
                    posting_observations(index, checkout)

    def test_wrong_source_commit_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            (checkout / "app/cbl").mkdir(parents=True)
            raw = b"000100 IDENTIFICATION DIVISION.\n"
            (checkout / POSTING_PATH).write_bytes(raw)
            index = {
                "source": {"repository": "aws-samples/aws-mainframe-modernization-carddemo", "commit": self.SHA},
                "files": [analyze_file(POSTING_PATH, raw, self.SHA)],
            }
            with patch("rose.carddemo_posting._commit", return_value="b" * 40):
                with self.assertRaisesRegex(ValueError, "does not match"):
                    posting_observations(index, checkout)

    def test_continuation_explicit_gap(self):
        report = self.fixture(
            "000100 IDENTIFICATION DIVISION.\n"
            "000200 PROGRAM-ID. CBTRN02C.\n"
            "000300 PROCEDURE DIVISION.\n"
            "000400- continued-token\n"
            "000500     ADD DALYTRAN-AMT TO ACCT-CURR-BAL\n"
        )
        self.assertIn("source-has-unsupported-continuations", {
            x["reason"] for x in report["review_gaps"]
        })
        match = next(x for x in report["observations"] if x["operation"] == "account_balance_add")
        self.assertTrue(match["continuation_nearby"])


if __name__ == "__main__":
    unittest.main()

"""Candidate ontology must not promote lexical findings into reviewed rules."""
import json
import tempfile
import unittest
from pathlib import Path

from rose.carddemo import analyze_file
from rose.carddemo_ontology import candidate_model, main


class CardDemoOntologyTests(unittest.TestCase):
    def fixture(self):
        source = (
            b"      * account record\n"
            b"       01 ACCOUNT-RECORD.\n"
            b"          05 ACCT-ID PIC 9(11).\n"
            b"          05 FILLER PIC X(3).\n"
            b"          05 ACCT-CURR-BAL PIC S9(10)V99.\n"
        )
        parsed = analyze_file("app/cpy/CVACT01Y.cpy", source, "a" * 40)
        return {
            "source": {
                "repository": "aws-samples/aws-mainframe-modernization-carddemo",
                "commit": "a" * 40,
            },
            "files": [parsed],
        }

    def test_generates_proposed_account_and_preserves_evidence(self):
        index = self.fixture()
        model = candidate_model(index)
        self.assertEqual("unreviewed-carddemo-ontology-candidates", model["kind"])
        self.assertEqual([], model["rules"])
        self.assertEqual([], model["links"])
        self.assertEqual([], model["actions"])
        self.assertEqual(1, len(model["objects"]))
        account = model["objects"][0]
        self.assertEqual("proposed", account["epistemic_status"])
        self.assertEqual("needs-domain-review", account["review_status"])
        self.assertEqual({"ACCT-ID", "ACCT-CURR-BAL"}, {
            x["source_field"] for x in account["properties"]
        })
        field = account["properties"][0]
        self.assertEqual("structural-observation", field["epistemic_status"])
        self.assertIn("/blob/" + "a" * 40 + "/", field["evidence"]["permalink"])
        self.assertEqual(3, field["evidence"]["start_line"])

    def test_missing_copybooks_are_explicit_gaps(self):
        model = candidate_model(self.fixture())
        self.assertEqual(5, len(model["review_gaps"]))
        self.assertTrue(all(x["reason"] == "source-missing-or-unsupported" for x in model["review_gaps"]))

    def test_partial_flag_survives(self):
        index = self.fixture()
        index["files"][0]["status"] = "partial"
        model = candidate_model(index)
        self.assertEqual("partial", model["objects"][0]["source_status"])
        self.assertIn("continuation-partial", {x["reason"] for x in model["review_gaps"]})

    def test_rejects_other_repository_and_invalid_index(self):
        index = self.fixture()
        index["source"]["repository"] = "other/project"
        with self.assertRaises(ValueError):
            candidate_model(index)
        with self.assertRaises(ValueError):
            candidate_model({"source": {"repository": "aws-samples/aws-mainframe-modernization-carddemo"}})

    def test_cli_creates_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            index_file = Path(tmp) / "evidence.json"
            output = Path(tmp) / "candidates.json"
            index_file.write_text(json.dumps(self.fixture()))
            self.assertEqual(0, main(["--evidence", str(index_file), "--output", str(output)]))
            self.assertEqual(1, len(json.loads(output.read_text())["objects"]))


if __name__ == "__main__":
    unittest.main()

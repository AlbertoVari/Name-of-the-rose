"""Static CardDemo graph regression tests using synthetic, pinned source bytes."""
from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rose.carddemo import analyze_file
from rose.carddemo_graph import build_graph, write_graph


class CardDemoGraphTests(unittest.TestCase):
    COMMIT = "a" * 40

    def checkout(self, root: Path):
        (root / "app/cbl").mkdir(parents=True)
        (root / "app/cpy").mkdir(parents=True)
        (root / "app/jcl").mkdir(parents=True)
        program = (
            b"000100 IDENTIFICATION DIVISION.\n"
            b"000200 PROGRAM-ID. POSTPROG.\n"
            b"000300 DATA DIVISION.\n"
            b"000400 WORKING-STORAGE SECTION.\n"
            b"000500 COPY CVACT01Y.\n"
            b"000600 PROCEDURE DIVISION.\n"
            b"000700 MAIN.\n"
            b"000800     CALL 'HELPER'.\n"
        )
        copybook = b"       01 ACCOUNT-RECORD.\n          05 ACCT-ID PIC 9(11).\n"
        jcl = (
            b"//POSTTRAN JOB 'TEST'\n"
            b"//* fake EXEC PGM=IGNORE\n"
            b"//STEP15 EXEC PGM=POSTPROG\n"
            b"//ACCTFILE DD DISP=SHR,\n"
            b"//         DSN=AWS.M2.CARDDEMO.ACCTDATA.PS\n"
        )
        (root / "app/cbl/POSTPROG.cbl").write_bytes(program)
        (root / "app/cpy/CVACT01Y.cpy").write_bytes(copybook)
        (root / "app/jcl/POSTTRAN.jcl").write_bytes(jcl)
        return {
            "source": {
                "repository": "aws-samples/aws-mainframe-modernization-carddemo",
                "commit": self.COMMIT,
            },
            "files": [
                analyze_file("app/cbl/POSTPROG.cbl", program, self.COMMIT),
                analyze_file("app/cpy/CVACT01Y.cpy", copybook, self.COMMIT),
            ],
        }

    def test_graph_has_pinned_evidence_and_unresolved_literal_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index = self.checkout(root)
            with patch("rose.carddemo_graph._commit", return_value=self.COMMIT):
                graph = build_graph(index, root)
            edges = {(e["source"], e["relation"], e["target"]) for e in graph["edges"]}
            self.assertIn(("program:POSTPROG", "copies", "copybook:CVACT01Y"), edges)
            self.assertIn(("program:POSTPROG", "literal-call", "program:HELPER"), edges)
            self.assertIn(("jcl:POSTTRAN", "executes-program", "program:POSTPROG"), edges)
            self.assertIn(("jcl:POSTTRAN", "declares-dd", "ddname:ACCTFILE"), edges)
            self.assertIn(("jcl:POSTTRAN", "mentions-dataset", "dataset:AWS.M2.CARDDEMO.ACCTDATA.PS"), edges)
            self.assertNotIn(("jcl:POSTTRAN", "executes-program", "program:IGNORE"), edges)
            unresolved = next(n for n in graph["nodes"] if n["id"] == "program:HELPER")
            self.assertEqual("unresolved", unresolved["status"])
            call = next(e for e in graph["edges"] if e["relation"] == "literal-call")
            self.assertEqual("lexical-observation", call["epistemic_status"])
            self.assertEqual("app/cbl/POSTPROG.cbl", call["evidence"]["path"])
            self.assertTrue(call["evidence"]["excerpt_sha256"])
            self.assertIn("/blob/" + self.COMMIT + "/", call["evidence"]["permalink"])
            self.assertIn("No inferred account/card", " ".join(graph["limitations"]))

    def test_source_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index = self.checkout(root)
            (root / "app/cbl/POSTPROG.cbl").write_bytes(b"changed")
            with patch("rose.carddemo_graph._commit", return_value=self.COMMIT):
                with self.assertRaisesRegex(ValueError, "Source drift"):
                    build_graph(index, root)

    def test_commit_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index = self.checkout(root)
            with patch("rose.carddemo_graph._commit", return_value="b" * 40):
                with self.assertRaisesRegex(ValueError, "HEAD differs"):
                    build_graph(index, root)

    def test_graph_exports_json_csv_dot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index = self.checkout(root)
            with patch("rose.carddemo_graph._commit", return_value=self.COMMIT):
                graph = build_graph(index, root)
            out = root / "results"
            write_graph(graph, out)
            self.assertEqual(graph, json.loads((out / "graph.json").read_text()))
            self.assertIn("digraph CardDemo", (out / "graph.dot").read_text())
            with (out / "edges.csv").open(newline="") as stream:
                self.assertEqual(len(graph["edges"]), len(list(csv.DictReader(stream))))

    def test_no_jcl_does_not_infer_batch_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index = self.checkout(root)
            (root / "app/jcl/POSTTRAN.jcl").unlink()
            with patch("rose.carddemo_graph._commit", return_value=self.COMMIT):
                graph = build_graph(index, root)
            self.assertFalse(any(e["relation"] == "executes-program" for e in graph["edges"]))
            self.assertTrue(any(e["relation"] == "copies" for e in graph["edges"]))

    def test_index_rejects_unrelated_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index = self.checkout(root)
            index["source"]["repository"] = "someone/else"
            with self.assertRaisesRegex(ValueError, "Expected pinned"):
                build_graph(index, root)


if __name__ == "__main__":
    unittest.main()

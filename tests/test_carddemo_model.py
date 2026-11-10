"""Source-integrity and semantic-boundary regressions for authored CardDemo."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from rose.artifacts import query, write_artifacts
from rose.carddemo import REPOSITORY, _commit, analyze_file
from rose.carddemo_model import ROOT, render, validate_carddemo
from rose.carddemo_ontology import candidate_model
from rose.extract import blob_sha, digest, evidence_ref, verify_source
from rose.model import read_json, validate_crosswalk


class AuthoredCardDemoTests(unittest.TestCase):
    def fixture(self):
        path, commit = "app/cpy/EXAMPLE.cpy", "a" * 40
        raw = b"       01 RECORD-A.\n          05 A-ID PIC 9(11).\n"
        ref = evidence_ref(path, 2, 2, raw, REPOSITORY, commit)
        lock = {"schema_version": "1.0", "repository": REPOSITORY, "commit": commit,
                "scope": "synthetic", "files": [{"path": path, "sha256": digest(raw), "git_blob_sha": blob_sha(raw)}]}
        obj = {"id": "carddemo.A", "label": "A", "description": "Synthetic record",
               "epistemic_status": "observed", "evidence": [ref], "key_fields": ["A-ID"],
               "properties": [{"name": "A-ID", "source_field": "A-ID", "datatype": "PIC 9(11)",
                               "description": "Identifier", "evidence": [ref]}]}
        model = {"schema_version": "1.0", "source": {"repository": REPOSITORY, "commit": commit},
                 "objects": [obj], "links": [{"id": "carddemo.link.A", "label": "A association",
                  "description": "Synthetic relation", "from": "carddemo.A", "to": "carddemo.A",
                  "from_properties": ["A-ID"], "to_properties": ["A-ID"], "cardinality": "unvalidated",
                  "epistemic_status": "inferred", "evidence": [ref]}], "rules": [],
                 "actions": [{"id": "carddemo.action.A", "label": "Describe A", "description": "Synthetic action",
                  "epistemic_status": "observed", "evidence": [ref], "inputs": ["carddemo.A"],
                  "outputs": [], "rule_ids": [], "execution_mode": "descriptive-only",
                  "steps": [{"operation": "Read declaration", "evidence": [deepcopy(ref)]}]}],
                 "review": {"status": "synthetic"}, "limitations": ["Synthetic fixture"]}
        return model, lock, {path: raw}, {"files": [analyze_file(path, raw, commit)]}

    def test_valid_authored_shape_and_export_drift(self):
        model, lock, contents, index = self.fixture()
        validate_carddemo(model, lock, contents, index)
        exports = render(model, lock, contents, index)
        self.assertNotIn("evidence.json", exports)
        self.assertEqual(exports, render(model, lock, contents, index))
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            write_artifacts(output, exports)
            write_artifacts(output, exports, check=True)
            (output / "ontology.jsonld").write_text("drift")
            with self.assertRaisesRegex(ValueError, "drift"):
                write_artifacts(output, exports, check=True)
            self.assertEqual("drift", (output / "ontology.jsonld").read_text())

    def test_nested_step_evidence_cannot_forge_hash_or_link(self):
        for key, value in (("excerpt_sha256", "0" * 64), ("permalink", "https://github.com/other/repo")):
            model, lock, contents, index = self.fixture()
            model["actions"][0]["steps"][0]["evidence"][0][key] = value
            with self.assertRaisesRegex(ValueError, "Nested evidence"):
                validate_carddemo(model, lock, contents, index)

    def test_nonexistent_or_mismatched_key_parts_fail(self):
        for attr, values in (("from_properties", ["UNKNOWN"]), ("to_properties", ["A-ID", "A-ID"])):
            model, lock, contents, index = self.fixture()
            model["links"][0][attr] = values
            with self.assertRaises(ValueError):
                validate_carddemo(model, lock, contents, index)

    def test_executable_action_and_claimed_cardinality_fail(self):
        model, lock, contents, index = self.fixture()
        model["actions"][0]["execution_mode"] = "execute-payment"
        with self.assertRaisesRegex(ValueError, "descriptive-only"):
            validate_carddemo(model, lock, contents, index)
        model, lock, contents, index = self.fixture()
        model["links"][0]["cardinality"] = "one-to-one"
        with self.assertRaisesRegex(ValueError, "unvalidated"):
            validate_carddemo(model, lock, contents, index)

    def test_locked_bytes_cannot_drift_even_with_a_known_commit(self):
        _, lock, contents, _ = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, raw in contents.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(raw)
            self.assertEqual(contents, verify_source(lock, root))
            (root / lock["files"][0]["path"]).write_bytes(next(iter(contents.values())) + b"\n")
            with self.assertRaisesRegex(ValueError, "Source drift"):
                verify_source(lock, root)

    def test_checked_in_model_is_separate_queryable_and_crosswalk_is_proposed(self):
        model = read_json(ROOT / "model/carddemo/ontology.json")
        lock = read_json(ROOT / "source-lock-carddemo.json")
        crosswalk = read_json(ROOT / "model/carddemo/standards-crosswalk.json")
        validate_crosswalk(crosswalk, model)
        self.assertEqual(REPOSITORY, model["source"]["repository"])
        self.assertEqual(lock["commit"], model["source"]["commit"])
        self.assertTrue(all(r["id"].startswith("carddemo.") for k in ("objects", "links", "actions", "rules") for r in model[k]))
        self.assertTrue(all(m["status"] == "proposed" for m in crosswalk["mappings"]))
        matches = query(model, "signed_balance")
        self.assertEqual("carddemo.rule.signed_balance", matches[0]["id"])
        self.assertIn("/blob/" + lock["commit"] + "/", matches[0]["evidence"][0]["permalink"])

    def test_semantic_boundaries_and_export_graph_references(self):
        model = read_json(ROOT / "model/carddemo/ontology.json")
        rules = {r["id"]: r for r in model["rules"]}
        self.assertIn("- ACCT-CURR-CYC-DEBIT", rules["carddemo.rule.credit_limit"]["expression"])
        self.assertIn("cycle_debit += amount", rules["carddemo.rule.signed_balance"]["expression"])
        self.assertIn("/ 1200", rules["carddemo.rule.monthly_interest"]["expression"])
        self.assertIn("SYSTRAN(+1)", rules["carddemo.rule.interest_output"]["description"])
        graph = read_json(ROOT / "build/carddemo/ontology.jsonld")["@graph"]
        ids = {r["@id"] for r in graph}
        self.assertEqual(sum(len(model[k]) for k in ("objects", "links", "actions", "rules")), len(ids))
        for r in graph:
            for attr in ("from", "to"):
                if attr in r:self.assertIn(r[attr]["@id"], ids)
        self.assertFalse(any("GL" in o["id"] or "SOS" in o["id"] for o in model["objects"]))

    def test_candidate_generator_rejects_abbreviated_pin(self):
        with self.assertRaisesRegex(ValueError, "pinned source commit"):
            candidate_model({"source": {"repository": REPOSITORY, "commit": "abc123"}, "files": []})


class CheckoutProvenanceTests(unittest.TestCase):
    def test_discovery_rejects_dirty_and_untracked_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True)
            git("init", "-q")
            p = root / "app/cbl/TEST.cbl"
            p.parent.mkdir(parents=True)
            original = "       IDENTIFICATION DIVISION.\n"
            p.write_text(original)
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Synthetic fixture")
            commit = _commit(root)
            self.assertEqual(40, len(commit))
            p.write_text(original + "       PROGRAM-ID. EDITED.\n")
            with self.assertRaisesRegex(ValueError, "local changes"):
                _commit(root)
            p.write_text(original)
            extra = p.with_name("UNTRACKED.cbl")
            extra.write_text(original)
            with self.assertRaisesRegex(ValueError, "untracked"):
                _commit(root)
            extra.unlink()
            (root / "notes.txt").write_text("Unrelated work is allowed")
            self.assertEqual(commit, _commit(root))


if __name__ == "__main__":
    unittest.main()

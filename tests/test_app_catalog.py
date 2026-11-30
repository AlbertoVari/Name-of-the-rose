"""Read-only app service and source-package regressions; no Streamlit dependency."""
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rose_app.catalog import (ROOT, agent_profile, context_packet, downloads, graph_dot,
                              load_dataset, search, verify_package)
from scripts.package_app import package
from launch import command


class AppCatalogTests(unittest.TestCase):
    def test_sources_stay_separate_and_search_links_are_pinned(self):
        card, vault = load_dataset("carddemo"), load_dataset("vault")
        self.assertNotEqual(card.model["source"], vault.model["source"])
        self.assertFalse(set(card.by_id).intersection(vault.by_id))
        matches = search(card, "interest_account", ("rule",))
        self.assertEqual("carddemo.rule.interest_account", matches[0]["id"])
        self.assertIn(card.lock["commit"], matches[0]["evidence"][0]["permalink"])
        self.assertIsNone(vault.runtime)

    def test_graph_focus_and_context_references_do_not_cross_datasets(self):
        ds = load_dataset("carddemo")
        dot = graph_dot(ds, "carddemo.Account", ["observed", "inferred"])
        self.assertIn('"carddemo.Account"', dot)
        self.assertNotIn('"carddemo.ApplicationUser" [', dot)
        packet = context_packet(ds, "Explain account effects", ["carddemo.Account"], "Peter")
        self.assertEqual("context-prepared; agent-not-invoked", packet["execution_status"])
        self.assertTrue(all(r["id"] in ds.by_id for r in packet["annotations"]))
        self.assertTrue(all(ds.lock["commit"] in e["permalink"] for r in packet["annotations"] for e in r["evidence"]))

    def test_unknown_source_agent_and_semantic_ids_are_rejected(self):
        with self.assertRaises(ValueError): load_dataset("../secrets")
        with self.assertRaises(ValueError): agent_profile("../secrets")
        ds = load_dataset("carddemo")
        with self.assertRaises(ValueError): context_packet(ds, "Explain", ["object.account"], "Peter")
        with self.assertRaises(ValueError): context_packet(ds, "x" * 4001, [], "Peter")
        self.assertTrue(all(p.is_relative_to(ROOT) for p in downloads(ds).values()))

    def test_standalone_package_loads_both_sources_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "app"
            manifest = package(output)
            names = {f["path"] for f in manifest["files"]}
            self.assertFalse(any(n.startswith(("runtime/", "tests/", ".carddemo/", ".upstream/")) for n in names))
            self.assertNotIn(".env", names)
            self.assertNotIn(".streamlit/secrets.toml", names)
            self.assertIn(".streamlit/config.toml", names)
            verify_package(output)
            for key in ("carddemo", "vault"):
                self.assertEqual(load_dataset(key).model, load_dataset(key, output).model)
            (output / "model/carddemo/ontology.json").write_text("tampered")
            with self.assertRaisesRegex(ValueError, "integrity failure"):
                verify_package(output)

    def test_packaging_does_not_overwrite_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "app"
            output.mkdir(); marker = output / "existing.txt"; marker.write_text("keep")
            with self.assertRaises(ValueError): package(output)
            self.assertEqual("keep", marker.read_text())
        with self.assertRaises(ValueError): package(ROOT)

    def test_launcher_uses_assigned_port_without_a_shell(self):
        with patch.dict(os.environ, {"DATABRICKS_APP_PORT": "9876"}):
            argv = command()
            self.assertIn("--server.port=9876", argv)
            self.assertIn("--server.address=0.0.0.0", argv)
            self.assertNotIn("$DATABRICKS_APP_PORT", " ".join(argv))
        with patch.dict(os.environ, {"DATABRICKS_APP_PORT": "0"}):
            with self.assertRaises(ValueError): command()


if __name__ == "__main__":
    unittest.main()

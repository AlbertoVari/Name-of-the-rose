"""Streamlit interactions over both datasets; run against the staged package in CI."""
import os
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

ROOT = Path(os.environ.get("ROSE_APP_TEST_ROOT", Path(__file__).resolve().parents[1]))
SECTIONS = ["Overview", "Concept explorer", "Relationship graph", "Rules & actions",
            "Institutional alignment", "Runtime evidence", "Copilot workspace", "Downloads"]


class ExplorerUITests(unittest.TestCase):
    def app(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        self.assertFalse(app.exception)
        return app

    def test_all_screens_render_for_both_sources(self):
        for source in ("carddemo", "vault"):
            app = self.app()
            app.selectbox(key="source_system").select(source).run()
            for section in SECTIONS:
                with self.subTest(source=source, section=section):
                    app.radio(key="section").set_value(section).run()
                    self.assertFalse(app.exception)

    def test_source_search_and_empty_state(self):
        app = self.app()
        app.radio(key="section").set_value("Concept explorer").run()
        app.text_input(key="concept_search").input("ACCT-CURR-BAL").run()
        self.assertFalse(app.exception)
        self.assertIn("Account", [s.value for s in app.subheader])
        app.text_input(key="concept_search").input("no_such_cobol_field_123").run()
        self.assertTrue(app.info)
        self.assertFalse(app.exception)

    def test_rules_preserve_runtime_defects(self):
        app = self.app()
        app.radio(key="section").set_value("Rules & actions").run()
        app.text_input(key="rule_search").input("interest_account").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("final account remains unchanged" in m.value for m in app.markdown))

    def test_overview_navigation_passes_context(self):
        app = self.app()
        next(b for b in app.button if b.label == "Read the posting rule").click().run()
        self.assertEqual("Rules & actions", app.radio(key="section").value)
        self.assertEqual("posting_order", app.text_input(key="rule_search").value)
        self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()

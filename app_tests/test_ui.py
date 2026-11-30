"""Streamlit interactions over both datasets; run against the staged package in CI."""
import os
from pathlib import Path
import unittest
import json
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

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

    def test_agent_setup_state_disables_network_execution(self):
        with patch.dict(os.environ, {"ROSE_MODEL": ""}):
            app = self.app()
            app.radio(key="section").set_value("Copilot workspace").run()
            self.assertTrue(app.button(key="ask_agent").disabled)
            self.assertTrue(any("Configure a model" in x.value for x in app.info))

    def test_selected_profile_runs_once_and_rerenders_do_not_reinvoke_it(self):
        client = Mock()
        payload = {"answer": "Eric reviewed the supplied account evidence.", "claims": [], "evidence_refs": ["carddemo.Account"], "unknowns": []}
        client.chat.completions.create.return_value = NS(id="ui-response", choices=[NS(message=NS(content=json.dumps(payload)), finish_reason="stop")], usage=None)
        with patch.dict(os.environ, {"ROSE_MODEL": "example-chat", "ROSE_LLM_COOLDOWN_SECONDS": "5"}), \
             patch("rose_app.agents._new_client", return_value=client):
            app = self.app()
            app.radio(key="section").set_value("Copilot workspace").run()
            app.selectbox(key="agent_role").select("Eric").run()
            app.text_area(key="agent_question").input("Explain the account").run()
            client.chat.completions.create.assert_not_called()
            app.button(key="ask_agent").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Eric · generated answer" == x.value for x in app.subheader))
            self.assertTrue(any("Eric reviewed" in x.value for x in app.text))
            client.chat.completions.create.assert_called_once()
            self.assertIn("You are Eric", client.chat.completions.create.call_args.kwargs["messages"][0]["content"])
            app.run()
            app.button(key="ask_agent").click().run()
            client.chat.completions.create.assert_called_once()
            self.assertTrue(any("wait" in w.value for w in app.warning))
            app.selectbox(key="agent_role").select("Hegel").run()
            self.assertFalse(any("Eric · generated answer" == x.value for x in app.subheader))
            app.selectbox(key="source_system").select("vault").run()
            self.assertFalse(any("generated answer" in x.value for x in app.subheader))
            client.chat.completions.create.assert_called_once()

    def test_agent_failure_is_actionable_and_not_a_streamlit_exception(self):
        client = Mock(); error = RuntimeError("SECRET provider body"); error.status_code = 403
        client.chat.completions.create.side_effect = error
        with patch.dict(os.environ, {"ROSE_MODEL": "example-chat"}), patch("rose_app.agents._new_client", return_value=client):
            app = self.app()
            app.radio(key="section").set_value("Copilot workspace").run()
            app.button(key="ask_agent").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("cannot query" in x.value for x in app.error))
            self.assertFalse(any("SECRET" in x.value for x in app.error))

    def test_openai_profile_runs_on_click_and_key_is_not_rendered(self):
        client = Mock()
        client.responses.create.return_value = NS(id="resp-ui", status="completed", incomplete_details=None,
            output_text=json.dumps({"answer": "OpenAI Eric reviewed Account", "claims": [], "evidence_refs": ["carddemo.Account"]}), usage=None)
        with patch.dict(os.environ, {"ROSE_PROVIDER": "openai", "OPENAI_API_KEY": "test-only-secret", "OPENAI_MODEL": "gpt-4.1-mini"}), \
             patch("rose_app.agents._new_client", return_value=client):
            app = self.app()
            app.radio(key="section").set_value("Copilot workspace").run()
            app.selectbox(key="agent_role").select("Eric").run()
            self.assertFalse(app.button(key="ask_agent").disabled)
            self.assertTrue(any("OpenAI model" in x.value for x in app.caption))
            client.responses.create.assert_not_called()
            app.button(key="ask_agent").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("OpenAI Eric" in x.value for x in app.text))
            self.assertNotIn("test-only-secret", str(app))
            client.responses.create.assert_called_once()
            app.run()
            client.responses.create.assert_called_once()


if __name__ == "__main__":
    unittest.main()

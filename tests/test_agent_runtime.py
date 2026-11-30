"""Agent boundaries, prompt fidelity and failure handling without platform dependencies."""
from copy import deepcopy
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from rose_app.agents import (AgentError, MAX_CONTEXT_CHARS, ModelSettings,
                             model_settings, prepare_request, run_agent)
from rose_app.catalog import AGENTS, agent_profile, load_dataset


def completion(content, finish_reason="stop"):
    return NS(id="response-test", choices=[NS(message=NS(content=content), finish_reason=finish_reason)],
              usage=NS(prompt_tokens=200, completion_tokens=40, total_tokens=240))


class AgentRuntimeTests(unittest.TestCase):
    def request(self, key="carddemo", role="Peter", question="Explain the account and interest effects"):
        ds = load_dataset(key)
        settings = ModelSettings("example-model")
        req = prepare_request(ds, question, [ds.model["objects"][0]["id"]], role, settings)
        return req, settings

    def test_model_configuration_is_optional_bounded_and_not_a_url(self):
        self.assertIsNone(model_settings({}))
        self.assertEqual("gateway", model_settings({"ROSE_MODEL": "system.ai.example"}).api)
        self.assertEqual("serving", model_settings({"ROSE_MODEL": "example-endpoint"}).api)
        self.assertEqual("serving", model_settings({"ROSE_MODEL": "system.ai.example", "ROSE_MODEL_API": "serving"}).api)
        for env in ({"ROSE_MODEL": "https://outside.example"}, {"ROSE_MODEL": "a", "ROSE_MODEL_API": "other"},
                    {"ROSE_MODEL": "a", "ROSE_MAX_OUTPUT_TOKENS": "99999"},
                    {"ROSE_MODEL": "a", "ROSE_MODEL_TIMEOUT_SECONDS": "secret"}):
            with self.assertRaises(AgentError): model_settings(env)

    def test_openai_selection_defaults_and_databricks_precedence(self):
        config = model_settings({"OPENAI_API_KEY": "test-only-secret"})
        self.assertEqual(("openai", "responses", "gpt-4.1-mini"), (config.provider, config.api, config.model))
        self.assertNotIn("test-only-secret", repr(config))
        both = {"OPENAI_API_KEY": "test-only-secret", "ROSE_MODEL": "db-model", "OPENAI_MODEL": "custom-model"}
        self.assertEqual("databricks", model_settings(both).provider)
        self.assertEqual("custom-model", model_settings({**both, "ROSE_PROVIDER": "openai"}).model)
        for env in ({"ROSE_PROVIDER": "other"}, {"ROSE_PROVIDER": "openai"},
                    {"OPENAI_MODEL": "gpt-4.1-mini"},
                    {"OPENAI_API_KEY": "test-only-secret", "OPENAI_MODEL": "https://outside.example"}):
            with self.assertRaises(AgentError): model_settings(env)

    def test_provider_changes_hide_a_previous_answer(self):
        ds = load_dataset("carddemo")
        one = prepare_request(ds, "Explain Account", ["carddemo.Account"], "Eric", ModelSettings("same-model"))
        two = prepare_request(ds, "Explain Account", ["carddemo.Account"], "Eric", ModelSettings("same-model", provider="openai"))
        self.assertNotEqual(one["fingerprint"], two["fingerprint"])

    def test_openai_responses_are_bounded_stateless_and_normalize_usage(self):
        ds = load_dataset("carddemo")
        settings = ModelSettings("gpt-4.1-mini", "responses", provider="openai")
        req = prepare_request(ds, "Explain Account", ["carddemo.Account"], "Eric", settings)
        client = Mock()
        client.responses.create.return_value = NS(id="resp-test", status="incomplete", incomplete_details=NS(reason="max_output_tokens"),
            output_text=json.dumps({"answer": "Account evidence", "claims": [], "evidence_refs": ["carddemo.Account"]}),
            usage=NS(input_tokens=200, output_tokens=40, total_tokens=240))
        result = run_agent(req, settings, lambda _: client)
        client.responses.create.assert_called_once_with(model="gpt-4.1-mini", input=req["messages"], max_output_tokens=1536, store=False)
        client.chat.completions.create.assert_not_called()
        self.assertEqual("openai-llm-profile", result["execution_mode"])
        self.assertEqual("length", result["finish_reason"])
        self.assertEqual({"prompt_tokens": 200, "completion_tokens": 40, "total_tokens": 240}, result["usage"])
        self.assertTrue(any("output-token limit" in w for w in result["warnings"]))
        for text, status in (("", "completed"), ("", "failed")):
            client.responses.create.return_value = NS(output_text=text, status=status)
            with self.assertRaises(AgentError): run_agent(req, settings, lambda _: client)

    def test_openai_errors_are_sanitized_and_not_retried(self):
        req, _ = self.request()
        settings = ModelSettings("gpt-4.1-mini", "responses", provider="openai")
        for status, expected in ((401, "OPENAI_API_KEY"), (403, "permissions"), (404, "not found"), (429, "billing"), (500, "failed")):
            client = Mock(); error = RuntimeError("SECRET provider-body"); error.status_code = status
            client.responses.create.side_effect = error
            with self.assertRaises(AgentError) as caught: run_agent(req, settings, lambda _: client)
            self.assertIn(expected, str(caught.exception))
            self.assertNotIn("SECRET", str(caught.exception))
            client.responses.create.assert_called_once(); client.close.assert_called_once()

    def test_every_profile_is_loaded_exactly_into_a_bounded_read_only_prompt(self):
        for key in ("carddemo", "vault"):
            for role in AGENTS:
                with self.subTest(key=key, role=role):
                    req, _ = self.request(key, role)
                    system = req["messages"][0]["content"]
                    self.assertIn(agent_profile(role).split("---", 2)[2].strip(), system)
                    self.assertIn("No tools, filesystem access", system)
                    self.assertNotIn("tools: [", system)
                    self.assertEqual([], req["context"]["tools_available"])
                    self.assertLessEqual(len(json.dumps(req["context"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))), MAX_CONTEXT_CHARS)
                    self.assertTrue(all(a["id"].startswith("carddemo.") == (key == "carddemo") for a in req["context"]["annotations"]))
                    self.assertTrue(all(req["source"]["commit"] in e["permalink"] for a in req["context"]["annotations"] for e in a["evidence"]))

    def test_runtime_context_preserves_historical_defects_and_no_execution_claim(self):
        req, _ = self.request(question="interest_account final account")
        runtime = req["context"]["recorded_runtime"]
        self.assertEqual(20, runtime["total"])
        self.assertIn("interest-final-account-not-updated", [c["id"] for c in runtime["cases"]])
        self.assertIn("historical", req["messages"][0]["content"])
        self.assertTrue(any("properties" in a for a in req["context"]["annotations"]))
        vault, _ = self.request("vault")
        self.assertIsNone(vault["context"]["recorded_runtime"])

    def test_missing_question_concepts_and_cross_dataset_ids_fail_before_inference(self):
        ds = load_dataset("carddemo"); settings = ModelSettings("example")
        for question, selected in ((" ", ["carddemo.Account"]), ("Explain", []), ("Explain", ["object.account"])):
            with self.assertRaises((ValueError, AgentError)):
                prepare_request(ds, question, selected, "Eric", settings)

    def test_question_and_profile_changes_invalidate_the_answer_fingerprint(self):
        one, _ = self.request(role="Eric")
        two, _ = self.request(role="Peter")
        three, _ = self.request(role="Eric", question="Different question")
        self.assertNotEqual(one["fingerprint"], two["fingerprint"])
        self.assertNotEqual(one["fingerprint"], three["fingerprint"])
        self.assertNotEqual(one["profile_sha256"], two["profile_sha256"])

    def test_one_call_contains_role_and_context_and_produces_a_real_run_record(self):
        req, settings = self.request(role="Eric")
        identifier = req["context"]["annotations"][0]["id"]
        payload = {"answer": "Review this evidence", "claims": [{"text": "A claim", "classification": "inferred", "evidence_refs": [identifier]}],
                   "evidence_refs": [identifier], "unknowns": [], "verdict": "revise"}
        original = deepcopy(req)
        client = Mock(); client.chat.completions.create.return_value = completion(json.dumps(payload))
        result = run_agent(req, settings, lambda _: client)
        client.chat.completions.create.assert_called_once_with(model="example-model", messages=req["messages"], max_tokens=1536, stream=False)
        client.close.assert_called_once()
        self.assertEqual(original, req)
        self.assertEqual("Eric", result["agent"])
        self.assertFalse(result["live_copilot"])
        self.assertEqual("databricks-llm-profile", result["execution_mode"])
        self.assertEqual(240, result["usage"]["total_tokens"])
        self.assertEqual([identifier], result["structured"]["evidence_refs"])
        self.assertEqual([], result["warnings"])

    def test_hallucinated_evidence_ids_are_flagged_without_becoming_links(self):
        req, settings = self.request()
        client = Mock(); client.chat.completions.create.return_value = completion(json.dumps({
            "answer": "An unsupported claim", "claims": [{"text": "claim", "classification": "observed", "evidence_refs": ["invented.id"]}],
            "evidence_refs": ["invented.id"]}))
        result = run_agent(req, settings, lambda _: client)
        self.assertEqual([], result["valid_evidence_refs"])
        self.assertTrue(any("outside" in w for w in result["warnings"]))
        self.assertTrue(any("lacks" in w for w in result["warnings"]))

    def test_unstructured_or_truncated_answers_do_not_claim_validation(self):
        req, settings = self.request(); client = Mock()
        client.chat.completions.create.return_value = completion("Plain answer", "length")
        result = run_agent(req, settings, lambda _: client)
        self.assertEqual("Plain answer", result["answer"])
        self.assertIsNone(result["structured"])
        self.assertEqual(2, len(result["warnings"]))
        client.chat.completions.create.return_value = completion(None)
        with self.assertRaisesRegex(AgentError, "no text answer"):
            run_agent(req, settings, lambda _: client)

    def test_malformed_model_fields_are_flagged_without_crashing(self):
        req, settings = self.request(); client = Mock()
        client.chat.completions.create.return_value = completion(json.dumps({
            "answer": "Review needed", "claims": [{"text": "claim", "classification": [], "evidence_refs": [{}]}],
            "evidence_refs": [[], {}]}))
        result = run_agent(req, settings, lambda _: client)
        self.assertEqual([], result["valid_evidence_refs"])
        self.assertTrue(result["warnings"])

    def test_provider_errors_and_credentials_are_not_exposed_or_retried(self):
        req, settings = self.request()
        for status, expected in ((403, "cannot query"), (404, "not found"), (429, "quota"), (500, "failed")):
            client = Mock(); error = RuntimeError("SECRET-token provider-body user-question"); error.status_code = status
            client.chat.completions.create.side_effect = error
            with self.assertRaises(AgentError) as caught:
                run_agent(req, settings, lambda _: client)
            self.assertIn(expected, str(caught.exception))
            self.assertNotIn("SECRET", str(caught.exception))
            client.chat.completions.create.assert_called_once(); client.close.assert_called_once()
        client = Mock(); client.chat.completions.create.side_effect = TimeoutError("SECRET")
        with self.assertRaisesRegex(AgentError, "timed out"):
            run_agent(req, settings, lambda _: client)


if __name__ == "__main__":
    unittest.main()

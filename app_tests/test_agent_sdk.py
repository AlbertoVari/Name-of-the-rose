"""Installed Databricks SDK over a fake HTTP transport; no live model or secrets."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import httpx
from openai import OpenAI
from streamlit import config as streamlit_config
from streamlit.runtime.secrets import Secrets
from databricks_openai.utils.clients import BearerAuth

from rose_app.agents import AgentError, ModelSettings, prepare_request, run_agent
from rose_app.catalog import load_dataset
from rose_app.ui import configured_model


class DatabricksAdapterTests(unittest.TestCase):
    def invoke(self, model, api, status=200):
        requests = []

        def respond(request):
            requests.append(request)
            content = {"answer": "Adapter test response", "claims": [], "evidence_refs": ["carddemo.Account"], "unknowns": []}
            payload = {"id": "sdk-response", "object": "chat.completion", "created": 0, "model": model,
                       "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(content)}}],
                       "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20}}
            return httpx.Response(status, json=payload if status == 200 else {"error": {"message": "SECRET provider body", "type": "permission_error", "code": "DENIED"}})

        config = NS(host="https://workspace.example", authenticate=lambda: {"Authorization": "Bearer test-only-oauth"})
        transport = httpx.MockTransport(respond)
        ds = load_dataset("carddemo"); settings = ModelSettings(model, api)
        req = prepare_request(ds, "Explain Account", ["carddemo.Account"], "Peter", settings)
        with patch("databricks_openai.utils.clients.WorkspaceClient", return_value=NS(config=config)), \
             patch("databricks_openai.utils.clients._get_authorized_http_client", side_effect=lambda *args, **kwargs: httpx.Client(transport=transport, auth=BearerAuth(config.authenticate))):
            if status == 200:
                result = run_agent(req, settings)
                self.assertEqual("Adapter test response", result["answer"])
            else:
                with self.assertRaises(AgentError) as caught: run_agent(req, settings)
                self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(1, len(requests))  # Includes error paths: SDK retries are off.
        request = requests[0]
        self.assertEqual("Bearer test-only-oauth", request.headers["Authorization"])
        body = json.loads(request.content)
        self.assertEqual(model, body["model"])
        self.assertNotIn("tools", body)
        self.assertNotIn("test-only-oauth", body["messages"][0]["content"])
        expected_path = "/ai-gateway/mlflow/v1/chat/completions" if api == "gateway" else "/serving-endpoints/chat/completions"
        self.assertEqual(expected_path, request.url.path)

    def test_serving_endpoint_uses_oauth_and_chat_completions(self):
        self.invoke("example-chat-endpoint", "serving")

    def test_unity_gateway_model_service_uses_the_gateway_route(self):
        self.invoke("system.ai.example-chat", "gateway")

    def test_forbidden_response_is_sanitized_and_not_retried(self):
        self.invoke("example-chat-endpoint", "serving", 403)


class OpenAIAdapterTests(unittest.TestCase):
    def invoke(self, status=200, empty=False):
        requests = []
        def respond(request):
            requests.append(request)
            text = json.dumps({"answer": "OpenAI adapter answer", "claims": [], "evidence_refs": ["carddemo.Account"]})
            payload = {"id": "resp-sdk", "object": "response", "created_at": 0, "status": "completed", "model": "gpt-4.1-mini",
                       "output": [{"id": "msg-sdk", "type": "message", "role": "assistant", "status": "completed",
                                   "content": [{"type": "output_text", "text": "" if empty else text, "annotations": []}]}],
                       "usage": {"input_tokens": 12, "output_tokens": 8, "total_tokens": 20}}
            return httpx.Response(status, json=payload if status == 200 else {"error": {"message": "SECRET provider body", "type": "test_error", "code": "DENIED"}})
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            path = Path(folder) / "secrets.toml"
            path.write_text('ROSE_PROVIDER = "openai"\nOPENAI_API_KEY = "test-only-secret"\nOPENAI_MODEL = "gpt-4.1-mini"\n')
            secrets = Secrets()
            get_option = streamlit_config.get_option
            with patch("streamlit.runtime.secrets.config.get_option", side_effect=lambda name: [str(path)] if name == "secrets.files" else get_option(name)), \
                 patch("rose_app.ui.st.secrets", secrets):
                settings = configured_model()  # Exercise real Streamlit root-secret export.
            self.assertEqual("openai", settings.provider)
            self.assertEqual("test-only-secret", os.environ["OPENAI_API_KEY"])
            os.environ["OPENAI_BASE_URL"] = "https://outside.example/v1"
            req = prepare_request(load_dataset("carddemo"), "Explain Account", ["carddemo.Account"], "Eric", settings)
            def client_factory(**kwargs):
                self.assertEqual(0, kwargs["max_retries"])
                return OpenAI(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(respond)))
            with patch("openai.OpenAI", side_effect=client_factory):
                if status == 200 and not empty:
                    result = run_agent(req, settings)
                    self.assertEqual("OpenAI adapter answer", result["answer"])
                    self.assertEqual(20, result["usage"]["total_tokens"])
                    self.assertNotIn("test-only-secret", json.dumps(result))
                else:
                    with self.assertRaises(AgentError) as caught: run_agent(req, settings)
                    self.assertNotIn("SECRET", str(caught.exception))
            secrets._reset()  # Clear exported test values before restoring the environment.
        self.assertEqual(1, len(requests))
        self.assertEqual("api.openai.com", requests[0].url.host)
        self.assertEqual("/v1/responses", requests[0].url.path)
        self.assertEqual("Bearer test-only-secret", requests[0].headers["Authorization"])
        body = json.loads(requests[0].content)
        self.assertFalse(body["store"])
        self.assertEqual(1536, body["max_output_tokens"])
        self.assertIn("You are Eric", body["input"][0]["content"])
        self.assertNotIn("tools", body)
        self.assertNotIn("test-only-secret", json.dumps(body))

    def test_streamlit_secrets_authenticate_a_real_sdk_response(self):
        self.invoke()

    def test_authentication_failure_is_sanitized_without_retries(self):
        self.invoke(401)

    def test_quota_failure_is_sanitized_without_retries(self):
        self.invoke(429)

    def test_empty_response_is_not_presented_as_an_answer(self):
        self.invoke(empty=True)


if __name__ == "__main__":
    unittest.main()

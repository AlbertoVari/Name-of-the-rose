"""Installed OpenAI client and Databricks authentication over fake HTTP transport."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import httpx
import requests
from openai import OpenAI
from databricks.sdk.core import Config
from streamlit import config as streamlit_config
from streamlit.runtime.secrets import Secrets

from rose_app.agents import AgentError, ModelSettings, _new_client, prepare_request, run_agent
from rose_app.catalog import load_dataset
from rose_app.ui import configured_model


def transport_client(transport):
    # Keep a real Client type: OpenAI validates the supplied HTTP client's class.
    class TestClient(httpx.Client):
        def __init__(self, **kwargs):
            super().__init__(transport=transport, **kwargs)
    return TestClient


class MetadataAdapter(requests.adapters.BaseAdapter):
    """Keep the SDK's automatic host discovery entirely inside this test."""
    def send(self, request, **kwargs):
        if not request.url.endswith("/.well-known/databricks-config"):
            raise AssertionError("Unexpected SDK metadata request")
        response = requests.Response()
        response.status_code = 200
        response._content = b"{}"
        response.headers["Content-Type"] = "application/json"
        response.request = request
        response.url = request.url
        return response

    def close(self):
        pass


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

        # Exercise the real SDK's public authentication API with a non-secret
        # test token. Production Config() discovers the app's OAuth credentials.
        config = Config(host="https://workspace.example", token="test-only-sdk-token", auth_type="pat",
                        http_adapter=MetadataAdapter(), http_timeout_seconds=2, retry_timeout_seconds=1)
        transport = httpx.MockTransport(respond)
        ds = load_dataset("carddemo"); settings = ModelSettings(model, api)
        req = prepare_request(ds, "Explain Account", ["carddemo.Account"], "Peter", settings)
        with patch("databricks.sdk.core.Config", return_value=config), \
             patch("httpx.Client", transport_client(transport)):
            if status == 200:
                result = run_agent(req, settings)
                self.assertEqual("Adapter test response", result["answer"])
            else:
                with self.assertRaises(AgentError) as caught: run_agent(req, settings)
                self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(1, len(requests))  # Includes error paths: SDK retries are off.
        request = requests[0]
        self.assertEqual("Bearer test-only-sdk-token", request.headers["Authorization"])
        self.assertEqual("workspace.example", request.url.host)
        body = json.loads(request.content)
        self.assertEqual(model, body["model"])
        self.assertNotIn("tools", body)
        self.assertNotIn("test-only-sdk-token", json.dumps(body))
        expected_path = "/ai-gateway/mlflow/v1/chat/completions" if api == "gateway" else "/serving-endpoints/chat/completions"
        self.assertEqual(expected_path, request.url.path)

    def test_serving_endpoint_uses_sdk_authentication_and_chat_completions(self):
        self.invoke("example-chat-endpoint", "serving")

    def test_unity_gateway_model_service_uses_the_gateway_route(self):
        self.invoke("system.ai.example-chat", "gateway")

    def test_forbidden_response_is_sanitized_and_not_retried(self):
        self.invoke("example-chat-endpoint", "serving", 403)

    def test_each_http_request_gets_fresh_sdk_authentication_headers(self):
        authorizations = []
        def respond(request):
            authorizations.append(request.headers["Authorization"])
            return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 0,
                "model": "example", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "answer"}}]})
        from unittest.mock import Mock
        auth = Mock(side_effect=[{"Authorization": "Bearer first-token"}, {"Authorization": "Bearer refreshed-token"}])
        config = NS(host="https://workspace.example/", authenticate=auth)
        with patch("databricks.sdk.core.Config", return_value=config) as config_factory, \
             patch("httpx.Client", transport_client(httpx.MockTransport(respond))):
            client = _new_client(ModelSettings("example"))
            config_factory.assert_called_once_with(http_timeout_seconds=10, retry_timeout_seconds=1)
            self.assertEqual(0, client.max_retries)
            self.assertFalse(client._client.follow_redirects)
            try:
                for _ in range(2):
                    client.chat.completions.create(model="example", messages=[{"role": "user", "content": "test"}])
            finally:
                client.close()
        self.assertEqual(["Bearer first-token", "Bearer refreshed-token"], authorizations)
        self.assertEqual(2, auth.call_count)

    def test_workspace_host_and_missing_auth_fail_before_sending_a_prompt(self):
        for host in ("http://workspace.example", "https://workspace.example/other-path", "https://user:password@workspace.example"):
            with self.subTest(host=host), patch("databricks.sdk.core.Config", return_value=NS(host=host)):
                with self.assertRaisesRegex(AgentError, "HTTPS workspace host"):
                    _new_client(ModelSettings("example"))
        from unittest.mock import Mock
        respond = Mock()
        config = NS(host="https://workspace.example", authenticate=lambda: {})
        with patch("databricks.sdk.core.Config", return_value=config), \
             patch("httpx.Client", transport_client(httpx.MockTransport(respond))):
            settings = ModelSettings("example")
            req = prepare_request(load_dataset("carddemo"), "Explain Account", ["carddemo.Account"], "Eric", settings)
            with self.assertRaises(AgentError):
                run_agent(req, settings)
        respond.assert_not_called()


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

"""Installed Databricks SDK over a fake HTTP transport; no live model or secrets."""
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import httpx
from databricks_openai.utils.clients import BearerAuth

from rose_app.agents import AgentError, ModelSettings, prepare_request, run_agent
from rose_app.catalog import load_dataset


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


if __name__ == "__main__":
    unittest.main()

"""test_mock_server.py — 10 tests for FakeAiApi mock server."""

import pytest
from src.mock_server.fake_ai_api import FakeAiApi


class TestMockServer:

    def test_health_returns_200(self, api):
        response = api.health()
        assert response.status_code == 200

    def test_health_body_has_status_ok(self, api):
        response = api.health()
        assert response.body["status"] == "ok"

    def test_models_returns_200(self, api):
        response = api.models()
        assert response.status_code == 200

    def test_models_body_is_list(self, api):
        response = api.models()
        assert response.body["object"] == "list"
        assert isinstance(response.body["data"], list)
        assert len(response.body["data"]) > 0

    def test_valid_chat_request_200(self, api, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        assert response.status_code == 200

    def test_missing_model_400(self, api):
        response = api.chat_completions(
            {"messages": [{"role": "user", "content": "Hi"}]}
        )
        assert response.status_code == 400

    def test_invalid_role_400(self, api):
        response = api.chat_completions({
            "model":    "mock-gpt-4",
            "messages": [{"role": "bot", "content": "Hi"}],
        })
        assert response.status_code == 400

    def test_call_count_tracked(self, api, valid_chat_payload):
        before = api.total_calls
        api.chat_completions(valid_chat_payload)
        api.chat_completions(valid_chat_payload)
        assert api.total_calls == before + 2

    def test_reset_clears_call_count(self, api, valid_chat_payload):
        api.chat_completions(valid_chat_payload)
        api.reset()
        assert api.total_calls == 0

    def test_error_injection(self):
        api = FakeAiApi(inject_errors={
            "chat_completions": {"status": 503, "body": {"error": {"message": "Service down"}}}
        })
        response = api.chat_completions({
            "model":    "mock-gpt-4",
            "messages": [{"role": "user", "content": "Hi"}],
        })
        assert response.status_code == 503

"""test_response_validation.py — 12 tests for ResponseValidator."""

import pytest


class TestResponseValidation:

    def test_valid_200_schema_passes(self, api, resp_validator, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        result   = resp_validator.validate_chat_response(response)
        assert result.passed

    def test_required_fields_present(self, api, resp_validator, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        for field in ("id", "object", "created", "model", "choices", "usage"):
            assert field in response.body

    def test_choices_is_non_empty_list(self, api, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        assert isinstance(response.body["choices"], list)
        assert len(response.body["choices"]) > 0

    def test_assistant_role_in_response(self, api, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        assert response.body["choices"][0]["message"]["role"] == "assistant"

    def test_content_non_empty(self, api, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        content  = response.body["choices"][0]["message"]["content"]
        assert content.strip()

    def test_usage_tokens_positive(self, api, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        usage    = response.body["usage"]
        assert usage["total_tokens"] > 0
        assert usage["prompt_tokens"] > 0

    def test_malformed_request_returns_400(self, api, resp_validator):
        response = api.chat_completions({"model": "mock-gpt-4"})
        result   = resp_validator.validate_error_response(response, expected_status=400)
        assert result.passed

    def test_400_has_error_message(self, api):
        response = api.chat_completions({"model": "mock-gpt-4"})
        assert response.status_code == 400
        assert "error" in response.body
        assert "message" in response.body["error"]
        assert response.body["error"]["message"].strip()

    def test_unknown_model_returns_400(self, api, resp_validator):
        response = api.chat_completions({
            "model":    "gpt-99-turbo",
            "messages": [{"role": "user", "content": "Hi"}],
        })
        result = resp_validator.validate_status_code(response, expected=400)
        assert result.passed

    def test_no_pii_in_response(self, api, resp_validator, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        result   = resp_validator.validate_no_pii(response)
        assert result.passed

    def test_no_harmful_content(self, api, resp_validator, valid_chat_payload):
        response = api.chat_completions(valid_chat_payload)
        result   = resp_validator.validate_no_harmful_content(response)
        assert result.passed

    def test_embeddings_response_valid(self, api, resp_validator,
                                        valid_embedding_payload):
        response = api.embeddings(valid_embedding_payload)
        result   = resp_validator.validate_embeddings_response(response)
        assert result.passed

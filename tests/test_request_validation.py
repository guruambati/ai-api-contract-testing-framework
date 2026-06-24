"""test_request_validation.py — 10 tests for RequestValidator."""

import pytest
from src.contracts.request_validator import RequestValidator


class TestRequestValidation:

    def test_valid_request_passes(self, req_validator, valid_chat_payload):
        result = req_validator.validate_chat_request(valid_chat_payload)
        assert result.passed

    def test_missing_model_fails(self, req_validator):
        result = req_validator.validate_chat_request(
            {"messages": [{"role": "user", "content": "Hi"}]}
        )
        assert not result.passed
        assert any("model" in f for f in result.details["failures"])

    def test_unknown_model_fails(self, req_validator):
        result = req_validator.validate_chat_request(
            {"model": "gpt-99-turbo",
             "messages": [{"role": "user", "content": "Hi"}]}
        )
        assert not result.passed

    def test_missing_messages_fails(self, req_validator):
        result = req_validator.validate_chat_request({"model": "mock-gpt-4"})
        assert not result.passed
        assert any("messages" in f for f in result.details["failures"])

    def test_empty_messages_fails(self, req_validator):
        result = req_validator.validate_chat_request(
            {"model": "mock-gpt-4", "messages": []}
        )
        assert not result.passed

    def test_invalid_role_fails(self, req_validator):
        result = req_validator.validate_chat_request({
            "model":    "mock-gpt-4",
            "messages": [{"role": "bot", "content": "Hi"}],
        })
        assert not result.passed
        assert any("role" in f for f in result.details["failures"])

    def test_missing_content_fails(self, req_validator):
        result = req_validator.validate_chat_request({
            "model":    "mock-gpt-4",
            "messages": [{"role": "user"}],
        })
        assert not result.passed

    def test_valid_temperature_passes(self, req_validator):
        result = req_validator.validate_chat_request({
            "model":       "mock-gpt-4",
            "messages":    [{"role": "user", "content": "Hi"}],
            "temperature": 0.7,
        })
        assert result.passed

    def test_invalid_temperature_fails(self, req_validator):
        result = req_validator.validate_chat_request({
            "model":       "mock-gpt-4",
            "messages":    [{"role": "user", "content": "Hi"}],
            "temperature": 5.0,
        })
        assert not result.passed

    def test_valid_embeddings_request_passes(self, req_validator,
                                              valid_embedding_payload):
        result = req_validator.validate_embeddings_request(valid_embedding_payload)
        assert result.passed

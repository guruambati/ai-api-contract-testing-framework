"""test_retry.py — 10 tests for ContractRunner retry + rate-limit logic."""

import pytest
from src.mock_server.fake_ai_api import FakeAiApi, ApiResponse
from src.runner.contract_runner  import ContractRunner


class TestRetry:

    def test_success_on_first_attempt(self, runner, valid_chat_payload):
        response = runner.call_with_retry(
            runner._api.chat_completions, valid_chat_payload
        )
        assert response.status_code == 200

    def test_retries_on_transient_500(self):
        """API fails twice with 500 then succeeds on 3rd call."""
        call_n = {"n": 0}

        def flaky_fn(payload):
            call_n["n"] += 1
            if call_n["n"] < 3:
                return ApiResponse(status_code=500,
                                   body={"error": {"message": "Server error"}})
            return ApiResponse(status_code=200,
                               body={"choices": [{"message": {"content": "ok"},
                                                  "finish_reason": "stop"}],
                                     "id": "x", "object": "chat.completion",
                                     "created": 0, "model": "m",
                                     "usage": {"prompt_tokens": 1,
                                               "completion_tokens": 1,
                                               "total_tokens": 2}})

        api    = FakeAiApi()
        runner = ContractRunner(api=api, max_retries=3, retry_delay_s=0.01)
        result = runner.call_with_retry(flaky_fn, {})
        assert result.status_code == 200
        assert call_n["n"] == 3

    def test_no_retry_on_400(self):
        """400 is a client error — should NOT be retried."""
        call_n = {"n": 0}

        def bad_request_fn(payload):
            call_n["n"] += 1
            return ApiResponse(status_code=400,
                               body={"error": {"message": "Bad request"}})

        api    = FakeAiApi()
        runner = ContractRunner(api=api, max_retries=3, retry_delay_s=0.01)
        result = runner.call_with_retry(bad_request_fn, {})
        assert result.status_code == 400
        assert call_n["n"] == 1   # called exactly once

    def test_exhausted_retries_returns_last_response(self):
        """If all retries return 500, runner returns the last 500."""
        def always_500(payload):
            return ApiResponse(status_code=500,
                               body={"error": {"message": "Always fails"}})

        api    = FakeAiApi()
        runner = ContractRunner(api=api, max_retries=3, retry_delay_s=0.01)
        result = runner.call_with_retry(always_500, {})
        assert result.status_code == 500

    def test_rate_limit_response_has_retry_after(self, rate_limited_api):
        """After exceeding rate limit, 429 must include Retry-After header."""
        responses = []
        for _ in range(6):
            r = rate_limited_api.chat_completions({
                "model":    "mock-gpt-4",
                "messages": [{"role": "user", "content": "Hi"}],
            })
            responses.append(r)

        rate_limited = [r for r in responses if r.status_code == 429]
        assert len(rate_limited) > 0
        for r in rate_limited:
            assert "Retry-After" in r.headers

    def test_retry_on_429_pauses_then_succeeds(self):
        """Simulate rate-limit for first call, then succeed."""
        call_n = {"n": 0}

        def rate_limit_then_ok(payload):
            call_n["n"] += 1
            if call_n["n"] == 1:
                return ApiResponse(status_code=429,
                                   body={"error": {"message": "Rate limit"}},
                                   headers={"Retry-After": "1"})
            return ApiResponse(status_code=200,
                               body={"choices": [{"message": {"content": "ok"},
                                                  "finish_reason": "stop"}],
                                     "id": "y", "object": "chat.completion",
                                     "created": 0, "model": "m",
                                     "usage": {"prompt_tokens": 1,
                                               "completion_tokens": 1,
                                               "total_tokens": 2}})

        api    = FakeAiApi()
        runner = ContractRunner(api=api, max_retries=3,
                                retry_delay_s=0.01,
                                rate_limit_pause_s=0.01)
        result = runner.call_with_retry(rate_limit_then_ok, {})
        assert result.status_code == 200

    def test_burst_returns_multiple_responses(self, runner, valid_chat_payload):
        responses = runner.simulate_rate_limit_burst(
            runner._api.chat_completions, valid_chat_payload, burst_count=3
        )
        assert len(responses) == 3

    def test_rate_limit_validation(self, resp_validator, rate_limited_api):
        """Trigger rate limit and validate the 429 response format."""
        for _ in range(5):
            rate_limited_api.chat_completions({
                "model":    "mock-gpt-4",
                "messages": [{"role": "user", "content": "Hi"}],
            })
        response = rate_limited_api.chat_completions({
            "model":    "mock-gpt-4",
            "messages": [{"role": "user", "content": "Hi"}],
        })
        if response.status_code == 429:
            result = resp_validator.validate_rate_limit_response(response)
            assert result.passed

    def test_suite_runner_aggregates(self, runner, resp_validator, valid_chat_payload):
        from src.contracts.request_validator import ContractResult
        checks = [
            lambda: ContractResult("check_a", True,  "pass"),
            lambda: ContractResult("check_b", True,  "pass"),
            lambda: ContractResult("check_c", False, "fail", severity="ERROR"),
        ]
        suite = runner.run_suite(checks)
        assert suite.total  == 3
        assert suite.passed == 2
        assert suite.failed == 1

    def test_suite_all_passed_flag(self, runner):
        from src.contracts.request_validator import ContractResult
        checks  = [lambda: ContractResult("c", True, "ok")]
        suite   = runner.run_suite(checks)
        assert suite.all_passed is True

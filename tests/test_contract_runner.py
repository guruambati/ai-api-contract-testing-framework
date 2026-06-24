"""test_contract_runner.py — 10 integration tests combining all layers."""

import pytest
from src.contracts.request_validator  import RequestValidator, ContractResult
from src.contracts.response_validator import ResponseValidator
from src.contracts.latency_validator  import LatencyValidator
from src.runner.contract_runner       import ContractRunner, SuiteResult


class TestContractRunner:

    def test_full_happy_path_contract(self, api, resp_validator, valid_chat_payload):
        """Request → Response → all contract checks pass."""
        response = api.chat_completions(valid_chat_payload)
        results  = [
            resp_validator.validate_chat_response(response),
            resp_validator.validate_no_pii(response),
            resp_validator.validate_no_harmful_content(response),
        ]
        assert all(r.passed for r in results)

    def test_suite_result_structure(self, runner):
        checks = [
            lambda: ContractResult("c1", True, "ok"),
            lambda: ContractResult("c2", True, "ok"),
        ]
        suite = runner.run_suite(checks)
        assert isinstance(suite, SuiteResult)
        assert suite.total == 2

    def test_suite_pass_rate_calculation(self, runner):
        checks = [
            lambda: ContractResult("a", True,  "pass"),
            lambda: ContractResult("b", False, "fail", severity="ERROR"),
        ]
        suite = runner.run_suite(checks)
        assert suite.pass_rate == 0.5

    def test_all_passed_true_when_no_failures(self, runner):
        checks = [lambda: ContractResult("c", True, "ok")]
        suite  = runner.run_suite(checks)
        assert suite.all_passed is True

    def test_all_passed_false_when_any_fail(self, runner):
        checks = [
            lambda: ContractResult("a", True,  "ok"),
            lambda: ContractResult("b", False, "fail"),
        ]
        suite = runner.run_suite(checks)
        assert suite.all_passed is False

    def test_exception_in_check_caught(self, runner):
        def bad_check():
            raise RuntimeError("Unexpected crash")
        suite = runner.run_suite([bad_check])
        assert suite.total  == 1
        assert suite.passed == 0
        assert "exception" in suite.results[0].message.lower()

    def test_request_and_response_validation_chain(self, api, req_validator,
                                                    resp_validator,
                                                    valid_chat_payload):
        req_result  = req_validator.validate_chat_request(valid_chat_payload)
        assert req_result.passed

        response     = api.chat_completions(valid_chat_payload)
        resp_result  = resp_validator.validate_chat_response(response)
        assert resp_result.passed

    def test_latency_check_in_suite(self, runner, fast_api, valid_chat_payload):
        lat = LatencyValidator(p99_threshold_ms=500)
        checks = [
            lambda: lat.run(fast_api.chat_completions, valid_chat_payload, n_calls=5)
        ]
        suite = runner.run_suite(checks)
        assert suite.total == 1

    def test_embeddings_full_contract(self, api, req_validator,
                                       resp_validator, valid_embedding_payload):
        req_result  = req_validator.validate_embeddings_request(valid_embedding_payload)
        assert req_result.passed

        response     = api.embeddings(valid_embedding_payload)
        resp_result  = resp_validator.validate_embeddings_response(response)
        assert resp_result.passed
        assert response.body["data"][0]["embedding"]

    def test_error_injection_detected_in_suite(self):
        from src.mock_server.fake_ai_api import FakeAiApi
        api = FakeAiApi(inject_errors={
            "chat_completions": {
                "status": 503,
                "body":   {"error": {"message": "Service unavailable"}}
            }
        })
        resp_v = ResponseValidator()
        payload = {
            "model":    "mock-gpt-4",
            "messages": [{"role": "user", "content": "Hi"}],
        }
        checks = [
            lambda: resp_v.validate_status_code(api.chat_completions(payload), 200)
        ]
        runner = ContractRunner(api=api, max_retries=1, retry_delay_s=0.01)
        suite  = runner.run_suite(checks)
        assert suite.failed == 1

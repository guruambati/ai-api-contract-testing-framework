"""test_latency.py — 10 tests for LatencyValidator."""

import pytest
from src.contracts.latency_validator import LatencyValidator


class TestLatency:

    def test_fast_api_passes_p99(self, fast_api, lat_validator, valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=10)
        assert result.passed

    def test_details_contain_percentiles(self, fast_api, lat_validator,
                                          valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=5)
        for key in ("p50_ms", "p95_ms", "p99_ms", "min_ms", "max_ms", "mean_ms"):
            assert key in result.details

    def test_p99_ge_p95(self, fast_api, lat_validator, valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=10)
        assert result.details["p99_ms"] >= result.details["p95_ms"]

    def test_p95_ge_p50(self, fast_api, lat_validator, valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=10)
        assert result.details["p95_ms"] >= result.details["p50_ms"]

    def test_tight_threshold_fails(self, fast_api, valid_chat_payload):
        # 0ms threshold — impossible to pass
        validator = LatencyValidator(p99_threshold_ms=0,
                                      p95_threshold_ms=0,
                                      p50_threshold_ms=0)
        result = validator.run(fast_api.chat_completions,
                               valid_chat_payload, n_calls=5)
        assert not result.passed

    def test_latencies_non_negative(self, fast_api, lat_validator, valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=5)
        assert result.details["min_ms"] >= 0.0

    def test_n_calls_reflected_in_details(self, fast_api, lat_validator,
                                           valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=7)
        assert result.details["n_calls"] == 7

    def test_zero_n_calls_fails(self, fast_api, lat_validator, valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=0)
        assert not result.passed

    def test_single_call_passes(self, fast_api, valid_chat_payload):
        validator = LatencyValidator(p99_threshold_ms=500)
        result    = validator.run(fast_api.chat_completions,
                                  valid_chat_payload, n_calls=1)
        assert result.passed

    def test_check_name_correct(self, fast_api, lat_validator, valid_chat_payload):
        result = lat_validator.run(fast_api.chat_completions,
                                   valid_chat_payload, n_calls=3)
        assert result.check_name == "api_latency_sla"

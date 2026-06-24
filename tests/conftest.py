"""conftest.py — shared fixtures for API contract tests."""

import pytest
from src.mock_server.fake_ai_api     import FakeAiApi
from src.contracts.request_validator  import RequestValidator
from src.contracts.response_validator import ResponseValidator
from src.contracts.latency_validator  import LatencyValidator
from src.runner.contract_runner       import ContractRunner


VALID_CHAT_PAYLOAD = {
    "model":    "mock-gpt-4",
    "messages": [{"role": "user", "content": "Hello"}],
}

VALID_EMBEDDING_PAYLOAD = {
    "model": "mock-gpt-4",
    "input": "Hello world",
}


@pytest.fixture
def api():
    return FakeAiApi(simulate_latency_ms=5.0)

@pytest.fixture
def fast_api():
    return FakeAiApi(simulate_latency_ms=1.0)

@pytest.fixture
def rate_limited_api():
    """API that triggers rate-limit after 3 calls."""
    return FakeAiApi(simulate_latency_ms=1.0, rate_limit_per_min=3)

@pytest.fixture
def req_validator():
    return RequestValidator()

@pytest.fixture
def resp_validator():
    return ResponseValidator()

@pytest.fixture
def lat_validator():
    return LatencyValidator(p99_threshold_ms=500,
                             p95_threshold_ms=400,
                             p50_threshold_ms=300)

@pytest.fixture
def runner(api):
    return ContractRunner(api=api, max_retries=3, retry_delay_s=0.01)

@pytest.fixture
def valid_chat_payload():
    return dict(VALID_CHAT_PAYLOAD)

@pytest.fixture
def valid_embedding_payload():
    return dict(VALID_EMBEDDING_PAYLOAD)

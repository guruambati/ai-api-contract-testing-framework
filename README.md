# AI API Contract Testing Framework

![CI](https://github.com/guruambati/ai-api-contract-testing-framework/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Type](https://img.shields.io/badge/type-AI%20QA%20Portfolio-purple)

A **contract testing framework** for AI/LLM service APIs. Validates that LLM
endpoints honour their request/response contracts, meet latency SLAs, handle
malformed inputs gracefully, and recover correctly from transient failures.

Built as a portfolio project demonstrating how to apply API contract testing
discipline — normally applied to REST microservices — to AI/LLM endpoints.

---

## Problem This Solves

LLM API providers and internal AI services break contracts in subtle ways:

| Contract Violation | What Breaks | Check |
|---|---|---|
| Missing required response field | Frontend crashes on `KeyError` | `ResponseSchemaCheck` |
| Wrong status code on bad input | Client retries instead of failing fast | `StatusCodeCheck` |
| Latency spike beyond SLA | User-facing timeout | `LatencyCheck` |
| No error message on 4xx | Client can't diagnose the problem | `ErrorBodyCheck` |
| Rate limit not enforced | Resource exhaustion in production | `RateLimitCheck` |
| No retry-after header | Client hammers server on 429 | `RetryBehaviourCheck` |
| Schema drift between versions | Silent breakage after deploy | `SchemaRegressionCheck` |

---

## Architecture

```mermaid
flowchart TD
    A[Test Suite] --> B[ContractRunner]
    B --> C[FakeAiApi\nmock server]
    B --> D[RequestValidator\nschema + fields]
    B --> E[ResponseValidator\nstatus + body + schema]
    B --> F[LatencyValidator\nP99 SLA]
    C --> G[/v1/chat/completions]
    C --> H[/v1/embeddings]
    C --> I[/health]
    D & E & F --> J[ContractResult list]
    J --> K[Pass / Fail report]
```

---

## Folder Structure

```
ai-api-contract-testing-framework/
├── .github/workflows/ci.yml
├── docs/
│   ├── interview-notes.md
│   └── resume-bullets.md
├── src/
│   ├── contracts/
│   │   ├── request_validator.py    # Field presence, types, enum values
│   │   ├── response_validator.py   # Status codes, body schema, error format
│   │   └── latency_validator.py    # P50/P95/P99 SLA gates
│   ├── mock_server/
│   │   └── fake_ai_api.py          # Full in-process mock — no real API key
│   └── runner/
│       └── contract_runner.py      # Retry logic, rate-limit simulation, suite runner
├── tests/
│   ├── conftest.py
│   ├── test_request_validation.py  # 10 tests
│   ├── test_response_validation.py # 12 tests
│   ├── test_latency.py             # 10 tests
│   ├── test_mock_server.py         # 10 tests
│   ├── test_retry.py               # 10 tests
│   └── test_contract_runner.py     # 10 tests
└── requirements.txt
```

---

## Setup

```bash
git clone https://github.com/guruambati/ai-api-contract-testing-framework.git
cd ai-api-contract-testing-framework
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## Run Tests

```bash
pytest
pytest --cov=src --cov-report=term-missing
pytest tests/test_retry.py -v
```

---

## Quick Example

```python
from src.mock_server.fake_ai_api import FakeAiApi
from src.contracts.response_validator import ResponseValidator
from src.contracts.latency_validator import LatencyValidator

api = FakeAiApi()

# Valid request
resp = api.chat_completions({
    "model":    "mock-gpt-4",
    "messages": [{"role": "user", "content": "Hello"}]
})

# Validate response contract
result = ResponseValidator().validate_chat_response(resp)
assert result.passed

# Validate latency SLA
lat = LatencyValidator(p99_threshold_ms=500)
result = lat.run(api.chat_completions,
                 {"model": "mock-gpt-4",
                  "messages": [{"role": "user", "content": "Hi"}]},
                 n_calls=20)
assert result.passed
```

---

## Sample Test Output

```
tests/test_request_validation.py::TestRequestValidation::test_valid_request_passes       PASSED
tests/test_request_validation.py::TestRequestValidation::test_missing_model_fails        PASSED
tests/test_response_validation.py::TestResponseValidation::test_200_schema_valid         PASSED
tests/test_response_validation.py::TestResponseValidation::test_malformed_request_400    PASSED
tests/test_latency.py::TestLatency::test_fast_api_passes_p99                            PASSED
tests/test_retry.py::TestRetry::test_succeeds_after_transient_failure                   PASSED
tests/test_retry.py::TestRetry::test_exhausted_retries_raises                           PASSED

========== 62 passed in 0.88s ==========
```

---

## Tech Stack

Python 3.11 · pytest · dataclasses · time · json · GitHub Actions CI

No real LLM API key required — FakeAiApi provides a full in-process mock.

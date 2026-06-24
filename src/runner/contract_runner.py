"""
contract_runner.py
==================
ContractRunner — executes a suite of contract checks against an API,
with built-in retry logic and rate-limit simulation.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from src.contracts.request_validator import ContractResult
from src.mock_server.fake_ai_api import ApiResponse, FakeAiApi


class RetryableError(Exception):
    """Raised by the runner to signal a retryable transient failure."""


@dataclass
class SuiteResult:
    """Aggregated result of a full contract test run."""
    total:   int
    passed:  int
    failed:  int
    results: list[ContractResult]

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def all_passed(self) -> bool:
        return self.failed == 0


class ContractRunner:
    """
    Executes API contract checks with:
      - Configurable retry on transient failures
      - Exponential back-off between retries
      - Rate-limit detection and pause
      - Full result aggregation

    Usage:
        runner = ContractRunner(api=FakeAiApi(), max_retries=3)
        result = runner.call_with_retry(
            api.chat_completions,
            {"model": "mock-gpt-4",
             "messages": [{"role": "user", "content": "Hi"}]}
        )
    """

    def __init__(self, api: FakeAiApi,
                 max_retries: int = 3,
                 retry_delay_s: float = 0.05,
                 rate_limit_pause_s: float = 0.1):
        self._api               = api
        self.max_retries        = max_retries
        self.retry_delay_s      = retry_delay_s
        self.rate_limit_pause_s = rate_limit_pause_s

    # ── Call with retry ───────────────────────────────────────

    def call_with_retry(self, api_fn: Callable[..., ApiResponse],
                        payload: dict,
                        retryable_statuses: tuple = (429, 500, 502, 503)
                        ) -> ApiResponse:
        """
        Call api_fn(payload) with exponential back-off retry.

        Retries on:
          - HTTP 429 (rate limit) — pauses before retry
          - HTTP 5xx (transient server error)

        Does NOT retry on:
          - HTTP 4xx other than 429 (client errors — fix the request)
        """
        last_response = None

        for attempt in range(1, self.max_retries + 1):
            response = api_fn(payload)

            if response.status_code not in retryable_statuses:
                return response

            last_response = response

            if response.status_code == 429:
                time.sleep(self.rate_limit_pause_s * attempt)
            else:
                time.sleep(self.retry_delay_s * (2 ** (attempt - 1)))

        # All retries exhausted — return last response
        return last_response

    # ── Suite runner ──────────────────────────────────────────

    def run_suite(self, checks: list[Callable[[], ContractResult]]) -> SuiteResult:
        """
        Execute a list of zero-arg check callables and aggregate results.
        Each check must return a ContractResult.
        """
        results = []
        for check in checks:
            try:
                result = check()
                results.append(result)
            except Exception as exc:
                results.append(ContractResult(
                    check_name = check.__name__ if hasattr(check, "__name__") else "unknown",
                    passed     = False,
                    message    = f"Check raised exception: {exc}",
                    severity   = "ERROR",
                ))

        passed = sum(1 for r in results if r.passed)
        return SuiteResult(
            total   = len(results),
            passed  = passed,
            failed  = len(results) - passed,
            results = results,
        )

    # ── Rate-limit simulation ─────────────────────────────────

    def simulate_rate_limit_burst(self, api_fn: Callable[..., ApiResponse],
                                   payload: dict,
                                   burst_count: int = 5
                                   ) -> list[ApiResponse]:
        """
        Fire burst_count rapid calls and return all responses.
        Used to verify rate-limit headers are present on 429 responses.
        """
        return [api_fn(payload) for _ in range(burst_count)]

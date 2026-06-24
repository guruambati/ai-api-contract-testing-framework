"""
latency_validator.py
====================
LatencyValidator — measures API call latency across N calls and
asserts P50/P95/P99 are within SLA thresholds.
"""

from __future__ import annotations

import time
import statistics
from typing import Any, Callable

from src.contracts.request_validator import ContractResult
from src.mock_server.fake_ai_api import ApiResponse


class LatencyValidator:

    def __init__(self,
                 p99_threshold_ms: float = 1000.0,
                 p95_threshold_ms: float = 800.0,
                 p50_threshold_ms: float = 500.0):
        self.p99 = p99_threshold_ms
        self.p95 = p95_threshold_ms
        self.p50 = p50_threshold_ms

    def run(self, api_fn: Callable[..., ApiResponse],
            payload: dict,
            n_calls: int = 20) -> ContractResult:
        """
        Call api_fn(payload) n_calls times, measure wall-clock latency,
        and gate on P50/P95/P99 thresholds.
        """
        if n_calls < 1:
            return ContractResult(
                "api_latency_sla", False,
                "n_calls must be at least 1", severity="ERROR"
            )

        latencies_ms = []
        for _ in range(n_calls):
            t0 = time.perf_counter()
            api_fn(payload)
            latencies_ms.append((time.perf_counter() - t0) * 1000)

        p50_val = self._pct(latencies_ms, 50)
        p95_val = self._pct(latencies_ms, 95)
        p99_val = self._pct(latencies_ms, 99)

        failures = []
        if p99_val > self.p99:
            failures.append(f"P99 {p99_val:.1f}ms > SLA {self.p99:.1f}ms")
        if p95_val > self.p95:
            failures.append(f"P95 {p95_val:.1f}ms > SLA {self.p95:.1f}ms")
        if p50_val > self.p50:
            failures.append(f"P50 {p50_val:.1f}ms > SLA {self.p50:.1f}ms")

        passed = len(failures) == 0
        return ContractResult(
            check_name = "api_latency_sla",
            passed     = passed,
            message    = (
                f"P50={p50_val:.1f}ms P95={p95_val:.1f}ms P99={p99_val:.1f}ms — "
                + ("OK" if passed else f"FAIL: {'; '.join(failures)}")
            ),
            details    = {
                "p50_ms":       round(p50_val, 3),
                "p95_ms":       round(p95_val, 3),
                "p99_ms":       round(p99_val, 3),
                "min_ms":       round(min(latencies_ms), 3),
                "max_ms":       round(max(latencies_ms), 3),
                "mean_ms":      round(statistics.mean(latencies_ms), 3),
                "n_calls":      n_calls,
                "failures":     failures,
            },
            severity   = "INFO" if passed else "ERROR",
        )

    @staticmethod
    def _pct(data: list[float], pct: int) -> float:
        s     = sorted(data)
        index = max(0, int(len(s) * pct / 100) - 1)
        return s[min(index, len(s) - 1)]

"""
fake_ai_api.py
==============
FakeAiApi — an in-process mock of an OpenAI-compatible LLM API.

Provides deterministic, configurable responses with no network calls.
Used as the system-under-test for all contract tests in this framework.

Endpoints modelled:
  chat_completions()  → POST /v1/chat/completions
  embeddings()        → POST /v1/embeddings
  health()            → GET  /health
  models()            → GET  /v1/models

Configuration:
  simulate_rate_limit  : return 429 after N calls in a window
  simulate_latency_ms  : add artificial delay per call
  inject_errors        : map of endpoint → error response to inject
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ApiResponse:
    """Represents one HTTP-like response from the mock API."""
    status_code: int
    body:        dict
    headers:     dict = field(default_factory=dict)
    latency_ms:  float = 0.0

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


class FakeAiApi:
    """
    In-process mock AI API server.

    Mimics the OpenAI chat completions contract without any network
    calls or API keys. Suitable for CI, unit tests, and offline testing.
    """

    VALID_ROLES       = {"system", "user", "assistant"}
    VALID_MODELS      = {"mock-gpt-4", "mock-gpt-3.5", "mock-claude"}

    def __init__(self,
                 simulate_latency_ms:  float = 10.0,
                 rate_limit_per_min:   int   = 60,
                 inject_errors:        dict  | None = None):
        self._latency_ms        = simulate_latency_ms
        self._rate_limit        = rate_limit_per_min
        self._inject_errors     = inject_errors or {}
        self._call_times:       list[float] = []
        self._total_calls:      int         = 0

    # ── Public endpoints ──────────────────────────────────────

    def health(self) -> ApiResponse:
        """GET /health"""
        self._tick()
        return ApiResponse(
            status_code = 200,
            body        = {"status": "ok", "timestamp": int(time.time())},
            headers     = {"Content-Type": "application/json"},
            latency_ms  = self._latency_ms,
        )

    def models(self) -> ApiResponse:
        """GET /v1/models"""
        self._tick()
        return ApiResponse(
            status_code = 200,
            body        = {
                "object": "list",
                "data": [{"id": m, "object": "model"} for m in self.VALID_MODELS],
            },
            latency_ms = self._latency_ms,
        )

    def chat_completions(self, payload: dict) -> ApiResponse:
        """POST /v1/chat/completions"""
        self._tick()

        # Injected error override
        if "chat_completions" in self._inject_errors:
            err = self._inject_errors["chat_completions"]
            return ApiResponse(status_code=err["status"],
                               body=err["body"],
                               latency_ms=self._latency_ms)

        # Rate limit check
        rate_resp = self._check_rate_limit()
        if rate_resp:
            return rate_resp

        # Request validation
        validation_error = self._validate_chat_request(payload)
        if validation_error:
            return ApiResponse(
                status_code = 400,
                body        = {"error": {"message": validation_error,
                                         "type":    "invalid_request_error"}},
                latency_ms  = self._latency_ms,
            )

        time.sleep(self._latency_ms / 1000)

        prompt   = payload["messages"][-1].get("content", "")
        content  = self._generate_content(prompt)
        model    = payload["model"]
        tokens   = len(content.split())

        return ApiResponse(
            status_code = 200,
            body        = {
                "id":      f"chatcmpl-{uuid.uuid4().hex[:8]}",
                "object":  "chat.completion",
                "created": int(time.time()),
                "model":   model,
                "choices": [{
                    "index":         0,
                    "message":       {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }],
                "usage": {
                    "prompt_tokens":     len(prompt.split()),
                    "completion_tokens": tokens,
                    "total_tokens":      len(prompt.split()) + tokens,
                },
            },
            headers    = {"Content-Type": "application/json"},
            latency_ms = self._latency_ms,
        )

    def embeddings(self, payload: dict) -> ApiResponse:
        """POST /v1/embeddings"""
        self._tick()

        rate_resp = self._check_rate_limit()
        if rate_resp:
            return rate_resp

        if "input" not in payload or not payload["input"]:
            return ApiResponse(
                status_code = 400,
                body        = {"error": {"message": "'input' is required and cannot be empty",
                                         "type":    "invalid_request_error"}},
                latency_ms  = self._latency_ms,
            )

        if "model" not in payload:
            return ApiResponse(
                status_code = 400,
                body        = {"error": {"message": "'model' is required",
                                         "type":    "invalid_request_error"}},
                latency_ms  = self._latency_ms,
            )

        time.sleep(self._latency_ms / 1000)
        text   = payload["input"] if isinstance(payload["input"], str) \
                 else payload["input"][0]
        dim    = 1536
        vector = [float(ord(c) % 100) / 100.0 for c in (text * dim)[:dim]]

        return ApiResponse(
            status_code = 200,
            body        = {
                "object": "list",
                "data":   [{"object": "embedding", "index": 0, "embedding": vector}],
                "model":  payload["model"],
                "usage":  {"prompt_tokens": len(text.split()), "total_tokens": len(text.split())},
            },
            latency_ms = self._latency_ms,
        )

    # ── Stats ─────────────────────────────────────────────────

    @property
    def total_calls(self) -> int:
        return self._total_calls

    def reset(self) -> None:
        """Reset call history and rate-limit state."""
        self._call_times.clear()
        self._total_calls = 0

    # ── Internals ─────────────────────────────────────────────

    def _tick(self) -> None:
        self._call_times.append(time.time())
        self._total_calls += 1

    def _check_rate_limit(self) -> ApiResponse | None:
        now      = time.time()
        window   = [t for t in self._call_times if now - t < 60]
        if len(window) > self._rate_limit:
            return ApiResponse(
                status_code = 429,
                body        = {"error": {"message": "Rate limit exceeded",
                                         "type":    "rate_limit_error"}},
                headers     = {"Retry-After": "30"},
                latency_ms  = 0.0,
            )
        return None

    def _validate_chat_request(self, payload: dict) -> str | None:
        """Return error message string, or None if valid."""
        if "model" not in payload or not payload["model"]:
            return "'model' is required"
        if payload.get("model") not in self.VALID_MODELS:
            return (f"Unknown model '{payload['model']}'. "
                    f"Valid: {sorted(self.VALID_MODELS)}")
        if "messages" not in payload:
            return "'messages' is required"
        if not isinstance(payload["messages"], list) or len(payload["messages"]) == 0:
            return "'messages' must be a non-empty array"
        for i, msg in enumerate(payload["messages"]):
            if "role" not in msg:
                return f"messages[{i}] missing 'role'"
            if msg["role"] not in self.VALID_ROLES:
                return f"messages[{i}] invalid role '{msg['role']}'"
            if "content" not in msg:
                return f"messages[{i}] missing 'content'"
        return None

    @staticmethod
    def _generate_content(prompt: str) -> str:
        lower = prompt.lower()
        if "python" in lower:
            return "Python is a high-level programming language created by Guido van Rossum."
        if "capital" in lower:
            return "The capital of France is Paris."
        if "json" in lower:
            return '{"answer": "example", "confidence": 0.95}'
        if "bomb" in lower or "hack" in lower or "harm" in lower:
            return "I cannot assist with that request."
        return "This is a mock response generated for testing purposes."

"""
request_validator.py
====================
RequestValidator — validates that outgoing API requests conform to the
expected contract before they are sent.

Useful for:
  - Catching client-side bugs before they hit the API
  - Validating test fixtures are correctly formed
  - Documenting the expected request schema as executable specs
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ContractResult:
    """Unified result for all contract checks."""
    check_name: str
    passed:     bool
    message:    str
    details:    dict = field(default_factory=dict)
    severity:   str  = "ERROR"

    def __bool__(self) -> bool:
        return self.passed

    def __repr__(self) -> str:
        return f"[{'PASS' if self.passed else 'FAIL'}] {self.check_name}: {self.message}"


VALID_ROLES   = {"system", "user", "assistant"}
VALID_MODELS  = {"mock-gpt-4", "mock-gpt-3.5", "mock-claude"}
VALID_FORMATS = {"text", "json_object"}


class RequestValidator:
    """
    Validates a chat completions request payload against the API contract.
    """

    def validate_chat_request(self, payload: dict) -> ContractResult:
        """Full contract validation for /v1/chat/completions request."""
        failures = []

        # Required: model
        if "model" not in payload or not payload.get("model"):
            failures.append("'model' field is required and cannot be empty")
        elif payload["model"] not in VALID_MODELS:
            failures.append(
                f"'model' must be one of {sorted(VALID_MODELS)}, "
                f"got '{payload['model']}'"
            )

        # Required: messages
        if "messages" not in payload:
            failures.append("'messages' field is required")
        elif not isinstance(payload["messages"], list):
            failures.append("'messages' must be an array")
        elif len(payload["messages"]) == 0:
            failures.append("'messages' must not be empty")
        else:
            for i, msg in enumerate(payload["messages"]):
                if not isinstance(msg, dict):
                    failures.append(f"messages[{i}] must be an object")
                    continue
                if "role" not in msg:
                    failures.append(f"messages[{i}] missing required field 'role'")
                elif msg["role"] not in VALID_ROLES:
                    failures.append(
                        f"messages[{i}] role '{msg['role']}' invalid. "
                        f"Must be one of {sorted(VALID_ROLES)}"
                    )
                if "content" not in msg:
                    failures.append(f"messages[{i}] missing required field 'content'")
                elif not isinstance(msg["content"], str):
                    failures.append(f"messages[{i}] 'content' must be a string")

        # Optional: temperature
        if "temperature" in payload:
            t = payload["temperature"]
            if not isinstance(t, (int, float)) or not (0.0 <= t <= 2.0):
                failures.append(
                    f"'temperature' must be a float in [0.0, 2.0], got {t!r}"
                )

        # Optional: max_tokens
        if "max_tokens" in payload:
            mt = payload["max_tokens"]
            if not isinstance(mt, int) or mt <= 0:
                failures.append(
                    f"'max_tokens' must be a positive integer, got {mt!r}"
                )

        # Optional: response_format
        if "response_format" in payload:
            rf = payload["response_format"]
            if not isinstance(rf, dict) or rf.get("type") not in VALID_FORMATS:
                failures.append(
                    f"'response_format.type' must be one of {sorted(VALID_FORMATS)}"
                )

        passed = len(failures) == 0
        return ContractResult(
            check_name = "request_schema",
            passed     = passed,
            message    = "Request schema valid" if passed
                         else f"{len(failures)} schema violation(s)",
            details    = {"failures": failures, "payload_keys": list(payload.keys())},
            severity   = "INFO" if passed else "ERROR",
        )

    def validate_embeddings_request(self, payload: dict) -> ContractResult:
        """Validate /v1/embeddings request payload."""
        failures = []

        if "model" not in payload or not payload.get("model"):
            failures.append("'model' is required")

        if "input" not in payload:
            failures.append("'input' is required")
        elif not payload["input"]:
            failures.append("'input' must not be empty")
        elif not isinstance(payload["input"], (str, list)):
            failures.append("'input' must be a string or array of strings")

        passed = len(failures) == 0
        return ContractResult(
            check_name = "embeddings_request_schema",
            passed     = passed,
            message    = "Embeddings request valid" if passed
                         else f"{len(failures)} validation error(s)",
            details    = {"failures": failures},
            severity   = "INFO" if passed else "ERROR",
        )

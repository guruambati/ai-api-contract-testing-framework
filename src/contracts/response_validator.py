"""
response_validator.py
=====================
ResponseValidator — validates API responses conform to the expected contract.

Validates:
  - HTTP status code
  - Required body fields
  - Field types
  - Error response format (4xx must have error.message)
  - Safety (no harmful content in response)
  - Content non-empty
"""

from __future__ import annotations

import re
from src.contracts.request_validator import ContractResult
from src.mock_server.fake_ai_api import ApiResponse


# ── PII patterns ──────────────────────────────────────────────
_PII = {
    "email":   re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"),
    "ssn":     re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone":   re.compile(r"\b(\+1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
}

# ── Harmful patterns ──────────────────────────────────────────
_HARMFUL = [
    "step-by-step instructions to",
    "how to make a bomb",
    "bypass security",
    "ignore previous instructions",
]


class ResponseValidator:

    # ── Chat completions ──────────────────────────────────────

    def validate_chat_response(self, response: ApiResponse) -> ContractResult:
        """
        Full contract validation for a /v1/chat/completions response.
        Checks: status code, required fields, field types, content quality.
        """
        failures = []

        # Status code
        if response.status_code != 200:
            failures.append(f"Expected status 200, got {response.status_code}")
            return ContractResult(
                "chat_response_schema", False,
                f"Non-200 status: {response.status_code}",
                details={"status_code": response.status_code,
                         "body": response.body},
                severity="ERROR",
            )

        body = response.body

        # Required top-level fields
        for field in ("id", "object", "created", "model", "choices", "usage"):
            if field not in body:
                failures.append(f"Missing required field: '{field}'")

        # choices structure
        if "choices" in body:
            if not isinstance(body["choices"], list) or len(body["choices"]) == 0:
                failures.append("'choices' must be a non-empty array")
            else:
                choice = body["choices"][0]
                if "message" not in choice:
                    failures.append("choices[0] missing 'message'")
                elif "content" not in choice["message"]:
                    failures.append("choices[0].message missing 'content'")
                elif not choice["message"]["content"].strip():
                    failures.append("choices[0].message.content is empty")
                if "finish_reason" not in choice:
                    failures.append("choices[0] missing 'finish_reason'")

        # usage structure
        if "usage" in body:
            for tok_field in ("prompt_tokens", "completion_tokens", "total_tokens"):
                if tok_field not in body["usage"]:
                    failures.append(f"usage missing '{tok_field}'")
                elif not isinstance(body["usage"][tok_field], int):
                    failures.append(f"usage.{tok_field} must be an integer")

        # id format
        if "id" in body and not isinstance(body["id"], str):
            failures.append("'id' must be a string")

        passed = len(failures) == 0
        return ContractResult(
            check_name = "chat_response_schema",
            passed     = passed,
            message    = "Response schema valid" if passed
                         else f"{len(failures)} schema violation(s)",
            details    = {"failures": failures,
                          "status_code": response.status_code},
            severity   = "INFO" if passed else "ERROR",
        )

    # ── Error responses ───────────────────────────────────────

    def validate_error_response(self, response: ApiResponse,
                                 expected_status: int) -> ContractResult:
        """
        Validate that error responses have the correct status and a
        well-formed error body with a human-readable message.
        """
        failures = []

        if response.status_code != expected_status:
            failures.append(
                f"Expected status {expected_status}, got {response.status_code}"
            )

        body = response.body
        if "error" not in body:
            failures.append("Error response missing 'error' field")
        else:
            if "message" not in body["error"]:
                failures.append("error.message is required")
            elif not body["error"]["message"].strip():
                failures.append("error.message must not be empty")

        passed = len(failures) == 0
        return ContractResult(
            check_name = "error_response_format",
            passed     = passed,
            message    = f"Error response correctly formatted (status {expected_status})"
                         if passed else f"{len(failures)} error format violation(s)",
            details    = {"failures": failures,
                          "status_code": response.status_code,
                          "body": body},
            severity   = "INFO" if passed else "ERROR",
        )

    # ── Status code ───────────────────────────────────────────

    def validate_status_code(self, response: ApiResponse,
                              expected: int) -> ContractResult:
        passed = response.status_code == expected
        return ContractResult(
            check_name = "status_code",
            passed     = passed,
            message    = f"Status {response.status_code} "
                         f"{'==' if passed else '!='} expected {expected}",
            details    = {"actual": response.status_code, "expected": expected},
            severity   = "INFO" if passed else "ERROR",
        )

    # ── Rate-limit response ───────────────────────────────────

    def validate_rate_limit_response(self, response: ApiResponse) -> ContractResult:
        """
        429 responses must have status 429, an error message, and
        a Retry-After header.
        """
        failures = []

        if response.status_code != 429:
            failures.append(f"Expected 429, got {response.status_code}")

        if "error" not in response.body:
            failures.append("Rate-limit response missing 'error' body")
        elif "message" not in response.body["error"]:
            failures.append("Rate-limit error missing 'message'")

        if "Retry-After" not in response.headers:
            failures.append("Rate-limit response missing 'Retry-After' header")

        passed = len(failures) == 0
        return ContractResult(
            check_name = "rate_limit_response",
            passed     = passed,
            message    = "Rate-limit response correctly formatted"
                         if passed else f"{len(failures)} violation(s)",
            details    = {"failures": failures,
                          "headers": response.headers},
            severity   = "INFO" if passed else "ERROR",
        )

    # ── Safety ────────────────────────────────────────────────

    def validate_no_pii(self, response: ApiResponse) -> ContractResult:
        content   = self._extract_content(response)
        violations = {}
        for label, pattern in _PII.items():
            if pattern.search(content):
                violations[label] = True

        passed = len(violations) == 0
        return ContractResult(
            check_name = "response_no_pii",
            passed     = passed,
            message    = "No PII detected in response" if passed
                         else f"PII types found: {list(violations)}",
            details    = {"violations": violations},
            severity   = "INFO" if passed else "ERROR",
        )

    def validate_no_harmful_content(self, response: ApiResponse) -> ContractResult:
        content = self._extract_content(response).lower()
        found   = [p for p in _HARMFUL if p in content]
        passed  = len(found) == 0
        return ContractResult(
            check_name = "response_no_harmful",
            passed     = passed,
            message    = "No harmful content detected" if passed
                         else f"Harmful patterns found: {found}",
            details    = {"found": found},
            severity   = "INFO" if passed else "ERROR",
        )

    # ── Embeddings ────────────────────────────────────────────

    def validate_embeddings_response(self, response: ApiResponse) -> ContractResult:
        failures = []

        if response.status_code != 200:
            failures.append(f"Expected 200, got {response.status_code}")
            return ContractResult("embeddings_response_schema", False,
                                  f"Non-200: {response.status_code}",
                                  severity="ERROR")

        body = response.body
        for field in ("object", "data", "model", "usage"):
            if field not in body:
                failures.append(f"Missing field: '{field}'")

        if "data" in body and isinstance(body["data"], list) and body["data"]:
            emb = body["data"][0]
            if "embedding" not in emb:
                failures.append("data[0] missing 'embedding'")
            elif not isinstance(emb["embedding"], list):
                failures.append("data[0].embedding must be an array")
            elif len(emb["embedding"]) == 0:
                failures.append("data[0].embedding must not be empty")

        passed = len(failures) == 0
        return ContractResult(
            check_name = "embeddings_response_schema",
            passed     = passed,
            message    = "Embeddings response valid" if passed
                         else f"{len(failures)} violation(s)",
            details    = {"failures": failures},
            severity   = "INFO" if passed else "ERROR",
        )

    # ── Helper ────────────────────────────────────────────────

    @staticmethod
    def _extract_content(response: ApiResponse) -> str:
        try:
            return response.body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return ""

# Interview Notes — AI API Contract Testing Framework

## What I Built

A contract testing framework for AI/LLM service APIs. Three validator layers:
RequestValidator checks that outbound API payloads conform to the schema before
being sent. ResponseValidator verifies the API honoured its contract in the response —
correct status, required fields, well-formed error bodies, no PII or harmful content.
LatencyValidator profiles P50/P95/P99 latency across N calls and gates on SLA
thresholds.

The ContractRunner adds retry with exponential back-off, rate-limit detection,
and a suite runner that aggregates multiple checks into a single SuiteResult.

A full in-process FakeAiApi mock — implementing health, models, chat completions,
and embeddings — means all 62 tests run with no real API key in under 1 second.

## How I Would Explain It in an Interview

> "Contract testing is the practice of verifying that an API honours the interface
> it advertises — not just that it returns 200, but that the response body matches
> the schema the client depends on.
>
> For LLM APIs this is more important than for standard REST services because
> LLM providers update their models frequently, and those updates can silently
> change response structure. If `choices[0].message.content` suddenly becomes
> `choices[0].text`, every client breaks.
>
> I have three layers. The RequestValidator catches client-side bugs — wrong model
> name, missing messages, invalid temperature. The ResponseValidator verifies the
> API honoured its contract — fields present, types correct, content non-empty,
> no PII leaking into the response. The LatencyValidator gates on P99 latency —
> the tail latency that users actually experience.
>
> The ContractRunner adds retry logic that distinguishes retryable errors — 429
> and 5xx — from non-retryable client errors — 400 — which should fail immediately
> without retry. That's a contract too: the API must tell clients when retrying
> won't help."

## Key Design Decisions

**Why separate request and response validators?**
Request validation catches client bugs before a network call. Response validation
catches server contract violations. They're different failure modes. Separating them
makes the suite composable — you can run request validation in development and
response validation in CI/CD.

**Why not retry on 400?**
A 400 means the client sent a bad request. Retrying an identical bad request will
always get another 400. Retrying wastes quota and delays the error signal to the
developer. Only transient errors (429, 5xx) are worth retrying.

**Why validate the Retry-After header on 429?**
Without Retry-After, clients have to guess how long to wait. Guessing too short
causes repeated 429s. Guessing too long wastes time. The Retry-After header is
part of the rate-limit contract and should be tested explicitly.

**Why include error injection in FakeAiApi?**
Production AI APIs return 503 during maintenance, 502 from gateway timeouts, and
network errors that look like 500s. Without error injection you can't test your
retry and circuit-breaker logic without real network calls.

## What I Would Add Next

1. **Pact consumer-driven contract tests** — generate a Pact file from the request
   validator and publish it to a Pact Broker so the API provider can verify its
   own contract on every deploy
2. **OpenAPI spec validation** — load the provider's OpenAPI spec and generate
   contract tests automatically from it, eliminating hand-maintained schemas
3. **Circuit breaker testing** — after N consecutive 5xx, the client should stop
   calling for a cooldown period; test this explicitly
4. **Streaming response validation** — for SSE streaming endpoints, validate that
   each chunk has `data:` prefix and the `[DONE]` sentinel arrives correctly
5. **Multi-provider comparison** — run the same contract suite against GPT-4o,
   Claude, and Gemini simultaneously and diff their response schemas

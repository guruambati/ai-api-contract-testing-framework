# Resume Bullets — AI API Contract Testing Framework

## Option A — AI QA Engineer / API Testing focus

- Built a contract testing framework for LLM service APIs (Python, pytest) with
  three validation layers — request schema, response schema/safety, and P99 latency
  SLA — plus a ContractRunner with exponential back-off retry, rate-limit detection,
  and error injection; 62 tests run against an in-process mock API with no real key

## Option B — AI SDET / Test Automation focus

- Implemented retry logic distinguishing retryable transient errors (429, 5xx)
  from non-retryable client errors (400); validated that 429 responses include
  Retry-After headers and that error bodies always contain a human-readable message
  — treating the error contract as a testable specification

## Option C — GenAI QA / LLM Evaluation Engineer focus

- Designed a composable contract validation suite covering request field validation,
  response schema regression, PII detection in LLM outputs, harmful content checks,
  and embeddings vector shape validation; framework is provider-agnostic and targets
  the OpenAI-compatible API schema used by GPT-4, Claude, and Mistral endpoints

## Notes on Usage

- Strongest talking point: "Contract testing for LLM APIs matters more than for
  standard REST APIs because providers update models frequently, and those updates
  can silently change response structure. If choices[0].message.content changes to
  choices[0].text, every client breaks with a KeyError."
- For interviews that ask about Pact or consumer-driven contracts: "This framework
  implements the consumer side of contract testing. The natural next step is
  publishing a Pact file so the provider can verify their own schema on every deploy."

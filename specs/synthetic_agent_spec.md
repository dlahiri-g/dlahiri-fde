# Spec: Synthetic IT Ticket Triage & Bug Logger (Enterprise Track)

## 1. Tool & Interface Design (20 pts)
tools:
  - name: lookup_synthetic_faq
    purpose: Search a mock in-memory IT knowledge base for common troubleshooting steps.
    schema: Pydantic input/output models
  - name: create_critical_bug
    purpose: Log a synthetic P1-P4 bug ticket in a mock in-memory tracker.
    schema: Pydantic input/output models
    error_handling: Return structured recovery dicts (e.g., {"status": "error", "recovery_hint": "..."}) instead of raising raw exceptions.

## 2. Context & Memory (20 pts)
context_and_memory:
  system_constitution: Explicit role boundaries, refusal rules, and tool-usage criteria.
  compaction: Enable ADK `EventsCompactionConfig` (e.g., interval=5, overlap=1) to prevent context bloat.
  sessions: Use persistent ADK Session storage.
  long_term_memory: Implement async (`async def`) memory write/retrieval callbacks (Memory Bank / mock persistent store).

## 3. Orchestration & Logic (20 pts)
orchestration:
  pattern: Multi-agent ADK topology (`SequentialAgent` or Coordinator with `sub_agents`).
  routing:
    - triage_agent: gemini-2.5-flash
    - resolution_agent: gemini-2.5-pro
  guardrails:
    - before_model_callback: Input injection/safety check
    - after_model_callback: Output safety check
  hitl:
    - before_tool_callback: Pause and require explicit user confirmation before executing `create_critical_bug`.

## 4. Observability & Tracing (20 pts)
observability:
  logging: Structured JSON logs capturing **intent BEFORE** tool execution and **outcome AFTER** completion.
  tracing: Enable OpenTelemetry distributed tracing (OTel spans).
  pii_redaction: Active regex scrubber in `after_tool_callback` and log formatter masking emails, SSNs, and tokens.

## 5. Infrastructure & CI/CD (15 pts)
infrastructure:
  eval_suite: `eval/golden_dataset.test.json` (3-5 synthetic prompts + expected tool trajectories) run via `pytest`.
  iac: `terraform/main.tf` declaring Secret Manager secret and Agent Runtime / Cloud Run resources.
  docs: `README.md` with architecture diagram/summary and `agents-cli` deployment steps.

## 6. Acceptance Scenarios (Gherkin BDD)

Feature: Safe Synthetic Bug Creation & PII Redaction
  Scenario: User requests a critical bug with accidental PII
    Given the user submits a ticket containing "contact alice@example.com for server crash"
    When the triage_agent routes to resolution_agent
    Then the PII scrubber masks "alice@example.com" before logging
    And before_tool_callback pauses for explicit Human-in-the-Loop confirmation before calling create_critical_bug
    And structured JSON logs record both intent before and outcome after tool execution.

  Scenario: Invalid severity triggers guided recovery
    Given the user requests a bug with severity "P99"
    When create_critical_bug validates the Pydantic schema
    Then it returns a guided recovery hint asking for P1-P4 instead of a stack trace.

# Synthetic IT Ticket Triage & Bug Logger (Google ADK)

A strictly synthetic, Spec-Driven Development (SDD) reference implementation of an Enterprise IT Ticket Triage & Bug Logger built with **Google ADK**, `uv`, OpenTelemetry, and Terraform.

## Architecture Overview

```mermaid
flowchart LR
    U["User Ticket Input"] --> BM["before_model_callback (Injection & Safety Check)"]
    BM --> MEM_R["retrieve_long_term_memory (async)"]
    MEM_R --> TRIAGE["triage_agent (gemini-2.5-flash)"]
    TRIAGE -->|lookup_synthetic_faq| FAQ["In-Memory Synthetic FAQ Store"]
    TRIAGE -->|"triage_summary"| RES["resolution_agent (gemini-2.5-pro)"]
    RES -->|"before_tool_callback (JSON Intent + OTel Span + HITL Gate)"| BUG["create_critical_bug (P1-P4 Pydantic)"]
    BUG -->|"after_tool_callback (PII Scrubber + JSON Outcome + Span End)"| AM["after_model_callback (Output Safety & PII Check)"]
    AM --> MEM_W["persist_long_term_memory (async)"]
    MEM_W --> APP["ADK App (EventsCompactionConfig + DatabaseSessionService)"]
```

### Key Capabilities
- **Multi-Agent Routing (`agent.py`):** `SequentialAgent` pipeline routing from `triage_agent` (`gemini-2.5-flash`) to `resolution_agent` (`gemini-2.5-pro`).
- **Typed Tools & Guided Recovery (`tools.py`):** Pydantic-validated `lookup_synthetic_faq` and `create_critical_bug` using mock in-memory stores and returning structured recovery dicts (`{"status": "error", "recovery_hint": ...}`) instead of raw stack traces.
- **Context & Memory (`agent.py`):** Explicit system constitution, `EventsCompactionConfig(compaction_interval=5, overlap_size=1)`, persistent ADK `DatabaseSessionService`, and async memory retrieval/persistence callbacks.
- **Guardrails & HITL (`agent.py`):** `before_model_callback` / `after_model_callback` safety checks plus a Human-in-the-Loop confirmation pause (`tool_context.request_confirmation`) in `before_tool_callback` prior to `create_critical_bug`.
- **Observability & PII Redaction (`observability.py`):** Structured JSON logging (intent BEFORE and outcome AFTER tool execution), OpenTelemetry distributed spans, and regex PII scrubbing (emails, SSNs, tokens) across logs and tool outputs.
- **Secrets & IaC (`terraform/`):** Zero hardcoded credentials; runtime secrets are provisioned via Google Cloud Secret Manager and injected into Cloud Run.

## Project Layout

```text
.
├── AGENTS.md
├── README.md
├── pyproject.toml
├── uv.lock
├── agent.py
├── tools.py
├── observability.py
├── specs/
│   └── synthetic_agent_spec.md
├── eval/
│   ├── golden_dataset.test.json
│   └── test_eval.py
└── terraform/
    ├── main.tf
    ├── variables.tf
    └── outputs.tf
```

## Quickstart & Verification

### 1. Install Dependencies
```bash
uv sync
```

### 2. Run Unit & Golden-Dataset Evals
```bash
uv run pytest eval/
```

### 3. Step-by-Step `agents-cli` Workflow
Provide runtime credentials via environment or Secret Manager (never commit secrets):
```bash
export GOOGLE_API_KEY="<your-gemini-api-key>"

# 1) (Optional reference) Initialize a new ADK project scaffold
agents-cli create synthetic-it-triage-agent -y

# 2) Start the local interactive playground
agents-cli playground

# 3) Run agent inference evaluation and grade traces
agents-cli eval run

# 4) Deploy the agent runtime to Google Cloud
agents-cli deploy
```

### 4. Provision Infrastructure with Terraform (Local or Google Cloud Shell)
You can run Terraform locally or directly in **Google Cloud Shell** (recommended if local security policy restricts third-party binaries):
```bash
cd terraform
terraform init
terraform plan -var="project_id=<YOUR_GCP_PROJECT_ID>"
terraform apply -var="project_id=<YOUR_GCP_PROJECT_ID>"
```
Add a Secret Manager secret version for `synthetic-agent-gemini-api-key`, then deploy via `agents-cli deploy`.

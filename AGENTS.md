# AGENTS.md — Synthetic ADK Agent Project

## 1. Non-Negotiable Constraints
- **Strictly Synthetic:** Zero Google-internal code, customer data, internal URLs (`go/` links), or hardcoded API keys/secrets.
- **Public Root Layout:** All deliverables (`agent.py`, `tools.py`, `observability.py`, `eval/`, `terraform/`, `README.md`) MUST live at the repository root, never nested in a subfolder.
- **No YOLO Mode:** Before writing code, propose the directory tree, pinned dependency versions, and architecture for approval.
- **Secrets:** Reference credentials exclusively via Google Cloud Secret Manager (injected at runtime via Terraform/env).

## 2. Tech Stack & Conventions
- **Language / Runtime:** Python >= 3.11 managed with `uv` (`google-adk`).
- **Model Routing:** Use `gemini-2.5-flash` for triage/routing and `gemini-2.5-pro` for complex synthesis (pin exact model IDs).
- **Docstrings:** Use Google Style Docstrings on every tool and module so agents and the evaluator understand contracts clearly.
- **Specs:** Read `specs/synthetic_agent_spec.md` before implementing or modifying any component.

## 3. Build, Eval & Verification Commands
- Install deps: `uv sync`
- Run unit & golden-dataset evals: `uv run pytest eval/`
- Local playground: `agents-cli playground`
- Deploy: `agents-cli deploy`

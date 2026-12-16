# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_DEV=1 \
    PORT=8080 \
    PYTHONPATH=/app/synthetic_it_triage_agent

WORKDIR /app/synthetic_it_triage_agent

COPY --from=ghcr.io/astral-sh/uv:0.6.12 /uv /uvx /bin/

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-install-project

COPY agent.py tools.py observability.py ./

EXPOSE 8080

CMD ["sh", "-c", "exec uv run --no-sync adk api_server --host 0.0.0.0 --port ${PORT:-8080} --session_service_uri sqlite+aiosqlite:////tmp/synthetic_sessions.db /app/synthetic_it_triage_agent"]

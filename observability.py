"""Observability, structured JSON logging, PII redaction, and OpenTelemetry tracing.

This module enforces strict PII scrubbing across both log records and ADK tool
outputs, captures structured JSON intent/outcome events around tool execution,
and configures OpenTelemetry distributed tracing spans.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)

SERVICE_NAME = "synthetic-it-triage-agent"

# Compiled regex patterns for PII and secret redaction.
_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_BEARER_TOKEN_RE = re.compile(
    r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*"
)
_API_TOKEN_RE = re.compile(
    r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[A-Za-z0-9\-_]{16,}|ghp_[A-Za-z0-9]{20,}|tok_[A-Za-z0-9]{12,})\b"
)
_SECRET_KV_RE = re.compile(
    r"(?i)\b(api[_-]?key|token|secret|password)\s*[:=]\s*(['\"]?)([^\s,'\"]+)\2"
)

_REDACTION_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (_EMAIL_RE, "[REDACTED_EMAIL]"),
    (_SSN_RE, "[REDACTED_SSN]"),
    (_BEARER_TOKEN_RE, "Bearer [REDACTED_TOKEN]"),
    (_API_TOKEN_RE, "[REDACTED_TOKEN]"),
)

_TRACER_INITIALIZED = False
_IN_MEMORY_EXPORTER: InMemorySpanExporter | None = None


def scrub_pii(text: str) -> str:
    """Mask emails, SSNs, and API/auth tokens in a string.

    Args:
        text: Raw text that may contain accidental PII or credential tokens.

    Returns:
        Sanitized string with sensitive substrings replaced by redaction tags.
    """
    sanitized = text
    for pattern, replacement in _REDACTION_RULES:
        sanitized = pattern.sub(replacement, sanitized)
    sanitized = _SECRET_KV_RE.sub(
        lambda m: f"{m.group(1)}=[REDACTED_TOKEN]",
        sanitized,
    )
    return sanitized


def scrub_pii_value(value: Any) -> Any:
    """Recursively mask PII and tokens inside strings, dicts, and sequences.

    Args:
        value: Arbitrary JSON-like value (str, dict, list, tuple, or scalar).

    Returns:
        A deep-scrubbed copy with all string leaves sanitized via ``scrub_pii``.
    """
    if isinstance(value, str):
        return scrub_pii(value)
    if isinstance(value, dict):
        return {
            scrub_pii(str(k)) if isinstance(k, str) else k: scrub_pii_value(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [scrub_pii_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(scrub_pii_value(item) for item in value)
    return value


class JsonPiiFormatter(logging.Formatter):
    """Structured JSON log formatter that scrubs PII from all emitted fields."""

    def format(self, record: logging.LogRecord) -> str:
        """Format a ``LogRecord`` into a single-line PII-scrubbed JSON object.

        Args:
            record: Standard Python logging record.

        Returns:
            Serialized JSON string with timestamp, level, event, message, and
            trace context.
        """
        span_ctx = trace.get_current_span().get_span_context()
        trace_id = (
            format(span_ctx.trace_id, "032x")
            if span_ctx and span_ctx.is_valid
            else None
        )
        span_id = (
            format(span_ctx.span_id, "016x")
            if span_ctx and span_ctx.is_valid
            else None
        )

        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": getattr(record, "event_type", "log"),
            "message": scrub_pii(record.getMessage()),
            "trace_id": trace_id,
            "span_id": span_id,
        }

        extra_data = getattr(record, "structured_data", None)
        if extra_data is not None:
            payload["data"] = scrub_pii_value(extra_data)

        return json.dumps(payload, default=str, ensure_ascii=False)


def get_logger(name: str = SERVICE_NAME) -> logging.Logger:
    """Return a logger configured with ``JsonPiiFormatter``.

    Args:
        name: Logger name. Defaults to ``synthetic-it-triage-agent``.

    Returns:
        Configured ``logging.Logger`` emitting structured JSON to stderr.
    """
    logger = logging.getLogger(name)
    if not any(
        isinstance(getattr(h, "formatter", None), JsonPiiFormatter)
        for h in logger.handlers
    ):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(JsonPiiFormatter())
        logger.addHandler(handler)
    logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    logger.propagate = False
    return logger


def log_structured_event(
    logger: logging.Logger,
    event_type: str,
    message: str,
    data: dict[str, Any] | None = None,
    level: int = logging.INFO,
) -> None:
    """Emit a structured JSON log record with PII scrubbing applied.

    Args:
        logger: Target structured logger.
        event_type: Machine-readable event category (e.g., ``tool_intent``).
        message: Human-readable summary message.
        data: Optional structured metadata payload.
        level: Python logging level.
    """
    logger.log(
        level,
        message,
        extra={
            "event_type": event_type,
            "structured_data": data or {},
        },
    )


def configure_tracing(
    exporter: SpanExporter | None = None,
    enable_in_memory: bool = False,
) -> TracerProvider:
    """Configure OpenTelemetry tracing for the synthetic agent runtime.

    Args:
        exporter: Optional explicit OpenTelemetry ``SpanExporter`` instance.
        enable_in_memory: When True, attaches an ``InMemorySpanExporter`` so
            tests and evaluations can inspect emitted spans directly.

    Returns:
        Active OpenTelemetry ``TracerProvider``.
    """
    global _TRACER_INITIALIZED, _IN_MEMORY_EXPORTER

    current = trace.get_tracer_provider()
    if not _TRACER_INITIALIZED or not isinstance(current, TracerProvider):
        resource = Resource.create({"service.name": SERVICE_NAME})
        provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(provider)
        _TRACER_INITIALIZED = True
    else:
        provider = current

    if exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(exporter))
    elif os.getenv("OTEL_CONSOLE_EXPORT", "").lower() == "true":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    if enable_in_memory and _IN_MEMORY_EXPORTER is None:
        _IN_MEMORY_EXPORTER = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(_IN_MEMORY_EXPORTER))

    return provider


def get_in_memory_exporter() -> InMemorySpanExporter:
    """Return the shared in-memory span exporter, configuring it if needed.

    Returns:
        ``InMemorySpanExporter`` collecting spans emitted by ``get_tracer``.
    """
    configure_tracing(enable_in_memory=True)
    assert _IN_MEMORY_EXPORTER is not None
    return _IN_MEMORY_EXPORTER


def get_tracer(instrumenting_module_name: str = SERVICE_NAME) -> trace.Tracer:
    """Return an OpenTelemetry ``Tracer`` after ensuring tracing is configured.

    Args:
        instrumenting_module_name: Logical tracer scope name.

    Returns:
        OpenTelemetry ``Tracer`` instance.
    """
    configure_tracing()
    return trace.get_tracer(instrumenting_module_name)

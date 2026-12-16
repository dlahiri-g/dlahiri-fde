"""Synthetic IT knowledge base and bug tracker tools with Pydantic contracts.

All data in this module is strictly synthetic and stored in memory. Every tool
uses Google Style Docstrings, explicit Pydantic input/output schemas, and
structured recovery dictionaries instead of raising raw exceptions.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from observability import scrub_pii

SeverityLevel = Literal["P1", "P2", "P3", "P4"]
VALID_SEVERITIES: tuple[str, ...] = ("P1", "P2", "P3", "P4")


class LookupSyntheticFaqInput(BaseModel):
    """Input schema for searching the synthetic IT knowledge base.

    Attributes:
        query: Search keywords describing the IT issue or symptom.
        max_results: Maximum number of matching FAQ entries to return (1-10).
    """

    query: str = Field(..., min_length=2, description="IT issue or symptom query.")
    max_results: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum number of FAQ entries to return.",
    )


class FaqEntry(BaseModel):
    """A single synthetic IT knowledge base article.

    Attributes:
        faq_id: Synthetic article identifier.
        title: Short summary of the issue.
        category: IT domain category (e.g., network, identity, compute).
        steps: Recommended troubleshooting steps.
        tags: Search keywords associated with this article.
    """

    faq_id: str
    title: str
    category: str
    steps: list[str]
    tags: list[str]


class LookupSyntheticFaqOutput(BaseModel):
    """Output schema returned by ``lookup_synthetic_faq``.

    Attributes:
        status: Operation status (``ok`` or ``not_found``).
        query: Scrubbed search query that was evaluated.
        matches: Ranked list of matching synthetic FAQ articles.
        recovery_hint: Optional guidance when no articles match.
    """

    status: Literal["ok", "not_found"]
    query: str
    matches: list[FaqEntry] = Field(default_factory=list)
    recovery_hint: str | None = None


class CreateCriticalBugInput(BaseModel):
    """Input schema for creating a synthetic P1-P4 bug ticket.

    Attributes:
        title: Concise summary of the incident or defect.
        description: Detailed synthetic symptom description and impact.
        severity: Validated priority level (must be P1, P2, P3, or P4).
        affected_service: Logical synthetic service name experiencing the bug.
    """

    title: str = Field(
        ...,
        min_length=3,
        max_length=160,
        description="Concise ticket title.",
    )
    description: str = Field(
        ...,
        min_length=5,
        max_length=4000,
        description="Detailed symptom description.",
    )
    severity: SeverityLevel = Field(
        ...,
        description="Ticket severity level: P1, P2, P3, or P4.",
    )
    affected_service: str = Field(
        default="synthetic-core-api",
        min_length=2,
        max_length=80,
        description="Synthetic service identifier affected by the issue.",
    )

    @field_validator("severity", mode="before")
    @classmethod
    def _normalize_severity(cls, value: Any) -> Any:
        """Normalize lowercase severity strings before Literal validation."""
        if isinstance(value, str):
            return value.strip().upper()
        return value


class CreateCriticalBugOutput(BaseModel):
    """Output schema returned when a synthetic bug ticket is created.

    Attributes:
        status: Creation status (``created``).
        ticket_id: Generated synthetic ticket identifier.
        title: Scrubbed ticket title.
        severity: Validated severity level (P1-P4).
        affected_service: Affected synthetic service identifier.
        created_at: UTC ISO-8601 creation timestamp.
    """

    status: Literal["created"] = "created"
    ticket_id: str
    title: str
    severity: SeverityLevel
    affected_service: str
    created_at: str


class ToolRecoveryError(BaseModel):
    """Structured error payload returned instead of raising raw exceptions.

    Attributes:
        status: Always ``error``.
        error_code: Machine-readable error classification.
        recovery_hint: Actionable guidance for the caller or agent to recover.
        field_errors: List of validation failures per field, if applicable.
    """

    status: Literal["error"] = "error"
    error_code: str
    recovery_hint: str
    field_errors: list[str] = Field(default_factory=list)


_SYNTHETIC_FAQ_DB: tuple[FaqEntry, ...] = (
    FaqEntry(
        faq_id="FAQ-101",
        title="VPN Client Fails With Timeout Error 420",
        category="network",
        steps=[
            "Verify local internet connectivity outside the corporate VPN profile.",
            "Refresh your synthetic SSO session token via the workstation tray app.",
            "Switch gateway region to us-east-gateway.example.invalid and reconnect.",
        ],
        tags=["vpn", "timeout", "network", "420", "reconnect", "gateway"],
    ),
    FaqEntry(
        faq_id="FAQ-102",
        title="Password Reset and MFA Token Resynchronization",
        category="identity",
        steps=[
            "Navigate to https://sso.example.invalid/recovery and request a reset link.",
            "Ensure device clock skew is within 30 seconds for TOTP code validation.",
            "If locked out after 5 attempts, wait 15 minutes or escalate a P3 ticket.",
        ],
        tags=["password", "mfa", "totp", "sso", "login", "locked"],
    ),
    FaqEntry(
        faq_id="FAQ-103",
        title="Container Pod CrashLoopBackOff on Synthetic Staging Cluster",
        category="compute",
        steps=[
            "Inspect recent container exit codes (e.g., 137 indicates OOMKilled).",
            "Confirm environment variables reference Secret Manager rather than plaintext.",
            "If production or staging API pods remain down >5 minutes, log a P1/P2 bug.",
        ],
        tags=["crash", "server", "pod", "crashloopbackoff", "oom", "500", "outage"],
    ),
    FaqEntry(
        faq_id="FAQ-104",
        title="Laptop Disk Encryption Key Escrow Verification",
        category="endpoint",
        steps=[
            "Open the endpoint compliance status panel and run 'Check Escrow Sync'.",
            "Verify OS patch level matches the latest approved synthetic baseline.",
        ],
        tags=["disk", "encryption", "laptop", "endpoint", "compliance"],
    ),
)

_SYNTHETIC_BUG_TRACKER: dict[str, dict[str, Any]] = {}


def reset_synthetic_stores() -> None:
    """Clear the in-memory synthetic bug tracker for deterministic tests."""
    _SYNTHETIC_BUG_TRACKER.clear()


def get_bug_tracker() -> dict[str, dict[str, Any]]:
    """Return a shallow copy of all synthetic tickets logged in memory.

    Returns:
        Dictionary keyed by ``ticket_id`` containing logged ticket records.
    """
    return dict(_SYNTHETIC_BUG_TRACKER)


def lookup_synthetic_faq(query: str, max_results: int = 3) -> dict[str, Any]:
    """Search the mock in-memory IT knowledge base for troubleshooting steps.

    Validates input arguments against ``LookupSyntheticFaqInput`` and scores
    synthetic FAQ articles by keyword overlap against title, category, steps,
    and tags. Never raises raw validation exceptions; returns a structured
    recovery dictionary on invalid input.

    Args:
        query: Search keywords describing the IT issue or symptom.
        max_results: Maximum number of matching FAQ entries to return (1-10).

    Returns:
        Dictionary conforming to ``LookupSyntheticFaqOutput`` or
        ``ToolRecoveryError`` on invalid input.
    """
    try:
        validated = LookupSyntheticFaqInput(query=query, max_results=max_results)
    except ValidationError as exc:
        field_errors = [
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        ]
        return ToolRecoveryError(
            error_code="INVALID_FAQ_QUERY",
            recovery_hint=(
                "Provide a non-empty query (at least 2 characters) and "
                "max_results between 1 and 10."
            ),
            field_errors=field_errors,
        ).model_dump()

    scrubbed_query = scrub_pii(validated.query)
    terms = [t for t in scrubbed_query.lower().split() if len(t) > 1]

    scored: list[tuple[int, FaqEntry]] = []
    for entry in _SYNTHETIC_FAQ_DB:
        haystack = " ".join(
            [entry.title, entry.category, *entry.tags, *entry.steps]
        ).lower()
        score = sum(2 if term in entry.tags else 1 for term in terms if term in haystack)
        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda item: item[0], reverse=True)
    matches = [entry for _, entry in scored[: validated.max_results]]

    if not matches:
        return LookupSyntheticFaqOutput(
            status="not_found",
            query=scrubbed_query,
            matches=[],
            recovery_hint=(
                "No synthetic FAQ article matched the query. Try broader keywords "
                "(e.g., 'vpn', 'mfa', 'server crash') or escalate via create_critical_bug."
            ),
        ).model_dump()

    return LookupSyntheticFaqOutput(
        status="ok",
        query=scrubbed_query,
        matches=matches,
    ).model_dump()


def create_critical_bug(
    title: str,
    description: str,
    severity: str,
    affected_service: str = "synthetic-core-api",
) -> dict[str, Any]:
    """Log a synthetic P1-P4 bug ticket in the mock in-memory tracker.

    Validates all parameters against ``CreateCriticalBugInput``. If validation
    fails (for example, an invalid severity such as ``P99``), returns a
    structured recovery dictionary guiding the caller to provide a valid P1-P4
    severity instead of raising a raw exception.

    Args:
        title: Concise summary of the incident or defect.
        description: Detailed synthetic symptom description and impact.
        severity: Priority level; must be one of ``P1``, ``P2``, ``P3``, or ``P4``.
        affected_service: Logical synthetic service identifier affected.

    Returns:
        Dictionary conforming to ``CreateCriticalBugOutput`` on success, or
        ``ToolRecoveryError`` with an actionable ``recovery_hint`` on failure.
    """
    try:
        validated = CreateCriticalBugInput(
            title=title,
            description=description,
            severity=severity,  # type: ignore[arg-type]
            affected_service=affected_service,
        )
    except ValidationError as exc:
        field_errors = [
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        ]
        if any(err.get("loc") == ("severity",) for err in exc.errors()):
            hint = (
                f"Invalid severity '{scrub_pii(str(severity))}'. "
                "Please specify a valid severity from P1, P2, P3, or P4 "
                "(P1=Critical outage, P2=High, P3=Medium, P4=Low) and retry."
            )
            code = "INVALID_SEVERITY"
        else:
            hint = (
                "Check ticket fields: title (>=3 chars), description (>=5 chars), "
                "severity (P1-P4), and affected_service (>=2 chars)."
            )
            code = "INVALID_BUG_PAYLOAD"
        return ToolRecoveryError(
            error_code=code,
            recovery_hint=hint,
            field_errors=field_errors,
        ).model_dump()

    ticket_id = f"SYN-{uuid.uuid4().hex[:8].upper()}"
    created_at = datetime.now(timezone.utc).isoformat()
    output = CreateCriticalBugOutput(
        ticket_id=ticket_id,
        title=scrub_pii(validated.title),
        severity=validated.severity,
        affected_service=scrub_pii(validated.affected_service),
        created_at=created_at,
    )
    record = output.model_dump()
    record["description"] = scrub_pii(validated.description)
    _SYNTHETIC_BUG_TRACKER[ticket_id] = record
    return output.model_dump()

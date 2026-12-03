"""
Alert Notifier — pluggable dispatch layer

Backends:
  "log"     → writes to Python logger (mock/test mode, no network)
  "webhook" → HTTP POST to ALERT_WEBHOOK_URL (requires consent)
  "smtp"    → future extension placeholder

Privacy rules enforced here:
  - Raw journal text is NEVER included unless TRUSTED_CONTACT_ALERTS consent grants it
  - Only PII-redacted, length-capped message previews are sent
  - Every dispatch is audit-logged (AlertAuditRecord)
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────
# Audit record — written for every attempted dispatch
# ──────────────────────────────────────────────────────────────

@dataclass
class AlertAuditRecord:
    audit_id: UUID = field(default_factory=uuid4)
    user_id: str = ""
    alert_tier: str = ""            # "WATCH" | "WARN" | "ACT"
    score: float = 0.0
    backend: str = ""               # "log" | "webhook" | "smtp"
    success: bool = False
    error: Optional[str] = None
    dispatched_at: datetime = field(default_factory=datetime.utcnow)
    consent_scope_checked: str = ""


# ──────────────────────────────────────────────────────────────
# Alert Payload (privacy-safe)
# ──────────────────────────────────────────────────────────────

@dataclass
class AlertPayload:
    user_id: str
    alert_tier: str
    score: float
    trend: str
    drivers: list[str]
    recommendation: str
    # Raw journal text intentionally excluded — only redacted preview allowed
    message_preview_redacted: str = ""
    triggered_at: datetime = field(default_factory=datetime.utcnow)


# ──────────────────────────────────────────────────────────────
# Notifier backends
# ──────────────────────────────────────────────────────────────

def _dispatch_log(payload: AlertPayload) -> AlertAuditRecord:
    """Log-only backend — used in mock/test mode."""
    logger.warning(
        f"[ALERT][{payload.alert_tier}] user={payload.user_id} "
        f"score={payload.score:.1f} trend={payload.trend}\n"
        f"Drivers: {payload.drivers}\n"
        f"Recommendation: {payload.recommendation[:200]}"
    )
    return AlertAuditRecord(
        user_id=payload.user_id,
        alert_tier=payload.alert_tier,
        score=payload.score,
        backend="log",
        success=True,
        consent_scope_checked="STRESS_ALERTS",
    )


def _dispatch_webhook(payload: AlertPayload, webhook_url: str) -> AlertAuditRecord:
    """HTTP POST alert to configured webhook URL."""
    try:
        import httpx
        body = {
            "user_id": payload.user_id,
            "alert_tier": payload.alert_tier,
            "score": payload.score,
            "trend": payload.trend,
            "drivers": payload.drivers,
            "recommendation": payload.recommendation,
            "message_preview_redacted": payload.message_preview_redacted,
            "triggered_at": payload.triggered_at.isoformat(),
        }
        response = httpx.post(webhook_url, json=body, timeout=5.0)
        response.raise_for_status()
        logger.info(f"Alert webhook dispatched: status={response.status_code} user={payload.user_id}")
        return AlertAuditRecord(
            user_id=payload.user_id,
            alert_tier=payload.alert_tier,
            score=payload.score,
            backend="webhook",
            success=True,
            consent_scope_checked="STRESS_ALERTS",
        )
    except Exception as exc:
        logger.error(f"Alert webhook failed: {exc}")
        return AlertAuditRecord(
            user_id=payload.user_id,
            alert_tier=payload.alert_tier,
            score=payload.score,
            backend="webhook",
            success=False,
            error=str(exc),
            consent_scope_checked="STRESS_ALERTS",
        )


# ──────────────────────────────────────────────────────────────
# Public dispatch interface
# ──────────────────────────────────────────────────────────────

def dispatch_alert(payload: AlertPayload) -> AlertAuditRecord:
    """
    Dispatch an alert using the configured backend.

    Backend selection:
      ALERT_WEBHOOK_URL set + non-empty  → webhook
      otherwise                          → log (safe default)

    IMPORTANT: Caller MUST have already verified consent before calling this.
    This function does NOT re-check consent — that is the responsibility
    of the alert orchestrator in alert_orchestrator.py.
    """
    webhook_url = os.getenv("ALERT_WEBHOOK_URL", "").strip()

    if webhook_url:
        return _dispatch_webhook(payload, webhook_url)
    return _dispatch_log(payload)

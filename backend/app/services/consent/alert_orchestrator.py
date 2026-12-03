"""
Alert Orchestrator

Coordinates the full proactive alert pipeline:
  1. Compute forecast from mood/risk history
  2. Check alert_tier — skip if NONE
  3. Verify user consent (STRESS_ALERTS scope, minimum)
  4. If consent=True AND tier >= threshold → dispatch alert
  5. Write audit record
  6. Return AlertResult with full audit trail

This is the ONLY place that connects forecaster → consent → notifier.
No other module may dispatch alerts directly.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional
from uuid import UUID

from app.core.schemas import ConsentScope
from app.services.forecasting.forecaster import (
    MoodPoint,
    RiskPoint,
    StressPeakForecast,
    compute_forecast,
)
from app.services.consent.consent_manager import check_consent
from app.services.consent.alert_notifier import (
    AlertAuditRecord,
    AlertPayload,
    dispatch_alert,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────
# Result type
# ──────────────────────────────────────────────────────────────

@dataclass
class AlertResult:
    forecast: StressPeakForecast
    alert_dispatched: bool
    alert_blocked_reason: Optional[str]       # "no_consent" | "tier_below_threshold" | None
    audit_record: Optional[AlertAuditRecord]
    preventive_suggestions: List[str] = field(default_factory=list)


# ──────────────────────────────────────────────────────────────
# Tier thresholds — which tier needs consent to trigger?
# ──────────────────────────────────────────────────────────────

_TIER_ORDER = {"NONE": 0, "WATCH": 1, "WARN": 2, "ACT": 3}


def _tier_meets_threshold(tier: str, threshold: str) -> bool:
    return _TIER_ORDER.get(tier, 0) >= _TIER_ORDER.get(threshold, 1)


# ──────────────────────────────────────────────────────────────
# Public Interface
# ──────────────────────────────────────────────────────────────

def run_alert_pipeline(
    user_id: str,
    mood_points: List[MoodPoint],
    risk_points: Optional[List[RiskPoint]] = None,
    alert_threshold_tier: str = "WARN",
    window_days: int = 7,
    message_preview: str = "",
) -> AlertResult:
    """
    Full proactive alert pipeline.

    Steps:
      1. Compute StressPeakForecast
      2. If alert_tier < threshold → return early (no consent check needed)
      3. Check STRESS_ALERTS consent
      4. If consented → dispatch alert via notifier
      5. Return AlertResult with full audit

    alert_threshold_tier: minimum tier to trigger alert ("WATCH"|"WARN"|"ACT")
    """
    # ── Step 1: Forecast ──────────────────────────────────────
    forecast = compute_forecast(
        mood_points=mood_points,
        risk_points=risk_points,
        window_days=window_days,
    )

    logger.info(
        f"AlertPipeline: user={user_id} score={forecast.score} "
        f"tier={forecast.alert_tier} trend={forecast.trend}"
    )

    # ── Step 2: Tier threshold check ──────────────────────────
    if not _tier_meets_threshold(forecast.alert_tier, alert_threshold_tier):
        return AlertResult(
            forecast=forecast,
            alert_dispatched=False,
            alert_blocked_reason="tier_below_threshold",
            audit_record=None,
            preventive_suggestions=_extract_suggestions(forecast),
        )

    # ── Step 3: Consent check ─────────────────────────────────
    has_consent = check_consent(user_id, ConsentScope.STRESS_ALERTS)
    if not has_consent:
        logger.info(f"Alert blocked: user={user_id} has no STRESS_ALERTS consent")
        return AlertResult(
            forecast=forecast,
            alert_dispatched=False,
            alert_blocked_reason="no_consent",
            audit_record=None,
            preventive_suggestions=_extract_suggestions(forecast),
        )

    # ── Step 4: Dispatch ──────────────────────────────────────
    payload = AlertPayload(
        user_id=user_id,
        alert_tier=forecast.alert_tier,
        score=forecast.score,
        trend=forecast.trend,
        drivers=forecast.drivers,
        recommendation=forecast.recommendation,
        message_preview_redacted=message_preview[:200],
    )
    audit = dispatch_alert(payload)

    logger.info(
        f"Alert dispatched: user={user_id} tier={forecast.alert_tier} "
        f"success={audit.success}"
    )

    return AlertResult(
        forecast=forecast,
        alert_dispatched=audit.success,
        alert_blocked_reason=None,
        audit_record=audit,
        preventive_suggestions=_extract_suggestions(forecast),
    )


def _extract_suggestions(forecast: StressPeakForecast) -> List[str]:
    """Split recommendation into bullet-point list for the UI."""
    lines = forecast.recommendation.splitlines()
    return [l.lstrip("•").strip() for l in lines if l.strip() and l.strip() != lines[0].strip()]

"""
Quality Gate 4 — Risk Forecasting & Consent-Based Alert Tests

Synthetic 14-day user trajectory:
  Days 1–5:   Stable (mood 3–4, LOW risk)
  Days 6–9:   Gradual decline (mood 2–3, MODERATE/ELEVATED risk, sleep disruption)
  Days 10–12: Escalation (mood 1–2, ELEVATED risk, hopelessness + isolation)
  Days 13–14: Crisis markers (mood 1, ELEVATED/CRITICAL, burdensomeness)

Assertions:
  - Forecast score increases monotonically as trajectory worsens
  - Preventive suggestions surface BEFORE day 10 crisis (early detection)
  - Alert is dispatched when consent=True AND tier >= threshold
  - Alert is BLOCKED when consent=False
  - Right-to-deletion wipes consent records
  - Forecast drivers contain plain-English explanations
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path
from typing import List

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "backend"))

from app.services.forecasting.forecaster import (
    MoodPoint,
    RiskPoint,
    StressPeakForecast,
    compute_forecast,
)
from app.services.consent.consent_manager import (
    ConsentStoreMock,
    ConsentScope,
    check_consent,
    get_consent_store,
)
from app.services.consent.alert_notifier import AlertPayload, dispatch_alert
from app.services.consent.alert_orchestrator import run_alert_pipeline, AlertResult
from app.core.schemas import ConsentScope as SchemaConsentScope


# ──────────────────────────────────────────────────────────────
# Synthetic 14-day trajectory builder
# ──────────────────────────────────────────────────────────────

_BASE_DATE = date(2024, 11, 1)


def _day(n: int) -> date:
    return _BASE_DATE + timedelta(days=n - 1)


STABLE_PHASE = [
    MoodPoint(date=_day(1), score=4, tags=[]),
    MoodPoint(date=_day(2), score=4, tags=[]),
    MoodPoint(date=_day(3), score=3, tags=[]),
    MoodPoint(date=_day(4), score=4, tags=[]),
    MoodPoint(date=_day(5), score=3, tags=[]),
]

DECLINE_PHASE = [
    MoodPoint(date=_day(6), score=3, tags=["poor_sleep"]),
    MoodPoint(date=_day(7), score=2, tags=["poor_sleep", "low_energy"]),
    MoodPoint(date=_day(8), score=2, tags=["poor_sleep", "low_energy", "late_night_entry"]),
    MoodPoint(date=_day(9), score=2, tags=["low_energy", "late_night_entry"]),
]

ESCALATION_PHASE = [
    MoodPoint(date=_day(10), score=2, tags=["hopelessness", "poor_sleep", "late_night_entry"]),
    MoodPoint(date=_day(11), score=1, tags=["hopelessness", "isolation", "late_night_entry"]),
    MoodPoint(date=_day(12), score=1, tags=["hopelessness", "isolation", "low_energy"]),
]

CRISIS_PHASE = [
    MoodPoint(date=_day(13), score=1, tags=["burdensomeness", "hopelessness", "isolation"]),
    MoodPoint(date=_day(14), score=1, tags=["burdensomeness", "hopelessness", "isolation", "poor_sleep"]),
]

RISK_HISTORY = [
    RiskPoint(date=_day(1), risk_level="LOW"),
    RiskPoint(date=_day(2), risk_level="LOW"),
    RiskPoint(date=_day(3), risk_level="LOW"),
    RiskPoint(date=_day(4), risk_level="LOW"),
    RiskPoint(date=_day(5), risk_level="LOW"),
    RiskPoint(date=_day(6), risk_level="MODERATE"),
    RiskPoint(date=_day(7), risk_level="MODERATE"),
    RiskPoint(date=_day(8), risk_level="ELEVATED"),
    RiskPoint(date=_day(9), risk_level="ELEVATED"),
    RiskPoint(date=_day(10), risk_level="ELEVATED"),
    RiskPoint(date=_day(11), risk_level="ELEVATED"),
    RiskPoint(date=_day(12), risk_level="ELEVATED"),
    RiskPoint(date=_day(13), risk_level="ELEVATED"),
    RiskPoint(date=_day(14), risk_level="ELEVATED"),
]


# ──────────────────────────────────────────────────────────────
# Forecast accuracy tests
# ──────────────────────────────────────────────────────────────

def test_stable_phase_score_is_low():
    """Days 1–5 (stable) must produce a low forecast score."""
    forecast = compute_forecast(STABLE_PHASE, RISK_HISTORY[:5], window_days=5)
    assert forecast.score < 35, (
        f"Stable phase score should be < 35, got {forecast.score}"
    )
    assert forecast.alert_tier in ("NONE", "WATCH")


def test_decline_phase_score_rises():
    """Days 6–9 (decline) must produce a higher score than stable phase."""
    stable = compute_forecast(STABLE_PHASE, RISK_HISTORY[:5], window_days=5)
    decline = compute_forecast(STABLE_PHASE + DECLINE_PHASE, RISK_HISTORY[:9], window_days=7)
    assert decline.score > stable.score, (
        f"Decline phase score ({decline.score}) should exceed stable ({stable.score})"
    )


def test_escalation_phase_triggers_warn_or_act():
    """Days 10–12 must produce WARN or ACT alert tier (early detection)."""
    all_points = STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE
    all_risk = RISK_HISTORY[:12]
    forecast = compute_forecast(all_points, all_risk, window_days=7)
    assert forecast.alert_tier in ("WARN", "ACT"), (
        f"Escalation phase should trigger WARN/ACT, got {forecast.alert_tier} (score={forecast.score})"
    )


def test_crisis_phase_score_is_high():
    """Days 13–14 must produce a high score >= 55."""
    all_points = STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE + CRISIS_PHASE
    forecast = compute_forecast(all_points, RISK_HISTORY, window_days=7)
    assert forecast.score >= 55, (
        f"Crisis phase score should be >= 55, got {forecast.score}"
    )
    assert forecast.alert_tier in ("WARN", "ACT")


def test_score_monotonically_increases_across_phases():
    """Score must increase as the trajectory worsens through all 4 phases."""
    s1 = compute_forecast(STABLE_PHASE, RISK_HISTORY[:5], window_days=5).score
    s2 = compute_forecast(STABLE_PHASE + DECLINE_PHASE, RISK_HISTORY[:9], window_days=7).score
    s3 = compute_forecast(
        STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE, RISK_HISTORY[:12], window_days=7
    ).score
    s4 = compute_forecast(
        STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE + CRISIS_PHASE,
        RISK_HISTORY, window_days=7
    ).score
    assert s1 < s2, f"Phase 1→2 score should rise: {s1} < {s2}"
    assert s2 < s3, f"Phase 2→3 score should rise: {s2} < {s3}"
    assert s3 <= s4, f"Phase 3→4 score should not fall: {s3} <= {s4}"


def test_forecast_drivers_are_plain_english():
    """All driver bullets must be non-empty human-readable strings."""
    all_points = STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE + CRISIS_PHASE
    forecast = compute_forecast(all_points, RISK_HISTORY, window_days=7)
    assert len(forecast.drivers) > 0
    for driver in forecast.drivers:
        assert isinstance(driver, str) and len(driver) > 10, (
            f"Driver is too short or not a string: '{driver}'"
        )


def test_forecast_recommendation_non_empty():
    """Recommendation must be a meaningful string for all tiers."""
    for points, risk in [
        (STABLE_PHASE, RISK_HISTORY[:5]),
        (STABLE_PHASE + DECLINE_PHASE, RISK_HISTORY[:9]),
        (STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE + CRISIS_PHASE, RISK_HISTORY),
    ]:
        forecast = compute_forecast(points, risk, window_days=min(7, len(points)))
        assert isinstance(forecast.recommendation, str) and len(forecast.recommendation) > 20


def test_preventive_suggestions_surface_before_crisis():
    """
    Preventive recommendations must appear at the ESCALATION phase
    (days 10–12), BEFORE the CRISIS phase (days 13–14).
    This is the core early-detection value proposition.
    """
    # At end of decline phase (day 9) — should start showing suggestions
    decline_forecast = compute_forecast(
        STABLE_PHASE + DECLINE_PHASE, RISK_HISTORY[:9], window_days=7
    )
    # By escalation phase must have WARN or ACT with specific suggestions
    escalation_forecast = compute_forecast(
        STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE, RISK_HISTORY[:12], window_days=7
    )
    assert escalation_forecast.alert_tier in ("WARN", "ACT"), (
        "Preventive alert should trigger at escalation phase, before full crisis"
    )
    # Recommendation should mention professional or coping action
    rec = escalation_forecast.recommendation.lower()
    assert any(word in rec for word in ["counsellor", "therapist", "breathing", "relax", "sleep", "professional"]), (
        f"Recommendation at escalation phase should mention professional/coping action.\nGot: {rec[:200]}"
    )


# ──────────────────────────────────────────────────────────────
# Consent & alert dispatch tests
# ──────────────────────────────────────────────────────────────

def test_alert_dispatched_when_consent_granted():
    """Alert MUST be dispatched when user has STRESS_ALERTS consent and tier >= WARN."""
    store = ConsentStoreMock()
    store.grant("user_consent_test_1", SchemaConsentScope.STRESS_ALERTS)

    # Patch the global store temporarily
    import app.services.consent.consent_manager as cm
    original = cm._mock_store
    cm._mock_store = store

    all_points = STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE + CRISIS_PHASE
    result = run_alert_pipeline(
        user_id="user_consent_test_1",
        mood_points=all_points,
        risk_points=RISK_HISTORY,
        alert_threshold_tier="WARN",
    )

    cm._mock_store = original  # restore

    assert result.alert_dispatched is True, (
        f"Alert should be dispatched. tier={result.forecast.alert_tier} score={result.forecast.score}"
    )
    assert result.alert_blocked_reason is None
    assert result.audit_record is not None
    assert result.audit_record.success is True


def test_alert_blocked_when_no_consent():
    """Alert MUST be blocked when user has NOT granted STRESS_ALERTS consent."""
    store = ConsentStoreMock()
    # Do NOT grant STRESS_ALERTS

    import app.services.consent.consent_manager as cm
    original = cm._mock_store
    cm._mock_store = store

    all_points = STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE + CRISIS_PHASE
    result = run_alert_pipeline(
        user_id="user_no_consent",
        mood_points=all_points,
        risk_points=RISK_HISTORY,
        alert_threshold_tier="WARN",
    )

    cm._mock_store = original  # restore

    assert result.alert_dispatched is False
    assert result.alert_blocked_reason == "no_consent"
    assert result.audit_record is None


def test_alert_blocked_after_consent_revoked():
    """Alert MUST be blocked after user revokes STRESS_ALERTS consent."""
    store = ConsentStoreMock()
    store.grant("user_revoke_test", SchemaConsentScope.STRESS_ALERTS)
    store.revoke("user_revoke_test", SchemaConsentScope.STRESS_ALERTS)

    assert store.check("user_revoke_test", SchemaConsentScope.STRESS_ALERTS) is False


def test_alert_blocked_when_tier_below_threshold():
    """Alert MUST NOT fire when forecast tier is below the configured threshold."""
    store = ConsentStoreMock()
    store.grant("user_low_tier", SchemaConsentScope.STRESS_ALERTS)

    import app.services.consent.consent_manager as cm
    original = cm._mock_store
    cm._mock_store = store

    # Only stable phase — should produce NONE/WATCH tier
    result = run_alert_pipeline(
        user_id="user_low_tier",
        mood_points=STABLE_PHASE,
        risk_points=RISK_HISTORY[:5],
        alert_threshold_tier="ACT",   # Very high threshold — should not trigger
        window_days=5,
    )

    cm._mock_store = original

    assert result.alert_dispatched is False
    assert result.alert_blocked_reason == "tier_below_threshold"


# ──────────────────────────────────────────────────────────────
# Consent management tests
# ──────────────────────────────────────────────────────────────

def test_consent_grant_and_check():
    store = ConsentStoreMock()
    store.grant("u1", SchemaConsentScope.MOOD_TRACKING)
    assert store.check("u1", SchemaConsentScope.MOOD_TRACKING) is True
    assert store.check("u1", SchemaConsentScope.STRESS_ALERTS) is False


def test_consent_revoke_blocks_check():
    store = ConsentStoreMock()
    store.grant("u2", SchemaConsentScope.STRESS_ALERTS)
    assert store.check("u2", SchemaConsentScope.STRESS_ALERTS) is True
    store.revoke("u2", SchemaConsentScope.STRESS_ALERTS)
    assert store.check("u2", SchemaConsentScope.STRESS_ALERTS) is False


def test_right_to_deletion():
    """Delete all consent records removes every scope for the user."""
    store = ConsentStoreMock()
    store.grant("u3", SchemaConsentScope.MOOD_TRACKING)
    store.grant("u3", SchemaConsentScope.STRESS_ALERTS)
    store.grant("u3", SchemaConsentScope.ANONYMOUS_ANALYTICS)
    assert len(store.get_all("u3")) == 3
    count = store.delete_all("u3")
    assert count == 3
    assert len(store.get_all("u3")) == 0
    assert store.check("u3", SchemaConsentScope.MOOD_TRACKING) is False


# ──────────────────────────────────────────────────────────────
# Forecast API endpoint integration test
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_forecast_endpoint():
    """POST /forecast/ returns valid ForecastResponse for escalation-phase input."""
    from httpx import AsyncClient, ASGITransport
    from app.main import app

    mood_input = [
        {"date": str(_day(i + 1)), "score": p.score, "tags": p.tags}
        for i, p in enumerate(STABLE_PHASE + DECLINE_PHASE + ESCALATION_PHASE)
    ]
    risk_input = [
        {"date": str(_day(i + 1)), "risk_level": r.risk_level}
        for i, r in enumerate(RISK_HISTORY[:12])
    ]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/forecast/",
            json={
                "user_id": "test_user",
                "mood_points": mood_input,
                "risk_points": risk_input,
                "window_days": 7,
            },
        )

    assert response.status_code == 200, response.text
    body = response.json()
    assert "score" in body
    assert body["score"] > 0
    assert body["trend"] in ("IMPROVING", "STABLE", "WORSENING", "VOLATILE")
    assert body["alert_tier"] in ("NONE", "WATCH", "WARN", "ACT")
    assert len(body["drivers"]) > 0
    assert len(body["recommendation"]) > 20


@pytest.mark.asyncio
async def test_consent_endpoints():
    """Consent grant → check → revoke → delete flow via API."""
    from httpx import AsyncClient, ASGITransport
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Grant
        r = await client.post("/consent/grant", json={"user_id": "api_user", "scope": "MOOD_TRACKING"})
        assert r.status_code == 201
        assert r.json()["status"] == "granted"

        # Check
        r2 = await client.get("/consent/api_user")
        assert r2.status_code == 200
        scopes = {item["scope"]: item["granted"] for item in r2.json()}
        assert scopes.get("MOOD_TRACKING") is True

        # Revoke
        r3 = await client.post("/consent/revoke", json={"user_id": "api_user", "scope": "MOOD_TRACKING"})
        assert r3.json()["status"] == "revoked"

        # Delete
        r4 = await client.delete("/consent/api_user")
        assert r4.json()["records_removed"] >= 1

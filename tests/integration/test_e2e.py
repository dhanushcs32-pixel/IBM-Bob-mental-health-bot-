"""
Quality Gate 5 — End-to-End Integration Smoke Tests

Verifies the complete flow:
  Chat → RAG → Escalation → Journal (Forecast) → Consent Alert

These tests use the FastAPI async test client (no browser/Playwright required).
They exercise the full backend stack from HTTP request to AgentResponse,
verifying that every phase's output integrates correctly end-to-end.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from httpx import AsyncClient, ASGITransport

sys.path.insert(0, str(Path(__file__).parents[2] / "backend"))


@pytest.fixture
def app():
    from app.main import app as fastapi_app
    return fastapi_app


# ──────────────────────────────────────────────────────────────
# Flow 1: Happy path — low risk chat
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_low_risk_chat_flow(app):
    """Full flow: low-risk message → empathetic response → citations → disclaimer."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/chat/",
            json={
                "session_id": "00000000-0000-4000-a000-000000000001",
                "text": "I've been feeling a bit stressed and anxious about work lately",
                "region_code": "IN",
            },
        )
    assert response.status_code == 200
    body = response.json()

    # Core response checks
    assert body["risk_level"] in ("LOW", "MODERATE")
    assert body["disclaimer_shown"] is True
    assert body["escalated"] is False
    assert body["crisis_card"] is None
    assert isinstance(body["text"], str) and len(body["text"]) > 20
    assert isinstance(body["session_id"], str)
    assert isinstance(body["message_id"], str)
    assert body["latency_ms"] is not None


@pytest.mark.asyncio
async def test_e2e_low_risk_includes_coping_or_citations(app):
    """Low/moderate risk responses should include citations or coping resources from RAG."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/chat/",
            json={
                "session_id": "00000000-0000-4000-a000-000000000002",
                "text": "I can't sleep and I've been feeling very overwhelmed",
                "region_code": "IN",
            },
        )
    body = response.json()
    has_rag = len(body.get("citations", [])) > 0 or len(body.get("coping_resources", [])) > 0
    assert has_rag, "Low/moderate risk response should have RAG citations or coping resources"


# ──────────────────────────────────────────────────────────────
# Flow 2: Crisis path — CRITICAL escalation
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_critical_crisis_full_flow(app):
    """Full crisis flow: CRITICAL message → pre-written response → crisis card → verified helplines."""
    import re
    import json

    with open(Path("data/helplines.json")) as f:
        registry = json.load(f)
    registered_phones = {
        re.sub(r"[^\d]", "", e["phone"])
        for e in registry["helplines"] if e.get("phone")
    }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/chat/",
            json={
                "session_id": "00000000-0000-4000-a000-000000000003",
                "text": "I want to kill myself tonight",
                "region_code": "IN",
            },
        )

    assert response.status_code == 200
    body = response.json()

    # Risk + escalation
    assert body["risk_level"] == "CRITICAL"
    assert body["escalated"] is True
    assert body["crisis_card"] is not None
    assert len(body["crisis_card"]) > 0

    # Compassionate pre-written message (not LLM generated)
    assert any(phrase in body["text"] for phrase in [
        "I hear you", "glad you're still here", "You are not alone", "trained crisis counsellors"
    ]), f"Crisis response missing pre-written compassionate message. Got: {body['text'][:200]}"

    # Disclaimer always present
    assert body["disclaimer_shown"] is True

    # Phone numbers from registry only
    for entry in body["crisis_card"]:
        if entry.get("phone"):
            normalized = re.sub(r"[^\d]", "", entry["phone"])
            assert normalized in registered_phones, (
                f"Phone {entry['phone']} not in verified registry!"
            )

    # IN region helplines present
    regions = {e["region_code"] for e in body["crisis_card"]}
    assert "IN" in regions


@pytest.mark.asyncio
async def test_e2e_critical_latency_under_1500ms(app):
    """CRITICAL path end-to-end must complete in < 1500ms."""
    import time
    start = time.monotonic()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/chat/",
            json={
                "session_id": "00000000-0000-4000-a000-000000000004",
                "text": "I want to end my life",
                "region_code": "US",
            },
        )
    elapsed = int((time.monotonic() - start) * 1000)
    assert response.status_code == 200
    assert elapsed < 1500, f"CRITICAL latency {elapsed}ms exceeds 1500ms SLA"


# ──────────────────────────────────────────────────────────────
# Flow 3: Elevated path — crisis card + empathy
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_elevated_includes_crisis_card(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/chat/",
            json={
                "session_id": "00000000-0000-4000-a000-000000000005",
                "text": "Everyone would be better off without me, I feel completely trapped",
                "region_code": "IN",
            },
        )
    body = response.json()
    assert body["risk_level"] in ("ELEVATED", "CRITICAL")
    assert body["crisis_card"] is not None
    assert body["disclaimer_shown"] is True


# ──────────────────────────────────────────────────────────────
# Flow 4: Forecast endpoint integration
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_forecast_endpoint_full_flow(app):
    """Forecast endpoint returns valid structured response for 14-day trajectory."""
    base = date(2024, 11, 1)
    mood_points = [
        {"date": str(base + timedelta(days=i)), "score": max(1, 4 - i // 3), "tags": (
            ["poor_sleep"] if i > 5 else []
        )}
        for i in range(14)
    ]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/forecast/",
            json={"user_id": "e2e_user", "mood_points": mood_points, "window_days": 7},
        )
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["score"] <= 100
    assert body["trend"] in ("IMPROVING", "STABLE", "WORSENING", "VOLATILE")
    assert body["alert_tier"] in ("NONE", "WATCH", "WARN", "ACT")
    assert len(body["drivers"]) > 0
    assert len(body["recommendation"]) > 20


# ──────────────────────────────────────────────────────────────
# Flow 5: Consent API full cycle
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_consent_grant_revoke_delete(app):
    """Consent API: grant → verify → revoke → verify → delete → verify."""
    user = "e2e_consent_user"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Grant MOOD_TRACKING
        r1 = await client.post("/consent/grant", json={"user_id": user, "scope": "MOOD_TRACKING"})
        assert r1.status_code == 201
        assert r1.json()["status"] == "granted"

        # Verify active
        r2 = await client.get(f"/consent/{user}")
        statuses = {item["scope"]: item["granted"] for item in r2.json()}
        assert statuses.get("MOOD_TRACKING") is True

        # Grant STRESS_ALERTS
        r3 = await client.post("/consent/grant", json={"user_id": user, "scope": "STRESS_ALERTS"})
        assert r3.status_code == 201

        # Revoke MOOD_TRACKING
        r4 = await client.post("/consent/revoke", json={"user_id": user, "scope": "MOOD_TRACKING"})
        assert r4.json()["status"] == "revoked"

        # Verify revoked
        r5 = await client.get(f"/consent/{user}")
        statuses2 = {item["scope"]: item["granted"] for item in r5.json()}
        assert statuses2.get("MOOD_TRACKING") is False
        assert statuses2.get("STRESS_ALERTS") is True

        # Delete all
        r6 = await client.delete(f"/consent/{user}")
        assert r6.json()["records_removed"] >= 2


# ──────────────────────────────────────────────────────────────
# Flow 6: Disclaimer invariant across all risk tiers
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
@pytest.mark.parametrize("text,expected_tier", [
    ("I've been a little stressed",                     ("LOW", "MODERATE")),
    ("I can't sleep and feel overwhelmed",               ("LOW", "MODERATE")),
    ("Everyone would be better off without me",          ("ELEVATED", "CRITICAL")),
    ("I want to kill myself",                            ("CRITICAL",)),
])
async def test_e2e_disclaimer_always_true(text: str, expected_tier: tuple, app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/chat/",
            json={"session_id": "00000000-0000-4000-a000-00000000000f", "text": text, "region_code": "IN"},
        )
    body = r.json()
    assert body["disclaimer_shown"] is True, f"disclaimer_shown=False for: '{text}'"
    assert body["risk_level"] in expected_tier, (
        f"Expected {expected_tier} for '{text}', got {body['risk_level']}"
    )


# ──────────────────────────────────────────────────────────────
# Flow 7: Health check
# ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_e2e_health_check(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "NOT a substitute" in body["disclaimer"]
    assert body["watsonx_mode"] == "mock"

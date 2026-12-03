"""Phase 1 integration test — FastAPI boots and /health responds cleanly."""

from __future__ import annotations

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_health_endpoint():
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["watsonx_mode"] == "mock"
    assert "disclaimer" in body
    assert "NOT a substitute" in body["disclaimer"]
    assert body["model_instruct"] == "ibm/granite-3-8b-instruct"
    assert body["model_guardian"] == "ibm/granite-guardian-3-8b"


@pytest.mark.asyncio
async def test_chat_endpoint_low_risk():
    """Chat endpoint returns a valid AgentResponse for a low-risk message."""
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/chat/",
            json={
                "session_id": "123e4567-e89b-12d3-a456-426614174000",
                "text": "I've been feeling a bit stressed lately",
                "region_code": "IN",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["disclaimer_shown"] is True
    assert body["risk_level"] in ("LOW", "MODERATE")
    assert "text" in body

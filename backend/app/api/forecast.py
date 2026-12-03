"""
/forecast endpoint — returns stress-peak forecast for a user.

POST /forecast/
  Body: ForecastRequest (user_id, mood_points, risk_points)
  Returns: ForecastResponse (score, trend, drivers, recommendation, alert_tier)
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.forecasting.forecaster import (
    MoodPoint,
    RiskPoint,
    StressPeakForecast,
    compute_forecast,
)

router = APIRouter()


class MoodPointIn(BaseModel):
    date: date
    score: int = Field(ge=1, le=5)
    tags: List[str] = Field(default_factory=list)


class RiskPointIn(BaseModel):
    date: date
    risk_level: str = "LOW"


class ForecastRequest(BaseModel):
    user_id: str
    mood_points: List[MoodPointIn]
    risk_points: Optional[List[RiskPointIn]] = None
    window_days: int = Field(default=7, ge=3, le=30)


class ForecastResponse(BaseModel):
    score: float
    trend: str
    alert_tier: str
    drivers: List[str]
    recommendation: str
    window_days: int


@router.post("/", response_model=ForecastResponse)
async def get_forecast(request: ForecastRequest) -> ForecastResponse:
    mood_points = [MoodPoint(date=p.date, score=p.score, tags=p.tags) for p in request.mood_points]
    risk_points = (
        [RiskPoint(date=p.date, risk_level=p.risk_level) for p in request.risk_points]
        if request.risk_points else []
    )

    forecast: StressPeakForecast = compute_forecast(
        mood_points=mood_points,
        risk_points=risk_points,
        window_days=request.window_days,
    )

    return ForecastResponse(
        score=forecast.score,
        trend=forecast.trend,
        alert_tier=forecast.alert_tier,
        drivers=forecast.drivers,
        recommendation=forecast.recommendation,
        window_days=forecast.window_days,
    )

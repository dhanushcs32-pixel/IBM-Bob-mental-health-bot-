"""
/health endpoint — liveness probe and configuration summary.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter()
settings = get_settings()


class HealthResponse(BaseModel):
    status: str
    version: str
    watsonx_mode: str
    model_instruct: str
    model_guardian: str
    model_embedding: str
    disclaimer: str


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version="1.0.0",
        watsonx_mode=settings.watsonx_mode,
        model_instruct=settings.model_instruct,
        model_guardian=settings.model_guardian,
        model_embedding=settings.model_embedding,
        disclaimer=(
            "This service provides educational and emotional support only. "
            "It is NOT a substitute for professional medical advice, "
            "therapy, diagnosis, or emergency services."
        ),
    )

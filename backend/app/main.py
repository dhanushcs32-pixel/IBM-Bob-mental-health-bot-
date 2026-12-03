"""
FastAPI application entry point.

Mounts:
  GET  /health        — liveness + config summary
  POST /chat          — main conversation endpoint (Phase 2+)
  POST /journal       — journaling endpoint (Phase 5+)
  POST /consent       — consent management (Phase 5+)
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.models.database import init_db
from app.api.health import router as health_router
from app.api.chat import router as chat_router
from app.api.forecast import router as forecast_router
from app.api.consent import router as consent_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("mha_agent")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Starting Mental Health Awareness Agent …")
    logger.info(f"   WATSONX_MODE : {settings.watsonx_mode}")
    logger.info(f"   MODEL        : {settings.model_instruct}")
    await init_db()
    logger.info("✅ Database initialised.")
    yield
    logger.info("👋 Shutting down Mental Health Awareness Agent.")


app = FastAPI(
    title="Mental Health Awareness & Suicide Prevention Agent",
    description=(
        "An empathetic, proactive, and safe AI agent powered by IBM watsonx. "
        "⚠️ This service provides educational and emotional support — "
        "it is NOT a substitute for professional medical advice or emergency services."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────
app.include_router(health_router, tags=["System"])
app.include_router(chat_router, prefix="/chat", tags=["Conversation"])
app.include_router(forecast_router, prefix="/forecast", tags=["Forecasting"])
app.include_router(consent_router, prefix="/consent", tags=["Consent"])

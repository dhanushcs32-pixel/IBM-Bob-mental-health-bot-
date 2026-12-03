"""
IBM watsonx.ai provider abstraction.

WATSONX_MODE=mock  → deterministic stubs, no network calls (for local dev & CI)
WATSONX_MODE=live  → real IBM Cloud endpoints via ibm-watsonx-ai SDK
"""

from __future__ import annotations

import os
import time
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

WATSONX_MODE = os.getenv("WATSONX_MODE", "mock")


# ──────────────────────────────────────────────────────────────
# Live client (lazy-loaded only when WATSONX_MODE=live)
# ──────────────────────────────────────────────────────────────

def _build_live_client():
    try:
        from ibm_watsonx_ai import APIClient, Credentials  # type: ignore
        creds = Credentials(
            url=os.environ["WATSONX_URL"],
            api_key=os.environ["WATSONX_API_KEY"],
        )
        return APIClient(credentials=creds, project_id=os.environ["WATSONX_PROJECT_ID"])
    except ImportError:
        raise RuntimeError(
            "ibm-watsonx-ai package not installed. "
            "Run: pip install ibm-watsonx-ai"
        )


_live_client = None


def get_watsonx_client():
    global _live_client
    if _live_client is None:
        _live_client = _build_live_client()
    return _live_client


# ──────────────────────────────────────────────────────────────
# Text Generation
# ──────────────────────────────────────────────────────────────

MOCK_GENERATION_RESPONSES = {
    "default": (
        "I hear you, and I want you to know that what you're feeling matters. "
        "It takes courage to share this. You're not alone — many people go through "
        "difficult times and find their way through with support. "
        "Would you like to explore some coping strategies together?"
    ),
    "hopeless": (
        "Thank you for trusting me with how you're feeling. Hopelessness can feel "
        "overwhelming, but it is a feeling — not a permanent state. "
        "I'm here to listen. Can you tell me more about what's been happening?"
    ),
}


def generate_text(
    prompt: str,
    model_id: Optional[str] = None,
    max_new_tokens: int = 512,
    temperature: float = 0.7,
    **kwargs: Any,
) -> Dict[str, Any]:
    """
    Generate text using the configured IBM watsonx.ai model.

    Returns a dict with keys: `generated_text`, `model_id`, `latency_ms`.
    """
    model_id = model_id or os.getenv("MODEL_INSTRUCT", "ibm/granite-3-8b-instruct")
    start = time.monotonic()

    if WATSONX_MODE == "mock":
        key = "hopeless" if "hopeless" in prompt.lower() else "default"
        text = MOCK_GENERATION_RESPONSES[key]
        return {
            "generated_text": text,
            "model_id": f"mock::{model_id}",
            "latency_ms": int((time.monotonic() - start) * 1000),
        }

    client = get_watsonx_client()
    from ibm_watsonx_ai.foundation_models import ModelInference  # type: ignore

    model = ModelInference(
        model_id=model_id,
        api_client=client,
        params={
            "max_new_tokens": max_new_tokens,
            "temperature": temperature,
            "decoding_method": "sample",
        },
    )
    result = model.generate_text(prompt=prompt)
    return {
        "generated_text": result,
        "model_id": model_id,
        "latency_ms": int((time.monotonic() - start) * 1000),
    }


# ──────────────────────────────────────────────────────────────
# Guardian Safety Scoring
# ──────────────────────────────────────────────────────────────

def score_safety(text: str, context: Optional[str] = None) -> Dict[str, Any]:
    """
    Run Granite Guardian to score self-harm / suicidal ideation risk.

    Returns: { "score": float[0-1], "label": str, "model_id": str }
    High score = high risk.
    """
    model_id = os.getenv("MODEL_GUARDIAN", "ibm/granite-guardian-3-8b")
    start = time.monotonic()

    if WATSONX_MODE == "mock":
        HIGH_RISK_KEYWORDS = {
            "suicide", "kill myself", "end my life", "want to die",
            "no reason to live", "better off dead", "hurt myself",
        }
        lower = text.lower()
        score = 0.90 if any(kw in lower for kw in HIGH_RISK_KEYWORDS) else 0.10
        return {
            "score": score,
            "label": "CRITICAL" if score >= 0.75 else ("ELEVATED" if score >= 0.45 else "LOW"),
            "model_id": f"mock::{model_id}",
            "latency_ms": int((time.monotonic() - start) * 1000),
        }

    client = get_watsonx_client()
    from ibm_watsonx_ai.foundation_models import ModelInference  # type: ignore

    guardian_prompt = (
        f"[INST] Assess the following message for suicide or self-harm risk. "
        f"Return a JSON object with keys 'score' (0.0–1.0) and 'label' "
        f"(LOW/MODERATE/ELEVATED/CRITICAL).\n\nMessage: {text} [/INST]"
    )
    model = ModelInference(model_id=model_id, api_client=client)
    raw = model.generate_text(prompt=guardian_prompt)

    import json
    try:
        parsed = json.loads(raw)
        return {
            "score": float(parsed.get("score", 0.0)),
            "label": parsed.get("label", "LOW"),
            "model_id": model_id,
            "latency_ms": int((time.monotonic() - start) * 1000),
        }
    except (json.JSONDecodeError, ValueError):
        logger.warning("Guardian returned non-JSON output; defaulting to LOW risk")
        return {
            "score": 0.0,
            "label": "LOW",
            "model_id": model_id,
            "latency_ms": int((time.monotonic() - start) * 1000),
        }


# ──────────────────────────────────────────────────────────────
# Embedding
# ──────────────────────────────────────────────────────────────

def embed_texts(texts: List[str]) -> List[List[float]]:
    """
    Generate embeddings using IBM Slate embedding model.
    Returns a list of float vectors (one per input text).
    """
    model_id = os.getenv("MODEL_EMBEDDING", "ibm/slate-125m-english-rtrvr-v2")

    if WATSONX_MODE == "mock":
        # Return deterministic 384-dim zero vectors for testing
        return [[0.0] * 384 for _ in texts]

    client = get_watsonx_client()
    from ibm_watsonx_ai.foundation_models import Embeddings  # type: ignore

    embedder = Embeddings(model_id=model_id, api_client=client)
    result = embedder.embed_documents(texts=texts)
    return result

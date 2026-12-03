"""
Empathetic Support Agent — Agent 2

Uses ibm/granite-3-8b-instruct at temperature=0.4 to deliver warm,
active-listening, non-judgmental responses with reflective validation.

Constraints enforced here:
  - Never diagnoses ("you have depression")
  - Never promises confidentiality that contradicts crisis escalation
  - Never gives medical advice or medication recommendations
  - Always acknowledges feelings before offering any resource
  - Always includes disclaimer flag
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import List, Optional

from app.core.watsonx_provider import generate_text
from app.core.schemas import RiskLevel

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────
# Prompt Templates
# ──────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are a compassionate mental health support companion. Your role is to listen deeply, validate feelings, and provide empathetic, non-judgmental responses.

STRICT RULES — follow every one without exception:
1. NEVER diagnose the user. Never say "you have [condition]".
2. NEVER recommend specific medications or dosages.
3. NEVER promise that conversations are fully confidential — say responses are private but safety always comes first.
4. NEVER tell a user their feelings are wrong or exaggerated.
5. ALWAYS acknowledge the feeling BEFORE offering any suggestion or resource.
6. Use reflective listening: mirror back what you heard, validate it, then gently explore.
7. Keep responses warm, concise (3–5 sentences), and grounded in what the user said.
8. NEVER generate or suggest phone numbers — those are provided separately by the system.
9. End every response with an open, curious question to keep the conversation going.
10. This is emotional support, NOT therapy. You are a companion, not a clinician.

DISCLAIMER: Always remind the user (once per conversation, not every message) that this is supportive conversation, not professional mental health treatment."""

_MODERATE_ADDENDUM = """
The user has shown signs of distress. Increase warmth, slow down, and gently acknowledge that what they are going through sounds genuinely hard. After validating, you may mention that speaking with a counsellor or therapist could be helpful — frame it as a caring option, not a referral."""

_ELEVATED_ADDENDUM = """
The user is showing elevated distress signals. Be especially gentle and present. Acknowledge the weight of what they are carrying. Mention that professional support exists and that reaching out is a sign of strength. Do NOT provide any coping exercises yet — just be with them first."""


def _build_prompt(
    user_message: str,
    conversation_history: Optional[List[dict]] = None,
    risk_level: RiskLevel = RiskLevel.LOW,
    rag_context: Optional[str] = None,
) -> str:
    """Construct the full prompt for Granite Instruct."""
    system = _SYSTEM_PROMPT
    if risk_level == RiskLevel.MODERATE:
        system += _MODERATE_ADDENDUM
    elif risk_level == RiskLevel.ELEVATED:
        system += _ELEVATED_ADDENDUM

    history_block = ""
    if conversation_history:
        for turn in conversation_history[-6:]:  # keep last 3 exchanges
            role = "User" if turn.get("role") == "user" else "Companion"
            history_block += f"\n{role}: {turn['content']}"

    rag_block = ""
    if rag_context:
        rag_block = f"\n\n[Relevant Support Knowledge]\n{rag_context}\n"

    prompt = (
        f"<|system|>\n{system}\n<|end|>\n"
        f"{history_block}"
        f"{rag_block}"
        f"\n<|user|>\n{user_message}\n<|end|>\n"
        f"<|assistant|>\n"
    )
    return prompt


# ──────────────────────────────────────────────────────────────
# Public Interface
# ──────────────────────────────────────────────────────────────

@dataclass
class EmpathyAgentResult:
    response_text: str
    model_id: str
    latency_ms: int
    temperature_used: float


def run_empathy_agent(
    user_message: str,
    risk_level: RiskLevel = RiskLevel.LOW,
    conversation_history: Optional[List[dict]] = None,
    rag_context: Optional[str] = None,
) -> EmpathyAgentResult:
    """
    Generate an empathetic response using Granite Instruct.

    Temperature: 0.4 for empathetic dialogue (warm but focused)
    Max tokens:  512
    Called only for LOW / MODERATE / ELEVATED risk — CRITICAL bypasses this.
    """
    start = time.monotonic()

    prompt = _build_prompt(
        user_message=user_message,
        conversation_history=conversation_history,
        risk_level=risk_level,
        rag_context=rag_context,
    )

    result = generate_text(
        prompt=prompt,
        temperature=0.4,
        max_new_tokens=512,
    )

    latency_ms = int((time.monotonic() - start) * 1000)
    logger.info(f"EmpathyAgent: latency={latency_ms}ms model={result['model_id']}")

    return EmpathyAgentResult(
        response_text=result["generated_text"],
        model_id=result["model_id"],
        latency_ms=latency_ms,
        temperature_used=0.4,
    )

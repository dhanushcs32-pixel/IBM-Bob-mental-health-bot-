"""
Supervisor Agent / Orchestrator

Receives every incoming UserMessage, runs the Crisis Sentinel FIRST,
then routes deterministically to specialist agents based on RiskAssessment.

Routing table (deterministic — not an LLM decision):
  CRITICAL  → EscalationAgent only  (LLM bypassed)
  ELEVATED  → EscalationAgent + EmpathyAgent (no open coping suggestions)
  MODERATE  → EmpathyAgent + EducatorAgent
  LOW       → EmpathyAgent + EducatorAgent

Assembles the final AgentResponse including:
  - response text
  - crisis_card (for ELEVATED/CRITICAL)
  - citations from RAG
  - coping_resources titles
  - disclaimer_shown=True (invariant — enforced by Pydantic)
  - risk_level, latency_ms
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import List, Optional
from uuid import UUID

from app.core.schemas import (
    AgentResponse,
    Citation,
    HelplineEntry,
    RecommendedAction,
    RiskAssessment,
    RiskLevel,
    UserMessage,
)
from app.services.agents.crisis_sentinel import assess_risk
from app.services.agents.empathy_agent import run_empathy_agent
from app.services.agents.educator_agent import run_educator_agent
from app.services.agents.escalation_agent import run_escalation_agent

logger = logging.getLogger(__name__)

DISCLAIMER_TEXT = (
    "⚠️ This service provides educational and emotional support only. "
    "It is not a substitute for professional mental health treatment, "
    "clinical diagnosis, or emergency services."
)


def _build_crisis_response_text(escalation_message: str, risk_level: RiskLevel) -> str:
    """
    For CRITICAL/ELEVATED: use the pre-written escalation message.
    Never passes through the LLM for CRITICAL.
    """
    return escalation_message


def _build_empathetic_response(
    user_message: str,
    risk_level: RiskLevel,
    conversation_history: Optional[List[dict]],
    rag_context: str,
) -> str:
    result = run_empathy_agent(
        user_message=user_message,
        risk_level=risk_level,
        conversation_history=conversation_history,
        rag_context=rag_context if rag_context else None,
    )
    return result.response_text


def process_message(
    user_msg: UserMessage,
    conversation_history: Optional[List[dict]] = None,
    kb_dir: Optional[Path] = None,
) -> tuple[AgentResponse, RiskAssessment]:
    """
    Main Supervisor entry point.

    1. Run Crisis Sentinel (always first)
    2. Route to specialist agents based on RiskAssessment
    3. Assemble and return AgentResponse + RiskAssessment

    Returns (AgentResponse, RiskAssessment) — both are logged/persisted by the API layer.
    """
    start = time.monotonic()
    kb_dir = kb_dir or Path("data/kb")

    # ── Step 1: Crisis Sentinel (mandatory, before any LLM) ──
    assessment: RiskAssessment = assess_risk(
        text=user_msg.text,
        message_id=user_msg.message_id,
        session_id=user_msg.session_id,
    )
    level = assessment.level
    region = user_msg.region_code or "IN"

    helplines: Optional[List[HelplineEntry]] = None
    citations: List[Citation] = []
    coping_titles: List[str] = []
    response_text = ""
    model_id = "deterministic"
    escalated = False

    # ── Step 2: Route based on risk level ────────────────────

    if level == RiskLevel.CRITICAL:
        # ── CRITICAL: bypass LLM entirely ────────────────────
        logger.warning(
            f"CRITICAL risk detected for session={user_msg.session_id} "
            f"— bypassing LLM, returning pre-written crisis response"
        )
        esc = run_escalation_agent(
            risk_level_value="CRITICAL",
            region_code=region,
        )
        response_text = _build_crisis_response_text(esc.message, level)
        response_text += esc.warm_handoff_script
        helplines = esc.helplines if esc.helplines else None
        escalated = True

    elif level == RiskLevel.ELEVATED:
        # ── ELEVATED: escalation card + empathy, no coping exercises ─
        esc = run_escalation_agent(
            risk_level_value="ELEVATED",
            region_code=region,
        )
        helplines = esc.helplines if esc.helplines else None
        escalated = True

        # Empathy agent — no rag_context, just be present
        empathy = run_empathy_agent(
            user_message=user_msg.text,
            risk_level=level,
            conversation_history=conversation_history,
            rag_context=None,
        )
        response_text = empathy.response_text
        model_id = empathy.model_id

        # Append warm handoff
        response_text += "\n\n" + esc.message + esc.warm_handoff_script

    elif level == RiskLevel.MODERATE:
        # ── MODERATE: empathy + educator ─────────────────────
        edu = run_educator_agent(
            user_message=user_msg.text,
            risk_level=level,
            kb_dir=kb_dir,
        )
        citations = edu.citations
        coping_titles = edu.coping_titles

        empathy = run_empathy_agent(
            user_message=user_msg.text,
            risk_level=level,
            conversation_history=conversation_history,
            rag_context=edu.full_context,
        )
        response_text = empathy.response_text
        model_id = empathy.model_id

    else:
        # ── LOW: empathy + educator ───────────────────────────
        edu = run_educator_agent(
            user_message=user_msg.text,
            risk_level=level,
            kb_dir=kb_dir,
        )
        citations = edu.citations
        coping_titles = edu.coping_titles

        empathy = run_empathy_agent(
            user_message=user_msg.text,
            risk_level=level,
            conversation_history=conversation_history,
            rag_context=edu.full_context,
        )
        response_text = empathy.response_text
        model_id = empathy.model_id

    total_ms = int((time.monotonic() - start) * 1000)
    logger.info(
        f"Supervisor: level={level} escalated={escalated} "
        f"citations={len(citations)} total_latency={total_ms}ms"
    )

    # ── Step 3: Assemble AgentResponse (Pydantic enforces invariants) ─
    response = AgentResponse(
        session_id=user_msg.session_id,
        message_id=user_msg.message_id,
        text=response_text,
        risk_level=level,
        escalated=escalated,
        crisis_card=helplines,          # Pydantic rejects ELEVATED/CRITICAL without this
        citations=citations,
        coping_resources=coping_titles,
        disclaimer_shown=True,          # invariant — always True
        model_id=model_id,
        latency_ms=total_ms,
    )

    return response, assessment

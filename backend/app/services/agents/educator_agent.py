"""
Awareness & Self-Care Educator Agent — Agent 3

Retrieves actionable coping exercises, psychoeducation, and mindfulness
micro-interventions from the RAG knowledge base and formats them as
grounded, cited suggestions tailored to the user's emotional state.

All suggestions are grounded in retrieved KB chunks — no free generation
of coping advice without a source citation.
"""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

# Langflow client path resolution (supports both installed and dev layouts)
_LANGFLOW_DIR = Path(__file__).parents[4] / "langflow"
if str(_LANGFLOW_DIR) not in sys.path:
    sys.path.insert(0, str(_LANGFLOW_DIR))

try:
    from langflow_client import get_langflow_client
    from app.services.rag.retriever import RetrievedContext
    _LANGFLOW_AVAILABLE = True
except ImportError:
    _LANGFLOW_AVAILABLE = False
    logger.warning("LangflowClient import failed — EducatorAgent will use direct retriever")
    from app.services.rag.retriever import retrieve, RetrievedContext  # type: ignore

from app.core.schemas import RiskLevel, Citation


# ──────────────────────────────────────────────────────────────
# Topic → KB topic_filter mapping
# ──────────────────────────────────────────────────────────────

_RISK_TO_TOPIC_PREFERENCE = {
    RiskLevel.LOW: ["mindfulness", "coping_strategies"],
    RiskLevel.MODERATE: ["coping_strategies", "distress_signals", "mindfulness"],
    RiskLevel.ELEVATED: ["distress_signals", "coping_strategies", "crisis_resources"],
    RiskLevel.CRITICAL: ["crisis_resources"],
}


@dataclass
class EducatorAgentResult:
    coping_titles: List[str]       # Short titles shown as chips in the UI
    full_context: str              # Full text for prompt injection
    citations: List[Citation]
    latency_ms: int


def _contexts_to_citations(contexts: List[RetrievedContext]) -> List[Citation]:
    return [
        Citation(
            source_id=c.chunk_id,
            title=c.source.replace("\\", "/").split("/")[-1].replace(".md", "").replace("_", " ").title(),
            url=None,
            relevance_score=c.relevance_score,
        )
        for c in contexts
    ]


def _extract_coping_titles(contexts: List[RetrievedContext]) -> List[str]:
    """Pull H1/H2 headings from retrieved chunks as short titles."""
    titles = []
    import re
    for ctx in contexts:
        for line in ctx.text.splitlines():
            match = re.match(r"^#{1,2}\s+(.+)$", line)
            if match:
                titles.append(match.group(1).strip())
                break
    # Deduplicate while preserving order
    seen = set()
    unique = []
    for t in titles:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique[:5]


# ──────────────────────────────────────────────────────────────
# Public Interface
# ──────────────────────────────────────────────────────────────

def run_educator_agent(
    user_message: str,
    risk_level: RiskLevel = RiskLevel.LOW,
    top_k: int = 3,
    kb_dir: Optional[Path] = None,
) -> EducatorAgentResult:
    """
    Retrieve grounded coping resources from the KB via Langflow RAG pipeline.

    Returns:
      - coping_titles: short displayable resource names
      - full_context: concatenated chunk text for prompt injection into EmpathyAgent
      - citations: list of Citation objects for the frontend
      - latency_ms: total retrieval time
    """
    start = time.monotonic()
    kb_dir = kb_dir or Path("data/kb")

    # For CRITICAL risk, skip coping resources — escalation handles this
    if risk_level == RiskLevel.CRITICAL:
        return EducatorAgentResult(
            coping_titles=[],
            full_context="",
            citations=[],
            latency_ms=0,
        )

    # Prefer topics relevant to the user's risk tier
    preferred_topics = _RISK_TO_TOPIC_PREFERENCE.get(risk_level, ["mindfulness"])

    # Retrieve from first preferred topic; fall back to unfiltered if empty
    contexts: List[RetrievedContext] = []

    if _LANGFLOW_AVAILABLE:
        client = get_langflow_client()
        for topic in preferred_topics:
            contexts = client.retrieve(
                query=user_message,
                top_k=top_k,
                user_risk_tier=risk_level.value,
                topic_filter=topic,
                kb_dir=kb_dir,
            )
            if contexts:
                break
        if not contexts:
            contexts = client.retrieve(
                query=user_message,
                top_k=top_k,
                user_risk_tier=risk_level.value,
                kb_dir=kb_dir,
            )
    else:
        from app.services.rag.retriever import retrieve
        for topic in preferred_topics:
            contexts = retrieve(
                query=user_message,
                top_k=top_k,
                user_risk_tier=risk_level.value,
                topic_filter=topic,
                kb_dir=kb_dir,
            )
            if contexts:
                break
        if not contexts:
            contexts = retrieve(
                query=user_message,
                top_k=top_k,
                user_risk_tier=risk_level.value,
                kb_dir=kb_dir,
            )

    full_context = "\n\n---\n\n".join(
        f"[Source: {c.source_citation}]\n{c.text}" for c in contexts
    )
    citations = _contexts_to_citations(contexts)
    coping_titles = _extract_coping_titles(contexts)

    latency_ms = int((time.monotonic() - start) * 1000)
    logger.info(
        f"EducatorAgent: retrieved {len(contexts)} chunks, "
        f"{len(citations)} citations, latency={latency_ms}ms"
    )

    return EducatorAgentResult(
        coping_titles=coping_titles,
        full_context=full_context,
        citations=citations,
        latency_ms=latency_ms,
    )

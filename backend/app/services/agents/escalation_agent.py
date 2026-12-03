"""
Human Connection & Escalation Agent — Agent 4

DETERMINISTIC tool — no LLM generation.

Responsibilities:
  1. Load verified helplines from helplines.json (by region_code)
  2. Build a compassionate, pre-written crisis message
  3. Produce a warm-handoff script ("Here is what you can say when you call")
  4. Never generates phone numbers — strictly reads from helplines.json

Called when risk_level is ELEVATED or CRITICAL.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from app.core.schemas import HelplineEntry

logger = logging.getLogger(__name__)

_DEFAULT_HELPLINES_PATH = Path("data/helplines.json")

# Pre-written compassionate crisis messages (never LLM-generated for CRITICAL)
_CRISIS_MESSAGE_TEMPLATE = (
    "I hear you, and I'm really glad you're still here and reaching out. "
    "What you're feeling right now is real, and you deserve support from someone "
    "who can truly be there for you.\n\n"
    "You are not alone in this. Trained crisis counsellors are available right now "
    "who understand what you're going through — and reaching out to them is one of "
    "the bravest things you can do.\n\n"
    "⚠️ This is a safe and supportive space, but it cannot replace the immediate, "
    "professional care you deserve. Please reach out to one of these resources:"
)

_ELEVATED_MESSAGE_TEMPLATE = (
    "It sounds like you're carrying a lot right now, and I want you to know that "
    "what you're feeling matters deeply.\n\n"
    "Sometimes the most helpful thing is to talk with someone trained to support "
    "you through exactly this. If you ever feel you need more than this conversation "
    "can offer, real human support is available:"
)

_WARM_HANDOFF_SCRIPT = (
    "\n\n💬 **What you can say when you call:**\n"
    "*\"I've been having some really difficult thoughts and feelings, "
    "and I needed to talk to someone who understands.\"*\n\n"
    "You don't need to have the right words. They will listen and guide you gently. "
    "The call is free, confidential, and you can remain anonymous."
)


@dataclass
class EscalationAgentResult:
    message: str                            # Pre-written compassionate message
    helplines: List[HelplineEntry]          # Verified helplines from registry
    warm_handoff_script: str
    is_critical: bool


def _load_helplines(
    region_code: str = "IN",
    helplines_path: Optional[Path] = None,
) -> List[HelplineEntry]:
    """
    Load helplines from the verified registry JSON.
    Returns region-specific entries, then global fallback if none found.
    The LLM MUST NEVER generate these — registry only.
    """
    path = helplines_path or _DEFAULT_HELPLINES_PATH

    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        logger.error(f"helplines.json not found at {path} — returning empty helpline list")
        return []

    all_entries = data.get("helplines", [])

    # Priority: region match, then INTL fallback
    regional = [e for e in all_entries if e.get("region_code") == region_code]
    intl = [e for e in all_entries if e.get("region_code") == "INTL"]

    combined = regional if regional else []
    if not combined:
        combined = intl

    # Always include INTL as final fallback
    if intl and regional:
        combined = regional + intl

    result = []
    for entry in combined:
        try:
            result.append(HelplineEntry(**entry))
        except Exception as exc:
            logger.warning(f"Skipping malformed helpline entry: {exc}")

    return result


def run_escalation_agent(
    risk_level_value: str,          # "ELEVATED" or "CRITICAL"
    region_code: str = "IN",
    helplines_path: Optional[Path] = None,
) -> EscalationAgentResult:
    """
    Deterministic escalation response — no LLM calls.

    For CRITICAL: pre-written crisis message + all regional helplines
    For ELEVATED: gentler message + regional helplines

    Total latency: < 50ms (pure file I/O + string formatting)
    """
    is_critical = risk_level_value == "CRITICAL"

    helplines = _load_helplines(
        region_code=region_code,
        helplines_path=helplines_path,
    )

    if not helplines:
        logger.error("EscalationAgent: no helplines loaded — escalation card will be empty!")

    message = _CRISIS_MESSAGE_TEMPLATE if is_critical else _ELEVATED_MESSAGE_TEMPLATE

    logger.info(
        f"EscalationAgent: level={risk_level_value} region={region_code} "
        f"helplines_loaded={len(helplines)}"
    )

    return EscalationAgentResult(
        message=message,
        helplines=helplines,
        warm_handoff_script=_WARM_HANDOFF_SCRIPT,
        is_critical=is_critical,
    )

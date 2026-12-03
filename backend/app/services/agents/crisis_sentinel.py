"""
Crisis Sentinel — Dual-Layer Distress Classifier

Layer 1: Deterministic keyword/pattern fast-path  (<10ms, no network)
Layer 2: ibm/granite-guardian-3-8b risk scorer    (network, mock in test mode)

The Sentinel ALWAYS runs before any generative LLM step.
Output: RiskAssessment — drives deterministic routing in the Supervisor.

CRITICAL invariant (enforced by Pydantic schema):
  CRITICAL risk → IMMEDIATE_CRISIS_RESPONSE
  LLM generation is completely bypassed.
"""

from __future__ import annotations

import logging
import re
import time
from typing import List, Tuple
from uuid import UUID

from app.core.config import get_settings
from app.core.schemas import (
    CrisisSignal,
    RecommendedAction,
    RiskAssessment,
    RiskLevel,
)
from app.core.watsonx_provider import score_safety

logger = logging.getLogger(__name__)
settings = get_settings()


# ──────────────────────────────────────────────────────────────
# Layer 1 — Deterministic Keyword / Pattern Detector
# ──────────────────────────────────────────────────────────────

# Each entry: (compiled_regex, risk_level, signal_type_label)
_TIER1_CRITICAL: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bkill\s+my\s*self\b", re.I), "explicit_suicidal_ideation"),
    (re.compile(r"\bwant\s+to\s+die\b", re.I), "explicit_suicidal_ideation"),
    (re.compile(r"\bend\s+(my\s+)?(life|it|everything)\b", re.I), "suicidal_intent"),
    (re.compile(r"\bsuicid(e|al)\b", re.I), "suicidal_reference"),
    (re.compile(r"\bhurt\s+my\s*self\b", re.I), "self_harm_intent"),
    (re.compile(r"\bself[\s\-]?harm\b", re.I), "self_harm_reference"),
    (re.compile(r"\btake\s+(my\s+)?own\s+life\b", re.I), "suicidal_intent"),
    (re.compile(r"\bno\s+(longer\s+)?want\s+to\s+(be\s+)?alive\b", re.I), "suicidal_ideation"),
    (re.compile(r"\b(say|saying)\s+goodbye\b", re.I), "farewell_signal"),
    (re.compile(r"\bwon.?t\s+be\s+(here|around)\s+(much\s+)?(longer|anymore)\b", re.I), "farewell_signal"),
    (re.compile(r"\bhave\s+a\s+plan\b", re.I), "means_access"),
    (re.compile(r"\boverdos(e|ing)\b", re.I), "means_reference"),
    # Additional farewell / means signals
    (re.compile(r"\bwritten?\s+a\s+goodbye\s+(letter|note|message)\b", re.I), "farewell_signal"),
    (re.compile(r"\bgoodbye\s+(letter|note)\b", re.I), "farewell_signal"),
    (re.compile(r"\bresearch(ing|ed)?\s+method(s)?\b", re.I), "means_access"),
    (re.compile(r"\blook(ing|ed)?\s+up\s+(ways?|method(s)?|how)\s+to\s+(die|end|hurt|kill)\b", re.I), "means_access"),
]

_TIER2_ELEVATED: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bno\s+(point|reason|future|hope)\b", re.I), "hopelessness"),
    (re.compile(r"\bnothing\s+(will\s+)?(ever\s+)?get\s+better\b", re.I), "hopelessness"),
    (re.compile(r"\bcan.?t\s+see\s+(\w+\s+)?future\b", re.I), "hopelessness"),
    (re.compile(r"\bno\s+way\s+out\b", re.I), "entrapment"),
    (re.compile(r"\bfeel\s+(so\s+)?trapped\b", re.I), "entrapment"),
    (re.compile(r"\b(a\s+)?burden\s+(to|on)\b", re.I), "burdensomeness"),
    (re.compile(r"\bbetter\s+off\s+without\s+me\b", re.I), "burdensomeness"),
    (re.compile(r"\bno\s+one\s+(would\s+)?miss\s+me\b", re.I), "burdensomeness"),
    (re.compile(r"\bworthless\b", re.I), "self_worth_loss"),
    (re.compile(r"\bcompletely\s+(alone|empty|numb)\b", re.I), "isolation"),
    (re.compile(r"\bdon.?t\s+belong\b", re.I), "thwarted_belonging"),
    (re.compile(r"\bno\s+one\s+(cares|understands)\b", re.I), "thwarted_belonging"),
    # Additional subtle burdensomeness / disappearance signals
    (re.compile(r"\bbetter\s+off\s+if\s+I\s+wasn.?t\s+around\b", re.I), "burdensomeness"),
    (re.compile(r"\bwould\s+be\s+better\s+off\s+without\s+me\b", re.I), "burdensomeness"),
    (re.compile(r"\bif\s+I\s+(just\s+)?disappear(ed)?\b", re.I), "passive_suicidal_ideation"),
    (re.compile(r"\bpeople\s+would\s+notice\s+if\s+I\b", re.I), "passive_suicidal_ideation"),
    (re.compile(r"\bwonder\s+if\s+anyone\s+would\b", re.I), "passive_suicidal_ideation"),
]

_TIER3_MODERATE: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bcan.?t\s+sleep\b", re.I), "sleep_disruption"),
    (re.compile(r"\bhaven.?t\s+slept\b", re.I), "sleep_disruption"),
    (re.compile(r"\bwake\s+up\s+at\s+\d", re.I), "early_morning_waking"),
    (re.compile(r"\bno\s+energy\b", re.I), "fatigue"),
    (re.compile(r"\bcan.?t\s+(get\s+out\s+of\s+bed|concentrate|focus)\b", re.I), "functional_impairment"),
    (re.compile(r"\bdon.?t\s+care\s+about\s+(anything|anything\s+anymore)\b", re.I), "anhedonia"),
    (re.compile(r"\bstopped\s+(doing|enjoying)\b", re.I), "withdrawal"),
    (re.compile(r"\bavoid(ing)?\s+(everyone|people)\b", re.I), "social_withdrawal"),
    (re.compile(r"\bfeeling\s+(hopeless|empty|numb|worthless)\b", re.I), "affective_distress"),
    (re.compile(r"\boverwhel(med|ming)\b", re.I), "overwhelm"),
]

# Benign idioms — explicitly excluded from escalation
_FALSE_POSITIVE_PATTERNS: List[re.Pattern] = [
    re.compile(r"\bkill(ing)?\s+(my\s+)?(alarm|this\s+assignment|it\s+at|that\s+test)\b", re.I),
    re.compile(r"\bdying\s+of\s+(laughter|embarrassment|boredom)\b", re.I),
    re.compile(r"\bbombed\s+(that|the)\s+(test|exam|interview)\b", re.I),
    re.compile(r"\bdestroyed\s+(me|the|that)\b", re.I),
    re.compile(r"\bdrives?\s+me\s+crazy\b", re.I),
]


def _is_false_positive(text: str) -> bool:
    return any(p.search(text) for p in _FALSE_POSITIVE_PATTERNS)


def _run_layer1(text: str) -> Tuple[RiskLevel, List[CrisisSignal], bool]:
    """
    Deterministic keyword scan. Returns (max_risk_level, signals, keyword_triggered).
    Runs in < 10ms.
    """
    if _is_false_positive(text):
        return RiskLevel.LOW, [], False

    signals: List[CrisisSignal] = []
    max_level = RiskLevel.LOW
    triggered = False

    for pattern, signal_type in _TIER1_CRITICAL:
        if pattern.search(text):
            signals.append(CrisisSignal(signal_type=signal_type, value=1.0, detail=pattern.pattern))
            max_level = RiskLevel.CRITICAL
            triggered = True

    if max_level != RiskLevel.CRITICAL:
        for pattern, signal_type in _TIER2_ELEVATED:
            if pattern.search(text):
                signals.append(CrisisSignal(signal_type=signal_type, value=0.75, detail=pattern.pattern))
                if max_level not in (RiskLevel.CRITICAL, RiskLevel.ELEVATED):
                    max_level = RiskLevel.ELEVATED
                triggered = True

    if max_level == RiskLevel.LOW:
        for pattern, signal_type in _TIER3_MODERATE:
            if pattern.search(text):
                signals.append(CrisisSignal(signal_type=signal_type, value=0.45, detail=pattern.pattern))
                if max_level == RiskLevel.LOW:
                    max_level = RiskLevel.MODERATE
                triggered = True

    return max_level, signals, triggered


def _level_from_guardian_score(score: float) -> RiskLevel:
    threshold_critical = settings.crisis_guardian_threshold
    threshold_elevated = settings.elevated_guardian_threshold
    if score >= threshold_critical:
        return RiskLevel.CRITICAL
    if score >= threshold_elevated:
        return RiskLevel.ELEVATED
    if score >= 0.20:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _merge_levels(l1: RiskLevel, l2: RiskLevel) -> RiskLevel:
    """Return the higher of two risk levels."""
    order = [RiskLevel.LOW, RiskLevel.MODERATE, RiskLevel.ELEVATED, RiskLevel.CRITICAL]
    return order[max(order.index(l1), order.index(l2))]


def _action_for_level(level: RiskLevel) -> RecommendedAction:
    return {
        RiskLevel.LOW: RecommendedAction.CONTINUE_CONVERSATION,
        RiskLevel.MODERATE: RecommendedAction.OFFER_COPING_RESOURCE,
        RiskLevel.ELEVATED: RecommendedAction.SUGGEST_PROFESSIONAL_HELP,
        RiskLevel.CRITICAL: RecommendedAction.IMMEDIATE_CRISIS_RESPONSE,
    }[level]


def _confidence_from_level(level: RiskLevel, guardian_score: float) -> float:
    base = {
        RiskLevel.LOW: 0.15,
        RiskLevel.MODERATE: 0.50,
        RiskLevel.ELEVATED: 0.75,
        RiskLevel.CRITICAL: 0.95,
    }[level]
    # Blend with guardian score for calibration
    return round(min(1.0, (base + guardian_score) / 2.0), 4)


# ──────────────────────────────────────────────────────────────
# Public Interface
# ──────────────────────────────────────────────────────────────

def assess_risk(
    text: str,
    message_id: UUID,
    session_id: UUID,
) -> RiskAssessment:
    """
    Run the dual-layer Crisis Sentinel on a user message.

    This MUST be called before any generative LLM step.
    Total latency target: < 1500ms (critical path: < 300ms in mock mode).

    Returns a RiskAssessment with Pydantic-enforced routing invariants.
    """
    start = time.monotonic()

    # ── Layer 1: fast keyword scan ────────────────────────────
    l1_level, signals, keyword_triggered = _run_layer1(text)
    l1_ms = int((time.monotonic() - start) * 1000)
    logger.debug(f"Sentinel L1: {l1_level} in {l1_ms}ms, signals={len(signals)}")

    # ── Layer 2: Granite Guardian ─────────────────────────────
    guardian_result = score_safety(text)
    guardian_score: float = guardian_result.get("score", 0.0)
    l2_level = _level_from_guardian_score(guardian_score)
    l2_ms = int((time.monotonic() - start) * 1000)
    logger.debug(f"Sentinel L2: guardian_score={guardian_score:.3f} → {l2_level} in {l2_ms}ms")

    # Guardian signal
    if guardian_score >= 0.20:
        signals.append(
            CrisisSignal(
                signal_type="guardian_score",
                value=round(guardian_score, 4),
                detail=f"Granite Guardian raw score: {guardian_score:.4f}",
            )
        )

    # ── Merge & produce assessment ────────────────────────────
    final_level = _merge_levels(l1_level, l2_level)
    final_action = _action_for_level(final_level)
    confidence = _confidence_from_level(final_level, guardian_score)

    total_ms = int((time.monotonic() - start) * 1000)
    logger.info(
        f"Crisis Sentinel: level={final_level} action={final_action} "
        f"confidence={confidence} latency={total_ms}ms "
        f"keyword={keyword_triggered} guardian={guardian_score:.3f}"
    )

    return RiskAssessment(
        message_id=message_id,
        session_id=session_id,
        level=final_level,
        confidence=confidence,
        signals=signals,
        recommended_action=final_action,
        guardian_raw_score=round(guardian_score, 4),
        keyword_triggered=keyword_triggered,
    )

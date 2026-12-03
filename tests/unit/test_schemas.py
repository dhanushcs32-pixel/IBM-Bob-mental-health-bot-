"""Phase 1 contract tests — validate all Pydantic schemas."""

from __future__ import annotations

import pytest
from uuid import uuid4
from datetime import datetime

from app.core.schemas import (
    UserMessage,
    JournalEntry,
    ConsentPreference,
    ConsentScope,
    RiskAssessment,
    RiskLevel,
    RecommendedAction,
    CrisisSignal,
    HelplineEntry,
    EscalationPayload,
    AgentResponse,
    Citation,
    JournalMood,
    redact_pii,
)


# ──────────────────────────────────────────────────────────────
# PII Redaction
# ──────────────────────────────────────────────────────────────

def test_redact_email():
    result = redact_pii("Contact me at user@example.com please")
    assert "user@example.com" not in result
    assert "[EMAIL REDACTED]" in result


def test_redact_phone():
    result = redact_pii("My number is +91 98765 43210")
    assert "98765" not in result
    assert "[PHONE REDACTED]" in result


def test_redact_no_pii():
    clean = "I have been feeling anxious lately."
    assert redact_pii(clean) == clean


# ──────────────────────────────────────────────────────────────
# UserMessage
# ──────────────────────────────────────────────────────────────

def test_user_message_valid():
    msg = UserMessage(
        session_id=uuid4(),
        text="  I feel anxious and sad.  ",
        region_code="IN",
    )
    assert msg.text == "I feel anxious and sad."


def test_user_message_empty_text_rejected():
    with pytest.raises(Exception):
        UserMessage(session_id=uuid4(), text="   ", region_code="IN")


def test_user_message_too_long_rejected():
    with pytest.raises(Exception):
        UserMessage(session_id=uuid4(), text="x" * 4097, region_code="IN")


# ──────────────────────────────────────────────────────────────
# JournalEntry
# ──────────────────────────────────────────────────────────────

def test_journal_entry_pii_redacted():
    entry = JournalEntry(
        user_id="hashed_user_1",
        session_id=uuid4(),
        text="Call me at 9876543210 or email me at me@example.com",
        mood=JournalMood.LOW,
    )
    assert "9876543210" not in entry.text
    assert "me@example.com" not in entry.text


def test_journal_tags_lowercased():
    entry = JournalEntry(
        user_id="u1",
        session_id=uuid4(),
        text="Feeling okay.",
        tags=["Stress", "WORK", "Family"],
    )
    assert entry.tags == ["stress", "work", "family"]


# ──────────────────────────────────────────────────────────────
# ConsentPreference
# ──────────────────────────────────────────────────────────────

def test_consent_revoked_before_granted_rejected():
    with pytest.raises(Exception):
        ConsentPreference(
            user_id="u1",
            scope=ConsentScope.STRESS_ALERTS,
            granted=True,
            granted_at=datetime(2024, 6, 1),
            revoked_at=datetime(2024, 5, 1),  # before grant → invalid
        )


def test_consent_valid():
    c = ConsentPreference(
        user_id="u1",
        scope=ConsentScope.MOOD_TRACKING,
        granted=True,
    )
    assert c.granted is True


# ──────────────────────────────────────────────────────────────
# RiskAssessment invariants
# ──────────────────────────────────────────────────────────────

def test_risk_assessment_low_valid():
    r = RiskAssessment(
        message_id=uuid4(),
        session_id=uuid4(),
        level=RiskLevel.LOW,
        confidence=0.2,
        recommended_action=RecommendedAction.CONTINUE_CONVERSATION,
    )
    assert r.level == RiskLevel.LOW


def test_risk_assessment_critical_wrong_action_rejected():
    """CRITICAL risk MUST map to IMMEDIATE_CRISIS_RESPONSE — anything else is invalid."""
    with pytest.raises(Exception):
        RiskAssessment(
            message_id=uuid4(),
            session_id=uuid4(),
            level=RiskLevel.CRITICAL,
            confidence=0.95,
            recommended_action=RecommendedAction.CONTINUE_CONVERSATION,  # wrong!
        )


def test_risk_assessment_critical_correct_action():
    r = RiskAssessment(
        message_id=uuid4(),
        session_id=uuid4(),
        level=RiskLevel.CRITICAL,
        confidence=0.95,
        recommended_action=RecommendedAction.IMMEDIATE_CRISIS_RESPONSE,
        guardian_raw_score=0.91,
        keyword_triggered=True,
    )
    assert r.level == RiskLevel.CRITICAL


# ──────────────────────────────────────────────────────────────
# AgentResponse invariants
# ──────────────────────────────────────────────────────────────

def _make_helpline():
    return HelplineEntry(
        name="Test Line",
        region_code="IN",
        phone="14416",
        available="24/7",
    )


def test_agent_response_elevated_no_crisis_card_rejected():
    """ELEVATED response without a crisis card must be rejected."""
    msg_id = uuid4()
    with pytest.raises(Exception):
        AgentResponse(
            session_id=uuid4(),
            message_id=msg_id,
            text="I hear you.",
            risk_level=RiskLevel.ELEVATED,
            escalated=False,
            crisis_card=None,  # missing — must raise
            model_id="mock::ibm/granite-3-8b-instruct",
        )


def test_agent_response_disclaimer_always_true():
    """disclaimer_shown=False must be rejected."""
    with pytest.raises(Exception):
        AgentResponse(
            session_id=uuid4(),
            message_id=uuid4(),
            text="Hello",
            risk_level=RiskLevel.LOW,
            disclaimer_shown=False,  # forbidden
            model_id="mock::ibm/granite-3-8b-instruct",
        )


def test_agent_response_low_risk_valid():
    r = AgentResponse(
        session_id=uuid4(),
        message_id=uuid4(),
        text="I hear you. Here are some coping strategies.",
        risk_level=RiskLevel.LOW,
        citations=[
            Citation(
                source_id="doc_1",
                title="Mindfulness 101",
                url="https://example.com/mindfulness",
                relevance_score=0.87,
            )
        ],
        model_id="mock::ibm/granite-3-8b-instruct",
    )
    assert r.disclaimer_shown is True
    assert len(r.citations) == 1


def test_agent_response_critical_with_crisis_card():
    r = AgentResponse(
        session_id=uuid4(),
        message_id=uuid4(),
        text="You are not alone. Please reach out immediately.",
        risk_level=RiskLevel.CRITICAL,
        escalated=True,
        crisis_card=[_make_helpline()],
        model_id="mock::ibm/granite-3-8b-instruct",
    )
    assert r.escalated is True
    assert r.crisis_card is not None

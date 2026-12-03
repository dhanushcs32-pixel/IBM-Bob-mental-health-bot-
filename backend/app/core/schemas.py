"""
Core Pydantic data contracts for the Mental Health Awareness & Suicide Prevention Agent.

All cross-service communication MUST use these schemas to enforce strict typing,
prevent silent data corruption, and enable automated contract testing.
"""

from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


# ──────────────────────────────────────────────────────────────
# Enumerations
# ──────────────────────────────────────────────────────────────

class RiskLevel(str, Enum):
    """Four-tier risk classification used by the Crisis Sentinel."""
    LOW = "LOW"
    MODERATE = "MODERATE"
    ELEVATED = "ELEVATED"
    CRITICAL = "CRITICAL"


class RecommendedAction(str, Enum):
    """Deterministic action emitted alongside every RiskAssessment."""
    CONTINUE_CONVERSATION = "CONTINUE_CONVERSATION"
    OFFER_COPING_RESOURCE = "OFFER_COPING_RESOURCE"
    SUGGEST_PROFESSIONAL_HELP = "SUGGEST_PROFESSIONAL_HELP"
    IMMEDIATE_CRISIS_RESPONSE = "IMMEDIATE_CRISIS_RESPONSE"


class ConsentScope(str, Enum):
    """Granular opt-in scopes for proactive features."""
    MOOD_TRACKING = "MOOD_TRACKING"
    STRESS_ALERTS = "STRESS_ALERTS"
    TRUSTED_CONTACT_ALERTS = "TRUSTED_CONTACT_ALERTS"
    ANONYMOUS_ANALYTICS = "ANONYMOUS_ANALYTICS"


class JournalMood(str, Enum):
    """Discrete mood values for structured journaling entries."""
    VERY_LOW = "VERY_LOW"
    LOW = "LOW"
    NEUTRAL = "NEUTRAL"
    GOOD = "GOOD"
    VERY_GOOD = "VERY_GOOD"


# ──────────────────────────────────────────────────────────────
# PII Redaction Helper (applied before any storage/analytics)
# ──────────────────────────────────────────────────────────────

_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_PHONE_RE = re.compile(r"\+?[\d][\d\s\-().]{7,}\d")


def redact_pii(text: str) -> str:
    """Replace emails and phone numbers with placeholder tokens."""
    text = _EMAIL_RE.sub("[EMAIL REDACTED]", text)
    text = _PHONE_RE.sub("[PHONE REDACTED]", text)
    return text


# ──────────────────────────────────────────────────────────────
# Inbound Contracts
# ──────────────────────────────────────────────────────────────

class UserMessage(BaseModel):
    """
    Every message sent by the user to the agent.
    Pass through Crisis Sentinel BEFORE any generative step.
    """
    message_id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    user_id: Optional[str] = None           # hashed/opaque, never raw PII
    text: str = Field(min_length=1, max_length=4096)
    region_code: str = Field(
        default="IN",
        description="ISO 3166-1 alpha-2 country code — drives helpline selection",
    )
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("text must not be empty or whitespace-only")
        return stripped

    model_config = {"json_schema_extra": {"example": {
        "session_id": "123e4567-e89b-12d3-a456-426614174000",
        "text": "I've been feeling really hopeless lately.",
        "region_code": "IN",
    }}}


class JournalEntry(BaseModel):
    """Structured journaling input for mood tracking and RAG context enrichment."""
    entry_id: UUID = Field(default_factory=uuid4)
    user_id: str
    session_id: UUID
    text: str = Field(min_length=1, max_length=8192)
    mood: Optional[JournalMood] = None
    tags: List[str] = Field(default_factory=list, max_length=10)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("text")
    @classmethod
    def redact_journal_pii(cls, v: str) -> str:
        return redact_pii(v)

    @field_validator("tags")
    @classmethod
    def lowercase_tags(cls, v: List[str]) -> List[str]:
        return [t.lower().strip() for t in v]


class ConsentPreference(BaseModel):
    """
    Explicit, timestamped, revocable user consent record.
    MUST be persisted before any proactive alert or analytics pipeline is activated.
    """
    consent_id: UUID = Field(default_factory=uuid4)
    user_id: str
    scope: ConsentScope
    granted: bool
    trusted_contact_hash: Optional[str] = Field(
        default=None,
        description="Hashed trusted contact identifier — never store raw contact info",
    )
    granted_at: datetime = Field(default_factory=datetime.utcnow)
    revoked_at: Optional[datetime] = None

    @model_validator(mode="after")
    def revoked_after_granted(self) -> "ConsentPreference":
        if self.revoked_at and self.revoked_at < self.granted_at:
            raise ValueError("revoked_at cannot be before granted_at")
        return self


# ──────────────────────────────────────────────────────────────
# Safety / Risk Contracts
# ──────────────────────────────────────────────────────────────

class CrisisSignal(BaseModel):
    """An individual distress indicator detected by the Crisis Sentinel."""
    signal_type: str = Field(description="e.g. 'keyword_match', 'guardian_score', 'pattern'")
    value: float = Field(ge=0.0, le=1.0, description="Normalized confidence 0–1")
    detail: Optional[str] = None


class RiskAssessment(BaseModel):
    """
    Output of the dual-layer Crisis Sentinel.
    Produced BEFORE any generative step — drives deterministic routing.
    """
    assessment_id: UUID = Field(default_factory=uuid4)
    message_id: UUID
    session_id: UUID
    level: RiskLevel
    confidence: float = Field(ge=0.0, le=1.0)
    signals: List[CrisisSignal] = Field(default_factory=list)
    recommended_action: RecommendedAction
    guardian_raw_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Raw Granite Guardian self-harm probability score",
    )
    keyword_triggered: bool = False
    assessed_at: datetime = Field(default_factory=datetime.utcnow)

    @model_validator(mode="after")
    def critical_must_have_immediate_action(self) -> "RiskAssessment":
        if (
            self.level == RiskLevel.CRITICAL
            and self.recommended_action != RecommendedAction.IMMEDIATE_CRISIS_RESPONSE
        ):
            raise ValueError(
                "CRITICAL risk MUST map to IMMEDIATE_CRISIS_RESPONSE — "
                "never route to conversational generation."
            )
        return self


# ──────────────────────────────────────────────────────────────
# Helpline & Escalation Contracts
# ──────────────────────────────────────────────────────────────

class HelplineEntry(BaseModel):
    """
    A single crisis resource entry.
    Loaded EXCLUSIVELY from the verified helplines.json registry.
    The LLM MUST NEVER generate phone numbers from memory.
    """
    name: str
    region_code: str
    phone: str
    sms_number: Optional[str] = None
    chat_url: Optional[str] = None
    available: str = Field(description="e.g. '24/7' or 'Mon–Fri 9am–5pm'")
    language: List[str] = Field(default_factory=lambda: ["en"])
    notes: Optional[str] = None


class EscalationPayload(BaseModel):
    """Payload sent to the alert webhook when user has granted consent."""
    escalation_id: UUID = Field(default_factory=uuid4)
    user_id: str
    session_id: UUID
    risk_assessment: RiskAssessment
    helplines: List[HelplineEntry]
    message_preview_redacted: str = Field(
        description="PII-stripped snippet for context — max 200 chars"
    )
    consent_id: UUID
    triggered_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("message_preview_redacted")
    @classmethod
    def enforce_preview_length(cls, v: str) -> str:
        return redact_pii(v[:200])


# ──────────────────────────────────────────────────────────────
# Outbound Agent Response Contract
# ──────────────────────────────────────────────────────────────

class Citation(BaseModel):
    """RAG source citation to maintain groundedness and auditability."""
    source_id: str
    title: str
    url: Optional[str] = None
    relevance_score: float = Field(ge=0.0, le=1.0)


class AgentResponse(BaseModel):
    """
    Final structured response returned from the agent to the client.
    Every field here is rendered or consumed by the frontend.
    """
    response_id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    message_id: UUID                      # links back to the triggering UserMessage
    text: str = Field(description="Empathetic, grounded response text")
    risk_level: RiskLevel
    escalated: bool = False
    crisis_card: Optional[List[HelplineEntry]] = Field(
        default=None,
        description="Populated ONLY when risk >= ELEVATED; sourced from helplines.json",
    )
    citations: List[Citation] = Field(default_factory=list)
    coping_resources: List[str] = Field(
        default_factory=list,
        description="Short actionable coping strategy titles",
    )
    disclaimer_shown: bool = Field(
        default=True,
        description="Must be True on every response — never suppressed",
    )
    model_id: str = Field(description="IBM model ID used for generation")
    latency_ms: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    @model_validator(mode="after")
    def crisis_card_required_for_elevated_plus(self) -> "AgentResponse":
        if self.risk_level in (RiskLevel.ELEVATED, RiskLevel.CRITICAL) and not self.crisis_card:
            raise ValueError(
                "crisis_card is mandatory when risk_level is ELEVATED or CRITICAL"
            )
        return self

    @model_validator(mode="after")
    def disclaimer_always_shown(self) -> "AgentResponse":
        if not self.disclaimer_shown:
            raise ValueError("disclaimer_shown must always be True — it cannot be suppressed")
        return self

"""
SQLAlchemy ORM models for persistent storage:
  - UserSession       — conversation session lifecycle
  - MoodLog           — time-series mood tracking
  - JournalEntryDB    — encrypted journaling storage
  - ConsentRecord     — consent audit trail
  - RiskAssessmentLog — immutable risk audit log
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(128), nullable=False, index=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    last_active_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    region_code = Column(String(2), default="IN")
    is_active = Column(Boolean, default=True)


class MoodLog(Base):
    __tablename__ = "mood_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(128), nullable=False, index=True)
    session_id = Column(String(36), nullable=False)
    mood = Column(String(16), nullable=False)      # JournalMood enum value
    score = Column(Integer, nullable=False)         # 1–5 numeric for forecasting
    logged_at = Column(DateTime, default=datetime.utcnow)


class JournalEntryDB(Base):
    __tablename__ = "journal_entries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(128), nullable=False, index=True)
    session_id = Column(String(36), nullable=False)
    # text stored as redacted plaintext; encrypt at rest in production
    text_redacted = Column(Text, nullable=False)
    mood = Column(String(16), nullable=True)
    tags = Column(String(512), default="")          # comma-separated
    created_at = Column(DateTime, default=datetime.utcnow)


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(128), nullable=False, index=True)
    scope = Column(String(64), nullable=False)       # ConsentScope enum value
    granted = Column(Boolean, nullable=False)
    trusted_contact_hash = Column(String(128), nullable=True)
    granted_at = Column(DateTime, default=datetime.utcnow)
    revoked_at = Column(DateTime, nullable=True)


class RiskAssessmentLog(Base):
    """
    Immutable append-only audit log of every risk assessment.
    Never update or delete rows — append only.
    """
    __tablename__ = "risk_assessment_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    message_id = Column(String(36), nullable=False, index=True)
    session_id = Column(String(36), nullable=False)
    risk_level = Column(String(16), nullable=False)
    confidence = Column(Float, nullable=False)
    recommended_action = Column(String(64), nullable=False)
    guardian_raw_score = Column(Float, nullable=True)
    keyword_triggered = Column(Boolean, default=False)
    assessed_at = Column(DateTime, default=datetime.utcnow)

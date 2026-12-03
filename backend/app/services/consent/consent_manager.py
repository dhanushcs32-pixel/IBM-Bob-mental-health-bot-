"""
Consent Module

Manages granular user opt-in records for proactive alerting.
Every alert dispatch MUST call check_consent() first.

Consent scopes (from core.schemas.ConsentScope):
  MOOD_TRACKING            — enable mood log persistence
  STRESS_ALERTS            — enable proactive stress alerts to self
  TRUSTED_CONTACT_ALERTS   — enable alert dispatch to trusted contact
  ANONYMOUS_ANALYTICS      — enable anonymised usage analytics

All operations are async-ready but can be used synchronously in tests
via the in-memory store (ConsentStoreMock).
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from uuid import uuid4

from app.core.schemas import ConsentPreference, ConsentScope

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────
# In-Memory Consent Store (used in mock mode / tests)
# Production: replace with async DB queries via SQLAlchemy
# ──────────────────────────────────────────────────────────────

class ConsentStoreMock:
    """Thread-safe in-memory consent store for testing and mock mode."""

    def __init__(self):
        # user_id → {scope → ConsentPreference}
        self._store: Dict[str, Dict[str, ConsentPreference]] = {}

    def grant(self, user_id: str, scope: ConsentScope, trusted_contact: Optional[str] = None) -> ConsentPreference:
        pref = ConsentPreference(
            user_id=user_id,
            scope=scope,
            granted=True,
            trusted_contact_hash=(
                hashlib.sha256(trusted_contact.encode()).hexdigest()
                if trusted_contact else None
            ),
        )
        self._store.setdefault(user_id, {})[scope.value] = pref
        logger.info(f"Consent granted: user={user_id} scope={scope.value}")
        return pref

    def revoke(self, user_id: str, scope: ConsentScope) -> bool:
        prefs = self._store.get(user_id, {})
        if scope.value in prefs:
            existing = prefs[scope.value]
            prefs[scope.value] = ConsentPreference(
                consent_id=existing.consent_id,
                user_id=user_id,
                scope=scope,
                granted=False,
                granted_at=existing.granted_at,
                revoked_at=datetime.utcnow(),
            )
            logger.info(f"Consent revoked: user={user_id} scope={scope.value}")
            return True
        return False

    def check(self, user_id: str, scope: ConsentScope) -> bool:
        """Return True only if consent is currently granted (not revoked)."""
        prefs = self._store.get(user_id, {})
        pref = prefs.get(scope.value)
        if pref is None:
            return False
        return pref.granted and pref.revoked_at is None

    def get_all(self, user_id: str) -> List[ConsentPreference]:
        return list(self._store.get(user_id, {}).values())

    def delete_all(self, user_id: str) -> int:
        """Right to deletion — remove all consent records for a user."""
        count = len(self._store.pop(user_id, {}))
        logger.info(f"Deleted {count} consent records for user={user_id}")
        return count


# Global mock store instance (used when WATSONX_MODE=mock)
_mock_store = ConsentStoreMock()


def get_consent_store() -> ConsentStoreMock:
    """Return the active consent store (mock in test mode)."""
    return _mock_store


def check_consent(user_id: str, scope: ConsentScope) -> bool:
    """
    Check whether a user has active consent for a given scope.
    Returns False if no record exists or consent has been revoked.
    """
    return get_consent_store().check(user_id, scope)

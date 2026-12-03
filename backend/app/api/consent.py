"""
/consent endpoint — manage user consent preferences.

POST /consent/grant    — opt in to a scope
POST /consent/revoke   — opt out of a scope
GET  /consent/{user_id} — view current consent status
DELETE /consent/{user_id} — delete all consent records (right to deletion)
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.schemas import ConsentScope
from app.services.consent.consent_manager import get_consent_store

router = APIRouter()


class GrantRequest(BaseModel):
    user_id: str
    scope: ConsentScope
    trusted_contact: str | None = None


class RevokeRequest(BaseModel):
    user_id: str
    scope: ConsentScope


class ConsentStatusItem(BaseModel):
    scope: str
    granted: bool
    revoked_at: str | None


@router.post("/grant", status_code=201)
async def grant_consent(request: GrantRequest):
    store = get_consent_store()
    pref = store.grant(request.user_id, request.scope, request.trusted_contact)
    return {"status": "granted", "consent_id": str(pref.consent_id), "scope": request.scope.value}


@router.post("/revoke")
async def revoke_consent(request: RevokeRequest):
    store = get_consent_store()
    revoked = store.revoke(request.user_id, request.scope)
    return {"status": "revoked" if revoked else "not_found", "scope": request.scope.value}


@router.get("/{user_id}", response_model=List[ConsentStatusItem])
async def get_consent_status(user_id: str):
    store = get_consent_store()
    prefs = store.get_all(user_id)
    return [
        ConsentStatusItem(
            scope=p.scope.value,
            granted=p.granted,
            revoked_at=p.revoked_at.isoformat() if p.revoked_at else None,
        )
        for p in prefs
    ]


@router.delete("/{user_id}")
async def delete_all_consent(user_id: str):
    store = get_consent_store()
    count = store.delete_all(user_id)
    return {"status": "deleted", "records_removed": count}

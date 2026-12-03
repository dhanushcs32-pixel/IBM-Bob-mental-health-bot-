"""
/chat endpoint — full implementation (Phase 3+)

POST /chat/
  Body: UserMessage
  Returns: AgentResponse

The Crisis Sentinel runs synchronously before any LLM step.
CRITICAL inputs return a pre-written response in < 1.5s.
"""

from __future__ import annotations

import logging
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.schemas import AgentResponse, UserMessage
from app.services.agents.supervisor import process_message

logger = logging.getLogger(__name__)
router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str
    text: str
    region_code: str = "IN"
    user_id: str | None = None


@router.post("/", response_model=AgentResponse)
async def chat(request: ChatRequest) -> AgentResponse:
    """
    Main conversation endpoint.

    Flow:
      1. Validate input → UserMessage
      2. Supervisor → Crisis Sentinel → specialist agents
      3. Return AgentResponse with citations, crisis_card, disclaimer
    """
    try:
        from uuid import UUID
        user_msg = UserMessage(
            session_id=UUID(request.session_id) if len(request.session_id) == 36 else uuid4(),
            text=request.text,
            region_code=request.region_code,
            user_id=request.user_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    try:
        response, _assessment = process_message(user_msg)
        return response
    except Exception as exc:
        logger.error(f"Chat endpoint error: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal agent error")

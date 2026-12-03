"""
Langflow REST API client wrapper.

In WATSONX_MODE=mock  : calls the local Python retriever directly (no Langflow server needed).
In WATSONX_MODE=live  : POSTs to the IBM Langflow server via its /api/v1/run/{flow_id} endpoint.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

import httpx

from app.core.config import get_settings
from app.core.watsonx_provider import WATSONX_MODE
from app.services.rag.retriever import RetrievedContext, retrieve

logger = logging.getLogger(__name__)

INGESTION_FLOW_ID = "mha-ingestion-flow-v1"
RETRIEVAL_FLOW_ID = "mha-retrieval-flow-v1"


class LangflowClient:
    """
    Thin wrapper around the IBM Langflow REST API.
    Falls back to the local Python pipeline in mock mode.
    """

    def __init__(self):
        self._settings = get_settings()

    # ── Retrieval ─────────────────────────────────────────────

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        user_risk_tier: str = "LOW",
        topic_filter: Optional[str] = None,
        kb_dir: Optional[Path] = None,
    ) -> List[RetrievedContext]:
        """
        Run the Early-Detection & Grounded Retrieval flow.
        Returns a list of RetrievedContext objects with source citations.
        """
        if WATSONX_MODE == "mock":
            return retrieve(
                query=query,
                top_k=top_k,
                user_risk_tier=user_risk_tier,
                topic_filter=topic_filter,
                kb_dir=kb_dir,
            )

        # Live Langflow call
        url = f"{self._settings.langflow_api_url}/api/v1/run/{RETRIEVAL_FLOW_ID}"
        payload = {
            "input_value": query,
            "tweaks": {
                "hybrid_retriever": {
                    "n_results": top_k * 2,
                },
                "context_ranker": {
                    "top_k_final": top_k,
                    "user_risk_tier": user_risk_tier,
                },
            },
        }
        headers = {"x-api-key": self._settings.langflow_api_key}
        try:
            response = httpx.post(url, json=payload, headers=headers, timeout=15.0)
            response.raise_for_status()
            raw = response.json()
            # Parse Langflow's output format → RetrievedContext list
            return self._parse_retrieval_output(raw)
        except httpx.HTTPError as exc:
            logger.error(f"Langflow retrieval call failed: {exc} — falling back to local retriever")
            return retrieve(query=query, top_k=top_k, user_risk_tier=user_risk_tier)

    def _parse_retrieval_output(self, raw: dict) -> List[RetrievedContext]:
        """Parse Langflow API response into RetrievedContext list."""
        try:
            outputs = raw.get("outputs", [{}])[0].get("outputs", [{}])[0]
            results_json = outputs.get("results", {}).get("retrieved_contexts_json", [])
            return [
                RetrievedContext(
                    chunk_id=item.get("chunk_id", ""),
                    text=item.get("text", ""),
                    source=item.get("source", ""),
                    source_citation=item.get("source_citation", ""),
                    topic=item.get("topic", "general"),
                    risk_tier=item.get("risk_tier", "LOW"),
                    tags=item.get("tags", []),
                    relevance_score=float(item.get("relevance_score", 0.0)),
                )
                for item in results_json
            ]
        except (KeyError, IndexError, TypeError) as exc:
            logger.error(f"Failed to parse Langflow output: {exc}")
            return []


# Singleton
_client: Optional[LangflowClient] = None


def get_langflow_client() -> LangflowClient:
    global _client
    if _client is None:
        _client = LangflowClient()
    return _client

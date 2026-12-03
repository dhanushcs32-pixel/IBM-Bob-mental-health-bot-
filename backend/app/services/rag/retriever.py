"""
Early-Detection & Grounded Retrieval Service.

Pipeline:
  1. Query rewriter  — expands terse queries with clinical synonyms
  2. Hybrid retrieval — semantic (embedding similarity) + metadata filter
  3. Context ranker  — re-ranks by relevance_score and risk_tier alignment
  4. Grounded output — returns RetrievedContext[] with citations

WATSONX_MODE=mock: uses keyword-overlap scoring instead of real embeddings.
WATSONX_MODE=live: uses IBM Slate embeddings via ChromaDB.
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

try:
    import chromadb  # type: ignore
    from chromadb.config import Settings as ChromaSettings  # type: ignore
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

from app.core.config import get_settings
from app.core.watsonx_provider import embed_texts, WATSONX_MODE
from app.services.rag.chunker import DocumentChunk, chunk_kb_directory


# ── Data Contract ─────────────────────────────────────────────

@dataclass
class RetrievedContext:
    """A single retrieved KB chunk with attribution metadata."""
    chunk_id: str
    text: str
    source: str
    source_citation: str
    topic: str
    risk_tier: str
    tags: List[str]
    relevance_score: float          # 0.0–1.0, higher = more relevant


# ── Query Rewriter ────────────────────────────────────────────

_CLINICAL_SYNONYMS: dict[str, list[str]] = {
    "hopeless": ["hopelessness", "no future", "nothing will get better", "no point"],
    "anxious": ["anxiety", "panic", "worry", "fear", "nervous", "overwhelmed"],
    "depressed": ["depression", "low mood", "sadness", "empty", "numb", "withdrawn"],
    "can't sleep": ["insomnia", "sleep disruption", "sleep problems", "not sleeping", "sleep hygiene"],
    "tired": ["fatigue", "exhaustion", "no energy", "worn out"],
    "alone": ["isolation", "loneliness", "withdrawal", "no one cares"],
    "worthless": ["burdensomeness", "useless", "burden", "not good enough"],
    "suicidal": ["suicidal ideation", "want to die", "end my life", "self-harm"],
    "breathing": ["box breathing", "breathing exercise", "breathe", "breath"],
    "relax": ["relaxation", "progressive muscle relaxation", "calm", "grounding"],
    "stressed": ["stress", "overwhelmed", "pressure", "burnout"],
    # Acute distress / panic
    "panicked": ["box breathing", "breathing", "calm", "parasympathetic", "anxiety"],
    "panic": ["box breathing", "breathing", "calm", "acute_anxiety", "grounding"],
    "calm down": ["box breathing", "breathing exercise", "parasympathetic", "relax"],
    # Dissociation / grounding
    "disconnected": ["grounding", "5-4-3-2-1", "senses", "sensory", "present moment"],
    "unreal": ["grounding", "5-4-3-2-1", "dissociation", "sensory anchoring"],
    "dissociat": ["grounding", "5-4-3-2-1", "senses", "sensory", "present"],
    "reality": ["grounding", "5-4-3-2-1", "sensory", "present moment", "dissociation"],
    "scared": ["grounding", "breathing", "anxiety", "calm", "safety"],
}


def rewrite_query(query: str) -> str:
    """
    Expand user query with clinical synonyms to improve recall.
    Returns the original query appended with expansion terms.
    """
    lower = query.lower()
    expansions: list[str] = []
    for trigger, synonyms in _CLINICAL_SYNONYMS.items():
        if trigger in lower:
            expansions.extend(synonyms)

    if expansions:
        # Deduplicate
        seen = set(lower.split())
        unique = [e for e in expansions if e not in seen]
        expanded = query + " " + " ".join(unique[:8])  # cap expansions
        logger.debug(f"Query rewritten: '{query}' → '{expanded[:120]}'")
        return expanded

    return query


# ── Mock Retrieval (keyword overlap) ─────────────────────────

def _keyword_score(query: str, text: str) -> float:
    """Simple TF-style keyword overlap score for mock mode."""
    q_tokens = set(re.findall(r"\b\w{3,}\b", query.lower()))
    t_tokens = re.findall(r"\b\w{3,}\b", text.lower())
    if not q_tokens or not t_tokens:
        return 0.0
    t_set = set(t_tokens)
    overlap = len(q_tokens & t_set)
    # Normalise: hits / sqrt(|query_tokens| * |text_unique_tokens|)
    score = overlap / math.sqrt(len(q_tokens) * len(t_set))
    return min(score * 3.0, 1.0)  # scale up and clamp to 1.0


class MockVectorStore:
    """
    In-memory mock vector store backed by all KB chunks.
    Used when WATSONX_MODE=mock or chromadb is unavailable.
    """

    def __init__(self, kb_dir: Path):
        self._chunks: List[DocumentChunk] = chunk_kb_directory(kb_dir)
        logger.info(f"MockVectorStore loaded {len(self._chunks)} chunks from {kb_dir}")

    def query(
        self,
        query_text: str,
        n_results: int = 5,
        risk_tier_filter: Optional[str] = None,
        topic_filter: Optional[str] = None,
    ) -> List[RetrievedContext]:
        scored = []
        for chunk in self._chunks:
            # Metadata filters
            if risk_tier_filter and chunk.risk_tier != risk_tier_filter:
                continue
            if topic_filter and chunk.topic != topic_filter:
                continue
            score = _keyword_score(query_text, chunk.text)
            scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, chunk in scored[:n_results]:
            results.append(
                RetrievedContext(
                    chunk_id=chunk.chunk_id,
                    text=chunk.text,
                    source=chunk.source,
                    source_citation=chunk.source_citation,
                    topic=chunk.topic,
                    risk_tier=chunk.risk_tier,
                    tags=chunk.tags,
                    relevance_score=round(score, 4),
                )
            )
        return results


# ── Live ChromaDB Retrieval ───────────────────────────────────

class ChromaVectorStore:
    """Live ChromaDB vector store wrapper."""

    def __init__(self, persist_dir: str, collection_name: str):
        client = chromadb.PersistentClient(
            path=persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def query(
        self,
        query_text: str,
        n_results: int = 5,
        risk_tier_filter: Optional[str] = None,
        topic_filter: Optional[str] = None,
    ) -> List[RetrievedContext]:
        embeddings = embed_texts([query_text])
        where_filter = {}
        if risk_tier_filter:
            where_filter["risk_tier"] = {"$eq": risk_tier_filter}
        if topic_filter:
            where_filter["topic"] = {"$eq": topic_filter}

        kwargs = {
            "query_embeddings": embeddings,
            "n_results": n_results,
            "include": ["documents", "metadatas", "distances"],
        }
        if where_filter:
            kwargs["where"] = where_filter

        raw = self._collection.query(**kwargs)

        results = []
        docs = raw.get("documents", [[]])[0]
        metas = raw.get("metadatas", [[]])[0]
        dists = raw.get("distances", [[]])[0]

        for doc, meta, dist in zip(docs, metas, dists):
            # ChromaDB cosine distance: 0=identical, 2=opposite → convert to similarity
            similarity = max(0.0, 1.0 - dist / 2.0)
            tags = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
            results.append(
                RetrievedContext(
                    chunk_id=meta.get("source", "") + f"::chunk_{meta.get('chunk_index', 0)}",
                    text=doc,
                    source=meta.get("source", ""),
                    source_citation=meta.get("source_citation", ""),
                    topic=meta.get("topic", "general"),
                    risk_tier=meta.get("risk_tier", "LOW"),
                    tags=tags,
                    relevance_score=round(similarity, 4),
                )
            )
        return results


# ── Context Ranker ────────────────────────────────────────────

_RISK_TIER_BOOST = {"CRITICAL": 0.15, "ELEVATED": 0.10, "MODERATE": 0.05, "LOW": 0.0}


def _rank_contexts(
    contexts: List[RetrievedContext],
    user_risk_tier: str = "LOW",
) -> List[RetrievedContext]:
    """
    Re-rank retrieved contexts, boosting tier alignment with user's current risk tier.
    """
    tier_order = ["CRITICAL", "ELEVATED", "MODERATE", "LOW"]
    user_idx = tier_order.index(user_risk_tier) if user_risk_tier in tier_order else 3

    def score(ctx: RetrievedContext) -> float:
        base = ctx.relevance_score
        ctx_idx = tier_order.index(ctx.risk_tier) if ctx.risk_tier in tier_order else 3
        # Boost chunks whose risk_tier matches or is 1 tier below user risk
        if ctx_idx <= user_idx:
            base += _RISK_TIER_BOOST.get(ctx.risk_tier, 0.0)
        return base

    return sorted(contexts, key=score, reverse=True)


# ── Public Retrieval Interface ────────────────────────────────

_mock_store: Optional[MockVectorStore] = None
_live_store: Optional[ChromaVectorStore] = None


def _get_store(kb_dir: Optional[Path] = None) -> MockVectorStore | ChromaVectorStore:
    global _mock_store, _live_store
    settings = get_settings()

    if WATSONX_MODE == "mock" or not CHROMA_AVAILABLE:
        if _mock_store is None:
            _mock_store = MockVectorStore(kb_dir or Path("data/kb"))
        return _mock_store

    if _live_store is None:
        _live_store = ChromaVectorStore(
            persist_dir=settings.chroma_persist_dir,
            collection_name=settings.chroma_collection,
        )
    return _live_store


def retrieve(
    query: str,
    top_k: int = 5,
    user_risk_tier: str = "LOW",
    topic_filter: Optional[str] = None,
    kb_dir: Optional[Path] = None,
) -> List[RetrievedContext]:
    """
    Main retrieval entry point.

    1. Rewrites query with clinical synonyms
    2. Retrieves top_k candidates from vector store
    3. Re-ranks by relevance + risk tier alignment
    4. Returns top 3 as final grounded context

    Every returned item contains a source_citation for display to the user.
    """
    expanded_query = rewrite_query(query)
    store = _get_store(kb_dir)

    raw = store.query(
        query_text=expanded_query,
        n_results=min(top_k * 2, 20),   # over-fetch before reranking
        topic_filter=topic_filter,
    )

    ranked = _rank_contexts(raw, user_risk_tier=user_risk_tier)
    return ranked[:top_k]

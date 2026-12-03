"""
Ingestion pipeline — loads KB chunks into ChromaDB with IBM Slate embeddings.

Run as a script:
    python -m app.services.rag.ingest --kb-dir data/kb
Or call ingest_kb() programmatically.
"""

from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

CHROMA_AVAILABLE = True
try:
    import chromadb  # type: ignore
    from chromadb.config import Settings as ChromaSettings  # type: ignore
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("chromadb not installed — vector store operations will use mock mode")

from app.core.config import get_settings
from app.core.watsonx_provider import embed_texts, WATSONX_MODE
from app.services.rag.chunker import DocumentChunk, chunk_kb_directory


def _get_chroma_client(persist_dir: str):
    if not CHROMA_AVAILABLE:
        return None
    return chromadb.PersistentClient(
        path=persist_dir,
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def _get_or_create_collection(client, collection_name: str):
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


BATCH_SIZE = 32


def ingest_kb(
    kb_dir: Optional[Path] = None,
    persist_dir: Optional[str] = None,
    collection_name: Optional[str] = None,
) -> int:
    """
    Chunk the KB, embed each chunk via IBM Slate, and upsert into ChromaDB.

    Returns the total number of chunks ingested.
    """
    settings = get_settings()
    kb_dir = kb_dir or Path("data/kb")
    persist_dir = persist_dir or settings.chroma_persist_dir
    collection_name = collection_name or settings.chroma_collection

    if WATSONX_MODE == "mock":
        logger.info("WATSONX_MODE=mock — using zero-vector embeddings for ingestion")

    logger.info(f"Chunking KB at: {kb_dir}")
    chunks: List[DocumentChunk] = chunk_kb_directory(kb_dir)
    logger.info(f"Total chunks produced: {len(chunks)}")

    if not CHROMA_AVAILABLE or WATSONX_MODE == "mock":
        # In mock mode: skip actual upsert, just validate the pipeline runs
        logger.info("Mock mode: skipping ChromaDB upsert, pipeline validated.")
        return len(chunks)

    client = _get_chroma_client(persist_dir)
    collection = _get_or_create_collection(client, collection_name)

    # Process in batches
    total_upserted = 0
    for i in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[i : i + BATCH_SIZE]
        texts = [c.text for c in batch]
        ids = [c.chunk_id for c in batch]
        metadatas = [
            {
                "topic": c.topic,
                "risk_tier": c.risk_tier,
                "source": c.source,
                "source_citation": c.source_citation,
                "tags": ",".join(c.tags),
                "chunk_index": c.chunk_index,
                "total_chunks": c.total_chunks,
            }
            for c in batch
        ]

        embeddings = embed_texts(texts)
        collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        total_upserted += len(batch)
        logger.info(f"Upserted batch {i // BATCH_SIZE + 1}: {total_upserted}/{len(chunks)} chunks")

    logger.info(f"✅ Ingestion complete. {total_upserted} chunks in collection '{collection_name}'.")
    return total_upserted


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Ingest KB into ChromaDB")
    parser.add_argument("--kb-dir", default="data/kb", help="Path to KB directory")
    parser.add_argument("--persist-dir", default=None, help="ChromaDB persist directory")
    parser.add_argument("--collection", default=None, help="ChromaDB collection name")
    args = parser.parse_args()

    count = ingest_kb(
        kb_dir=Path(args.kb_dir),
        persist_dir=args.persist_dir,
        collection_name=args.collection,
    )
    print(f"Ingested {count} chunks.")

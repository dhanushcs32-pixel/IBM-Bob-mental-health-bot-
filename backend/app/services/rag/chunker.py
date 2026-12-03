"""
Semantic chunker for the Mental Health KB.

Splits markdown documents into overlapping token-approximate chunks
with metadata inherited from the document's YAML front-matter.

Chunk size:  400 tokens (approximated as ~1600 chars; 1 token ≈ 4 chars)
Overlap:     60 tokens  (≈ 240 chars)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── Constants ────────────────────────────────────────────────
TARGET_CHUNK_CHARS = 1600   # ≈ 400 tokens at 1 tok/4 chars
OVERLAP_CHARS = 240         # ≈ 60 tokens


@dataclass
class DocumentChunk:
    """A single chunk ready for embedding and vector-store insertion."""
    chunk_id: str                       # "{source_path}::chunk_{n}"
    text: str
    source: str                         # file path relative to KB root
    topic: str
    risk_tier: str
    source_citation: str               # human-readable citation
    tags: List[str] = field(default_factory=list)
    chunk_index: int = 0
    total_chunks: int = 1


# ── Front-matter parser ──────────────────────────────────────

_FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_front_matter(content: str) -> tuple[Dict[str, Any], str]:
    """Extract YAML-like front-matter key: value pairs and return (meta, body)."""
    match = _FM_RE.match(content)
    if not match:
        return {}, content

    meta: Dict[str, Any] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, _, val = line.partition(":")
            key = key.strip()
            val = val.strip().strip('"')
            # Simple list parsing: [a, b, c]
            if val.startswith("[") and val.endswith("]"):
                items = [v.strip().strip('"').strip("'") for v in val[1:-1].split(",")]
                meta[key] = [i for i in items if i]
            else:
                meta[key] = val
    return meta, content[match.end():]


# ── Splitter ─────────────────────────────────────────────────

def _split_text(text: str, chunk_size: int = TARGET_CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> List[str]:
    """
    Split text into overlapping chunks, preferring paragraph boundaries.
    """
    # Normalise whitespace
    paragraphs = [p.strip() for p in re.split(r"\n\n+", text) if p.strip()]

    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) + 2 <= chunk_size:
            current = (current + "\n\n" + para).strip()
        else:
            if current:
                chunks.append(current)
            # If single paragraph exceeds chunk size, hard-split it
            if len(para) > chunk_size:
                for i in range(0, len(para), chunk_size - overlap):
                    sub = para[i : i + chunk_size]
                    if sub.strip():
                        chunks.append(sub.strip())
                current = ""
            else:
                # Start new chunk with overlap from end of previous chunk
                if chunks:
                    overlap_text = chunks[-1][-overlap:]
                    current = (overlap_text + "\n\n" + para).strip()
                else:
                    current = para

    if current:
        chunks.append(current)

    return chunks


# ── Public API ───────────────────────────────────────────────

def chunk_document(file_path: Path, kb_root: Optional[Path] = None) -> List[DocumentChunk]:
    """
    Read a KB markdown file, parse front-matter, and return a list of DocumentChunks.
    """
    content = file_path.read_text(encoding="utf-8")
    meta, body = _parse_front_matter(content)

    source_rel = str(file_path.relative_to(kb_root)) if kb_root else file_path.name

    topic = str(meta.get("topic", "general"))
    risk_tier = str(meta.get("risk_tier", "LOW"))
    source_citation = str(meta.get("source", source_rel))
    tags = meta.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",")]

    raw_chunks = _split_text(body)
    total = len(raw_chunks)

    result: List[DocumentChunk] = []
    for idx, chunk_text in enumerate(raw_chunks):
        result.append(
            DocumentChunk(
                chunk_id=f"{source_rel}::chunk_{idx}",
                text=chunk_text,
                source=source_rel,
                topic=topic,
                risk_tier=risk_tier,
                source_citation=source_citation,
                tags=tags,
                chunk_index=idx,
                total_chunks=total,
            )
        )
    return result


def chunk_kb_directory(kb_dir: Path) -> List[DocumentChunk]:
    """Walk the KB directory and chunk all .md files."""
    all_chunks: List[DocumentChunk] = []
    for md_file in sorted(kb_dir.rglob("*.md")):
        all_chunks.extend(chunk_document(md_file, kb_root=kb_dir))
    return all_chunks

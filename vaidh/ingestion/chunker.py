"""Deterministic page-aware and paragraph-aware chunker preserving exact offsets.

Guarantees:
- Never modifies or normalizes original extracted text.
- Every chunk satisfies `source_text[offset_start:offset_end] == chunk.text`.
- Avoids splitting sentences unnecessarily: splits long paragraphs only at sentence
  boundaries when exceeding `max_words`.
- Deterministic chunk IDs derived from provenance and exact offsets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_text

_PARA_BOUNDARY_RE = re.compile(r"\n\s*\n+")
_SENT_BOUNDARY_RE = re.compile(r"(?<=[.!?।])\s+")


@dataclass(frozen=True)
class TextChunk:
    """Lossless offset-grounded chunk linked to one physical page."""

    chunk_id: str
    document_id: str
    version: str
    page_number: int
    paragraph_index: int
    chunk_index: int
    offset_start: int
    offset_end: int
    text: str
    word_count: int
    text_sha256: str
    extraction_source: str


def _iter_nonempty_paragraphs(text: str) -> list[tuple[int, int]]:
    """Return (start, end) Unicode spans of non-empty paragraphs in `text`."""
    spans: list[tuple[int, int]] = []
    cursor = 0
    for match in _PARA_BOUNDARY_RE.finditer(text):
        raw_start, raw_end = cursor, match.start()
        if text[raw_start:raw_end].strip():
            # Trim outer whitespace while retaining exact inner indices
            ltrim = len(text[raw_start:raw_end]) - len(text[raw_start:raw_end].lstrip())
            rtrim = len(text[raw_start:raw_end]) - len(text[raw_start:raw_end].rstrip())
            spans.append((raw_start + ltrim, raw_end - rtrim))
        cursor = match.end()
    if cursor < len(text) and text[cursor:].strip():
        tail = text[cursor:]
        ltrim = len(tail) - len(tail.lstrip())
        rtrim = len(tail) - len(tail.rstrip())
        spans.append((cursor + ltrim, len(text) - rtrim))
    return spans


def _split_long_paragraph(text: str, para_start: int, para_end: int, max_words: int) -> list[tuple[int, int]]:
    """Group whole sentences inside one paragraph up to `max_words` without slicing mid-sentence."""
    para_text = text[para_start:para_end]
    if len(para_text.split()) <= max_words:
        return [(para_start, para_end)]

    sent_spans: list[tuple[int, int]] = []
    cursor = 0
    for match in _SENT_BOUNDARY_RE.finditer(para_text):
        s_end = match.start()
        if para_text[cursor:s_end].strip():
            sent_spans.append((para_start + cursor, para_start + s_end))
        cursor = match.end()
    if cursor < len(para_text) and para_text[cursor:].strip():
        sent_spans.append((para_start + cursor, para_end))

    if len(sent_spans) <= 1:
        return [(para_start, para_end)]

    grouped: list[tuple[int, int]] = []
    group_start, group_end = sent_spans[0]
    group_words = len(text[group_start:group_end].split())

    for s_start, s_end in sent_spans[1:]:
        s_words = len(text[s_start:s_end].split())
        if group_words + s_words <= max_words:
            group_end = s_end
            group_words += s_words
        else:
            grouped.append((group_start, group_end))
            group_start, group_end = s_start, s_end
            group_words = s_words
    grouped.append((group_start, group_end))
    return grouped


def chunk_page_text(
    text: str,
    *,
    document_id: str,
    version: str,
    page_number: int,
    extraction_source: str = "native_text",
    max_words: int = 200,
) -> list[TextChunk]:
    """Deterministically chunk a single page's exact text into paragraph/sentence chunks."""
    if not text or not text.strip():
        return []

    chunks: list[TextChunk] = []
    chunk_idx = 0
    for para_idx, (p_start, p_end) in enumerate(_iter_nonempty_paragraphs(text)):
        sub_spans = _split_long_paragraph(text, p_start, p_end, max_words=max_words)
        for s_start, s_end in sub_spans:
            slice_text = text[s_start:s_end]
            # Guarantee non-empty exact slice
            if not slice_text.strip():
                continue
            cid_seed = f"{document_id}|{version}|p{page_number}|c{chunk_idx}|{s_start}|{s_end}"
            cid = f"chk-{sha256_text(cid_seed)[:16]}"
            chunks.append(
                TextChunk(
                    chunk_id=cid,
                    document_id=document_id,
                    version=version,
                    page_number=page_number,
                    paragraph_index=para_idx,
                    chunk_index=chunk_idx,
                    offset_start=s_start,
                    offset_end=s_end,
                    text=slice_text,
                    word_count=len(slice_text.split()),
                    text_sha256=sha256_text(slice_text),
                    extraction_source=extraction_source,
                )
            )
            chunk_idx += 1
    return chunks


def save_chunks(db: VaidhDatabase, chunks: list[TextChunk]) -> int:
    """Persist chunks into SQLite (idempotent by chunk_id)."""
    if not chunks:
        return 0
    with db.connect() as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO chunks (
                chunk_id, document_id, version, page_number,
                paragraph_index, chunk_index, offset_start, offset_end,
                text, word_count, text_sha256, extraction_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c.chunk_id,
                    c.document_id,
                    c.version,
                    c.page_number,
                    c.paragraph_index,
                    c.chunk_index,
                    c.offset_start,
                    c.offset_end,
                    c.text,
                    c.word_count,
                    c.text_sha256,
                    c.extraction_source,
                )
                for c in chunks
            ],
        )
    return len(chunks)

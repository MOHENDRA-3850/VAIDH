"""Retrieval-oriented chunker for the full 244-doc / 1,000,000-word public corpus.

Distinct from Stage 02 ingestion chunking (`vaidh/ingestion/chunker.py`):
- Paragraph-aware & sentence-aware segmentation with configurable word budget
  and sliding sentence overlap.
- Default settings: target_words=220, max_words=300, overlap_words=45.
  Trade-off rationale: 220-300 English legal words (~300-420 WordPiece tokens) fit
  comfortably inside `BAAI/bge-small-en-v1.5`'s 512-token limit without silent
  truncation, while ~45-word overlap protects legal holdings spanning chunk borders.
- Every chunk preserves exact zero-based Unicode offsets: `doc.text[start:end] == text`.
- Never modifies, recleans, or normalizes original corpus text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from vaidh.retrieval.corpus_loader import CorpusDocument
from vaidh.utils.hashing import sha256_text

_PARA_RE = re.compile(r"\n\s*\n+")
_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[\"'])")


@dataclass(frozen=True)
class RetrievalChunk:
    """Immutable, offset-grounded passage ready for BM25, dense, and hybrid indexing."""

    chunk_id: str
    document_id: str
    case_family_id: str
    document_type: str
    title: str
    court: str | None
    decision_date: str | None
    year: int | None
    split: str
    scope: str
    matter_id: str | None
    chunk_index: int
    offset_start: int
    offset_end: int
    text: str
    word_count: int
    doc_text_sha256: str
    page_numbers: tuple[int, ...]

    def to_metadata(self) -> dict[str, Any]:
        """Return compact JSON-serializable metadata dict (without duplicating full doc text)."""
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "case_family_id": self.case_family_id,
            "document_type": self.document_type,
            "title": self.title,
            "court": self.court,
            "decision_date": self.decision_date,
            "year": self.year,
            "split": self.split,
            "scope": self.scope,
            "matter_id": self.matter_id,
            "chunk_index": self.chunk_index,
            "offset_start": self.offset_start,
            "offset_end": self.offset_end,
            "word_count": self.word_count,
            "doc_text_sha256": self.doc_text_sha256,
            "page_numbers": list(self.page_numbers),
        }


def _map_pages(page_map: tuple[dict[str, Any], ...], start: int, end: int) -> tuple[int, ...]:
    """Return physical PDF page numbers overlapping [start, end) when page_map exists."""
    if not page_map:
        return ()
    pages: list[int] = []
    for entry in page_map:
        ps = int(entry["offset_start"])
        pe = int(entry["offset_end"])
        if ps < end and pe > start:
            pages.append(int(entry["page"]))
    return tuple(sorted(set(pages)))


def _split_into_units(text: str, max_words: int) -> list[tuple[int, int, int]]:
    """Split text into paragraph/sentence atomic spans: (start, end, word_count)."""
    units: list[tuple[int, int, int]] = []
    para_cursor = 0
    raw_paras: list[tuple[int, int]] = []

    for m in _PARA_RE.finditer(text):
        if text[para_cursor : m.start()].strip():
            raw_paras.append((para_cursor, m.start()))
        para_cursor = m.end()
    if para_cursor < len(text) and text[para_cursor:].strip():
        raw_paras.append((para_cursor, len(text)))

    for p_start, p_end in raw_paras:
        p_text = text[p_start:p_end]
        ltrim = len(p_text) - len(p_text.lstrip())
        rtrim = len(p_text) - len(p_text.rstrip())
        ps, pe = p_start + ltrim, p_end - rtrim
        para_wc = len(text[ps:pe].split())
        if para_wc <= max_words:
            units.append((ps, pe, para_wc))
            continue

        # Split oversized paragraph at sentence boundaries
        s_cursor = ps
        sent_list: list[tuple[int, int, int]] = []
        for sm in _SENT_RE.finditer(text[ps:pe]):
            abs_end = ps + sm.start()
            seg = text[s_cursor:abs_end]
            if seg.strip():
                lt = len(seg) - len(seg.lstrip())
                rt = len(seg) - len(seg.rstrip())
                sent_list.append((s_cursor + lt, abs_end - rt, len(seg.split())))
            s_cursor = ps + sm.end()
        if s_cursor < pe and text[s_cursor:pe].strip():
            seg = text[s_cursor:pe]
            lt = len(seg) - len(seg.lstrip())
            rt = len(seg) - len(seg.rstrip())
            sent_list.append((s_cursor + lt, pe - rt, len(seg.split())))

        for us, ue, uwc in sent_list:
            if uwc <= max_words:
                units.append((us, ue, uwc))
            else:
                # Last-resort word-boundary split for unpunctuated wall of text
                for wm in _word_window_spans(text, us, ue, max_words):
                    units.append(wm)

    return units


def _word_window_spans(text: str, start: int, end: int, max_words: int) -> list[tuple[int, int, int]]:
    word_matches = list(re.finditer(r"\S+", text[start:end]))
    out: list[tuple[int, int, int]] = []
    for i in range(0, len(word_matches), max_words):
        grp = word_matches[i : i + max_words]
        ws = start + grp[0].start()
        we = start + grp[-1].end()
        out.append((ws, we, len(grp)))
    return out


def chunk_document(
    doc: CorpusDocument,
    *,
    target_words: int = 220,
    max_words: int = 300,
    overlap_words: int = 45,
) -> list[RetrievalChunk]:
    """Chunk one unmodified CorpusDocument deterministically with exact offsets."""
    if not doc.text or not doc.text.strip():
        return []

    units = _split_into_units(doc.text, max_words=max_words)
    if not units:
        return []

    chunks: list[RetrievalChunk] = []
    seen_spans: set[tuple[int, int]] = set()
    i = 0
    chunk_idx = 0
    n = len(units)

    while i < n:
        win_start = units[i][0]
        win_end = units[i][1]
        win_words = units[i][2]
        j = i + 1
        while j < n and win_words + units[j][2] <= max_words:
            if win_words >= target_words and win_words + units[j][2] > target_words + 40:
                break
            win_end = units[j][1]
            win_words += units[j][2]
            j += 1

        span_key = (win_start, win_end)
        if span_key not in seen_spans:
            slice_text = doc.text[win_start:win_end]
            if slice_text.strip():
                seen_spans.add(span_key)
                cid = f"rc-{sha256_text(f'{doc.document_id}|{win_start}|{win_end}')[:16]}"
                chunks.append(
                    RetrievalChunk(
                        chunk_id=cid,
                        document_id=doc.document_id,
                        case_family_id=doc.case_family_id,
                        document_type=doc.document_type,
                        title=doc.title,
                        court=doc.court,
                        decision_date=doc.decision_date,
                        year=doc.year,
                        split=doc.split,
                        scope=doc.scope,
                        matter_id=doc.matter_id,
                        chunk_index=chunk_idx,
                        offset_start=win_start,
                        offset_end=win_end,
                        text=slice_text,
                        word_count=len(slice_text.split()),
                        doc_text_sha256=doc.text_sha256,
                        page_numbers=_map_pages(doc.page_map, win_start, win_end),
                    )
                )
                chunk_idx += 1

        if j >= n:
            break

        # Advance window keeping ~overlap_words of trailing units (always progress by >=1)
        if overlap_words <= 0:
            i = j
        else:
            back_words = 0
            new_i = j
            while new_i > i + 1 and back_words < overlap_words:
                new_i -= 1
                back_words += units[new_i][2]
            i = max(new_i, i + 1)

    return chunks


def chunk_corpus(
    documents: list[CorpusDocument],
    *,
    target_words: int = 220,
    max_words: int = 300,
    overlap_words: int = 45,
) -> tuple[list[RetrievalChunk], dict[str, Any]]:
    """Chunk the entire corpus and return (chunks, chunking_stats)."""
    all_chunks: list[RetrievalChunk] = []
    covered_docs: set[str] = set()
    for doc in documents:
        doc_chunks = chunk_document(
            doc,
            target_words=target_words,
            max_words=max_words,
            overlap_words=overlap_words,
        )
        if doc_chunks:
            covered_docs.add(doc.document_id)
            all_chunks.extend(doc_chunks)

    wcs = [c.word_count for c in all_chunks]
    stats: dict[str, Any] = {
        "config": {
            "target_words": target_words,
            "max_words": max_words,
            "overlap_words": overlap_words,
        },
        "total_chunks": len(all_chunks),
        "unique_documents_covered": len(covered_docs),
        "min_chunk_words": min(wcs) if wcs else 0,
        "max_chunk_words": max(wcs) if wcs else 0,
        "mean_chunk_words": round(sum(wcs) / len(wcs), 2) if wcs else 0.0,
        "unique_chunk_ids": len({c.chunk_id for c in all_chunks}),
    }
    return all_chunks, stats

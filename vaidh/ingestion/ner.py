"""Deterministic rule-based legal NER with exact zero-based Unicode offsets.

Extracts ONLY spans physically present in source text — never invents entities or citations.
Every extracted entity preserves:
- entity_id
- document_id & version
- page_number (physical 1-based)
- entity_type (DATE, AMOUNT, LEGAL_SECTION, STATUTE, CASE_NAME, COURT, JUDGE,
               CITATION, PARTY, DOCUMENT_REF)
- exact_text == source_text[offset_start:offset_end]
- offset_start, offset_end (zero-based Unicode code points, end-exclusive)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_text


@dataclass(frozen=True)
class LegalEntity:
    """Single extracted entity grounded strictly to exact source offsets."""

    entity_id: str
    document_id: str
    version: str
    page_number: int
    entity_type: str
    exact_text: str
    offset_start: int
    offset_end: int
    extraction_source: str  # 'native_text' | 'ocr'
    rule_name: str


# Conservative, high-precision patterns (no fabricated values)
_ENTITY_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    # Amounts (INR / Rs. / ₹)
    (
        "AMOUNT",
        "currency_inr_or_rs",
        re.compile(
            r"\b(?:INR|Rs\.?|Rupees)\s*\d[\d,]*(?:\.\d{1,2})?(?:/-)?|\u20b9\s*\d[\d,]*(?:\.\d{1,2})?",
            re.IGNORECASE,
        ),
    ),
    # Dates (DD Month YYYY, Month DD YYYY, or ISO YYYY-MM-DD)
    (
        "DATE",
        "date_dmy_text",
        re.compile(
            r"\b\d{1,2}(?:st|nd|rd|th)?\s+"
            r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
            r"\s+\d{4}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "DATE",
        "date_iso",
        re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    ),
    # Document & transaction references (e.g., PO-2026-17, INV-2026-017, TXN-CEDAR-17, A-CEDAR-741)
    (
        "DOCUMENT_REF",
        "structured_doc_ref",
        re.compile(r"\b(?:PO|INV|TXN|OCR)-\d{4}-[A-Z0-9]+\b|\b(?:TXN|A|B)-[A-Z]+-\d+\b"),
    ),
    # Statutes
    (
        "STATUTE",
        "named_indian_act",
        re.compile(
            r"\b(?:Indian\s+Contract\s+Act|Arbitration\s+and\s+Conciliation\s+Act|"
            r"Limitation\s+Act|Transfer\s+of\s+Property\s+Act|Specific\s+Relief\s+Act|"
            r"Sale\s+of\s+Goods\s+Act|Code\s+of\s+Civil\s+Procedure)"
            r"(?:,?\s*\d{4})?\b",
            re.IGNORECASE,
        ),
    ),
    # Legal Sections / Articles
    (
        "LEGAL_SECTION",
        "section_number",
        re.compile(
            r"\b(?:Sections?|Sec\.|Articles?|Art\.)\s*\d+[A-Z]?(?:\(\d+\))?(?:\([a-z]\))?",
            re.IGNORECASE,
        ),
    ),
    # Formal law report citations (AIR, SCC, SCR, etc.)
    (
        "CITATION",
        "indian_law_report_citation",
        re.compile(
            r"\b(?:AIR\s+\d{4}\s+[A-Z]{2,5}\s+\d+|\(\d{4}\)\s+\d+\s+SCC\s+\d+|\[\d{4}\]\s+\d+\s+SCR\s+\d+)\b"
        ),
    ),
    # Case names (X vs Y / X v. Y)
    (
        "CASE_NAME",
        "vs_case_title",
        re.compile(
            r"\b[A-Z][A-Za-z0-9&.,'\-\s]{2,45}\s+(?:vs\.?|v\.)\s+[A-Z][A-Za-z0-9&.,'\-\s]{2,45}\b"
        ),
    ),
    # Court names
    (
        "COURT",
        "named_court",
        re.compile(
            r"\b(?:Supreme\s+Court\s+of\s+India|Supreme\s+Court|High\s+Court(?:\s+of\s+[A-Z][A-Za-z]+)?|"
            r"District\s+Court|Arbitral\s+Tribunal)\b"
        ),
    ),
    # Judges
    (
        "JUDGE",
        "named_judge",
        re.compile(
            r"\b(?:Justice\s+[A-Z][A-Za-z.\s]{2,30}|Hon['’]ble\s+Mr\.?\s+Justice\s+[A-Z][A-Za-z.\s]{2,30}|[A-Z][A-Za-z.]+,\s*J\.)"
        ),
    ),
    # Known legal party names appearing explicitly in text (company suffix or pleading role)
    (
        "PARTY",
        "named_org_party",
        re.compile(
            r"\b[A-Z][A-Za-z]+\s+(?:Components|Assemblies|Trading|Devices|Enterprises|Industries|"
            r"Associates|Corporation|Limited|Ltd\.?|Pvt\.?\s*Ltd\.?)\b"
        ),
    ),
    (
        "PARTY",
        "pleading_role",
        re.compile(r"\b(?:petitioner|respondent|appellant|plaintiff|defendant)\b", re.IGNORECASE),
    ),
)


def extract_entities(
    text: str,
    *,
    document_id: str,
    version: str,
    page_number: int,
    extraction_source: str = "native_text",
) -> list[LegalEntity]:
    """Run deterministic rule-based legal NER over exact unmodified `text`."""
    if not text:
        return []

    found: list[LegalEntity] = []
    seen_spans: set[tuple[str, int, int]] = set()

    for entity_type, rule_name, pattern in _ENTITY_RULES:
        for match in pattern.finditer(text):
            start, end = match.start(), match.end()
            exact = text[start:end]
            # Trim trailing whitespace / dangling punctuation (e.g., 'Rs. 1,000,')
            rtrimmed = exact.rstrip(" \t\r\n,;") if entity_type == "AMOUNT" else exact.rstrip()
            if len(rtrimmed) != len(exact):
                end = start + len(rtrimmed)
                exact = rtrimmed
            if not exact:
                continue
            key = (entity_type, start, end)
            if key in seen_spans:
                continue
            seen_spans.add(key)

            eid = sha256_text(f"{document_id}|{version}|{page_number}|{entity_type}|{start}|{end}|{exact}")[:20]
            found.append(
                LegalEntity(
                    entity_id=f"ent-{eid}",
                    document_id=document_id,
                    version=version,
                    page_number=page_number,
                    entity_type=entity_type,
                    exact_text=exact,
                    offset_start=start,
                    offset_end=end,
                    extraction_source=extraction_source,
                    rule_name=rule_name,
                )
            )

    found.sort(key=lambda e: (e.offset_start, e.offset_end, e.entity_type))
    return found


def save_entities(db: VaidhDatabase, entities: list[LegalEntity]) -> int:
    """Persist extracted entities into SQLite (idempotent by primary key)."""
    if not entities:
        return 0
    with db.connect() as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO entities (
                entity_id, document_id, version, page_number,
                entity_type, exact_text, offset_start, offset_end,
                extraction_source, rule_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    e.entity_id,
                    e.document_id,
                    e.version,
                    e.page_number,
                    e.entity_type,
                    e.exact_text,
                    e.offset_start,
                    e.offset_end,
                    e.extraction_source,
                    e.rule_name,
                )
                for e in entities
            ],
        )
    return len(entities)

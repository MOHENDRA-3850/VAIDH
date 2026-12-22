"""Metadata filtering and scope enforcement for VAIDH legal retrieval.

Guarantees:
- Public legal search strictly allows ONLY public corpus records (`matter_id=None`,
  public scope). Private client evidence (matter-a / matter-b) can never be returned
  through public search or cross-client queries.
- `None` filter fields mean "no restriction" — e.g., Q09 has court=None and
  decision_date_to=None, so statutory extracts with missing court/date are RETAINED.
- Non-null court/date filters strictly exclude records with missing or mismatched metadata.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from vaidh.security.access_control import SHARED_PUBLIC_SCOPES


@dataclass(frozen=True)
class MetadataFilter:
    """Optional retrieval metadata restrictions (None = no restriction)."""

    court: str | None = None
    case_family_id: str | None = None
    document_type: str | None = None
    year: int | None = None
    decision_date_from: str | None = None
    decision_date_to: str | None = None
    statute: str | None = None
    scope: str = "public_corpus"
    active_matter_id: str | None = None

    def matches(self, meta: Mapping[str, Any]) -> bool:
        """Return True iff chunk/document metadata satisfies every active restriction."""
        rec_matter = meta.get("matter_id")
        rec_scope = str(meta.get("scope") or "public_corpus")

        # Hard client isolation: public queries NEVER return private client evidence.
        if self.scope in SHARED_PUBLIC_SCOPES:
            if rec_matter is not None or rec_scope not in SHARED_PUBLIC_SCOPES:
                return False
        else:
            if not self.active_matter_id:
                return False
            if rec_matter is not None and rec_matter != self.active_matter_id:
                return False

        if self.court is not None:
            rec_court = meta.get("court")
            if rec_court is None or rec_court.strip().lower() != self.court.strip().lower():
                return False

        if self.case_family_id is not None:
            if meta.get("case_family_id") != self.case_family_id:
                return False

        if self.document_type is not None:
            if meta.get("document_type") != self.document_type:
                return False

        rec_date = meta.get("decision_date")
        if self.year is not None:
            if not rec_date or not str(rec_date).startswith(f"{self.year:04d}-"):
                return False

        if self.decision_date_from is not None:
            if not rec_date or str(rec_date) < self.decision_date_from:
                return False

        if self.decision_date_to is not None:
            if not rec_date or str(rec_date) > self.decision_date_to:
                return False

        if self.statute is not None:
            title = str(meta.get("title") or "").lower()
            doc_id = str(meta.get("document_id") or "").lower()
            needle = self.statute.strip().lower()
            if needle not in title and needle not in doc_id:
                return False

        return True

    def explain_active(self) -> dict[str, Any]:
        """Return dict of non-default active filter values for audit/reporting."""
        return {
            k: v
            for k, v in {
                "court": self.court,
                "case_family_id": self.case_family_id,
                "document_type": self.document_type,
                "year": self.year,
                "decision_date_from": self.decision_date_from,
                "decision_date_to": self.decision_date_to,
                "statute": self.statute,
                "scope": self.scope,
            }.items()
            if v is not None
        }


def filter_from_query_record(query: Mapping[str, Any]) -> MetadataFilter:
    """Build an exact MetadataFilter from a `retrieval_queries.jsonl` entry."""
    return MetadataFilter(
        court=query.get("court"),
        document_type=query.get("document_type"),
        decision_date_to=query.get("decision_date_to"),
        scope=query.get("corpus_scope") or "public_corpus",
    )

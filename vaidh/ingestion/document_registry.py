"""SQLite-backed Document Registry with duplicate, revision, and conflict management.

Guarantees:
- Preserves original assignment document IDs, matter/client boundaries, and versions.
- Detects byte-identical duplicates via SHA-256 and records them as aliases without
  inventing duplicate judgments or overwriting original records.
- Tracks revision chains (`revision_of`) and active/inactive flags faithfully.
  Never auto-activates a revised version (e.g., response_v2 stays inactive at start).
- Detects version conflicts (e.g., multiple active versions for one document_id,
  missing parent revision_of, or colliding version with different SHA-256).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from vaidh.ingestion.pdf_processor import ExtractedPage
from vaidh.security.access_control import AccessContext, AccessDeniedError, AccessGuard
from vaidh.storage.database import VaidhDatabase


class VersionConflictError(ValueError):
    """Raised when registering a conflicting document version with different bytes."""


@dataclass(frozen=True)
class RevisionToggleResult:
    """Auditable outcome returned by DocumentRegistry.toggle_active_version()."""

    document_id: str
    matter_id: str | None
    previous_version: str | None
    new_version: str
    actor_matter_id: str
    actor_client_id: str | None
    reason: str
    historical_versions_preserved: int
    timestamp_utc: str


@dataclass(frozen=True)
class RegisterOutcome:
    """Result returned by DocumentRegistry.register_document()."""

    status: str  # 'REGISTERED' | 'DUPLICATE_ALIAS' | 'UNCHANGED'
    document_id: str
    version: str
    sha256: str
    canonical_doc_id: str
    canonical_version: str
    message: str


class DocumentRegistry:
    """Persistent registry managing document metadata, versions, duplicates, and pages."""

    def __init__(self, db: VaidhDatabase) -> None:
        self.db = db

    def register_document(
        self,
        *,
        document_id: str,
        version: str,
        matter_id: str | None,
        client_id: str | None,
        document_type: str,
        scope: str,
        original_filename: str,
        source_path: str,
        sha256: str,
        revision_of: str | None = None,
        active_status: bool = True,
        language: str = "en",
        page_count: int = 1,
        is_synthetic: bool = False,
        extraction_status: str = "DISCOVERED",
        title: str | None = None,
        notes: str | None = None,
    ) -> RegisterOutcome:
        """Register a document version or record a byte-identical duplicate alias."""
        now = datetime.now(timezone.utc).isoformat()
        with self.db.connect() as conn:
            # 1. Exact (document_id, version) already present?
            existing = conn.execute(
                "SELECT * FROM documents WHERE document_id = ? AND version = ?",
                (document_id, version),
            ).fetchone()
            if existing is not None:
                if existing["sha256"] != sha256:
                    raise VersionConflictError(
                        f"Version conflict for {document_id}@{version}: "
                        f"existing sha256={existing['sha256'][:12]} != new sha256={sha256[:12]}."
                    )
                # Same content & same logical version registered under a different path -> alias
                if existing["source_path"] != source_path:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO document_duplicates (
                            sha256, canonical_doc_id, canonical_version,
                            alias_filename, alias_path, detected_timestamp
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (sha256, document_id, version, original_filename, source_path, now),
                    )
                    return RegisterOutcome(
                        status="DUPLICATE_ALIAS",
                        document_id=document_id,
                        version=version,
                        sha256=sha256,
                        canonical_doc_id=document_id,
                        canonical_version=version,
                        message=(
                            f"Exact byte duplicate of {document_id}@{version} "
                            f"recorded as alias '{original_filename}'."
                        ),
                    )
                return RegisterOutcome(
                    status="UNCHANGED",
                    document_id=document_id,
                    version=version,
                    sha256=sha256,
                    canonical_doc_id=document_id,
                    canonical_version=version,
                    message=f"{document_id}@{version} already registered with identical SHA-256.",
                )

            # 2. Byte-identical file already exists under another document_id or filename?
            dup_row = conn.execute(
                "SELECT document_id, version, source_path FROM documents WHERE sha256 = ? LIMIT 1",
                (sha256,),
            ).fetchone()
            if dup_row is not None:
                canon_id = dup_row["document_id"]
                canon_ver = dup_row["version"]
                conn.execute(
                    """
                    INSERT OR IGNORE INTO document_duplicates (
                        sha256, canonical_doc_id, canonical_version,
                        alias_filename, alias_path, detected_timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (sha256, canon_id, canon_ver, original_filename, source_path, now),
                )
                return RegisterOutcome(
                    status="DUPLICATE_ALIAS",
                    document_id=document_id,
                    version=version,
                    sha256=sha256,
                    canonical_doc_id=canon_id,
                    canonical_version=canon_ver,
                    message=(
                        f"Byte-identical duplicate of {canon_id}@{canon_ver} "
                        f"recorded as alias '{original_filename}'."
                    ),
                )

            # 3. Validate revision_of chain exists if specified
            if revision_of is not None:
                parent = conn.execute(
                    "SELECT 1 FROM documents WHERE document_id = ? AND version = ?",
                    (document_id, revision_of),
                ).fetchone()
                if parent is None:
                    raise VersionConflictError(
                        f"Cannot register {document_id}@{version}: parent revision "
                        f"'{revision_of}' is not registered yet."
                    )

            conn.execute(
                """
                INSERT INTO documents (
                    document_id, version, matter_id, client_id, document_type,
                    scope, original_filename, source_path, sha256, revision_of,
                    active_status, language, page_count, is_synthetic,
                    extraction_status, ingestion_timestamp, title, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    version,
                    matter_id,
                    client_id,
                    document_type,
                    scope,
                    original_filename,
                    source_path,
                    sha256,
                    revision_of,
                    1 if active_status else 0,
                    language,
                    page_count,
                    1 if is_synthetic else 0,
                    extraction_status,
                    now,
                    title,
                    notes,
                ),
            )
            return RegisterOutcome(
                status="REGISTERED",
                document_id=document_id,
                version=version,
                sha256=sha256,
                canonical_doc_id=document_id,
                canonical_version=version,
                message=f"Registered {document_id}@{version} (active={active_status}).",
            )

    def save_pages(self, pages: list[ExtractedPage]) -> None:
        """Persist extracted page records and update parent document extraction_status."""
        if not pages:
            return
        with self.db.connect() as conn:
            for p in pages:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO document_pages (
                        document_id, version, page_number, extraction_method,
                        native_text, char_count, stripped_char_count, word_count,
                        image_count, is_empty, is_suspicious_short, is_scanned,
                        is_corrupted_text, requires_ocr, ocr_status,
                        quality_flags_json, text_sha256
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p.document_id,
                        p.version,
                        p.page_number,
                        p.extraction_method,
                        p.native_text,
                        p.char_count,
                        p.stripped_char_count,
                        p.word_count,
                        p.image_count,
                        1 if p.is_empty else 0,
                        1 if p.is_suspicious_short else 0,
                        1 if p.is_scanned else 0,
                        1 if p.is_corrupted_text else 0,
                        1 if p.requires_ocr else 0,
                        p.ocr_status,
                        json.dumps(list(p.quality_flags), ensure_ascii=False),
                        p.text_sha256,
                    ),
                )
            doc_id, ver = pages[0].document_id, pages[0].version
            if any(p.requires_ocr and p.ocr_status in ("PENDING", "BLOCKED") for p in pages):
                doc_status = "OCR_BLOCKED" if any(p.ocr_status == "BLOCKED" for p in pages) else "OCR_REQUIRED"
            else:
                doc_status = "NATIVE_EXTRACTED"
            conn.execute(
                "UPDATE documents SET extraction_status = ? WHERE document_id = ? AND version = ?",
                (doc_status, doc_id, ver),
            )

    def update_extraction_status(self, document_id: str, version: str, status: str) -> None:
        """Explicitly update extraction_status (e.g., OCR_BLOCKED, PARTIAL_EXTRACTED)."""
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE documents SET extraction_status = ? WHERE document_id = ? AND version = ?",
                (status, document_id, version),
            )

    def toggle_active_version(
        self,
        *,
        actor_context: AccessContext | None,
        guard: AccessGuard,
        document_id: str,
        target_version: str,
        reason: str = "",
        expected_current_version: str | None = None,
    ) -> RevisionToggleResult:
        """Safely switch active version with ownership enforcement, conflict check, and audit log.

        Guarantees:
        - Caller must be authorized for the target document's matter/client.
        - Historical versions are preserved (active_status=0), never deleted.
        - Only versions sharing `(document_id, matter_id)` are updated so one client's
          toggle can never affect another client.
        - Missing/conflicting/invalid version refs raise explicit typed errors and are audited.
        """
        if not document_id or not target_version:
            raise ValueError("document_id and target_version must be non-empty strings.")
        # Authorize target document & version before modifying anything.
        target_rec = guard.require_document_access(
            actor_context,
            document_id,
            version=target_version,
            action="toggle_active_version",
            include_inactive=True,
        )
        assert isinstance(actor_context, AccessContext)
        target_matter = target_rec.get("matter_id")
        now = datetime.now(timezone.utc).isoformat()

        conflict_prev_ver: str | None = None
        with self.db.connect() as conn:
            cur_row = conn.execute(
                """
                SELECT version FROM documents
                WHERE document_id = ? AND active_status = 1
                  AND ((matter_id IS NULL AND ? IS NULL) OR matter_id = ?)
                LIMIT 1
                """,
                (document_id, target_matter, target_matter),
            ).fetchone()
            prev_ver = str(cur_row["version"]) if cur_row is not None else None

            if expected_current_version is not None and prev_ver != expected_current_version:
                conflict_prev_ver = prev_ver
            else:
                conn.execute(
                    """
                    UPDATE documents SET active_status = 0
                    WHERE document_id = ?
                      AND ((matter_id IS NULL AND ? IS NULL) OR matter_id = ?)
                    """,
                    (document_id, target_matter, target_matter),
                )
                conn.execute(
                    """
                    UPDATE documents SET active_status = 1
                    WHERE document_id = ? AND version = ?
                      AND ((matter_id IS NULL AND ? IS NULL) OR matter_id = ?)
                    """,
                    (document_id, target_version, target_matter, target_matter),
                )
                total_versions = int(
                    conn.execute(
                        """
                        SELECT COUNT(*) FROM documents
                        WHERE document_id = ?
                          AND ((matter_id IS NULL AND ? IS NULL) OR matter_id = ?)
                        """,
                        (document_id, target_matter, target_matter),
                    ).fetchone()[0]
                )
                conn.execute(
                    """
                    INSERT INTO revision_audit_log (
                        timestamp_utc, actor_matter_id, actor_client_id, document_id,
                        previous_version, new_version, reason, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        now,
                        actor_context.matter_id,
                        actor_context.client_id,
                        document_id,
                        prev_ver,
                        target_version,
                        reason or "authorized_version_toggle",
                        "APPLIED",
                    ),
                )

        if conflict_prev_ver is not None or (
            expected_current_version is not None and prev_ver != expected_current_version
        ):
            with self.db.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO revision_audit_log (
                        timestamp_utc, actor_matter_id, actor_client_id, document_id,
                        previous_version, new_version, reason, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        now,
                        actor_context.matter_id,
                        actor_context.client_id,
                        document_id,
                        prev_ver,
                        target_version,
                        reason or "optimistic_conflict",
                        "CONFLICT",
                    ),
                )
            raise VersionConflictError(
                f"Expected active version '{expected_current_version}', "
                f"but current active version is '{prev_ver}'."
            )

        return RevisionToggleResult(
            document_id=document_id,
            matter_id=str(target_matter) if target_matter is not None else None,
            previous_version=prev_ver,
            new_version=target_version,
            actor_matter_id=actor_context.matter_id,
            actor_client_id=actor_context.client_id,
            reason=reason or "authorized_version_toggle",
            historical_versions_preserved=total_versions,
            timestamp_utc=now,
        )

    def get_revision_audit_log(
        self,
        *,
        document_id: str | None = None,
        actor_matter_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve revision toggle audit records (optionally scoped to a matter/doc)."""
        clauses: list[str] = []
        params: list[Any] = []
        if document_id is not None:
            clauses.append("document_id = ?")
            params.append(document_id)
        if actor_matter_id is not None:
            clauses.append("actor_matter_id = ?")
            params.append(actor_matter_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db.connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM revision_audit_log {where} ORDER BY revision_event_id",
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def list_documents_for_context(
        self,
        context: AccessContext | None,
        guard: AccessGuard,
        *,
        include_inactive: bool = False,
    ) -> list[dict[str, Any]]:
        """List only documents accessible to `context`, excluding inactive versions by default."""
        with self.db.connect() as conn:
            if include_inactive:
                rows = conn.execute(
                    "SELECT * FROM documents ORDER BY document_id, version"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE active_status = 1 ORDER BY document_id, version"
                ).fetchall()
        return guard.filter_accessible(context, [dict(r) for r in rows])

    def set_active_version(self, document_id: str, target_version: str) -> None:
        """Atomically activate `target_version` and mark older/other versions inactive.

        Does NOT delete or overwrite old versions so historical citations keep working.
        Note: For client-facing operations, prefer `toggle_active_version()` which
        enforces AccessGuard ownership and records `revision_audit_log`.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self.db.connect() as conn:
            exists = conn.execute(
                "SELECT matter_id, client_id FROM documents WHERE document_id = ? AND version = ?",
                (document_id, target_version),
            ).fetchone()
            if exists is None:
                raise KeyError(f"Document version not found: {document_id}@{target_version}")
            cur_row = conn.execute(
                "SELECT version FROM documents WHERE document_id = ? AND active_status = 1 LIMIT 1",
                (document_id,),
            ).fetchone()
            prev_ver = str(cur_row["version"]) if cur_row is not None else None
            conn.execute(
                "UPDATE documents SET active_status = 0 WHERE document_id = ?",
                (document_id,),
            )
            conn.execute(
                "UPDATE documents SET active_status = 1 WHERE document_id = ? AND version = ?",
                (document_id, target_version),
            )
            conn.execute(
                """
                INSERT INTO revision_audit_log (
                    timestamp_utc, actor_matter_id, actor_client_id, document_id,
                    previous_version, new_version, reason, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    exists["matter_id"],
                    exists["client_id"],
                    document_id,
                    prev_ver,
                    target_version,
                    "set_active_version_direct",
                    "APPLIED",
                ),
            )

    def detect_version_conflicts(self) -> list[dict[str, Any]]:
        """Detect structural anomalies: multiple active versions or broken revision_of links."""
        conflicts: list[dict[str, Any]] = []
        with self.db.connect() as conn:
            multi_active = conn.execute(
                """
                SELECT document_id, COUNT(*) AS active_count
                FROM documents
                WHERE active_status = 1
                GROUP BY document_id
                HAVING COUNT(*) > 1
                """
            ).fetchall()
            for row in multi_active:
                conflicts.append(
                    {
                        "type": "multiple_active_versions",
                        "document_id": row["document_id"],
                        "active_count": row["active_count"],
                    }
                )
            broken = conn.execute(
                """
                SELECT d.document_id, d.version, d.revision_of
                FROM documents d
                WHERE d.revision_of IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM documents p
                      WHERE p.document_id = d.document_id AND p.version = d.revision_of
                  )
                """
            ).fetchall()
            for row in broken:
                conflicts.append(
                    {
                        "type": "missing_parent_revision",
                        "document_id": row["document_id"],
                        "version": row["version"],
                        "revision_of": row["revision_of"],
                    }
                )
        return conflicts

    def get_document(self, document_id: str, version: str | None = None) -> dict[str, Any] | None:
        """Retrieve a specific version or the currently active version of `document_id`."""
        with self.db.connect() as conn:
            if version is not None:
                row = conn.execute(
                    "SELECT * FROM documents WHERE document_id = ? AND version = ?",
                    (document_id, version),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM documents WHERE document_id = ? AND active_status = 1 LIMIT 1",
                    (document_id,),
                ).fetchone()
        return dict(row) if row else None

    def get_duplicates(self) -> list[dict[str, Any]]:
        """List all detected byte-identical duplicate aliases."""
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM document_duplicates ORDER BY duplicate_id").fetchall()
        return [dict(r) for r in rows]

    def get_version_history(self, document_id: str) -> list[dict[str, Any]]:
        """List all registered versions for a document_id."""
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents WHERE document_id = ? ORDER BY version",
                (document_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_documents(self, *, matter_id: str | None = None) -> list[dict[str, Any]]:
        """List registered document versions, optionally filtered by matter_id."""
        with self.db.connect() as conn:
            if matter_id is not None:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE matter_id = ? ORDER BY document_id, version",
                    (matter_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents ORDER BY document_id, version"
                ).fetchall()
        return [dict(r) for r in rows]

    def find_by_sha256(self, sha256: str) -> dict[str, Any] | None:
        """Look up canonical document record by SHA-256 digest."""
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE sha256 = ? LIMIT 1", (sha256,)
            ).fetchone()
        return dict(row) if row else None

    def get_stats(self) -> dict[str, int]:
        """Return exact counts from all Stage 02 SQLite tables."""
        with self.db.connect() as conn:
            return {
                "documents_versions": conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                "unique_document_ids": conn.execute(
                    "SELECT COUNT(DISTINCT document_id) FROM documents"
                ).fetchone()[0],
                "duplicate_aliases": conn.execute(
                    "SELECT COUNT(*) FROM document_duplicates"
                ).fetchone()[0],
                "pages_stored": conn.execute("SELECT COUNT(*) FROM document_pages").fetchone()[0],
                "ocr_results": conn.execute("SELECT COUNT(*) FROM ocr_results").fetchone()[0],
                "entities": conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0],
                "chunks": conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
            }

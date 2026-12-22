"""Strict client and matter isolation enforcement for VAIDH.

Enforces ownership across:
- Private PDF documents (matter-a vs matter-b)
- Private meeting transcripts (client_a_meeting.txt remains private to matter-a
  even though it belongs to the public_eval split)
- Derived outputs (minutes, entities, chunks, cached model results)

Shared public law (scope='shared_public', matter_id=None) is accessible to all matters.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Mapping, TypeVar

from vaidh.storage.database import VaidhDatabase

SHARED_PUBLIC_SCOPES: frozenset[str] = frozenset(
    {"shared_public", "public_corpus", "shared_public_reference", "public_raw"}
)
_VALID_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

T = TypeVar("T", bound=Mapping[str, object])


def validate_access_context(context: object) -> tuple[bool, str]:
    """Validate authorization context shape and identifier safety."""
    if context is None:
        return False, "missing_authorization_context"
    if not isinstance(context, AccessContext):
        return False, "invalid_authorization_context"
    matter_id = context.matter_id
    if not isinstance(matter_id, str) or not matter_id.strip():
        return False, "missing_matter_id"
    if not _VALID_ID_RE.match(matter_id):
        return False, "invalid_matter_id_format"
    if context.client_id is not None:
        if not isinstance(context.client_id, str) or not context.client_id.strip():
            return False, "invalid_client_id"
        if not _VALID_ID_RE.match(context.client_id):
            return False, "invalid_client_id_format"
    return True, "valid"


class AccessDeniedError(PermissionError):
    """Raised whenever a request is unauthorized or cannot be served in the active context.

    External string representation is deliberately sanitized so it never leaks
    private document IDs, version tags, titles, text, metadata, or existence.
    """

    def __init__(
        self,
        *,
        actor_matter_id: str | None,
        target_resource_id: str,
        target_matter_id: str | None,
        resource_type: str,
        reason: str,
    ) -> None:
        self.actor_matter_id = actor_matter_id
        self.target_resource_id = target_resource_id
        self.target_matter_id = target_matter_id
        self.resource_type = resource_type
        self.reason = reason
        super().__init__(
            "Access denied: requested resource is not available in the active matter context."
        )


@dataclass(frozen=True)
class AccessContext:
    """Identifies the currently active client matter."""

    matter_id: str
    client_id: str | None = None


class AccessGuard:
    """Central policy gate preventing cross-client and cross-matter leakage."""

    def __init__(self, db: VaidhDatabase | None = None) -> None:
        self.db = db

    def _log_decision(
        self,
        context: AccessContext | None,
        target_resource_id: str,
        target_matter_id: str | None,
        resource_type: str,
        action: str,
        allowed: bool,
        reason: str,
    ) -> None:
        if self.db is None:
            return
        actor_matter = context.matter_id if isinstance(context, AccessContext) else None
        actor_client = context.client_id if isinstance(context, AccessContext) else None
        # Log resource reference safely without ever storing document titles or private content
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO access_audit_log (
                    timestamp_utc, actor_matter_id, actor_client_id,
                    target_resource_id, target_matter_id, resource_type,
                    action, allowed, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    actor_matter,
                    actor_client,
                    str(target_resource_id)[:128],
                    target_matter_id,
                    resource_type,
                    action,
                    1 if allowed else 0,
                    reason,
                ),
            )

    def can_access(
        self,
        context: AccessContext | None,
        *,
        target_matter_id: str | None,
        target_scope: str | None = None,
        target_client_id: str | None = None,
    ) -> tuple[bool, str]:
        """Evaluate whether `context` may access a resource with the given ownership."""
        ok, ctx_reason = validate_access_context(context)
        if not ok:
            return False, ctx_reason
        assert isinstance(context, AccessContext)

        # Public law is shared only when explicitly unbound from any private matter
        if target_matter_id is None and (
            target_scope is None or target_scope in SHARED_PUBLIC_SCOPES
        ):
            return True, "shared_public_resource"

        # Private evidence (including private Client A meeting in public_eval)
        if target_matter_id != context.matter_id:
            return False, "resource_belongs_to_different_matter"

        if (
            target_client_id is not None
            and context.client_id is not None
            and target_client_id != context.client_id
        ):
            return False, "resource_belongs_to_different_client"

        return True, "owner_matter_match"

    def require_access(
        self,
        context: AccessContext | None,
        *,
        target_resource_id: str,
        target_matter_id: str | None,
        target_scope: str | None = None,
        target_client_id: str | None = None,
        resource_type: str = "document",
        action: str = "read",
    ) -> None:
        """Authorize access or raise sanitized AccessDeniedError without exposing private info."""
        allowed, reason = self.can_access(
            context,
            target_matter_id=target_matter_id,
            target_scope=target_scope,
            target_client_id=target_client_id,
        )
        self._log_decision(
            context=context,
            target_resource_id=target_resource_id,
            target_matter_id=target_matter_id,
            resource_type=resource_type,
            action=action,
            allowed=allowed,
            reason=reason,
        )
        if not allowed:
            actor_matter = context.matter_id if isinstance(context, AccessContext) else None
            raise AccessDeniedError(
                actor_matter_id=actor_matter,
                target_resource_id=target_resource_id,
                target_matter_id=target_matter_id,
                resource_type=resource_type,
                reason=reason,
            )

    def require_document_access(
        self,
        context: AccessContext | None,
        document_id: str,
        *,
        version: str | None = None,
        action: str = "read",
        include_inactive: bool = False,
    ) -> dict[str, object]:
        """Look up a document in SQLite and enforce ownership with uniform denial on missing/foreign docs."""
        if self.db is None:
            raise ValueError("AccessGuard requires a VaidhDatabase instance for document lookups.")
        ok, ctx_reason = validate_access_context(context)
        if not ok:
            self._log_decision(
                context=context,
                target_resource_id="redacted",
                target_matter_id=None,
                resource_type="document",
                action=action,
                allowed=False,
                reason=ctx_reason,
            )
            raise AccessDeniedError(
                actor_matter_id=None,
                target_resource_id="redacted",
                target_matter_id=None,
                resource_type="document",
                reason=ctx_reason,
            )
        assert isinstance(context, AccessContext)

        with self.db.connect() as conn:
            if version is not None:
                row = conn.execute(
                    "SELECT * FROM documents WHERE document_id = ? AND version = ?",
                    (document_id, version),
                ).fetchone()
            elif include_inactive:
                row = conn.execute(
                    "SELECT * FROM documents WHERE document_id = ? ORDER BY active_status DESC, rowid DESC LIMIT 1",
                    (document_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM documents WHERE document_id = ? AND active_status = 1 ORDER BY rowid DESC LIMIT 1",
                    (document_id,),
                ).fetchone()

        if row is None:
            # Uniform denial prevents probing whether a private document/version exists.
            self._log_decision(
                context=context,
                target_resource_id="not_found_or_unavailable",
                target_matter_id=None,
                resource_type="document",
                action=action,
                allowed=False,
                reason="resource_not_available",
            )
            raise AccessDeniedError(
                actor_matter_id=context.matter_id,
                target_resource_id="not_found_or_unavailable",
                target_matter_id=None,
                resource_type="document",
                reason="resource_not_available",
            )

        record = dict(row)
        self.require_access(
            context,
            target_resource_id=f"{record['document_id']}@{record['version']}",
            target_matter_id=record.get("matter_id"),  # type: ignore[arg-type]
            target_scope=record.get("scope"),          # type: ignore[arg-type]
            target_client_id=record.get("client_id"),  # type: ignore[arg-type]
            resource_type="document",
            action=action,
        )
        return record

    def filter_accessible(
        self,
        context: AccessContext,
        records: Iterable[T],
    ) -> list[T]:
        """Return only records accessible to `context` (public + own matter)."""
        result: list[T] = []
        for rec in records:
            allowed, _ = self.can_access(
                context,
                target_matter_id=rec.get("matter_id"),   # type: ignore[arg-type]
                target_scope=rec.get("scope"),           # type: ignore[arg-type]
                target_client_id=rec.get("client_id"),   # type: ignore[arg-type]
            )
            if allowed:
                result.append(rec)
        return result

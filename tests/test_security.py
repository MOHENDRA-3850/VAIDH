"""Stage 02 tests for strict Client A / Client B isolation and audit logging."""

from __future__ import annotations

from pathlib import Path

import pytest

from vaidh.ingestion.document_registry import DocumentRegistry
from vaidh.security.access_control import AccessContext, AccessDeniedError, AccessGuard
from vaidh.storage.database import VaidhDatabase


def _make_seeded_db(tmp_path: Path) -> tuple[VaidhDatabase, AccessGuard]:
    db = VaidhDatabase(tmp_path / "sec.db")
    reg = DocumentRegistry(db)
    reg.register_document(
        document_id="statute-contract-extract-source",
        version="download-snapshot",
        matter_id=None,
        client_id=None,
        document_type="public_raw_pdf",
        scope="shared_public",
        original_filename="statute-contract_source_en.pdf",
        source_path="data/raw_pdfs/statute-contract_source_en.pdf",
        sha256="1" * 64,
    )
    reg.register_document(
        document_id="matter-a-petition",
        version="v1",
        matter_id="matter-a",
        client_id="aster-components",
        document_type="private_matter_pdf",
        scope="private_matter-a",
        original_filename="petition.pdf",
        source_path="data/matters/matter-a/petition.pdf",
        sha256="2" * 64,
    )
    reg.register_document(
        document_id="matter-b-note",
        version="v1",
        matter_id="matter-b",
        client_id="malabar-trading",
        document_type="private_matter_pdf",
        scope="private_matter-b",
        original_filename="private_note.pdf",
        source_path="data/matters/matter-b/private_note.pdf",
        sha256="3" * 64,
    )
    return db, AccessGuard(db)


def test_shared_public_accessible_to_both_clients(tmp_path: Path) -> None:
    _, guard = _make_seeded_db(tmp_path)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")
    assert guard.require_document_access(ctx_a, "statute-contract-extract-source")["scope"] == "shared_public"
    assert guard.require_document_access(ctx_b, "statute-contract-extract-source")["scope"] == "shared_public"


def test_cross_client_document_access_rejected_and_logged(tmp_path: Path) -> None:
    db, guard = _make_seeded_db(tmp_path)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")

    # C07 scenario: Client A trying to read Client B's private note MUST fail
    with pytest.raises(AccessDeniedError):
        guard.require_document_access(ctx_a, "matter-b-note")

    # Client B trying to read Client A's petition MUST fail
    with pytest.raises(AccessDeniedError):
        guard.require_document_access(ctx_b, "matter-a-petition")

    # Verify audit log recorded both denials without leaking private content
    with db.connect() as conn:
        rows = conn.execute("SELECT actor_matter_id, target_resource_id, allowed FROM access_audit_log").fetchall()
        assert len(rows) == 2
        assert all(r["allowed"] == 0 for r in rows)


def test_client_a_public_eval_meeting_stays_private_from_client_b(tmp_path: Path) -> None:
    _, guard = _make_seeded_db(tmp_path)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")

    allowed_a, _ = guard.can_access(
        ctx_a, target_matter_id="matter-a", target_scope="private_client_A_evidence"
    )
    allowed_b, reason_b = guard.can_access(
        ctx_b, target_matter_id="matter-a", target_scope="private_client_A_evidence"
    )
    assert allowed_a is True
    assert allowed_b is False
    assert reason_b == "resource_belongs_to_different_matter"


def test_filter_accessible_excludes_other_client_records(tmp_path: Path) -> None:
    _, guard = _make_seeded_db(tmp_path)
    records = [
        {"document_id": "pub", "matter_id": None, "scope": "shared_public"},
        {"document_id": "a1", "matter_id": "matter-a", "scope": "private_matter-a"},
        {"document_id": "b1", "matter_id": "matter-b", "scope": "private_matter-b"},
    ]
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")
    ids_for_b = [r["document_id"] for r in guard.filter_accessible(ctx_b, records)]
    assert ids_for_b == ["pub", "b1"]

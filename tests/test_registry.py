"""Stage 02 tests for SQLite DocumentRegistry, duplicates, revisions, and conflicts."""

from __future__ import annotations

from pathlib import Path

import pytest

from vaidh.ingestion.document_registry import DocumentRegistry, VersionConflictError
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_file
from vaidh.utils.paths import resolve_data_path


def test_hindi_duplicate_detected_without_inventing_new_record(tmp_path: Path) -> None:
    db = VaidhDatabase(tmp_path / "reg.db")
    reg = DocumentRegistry(db)
    hi_orig = resolve_data_path("data/raw_pdfs/statute_contract_source_hi.pdf")
    hi_dup = resolve_data_path("data/raw_pdfs/statute_contract_source_hi_duplicate.pdf")
    h1, h2 = sha256_file(hi_orig), sha256_file(hi_dup)
    assert h1 == h2

    r1 = reg.register_document(
        document_id="statute-contract-source-hi",
        version="download-snapshot",
        matter_id=None,
        client_id=None,
        document_type="public_raw_pdf",
        scope="shared_public",
        original_filename=hi_orig.name,
        source_path="data/raw_pdfs/statute_contract_source_hi.pdf",
        sha256=h1,
        language="hi",
        page_count=41,
    )
    r2 = reg.register_document(
        document_id="statute-contract-source-hi-dup-attempt",
        version="download-snapshot",
        matter_id=None,
        client_id=None,
        document_type="public_raw_pdf",
        scope="shared_public",
        original_filename=hi_dup.name,
        source_path="data/raw_pdfs/statute_contract_source_hi_duplicate.pdf",
        sha256=h2,
        language="hi",
        page_count=41,
    )
    assert r1.status == "REGISTERED"
    assert r2.status == "DUPLICATE_ALIAS"
    assert r2.canonical_doc_id == "statute-contract-source-hi"
    assert reg.get_stats()["documents_versions"] == 1
    assert len(reg.get_duplicates()) == 1


def test_client_a_revision_preserves_initial_active_state_and_allows_switch(tmp_path: Path) -> None:
    db = VaidhDatabase(tmp_path / "rev.db")
    reg = DocumentRegistry(db)
    v1_path = resolve_data_path("data/matters/matter-a/response_v1.pdf")
    v2_path = resolve_data_path("data/matters/matter-a/response_v2.pdf")

    reg.register_document(
        document_id="matter-a-response",
        version="v1",
        matter_id="matter-a",
        client_id="aster-components",
        document_type="private_matter_pdf",
        scope="private_matter-a",
        original_filename="response_v1.pdf",
        source_path="data/matters/matter-a/response_v1.pdf",
        sha256=sha256_file(v1_path),
        revision_of=None,
        active_status=True,
    )
    reg.register_document(
        document_id="matter-a-response",
        version="v2",
        matter_id="matter-a",
        client_id="aster-components",
        document_type="private_matter_pdf",
        scope="private_matter-a",
        original_filename="response_v2.pdf",
        source_path="data/matters/matter-a/response_v2.pdf",
        sha256=sha256_file(v2_path),
        revision_of="v1",
        active_status=False,
    )

    # Initial state MUST keep v1 active and v2 inactive
    active = reg.get_document("matter-a-response")
    v2 = reg.get_document("matter-a-response", version="v2")
    assert active is not None and active["version"] == "v1"
    assert v2 is not None and v2["active_status"] == 0 and v2["revision_of"] == "v1"
    assert reg.detect_version_conflicts() == []

    # Switching to v2 preserves v1 in history
    reg.set_active_version("matter-a-response", "v2")
    assert reg.get_document("matter-a-response")["version"] == "v2"
    v1_after = reg.get_document("matter-a-response", version="v1")
    assert v1_after is not None and v1_after["active_status"] == 0
    assert len(reg.get_version_history("matter-a-response")) == 2


def test_version_conflict_detection(tmp_path: Path) -> None:
    db = VaidhDatabase(tmp_path / "conflict.db")
    reg = DocumentRegistry(db)
    reg.register_document(
        document_id="doc-x",
        version="v1",
        matter_id="matter-a",
        client_id="aster-components",
        document_type="private_matter_pdf",
        scope="private_matter-a",
        original_filename="x_v1.pdf",
        source_path="x_v1.pdf",
        sha256="a" * 64,
        active_status=True,
    )
    # Same version with different SHA-256 MUST raise VersionConflictError
    with pytest.raises(VersionConflictError):
        reg.register_document(
            document_id="doc-x",
            version="v1",
            matter_id="matter-a",
            client_id="aster-components",
            document_type="private_matter_pdf",
            scope="private_matter-a",
            original_filename="x_v1_tampered.pdf",
            source_path="x_v1_tampered.pdf",
            sha256="b" * 64,
            active_status=True,
        )
    # Missing parent revision_of MUST raise VersionConflictError
    with pytest.raises(VersionConflictError):
        reg.register_document(
            document_id="doc-y",
            version="v2",
            matter_id="matter-a",
            client_id="aster-components",
            document_type="private_matter_pdf",
            scope="private_matter-a",
            original_filename="y_v2.pdf",
            source_path="y_v2.pdf",
            sha256="c" * 64,
            revision_of="v1",
            active_status=False,
        )
    # Manually inserting second active version is flagged by detect_version_conflicts()
    reg.register_document(
        document_id="doc-x",
        version="v2",
        matter_id="matter-a",
        client_id="aster-components",
        document_type="private_matter_pdf",
        scope="private_matter-a",
        original_filename="x_v2.pdf",
        source_path="x_v2.pdf",
        sha256="d" * 64,
        revision_of="v1",
        active_status=True,
    )
    conflicts = reg.detect_version_conflicts()
    assert any(c["type"] == "multiple_active_versions" and c["document_id"] == "doc-x" for c in conflicts)

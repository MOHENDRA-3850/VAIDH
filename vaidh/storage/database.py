"""SQLite-backed storage layer for VAIDH document registry, extraction, NER, and chunks.

All tables live strictly outside the read-only Applied_AI_Student_Pack directory.
OCR outputs are stored in a dedicated table separate from native PDF extraction.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from configs.settings import SQLITE_DB_PATH
from vaidh.utils.errors import VaidhOperationError
from vaidh.utils.paths import assert_not_inside_data_root

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    document_id         TEXT NOT NULL,
    version             TEXT NOT NULL,
    matter_id           TEXT,
    client_id           TEXT,
    document_type       TEXT NOT NULL,
    scope               TEXT NOT NULL,
    original_filename   TEXT NOT NULL,
    source_path         TEXT NOT NULL,
    sha256              TEXT NOT NULL,
    revision_of         TEXT,
    active_status       INTEGER NOT NULL,
    language            TEXT NOT NULL,
    page_count          INTEGER NOT NULL,
    is_synthetic        INTEGER NOT NULL DEFAULT 0,
    extraction_status   TEXT NOT NULL,
    ingestion_timestamp TEXT NOT NULL,
    title               TEXT,
    notes               TEXT,
    PRIMARY KEY (document_id, version)
);

CREATE TABLE IF NOT EXISTS document_duplicates (
    duplicate_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    sha256              TEXT NOT NULL,
    canonical_doc_id    TEXT NOT NULL,
    canonical_version   TEXT NOT NULL,
    alias_filename      TEXT NOT NULL,
    alias_path          TEXT NOT NULL,
    detected_timestamp  TEXT NOT NULL,
    UNIQUE(sha256, alias_path),
    FOREIGN KEY (canonical_doc_id, canonical_version)
        REFERENCES documents (document_id, version)
);

CREATE TABLE IF NOT EXISTS document_pages (
    document_id         TEXT NOT NULL,
    version             TEXT NOT NULL,
    page_number         INTEGER NOT NULL,
    extraction_method   TEXT NOT NULL,
    native_text         TEXT NOT NULL,
    char_count          INTEGER NOT NULL,
    stripped_char_count INTEGER NOT NULL,
    word_count          INTEGER NOT NULL,
    image_count         INTEGER NOT NULL,
    is_empty            INTEGER NOT NULL,
    is_suspicious_short INTEGER NOT NULL,
    is_scanned          INTEGER NOT NULL,
    is_corrupted_text   INTEGER NOT NULL,
    requires_ocr        INTEGER NOT NULL,
    ocr_status          TEXT NOT NULL,
    quality_flags_json  TEXT NOT NULL,
    text_sha256         TEXT NOT NULL,
    PRIMARY KEY (document_id, version, page_number),
    FOREIGN KEY (document_id, version)
        REFERENCES documents (document_id, version)
);

CREATE TABLE IF NOT EXISTS ocr_results (
    document_id         TEXT NOT NULL,
    version             TEXT NOT NULL,
    page_number         INTEGER NOT NULL,
    language            TEXT NOT NULL,
    engine              TEXT NOT NULL,
    status              TEXT NOT NULL,
    ocr_text            TEXT,
    mean_confidence     REAL,
    dpi                 INTEGER,
    provenance_json     TEXT NOT NULL,
    error_message       TEXT,
    processed_timestamp TEXT NOT NULL,
    PRIMARY KEY (document_id, version, page_number, language),
    FOREIGN KEY (document_id, version, page_number)
        REFERENCES document_pages (document_id, version, page_number)
);

CREATE TABLE IF NOT EXISTS entities (
    entity_id           TEXT PRIMARY KEY,
    document_id         TEXT NOT NULL,
    version             TEXT NOT NULL,
    page_number         INTEGER NOT NULL,
    entity_type         TEXT NOT NULL,
    exact_text          TEXT NOT NULL,
    offset_start        INTEGER NOT NULL,
    offset_end          INTEGER NOT NULL,
    extraction_source   TEXT NOT NULL,
    rule_name           TEXT NOT NULL,
    FOREIGN KEY (document_id, version, page_number)
        REFERENCES document_pages (document_id, version, page_number)
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id            TEXT PRIMARY KEY,
    document_id         TEXT NOT NULL,
    version             TEXT NOT NULL,
    page_number         INTEGER NOT NULL,
    paragraph_index     INTEGER NOT NULL,
    chunk_index         INTEGER NOT NULL,
    offset_start        INTEGER NOT NULL,
    offset_end          INTEGER NOT NULL,
    text                TEXT NOT NULL,
    word_count          INTEGER NOT NULL,
    text_sha256         TEXT NOT NULL,
    extraction_source   TEXT NOT NULL,
    FOREIGN KEY (document_id, version, page_number)
        REFERENCES document_pages (document_id, version, page_number)
);

CREATE TABLE IF NOT EXISTS access_audit_log (
    event_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc       TEXT NOT NULL,
    actor_matter_id     TEXT,
    actor_client_id     TEXT,
    target_resource_id  TEXT NOT NULL,
    target_matter_id    TEXT,
    resource_type       TEXT NOT NULL,
    action              TEXT NOT NULL,
    allowed             INTEGER NOT NULL,
    reason              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS revision_audit_log (
    revision_event_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc       TEXT NOT NULL,
    actor_matter_id     TEXT,
    actor_client_id     TEXT,
    document_id         TEXT NOT NULL,
    previous_version    TEXT,
    new_version         TEXT NOT NULL,
    reason              TEXT NOT NULL,
    status              TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_docs_sha256 ON documents(sha256);
CREATE INDEX IF NOT EXISTS idx_docs_matter ON documents(matter_id);
CREATE INDEX IF NOT EXISTS idx_entities_doc ON entities(document_id, version, page_number);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(document_id, version, page_number);
CREATE INDEX IF NOT EXISTS idx_rev_audit_doc ON revision_audit_log(document_id);
"""


class VaidhDatabase:
    """Thin SQLite database manager ensuring safe writes and schema initialization."""

    def __init__(self, db_path: str | Path = SQLITE_DB_PATH, *, timeout: float = 30.0) -> None:
        self.db_path: Path = assert_not_inside_data_root(db_path)
        self.timeout: float = timeout
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a SQLite connection with foreign keys enabled and dict-like rows."""
        try:
            conn = sqlite3.connect(self.db_path, timeout=self.timeout)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
        except sqlite3.Error as exc:
            raise VaidhOperationError(
                step="database_connect",
                error_type=type(exc).__name__,
                message="Database is currently unavailable or cannot be opened.",
                recoverable=False,
                details={"db_name": self.db_path.name},
            ) from exc
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise VaidhOperationError(
                step="database_transaction",
                error_type=type(exc).__name__,
                message="Database operation failed and was rolled back safely.",
                recoverable=False,
                details={"db_name": self.db_path.name},
            ) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create required tables and indexes if absent."""
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

"""Stage 09 FastAPI integration tests verifying real backend wiring & strict HTTP client isolation."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from vaidh.api.server import app

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LIVE_DB = PROJECT_ROOT / "artifacts" / "vaidh.db"

HDR_A = {"X-VAIDH-Matter": "matter-a", "X-VAIDH-Client": "aster-components"}
HDR_B = {"X-VAIDH-Matter": "matter-b", "X-VAIDH-Client": "malabar-trading"}

client = TestClient(app)


def test_health_dashboard_and_public_endpoints() -> None:
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    d = client.get("/api/dashboard")
    assert d.status_code == 200
    body = d.json()
    assert body["corpus"]["documents"] == 244
    assert body["corpus"]["words"] == 1_000_000
    assert body["graph"]["nodes"] == 80
    assert body["graph"]["edges"] == 108

    g = client.get("/api/graph/summary")
    assert g.status_code == 200
    assert g.json()["public_only"] is True

    m = client.get("/api/meetings/summary")
    assert m.status_code == 200
    assert m.json()["public_eval_metrics"]["models"]["finetuned_contextual"]["macro_f1"] > 0.7

    mon = client.get("/api/system/monitor")
    assert mon.status_code == 200
    assert mon.json()["security_results"]["passed_tests"] == 12


def test_http_client_isolation_and_uniform_403() -> None:
    # Missing / invalid auth header -> 403
    assert client.get("/api/documents").status_code == 403
    assert client.get("/api/documents", headers={"X-VAIDH-Matter": "bad; DROP TABLE"}).status_code == 403

    # Client B blocked from ALL Client A private endpoints
    for method, path in [
        ("GET", "/api/documents/matter-a-petition/content"),
        ("GET", "/api/search/q10-derived"),
        ("POST", "/api/legal/compare"),
        ("GET", "/api/legal/claims/preset"),
        ("GET", "/api/meetings/client-a-minutes"),
    ]:
        resp = client.request(method, path, headers=HDR_B, json={} if method == "POST" else None)
        assert resp.status_code == 403, f"Expected 403 for {method} {path}, got {resp.status_code}"
        txt = resp.text.lower()
        assert "a-cedar-741" not in txt
        assert "aster components" not in txt

    # Uniform 403 prevents foreign vs nonexistent doc existence oracle
    r_foreign = client.get("/api/documents/matter-b-note/content", headers=HDR_A)
    r_missing = client.get("/api/documents/does-not-exist-xyz/content", headers=HDR_A)
    assert r_foreign.status_code == 403
    assert r_missing.status_code == 403
    assert r_foreign.json()["detail"] == r_missing.json()["detail"]


def test_bm25_search_and_failure_simulations() -> None:
    res = client.post(
        "/api/search",
        json={"query": "Section 74 reasonable compensation penalty", "method": "bm25", "top_k": 5},
    )
    assert res.status_code == 200
    payload = res.json()
    assert payload["corpus_coverage"]["documents"] == 244
    assert len(payload["hits"]) == 5
    assert payload["evidence_answer"]["status"] in ("grounded_extract", "partial_evidence")

    for mode in ("corrupt_pdf", "missing_model", "invalid_offsets"):
        sim = client.post("/api/system/simulate-failure", json={"mode": mode})
        assert sim.status_code == 200
        assert sim.json()["handled"] is True
        assert "trace" in sim.json()


def test_workspace_toggle_does_not_mutate_live_db() -> None:
    client.post("/api/system/reset-workspace-db")
    tog = client.post(
        "/api/documents/toggle-version",
        headers=HDR_A,
        json={"document_id": "matter-a-response", "target_version": "v2", "reason": "api_test", "expected_current_version": "v1"},
    )
    assert tog.status_code == 200
    assert tog.json()["new_version"] == "v2"

    # Reset back to initial assignment state
    client.post("/api/system/reset-workspace-db")

    # Confirm original Stage 02/08 live DB was NEVER modified
    conn = sqlite3.connect(LIVE_DB)
    rows = conn.execute(
        "SELECT version, active_status FROM documents WHERE document_id='matter-a-response' ORDER BY version"
    ).fetchall()
    conn.close()
    assert rows == [("v1", 1), ("v2", 0)]

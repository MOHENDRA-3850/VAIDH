import { useCallback, useEffect, useMemo, useState } from 'react';
import { FileText, RefreshCw, ShieldCheck, Upload } from 'lucide-react';
import { apiFetch, ClientContext, formatApiError } from '../../api';
import { ServiceState, ViewSkeleton } from '../../components/ServiceState';

interface DocumentsViewProps {
  ctx: ClientContext;
}

export function DocumentsView({ ctx }: DocumentsViewProps) {
  const [data, setData] = useState<any>(null);
  const [audit, setAudit] = useState<any[]>([]);
  const [includeInactive, setIncludeInactive] = useState(true);
  const [searchText, setSearchText] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [selectedDoc, setSelectedDoc] = useState<any>(null);
  const [confirmToggle, setConfirmToggle] = useState<{ docId: string; target: string; current: string | null } | null>(null);
  const [msg, setMsg] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);
  const [loadErr, setLoadErr] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [ocrLang, setOcrLang] = useState('eng');
  const [dragOver, setDragOver] = useState(false);

  const load = useCallback(async (signal?: AbortSignal, bypassCache = false) => {
    setLoading(true);
    setLoadErr(null);
    try {
      const [docsRes, auditRes] = await Promise.all([
        apiFetch<any>(`/api/documents?include_inactive=${includeInactive}`, { signal, bypassCache }, ctx),
        apiFetch<any>('/api/documents/audit/revisions', { signal, bypassCache }, ctx),
      ]);
      setData(docsRes);
      setAudit(auditRes.events || []);
    } catch (e: any) {
      if (e?.name !== 'AbortError') {
        setLoadErr(e);
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [ctx, includeInactive]);

  useEffect(() => {
    setSelectedDoc(null);
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  const viewEvidence = async (docId: string, version: string) => {
    setMsg(null);
    try {
      const res = await apiFetch<any>(
        `/api/documents/${encodeURIComponent(docId)}/content?version=${encodeURIComponent(version)}&page=1`,
        {},
        ctx
      );
      setSelectedDoc(res);
    } catch (e: unknown) {
      setMsg({ kind: 'err', text: formatApiError(e).message });
    }
  };

  const applyToggle = async () => {
    if (!confirmToggle) return;
    const { docId, target, current } = confirmToggle;
    setConfirmToggle(null);
    setBusy(true);
    setMsg(null);
    try {
      const res = await apiFetch<any>(
        '/api/documents/toggle-version',
        {
          method: 'POST',
          body: JSON.stringify({
            document_id: docId,
            target_version: target,
            reason: `workspace_confirmed_toggle_${target}`,
            expected_current_version: current,
          }),
        },
        ctx
      );
      setMsg({
        kind: 'ok',
        text: `Activated ${res.document_id}@${res.new_version} (previous: ${res.previous_version}; ${res.historical_versions_preserved} historical versions preserved).`,
      });
      await load(undefined, true);
      await viewEvidence(docId, target);
    } catch (e: unknown) {
      setMsg({ kind: 'err', text: formatApiError(e).message });
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (file: File | null) => {
    if (!file) return;
    setBusy(true);
    setMsg(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await apiFetch<any>(
        `/api/documents/upload?run_ocr_if_needed=true&language=${encodeURIComponent(ocrLang)}`,
        { method: 'POST', body: fd },
        ctx
      );
      setMsg({ kind: 'ok', text: `${res.status}: ${res.message}` });
      await load(undefined, true);
    } catch (e: unknown) {
      setMsg({ kind: 'err', text: formatApiError(e).message });
    } finally {
      setBusy(false);
    }
  };

  const resetDemo = async () => {
    setBusy(true);
    setMsg(null);
    try {
      await apiFetch('/api/system/reset-workspace-db', { method: 'POST' }, ctx);
      setSelectedDoc(null);
      setMsg({ kind: 'ok', text: 'Workspace DB restored to original assignment state (v1 active, v2 inactive).' });
      await load(undefined, true);
    } catch (e: unknown) {
      setMsg({ kind: 'err', text: formatApiError(e).message });
    } finally {
      setBusy(false);
    }
  };

  const activeResp = useMemo(
    () => data?.documents?.find((d: any) => d.document_id === 'matter-a-response' && d.active_status === 1)?.version || null,
    [data]
  );

  const filteredDocs = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    return (data?.documents || []).filter((d: any) => {
      const okQ = !q || d.document_id.toLowerCase().includes(q) || (d.original_filename || '').toLowerCase().includes(q);
      const okT = !typeFilter || d.document_type === typeFilter;
      return okQ && okT;
    });
  }, [data, searchText, typeFilter]);

  if (loading && !data) return <ViewSkeleton title="Loading document registry…" />;
  if (loadErr && !data) {
    return (
      <div>
        <header className="ws-header">
          <div>
            <h1 className="ws-title">Documents, OCR &amp; Revisions</h1>
            <p className="ws-subtitle">Client-isolated document workspace for <span className="mono">{ctx.matterId}</span>.</p>
          </div>
        </header>
        <ServiceState label="DOCUMENTS API" error={loadErr} onRetry={() => load(undefined, true)} />
      </div>
    );
  }

  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Documents, OCR &amp; Revisions</h1>
          <p className="ws-subtitle">
            Client-isolated document workspace for <span className="cite-pill">{ctx.matterId}</span> — SHA-256 duplicate detection, Tesseract OCR, and audited revision control.
          </p>
        </div>
        <div className="form-row" style={{ marginBottom: 0 }}>
          <label className="mono ws-check-label">
            <input type="checkbox" checked={includeInactive} onChange={(e) => setIncludeInactive(e.target.checked)} />
            Include inactive versions
          </label>
          <button className="btn btn-secondary btn-sm" onClick={resetDemo} disabled={busy}>
            <RefreshCw size={12} /> Reset DB
          </button>
        </div>
      </header>

      {msg && <div className={`callout ${msg.kind === 'err' ? 'callout-err' : ''}`} role="status">{msg.text}</div>}

      <div
        className={`panel upload-dropzone ${dragOver ? 'drag-over' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          handleUpload(e.dataTransfer.files?.[0] || null);
        }}
      >
        <div className="form-row" style={{ justifyContent: 'space-between', marginBottom: 0 }}>
          <div>
            <strong className="upload-title">Drop or Upload PDF into Sandboxed Registry</strong>
            <div className="ws-subtitle">SHA-256 duplicate detection · Tesseract OCR · Version-safe registration.</div>
          </div>
          <div className="form-row" style={{ marginBottom: 0 }}>
            <select className="field-select" value={ocrLang} onChange={(e) => setOcrLang(e.target.value)} aria-label="OCR language">
              <option value="eng">OCR: English (eng)</option>
              <option value="hin">OCR: Hindi (hin)</option>
            </select>
            <label className="btn btn-primary btn-sm" style={{ cursor: 'pointer' }}>
              <Upload size={13} /> {busy ? 'Processing…' : 'Upload PDF'}
              <input type="file" accept=".pdf" style={{ display: 'none' }} disabled={busy} onChange={(e) => handleUpload(e.target.files?.[0] || null)} />
            </label>
          </div>
        </div>
      </div>

      <section className="panel">
        <div className="form-row" style={{ justifyContent: 'space-between' }}>
          <h2 className="panel-title" style={{ margin: 0 }}>Authorized Registry ({filteredDocs.length})</h2>
          <div className="form-row" style={{ marginBottom: 0 }}>
            <input
              className="field-input"
              placeholder="Search document ID or filename…"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
            <select className="field-select" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} aria-label="Document type filter">
              <option value="">All types</option>
              <option value="private_matter_pdf">Private matter PDF</option>
              <option value="public_raw_pdf">Public raw PDF</option>
              <option value="uploaded_matter_pdf">Uploaded PDF</option>
            </select>
          </div>
        </div>

        <div className="data-table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Document ID</th><th>Version</th><th>Scope</th><th>Status</th><th>Extraction</th><th>SHA-256</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {filteredDocs.map((d: any) => (
                <tr key={`${d.document_id}@${d.version}`}>
                  <td><span className="cite-pill">{d.document_id}</span></td>
                  <td className="mono">{d.version}{d.revision_of ? ` (of ${d.revision_of})` : ''}</td>
                  <td><span className={`badge ${d.scope === 'shared_public' ? 'badge-teal' : 'badge-bronze'}`}>{d.scope}</span></td>
                  <td><span className={`badge ${d.active_status === 1 ? 'badge-ok' : 'badge-navy'}`}>{d.active_status === 1 ? 'ACTIVE' : 'INACTIVE'}</span></td>
                  <td className="mono">{d.extraction_status}</td>
                  <td className="mono" style={{ color: 'var(--subtle)' }}>{String(d.sha256).slice(0, 12)}…</td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <button className="btn btn-secondary btn-sm" onClick={() => viewEvidence(d.document_id, d.version)}>Preview</button>
                      {d.document_id === 'matter-a-response' && d.active_status === 0 && (
                        <button
                          className="btn btn-primary btn-sm"
                          disabled={busy}
                          onClick={() => setConfirmToggle({ docId: d.document_id, target: d.version, current: activeResp })}
                        >
                          Activate {d.version}
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {selectedDoc && (
        <article className="doc-reader-card">
          <header className="doc-masthead">
            <div>
              <div className="doc-eyebrow mono">
                <FileText size={13} /> LEGAL DOCUMENT READER · PAGE 1
              </div>
              <h2 className="doc-title">{selectedDoc.document_id}</h2>
              <div className="doc-meta-strip">
                <span className="cite-pill">Version {selectedDoc.version}</span>
                <span className={`badge ${selectedDoc.active_status === 1 ? 'badge-ok' : 'badge-warn'}`}>
                  {selectedDoc.active_status === 1 ? 'ACTIVE VERSION' : `HISTORICAL · SUPERSEDED${selectedDoc.superseded_by ? ` BY ${selectedDoc.superseded_by}` : ''}`}
                </span>
              </div>
            </div>
          </header>

          <div className="doc-reader-body">
            {selectedDoc.superseded_by && (
              <div className="callout callout-warn">
                This immutable citation opens historical version <strong>{selectedDoc.version}</strong>. Version <strong>{selectedDoc.superseded_by}</strong> is currently active.
              </div>
            )}

            <div className="doc-reading-well">
              <div className="legal-prose">
                {selectedDoc.text || 'No native text extracted from this page — inspect the OCR transcript below.'}
              </div>
            </div>

            {selectedDoc.ocr && (
              <section className="doc-subpanel">
                <div className="doc-subpanel-head">
                  <span className="cite-pill">OCR Transcript ({selectedDoc.ocr.language})</span>
                  <span className="date-pill">{selectedDoc.ocr.status} · Confidence {selectedDoc.ocr.mean_confidence?.toFixed(1)}%</span>
                </div>
                <div className="legal-prose">{selectedDoc.ocr.ocr_text}</div>
              </section>
            )}

            {selectedDoc.entities?.length > 0 && (
              <section className="doc-subpanel">
                <div className="doc-subpanel-head">
                  <span className="band-eyebrow" style={{ margin: 0 }}>Extracted Legal Entities &amp; Offsets</span>
                </div>
                <div className="entity-chip-grid">
                  {selectedDoc.entities.slice(0, 18).map((en: any, i: number) => (
                    <span key={i} className="entity-chip">
                      <strong>{en.entity_type}</strong>
                      <span>{en.exact_text}</span>
                      <code className="mono">[{en.offset_start}–{en.offset_end}]</code>
                    </span>
                  ))}
                </div>
              </section>
            )}
          </div>
        </article>
      )}

      <div className="split-2">
        <section className="panel">
          <div className="panel-head">
            <h2 className="panel-title">Duplicate Alias Detection</h2>
            <span className="date-pill"><ShieldCheck size={12} /> SHA-256</span>
          </div>
          {(data?.duplicates || []).map((dup: any) => (
            <div key={dup.duplicate_id} className="evidence-excerpt" style={{ marginBottom: 10 }}>
              <div className="evidence-excerpt-meta">
                <strong>{dup.alias_filename}</strong>
                <span className="cite-pill">{dup.canonical_doc_id}@{dup.canonical_version}</span>
              </div>
              <div className="mono" style={{ color: 'var(--muted)' }}>SHA-256: {dup.sha256}</div>
            </div>
          ))}
        </section>

        <section className="panel">
          <h2 className="panel-title">Revision Audit Timeline ({ctx.matterId})</h2>
          {audit.length === 0 ? (
            <p className="ws-subtitle">No revision toggles recorded yet in this sandbox session.</p>
          ) : (
            <div className="data-table-wrap">
              <table className="data-table">
                <thead><tr><th>Change</th><th>Status</th><th>Reason</th></tr></thead>
                <tbody>
                  {audit.map((ev: any) => (
                    <tr key={ev.revision_event_id}>
                      <td className="mono">{ev.document_id}: {ev.previous_version} → {ev.new_version}</td>
                      <td><span className={`badge ${ev.status === 'APPLIED' ? 'badge-ok' : 'badge-err'}`}>{ev.status}</span></td>
                      <td className="mono">{ev.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Revision Switch Confirmation Modal */}
      {confirmToggle && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Confirm revision switch">
          <div className="modal-card">
            <h3 className="panel-title" style={{ marginTop: 0 }}>Confirm Active Revision Switch</h3>
            <p style={{ fontSize: 14, color: 'var(--graphite)', lineHeight: 1.6 }}>
              Switch active version of <span className="cite-pill">{confirmToggle.docId}</span> from{' '}
              <strong className="mono">{confirmToggle.current || 'none'}</strong> to{' '}
              <strong className="mono">{confirmToggle.target}</strong>? Historical versions will be preserved
              and remain accessible for old citations.
            </p>
            <div className="form-row" style={{ justifyContent: 'flex-end', marginBottom: 0, marginTop: 20 }}>
              <button className="btn btn-secondary btn-sm" onClick={() => setConfirmToggle(null)}>Cancel</button>
              <button className="btn btn-primary btn-sm" onClick={applyToggle}>Confirm Activation</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

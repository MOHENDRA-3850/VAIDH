import { useCallback, useEffect, useMemo, useState } from 'react';
import { Network } from 'lucide-react';
import { apiFetch } from '../../api';
import { ServiceState, ViewSkeleton } from '../../components/ServiceState';

export function GraphView() {
  const [summary, setSummary] = useState<any>(null);
  const [query, setQuery] = useState('What does Section 74 of the Indian Contract Act, 1872 say about reasonable compensation?');
  const [enableGraph, setEnableGraph] = useState(true);
  const [dateTo, setDateTo] = useState('');
  const [nodeSearch, setNodeSearch] = useState('');
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [graphZoom, setGraphZoom] = useState<number>(1);
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadErr, setLoadErr] = useState<unknown>(null);
  const [queryErr, setQueryErr] = useState<unknown>(null);

  const loadSummary = useCallback(async (signal?: AbortSignal, bypassCache = false) => {
    setLoading(true);
    setLoadErr(null);
    try {
      const d = await apiFetch<any>('/api/graph/summary', { signal, bypassCache });
      setSummary(d);
      const s74 = (d.nodes || []).find((n: any) => String(n.id).includes('S74'));
      if (s74) setSelectedNodeId((prev) => prev || s74.id);
    } catch (e: any) {
      if (e?.name !== 'AbortError') setLoadErr(e);
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    loadSummary(ctrl.signal);
    return () => ctrl.abort();
  }, [loadSummary]);

  const runQuery = async () => {
    setBusy(true);
    setQueryErr(null);
    try {
      const res = await apiFetch<any>('/api/graph/query', {
        method: 'POST',
        body: JSON.stringify({ query, enable_graph: enableGraph, top_k: 5, decision_date_to: dateTo || null }),
      });
      setResult(res);
    } catch (e: unknown) {
      setQueryErr(e);
    } finally {
      setBusy(false);
    }
  };

  const svgGraph = useMemo(() => {
    if (!summary?.nodes) return null;
    const priority = (t: string) =>
      t === 'StatutorySection' ? 0 : t === 'Statute' ? 1 : t === 'LegalCase' ? 2 : t === 'LegalIssue' || t === 'LegalPrinciple' ? 3 : 4;
    const q = nodeSearch.trim().toLowerCase();
    const sorted = [...summary.nodes].sort((a: any, b: any) => priority(a.type) - priority(b.type));
    const subset = q ? sorted.filter((n: any) => String(n.label).toLowerCase().includes(q) || String(n.id).toLowerCase().includes(q)).slice(0, 32) : sorted.slice(0, 32);
    const idSet = new Set(subset.map((n: any) => n.id));
    const edges = (summary.edges || []).filter((e: any) => idSet.has(e.source) && idSet.has(e.target)).slice(0, 80);
    const pos = new Map<string, { x: number; y: number }>();
    const inner = subset.filter((n: any) => n.type === 'StatutorySection' || n.type === 'Statute');
    const outer = subset.filter((n: any) => n.type !== 'StatutorySection' && n.type !== 'Statute');
    inner.forEach((n: any, i: number) => {
      const a = (i / Math.max(1, inner.length)) * Math.PI * 2 - Math.PI / 2;
      pos.set(n.id, { x: 340 + Math.cos(a) * 96, y: 290 + Math.sin(a) * 86 });
    });
    outer.forEach((n: any, i: number) => {
      const a = (i / Math.max(1, outer.length)) * Math.PI * 2 - Math.PI / 2;
      const r = n.type === 'LegalCase' ? 202 : 254;
      pos.set(n.id, { x: 340 + Math.cos(a) * r, y: 290 + Math.sin(a) * r * 0.85 });
    });
    return { subset, edges, pos };
  }, [summary, nodeSearch]);

  const selectedNode = useMemo(
    () => (summary?.nodes || []).find((n: any) => n.id === selectedNodeId),
    [summary, selectedNodeId]
  );

  const selectedEdges = useMemo(
    () => (summary?.edges || []).filter((e: any) => e.source === selectedNodeId || e.target === selectedNodeId),
    [summary, selectedNodeId]
  );

  if (loading && !summary) return <ViewSkeleton title="Loading GraphRAG knowledge graph…" />;
  if (loadErr && !summary) {
    return (
      <div>
        <header className="ws-header">
          <div>
            <h1 className="ws-title">Graph Explorer</h1>
            <p className="ws-subtitle">Public 13-document NetworkX legal knowledge graph.</p>
          </div>
        </header>
        <ServiceState label="GRAPHRAG API" error={loadErr} onRetry={() => loadSummary(undefined, true)} />
      </div>
    );
  }

  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Graph Explorer</h1>
          <p className="ws-subtitle">
            Public 13-document NetworkX knowledge graph (<strong>{summary?.statistics?.num_nodes ?? 80} nodes · {summary?.statistics?.num_edges ?? 108} provenance-verified edges</strong>). Zero private client records.
          </p>
        </div>
        <span className="badge badge-teal">MultiDiGraph · Public Only</span>
      </header>

      <section className="panel">
        <div className="form-row" style={{ marginBottom: 10 }}>
          <input
            className="field-input"
            style={{ flex: 1, minWidth: 240 }}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="GraphRAG query"
          />
          <label className="mono ws-check-label">
            <input type="checkbox" checked={enableGraph} onChange={(e) => setEnableGraph(e.target.checked)} /> Graph Enabled
          </label>
          <input type="date" className="field-input" value={dateTo} onChange={(e) => setDateTo(e.target.value)} aria-label="Decision date to" />
          <button className="btn btn-primary btn-sm" onClick={runQuery} disabled={busy}>
            <Network size={13} /> {busy ? 'Traversing…' : 'Run GraphRAG'}
          </button>
        </div>
        <input
          className="field-input"
          style={{ width: '100%', maxWidth: 360 }}
          placeholder="Search graph nodes (e.g. Section 74, Fateh Chand)…"
          value={nodeSearch}
          onChange={(e) => setNodeSearch(e.target.value)}
          aria-label="Filter graph nodes"
        />
      </section>

      {Boolean(queryErr) && (
        <div style={{ marginBottom: 16 }}>
          <ServiceState compact label="GRAPHRAG QUERY" error={queryErr} onRetry={runQuery} />
        </div>
      )}

      <div className="split-2">
        <section className="panel">
          <div className="panel-head">
            <h2 className="panel-title">Interactive Topology</h2>
            <div style={{ display: 'flex', gap: 6 }}>
              <button className="btn btn-secondary btn-sm" onClick={() => setGraphZoom((z) => Math.max(0.75, +(z - 0.15).toFixed(2)))} aria-label="Zoom out graph">−</button>
              <button className="btn btn-secondary btn-sm" onClick={() => setGraphZoom(1)} aria-label="Reset graph zoom">{Math.round(graphZoom * 100)}%</button>
              <button className="btn btn-secondary btn-sm" onClick={() => setGraphZoom((z) => Math.min(2.0, +(z + 0.15).toFixed(2)))} aria-label="Zoom in graph">+</button>
            </div>
          </div>
          {svgGraph && (
            <div className="graph-scroll-stage" role="region" aria-label="Zoomable GraphRAG topology" tabIndex={0}>
              <svg viewBox="0 0 680 580" className="graph-canvas-svg" style={{ width: `${Math.round(graphZoom * 100)}%`, minWidth: '100%', height: 'auto' }}>
                {svgGraph.edges.map((e: any, i: number) => {
                  const a = svgGraph.pos.get(e.source);
                  const b = svgGraph.pos.get(e.target);
                  if (!a || !b) return null;
                  const active = e.source === selectedNodeId || e.target === selectedNodeId;
                  return (
                    <line
                      key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                      stroke={active ? '#B89352' : e.relation === 'CASE_APPLIES_SECTION' ? 'rgba(14,107,104,0.5)' : 'rgba(20,43,59,0.16)'}
                      strokeWidth={active ? 2.4 : 1.1}
                    />
                  );
                })}
                {svgGraph.subset.map((n: any) => {
                  const pt = svgGraph.pos.get(n.id)!;
                  const isSel = n.id === selectedNodeId;
                  const fill = n.type === 'StatutorySection' ? '#A6533D' : n.type === 'Statute' ? '#B89352' : n.type === 'LegalCase' ? '#0E6B68' : '#142B3B';
                  return (
                    <g key={n.id} style={{ cursor: 'pointer' }} onClick={() => setSelectedNodeId(n.id)}>
                      <circle cx={pt.x} cy={pt.y} r={isSel ? 11.5 : 7.5} fill={fill} stroke={isSel ? '#0C1E26' : '#FFFFFF'} strokeWidth={isSel ? 2.6 : 1.6} />
                      <text x={pt.x} y={pt.y - 13} textAnchor="middle" fontSize="9.5" fill="#14212E" fontWeight={isSel ? 700 : 500}>
                        {String(n.label).slice(0, 18)}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
          )}
          <div className="graph-legend mono">
            <span><i style={{ background: '#A6533D' }} /> Section</span>
            <span><i style={{ background: '#B89352' }} /> Statute</span>
            <span><i style={{ background: '#0E6B68' }} /> Case</span>
            <span><i style={{ background: '#142B3B' }} /> Issue / Court</span>
          </div>
        </section>

        <section className="panel">
          <h2 className="panel-title">Node Provenance &amp; Traversal Result</h2>
          {selectedNode && (
            <div className="doc-subpanel" style={{ marginBottom: 16 }}>
              <div className="doc-subpanel-head">
                <span className="cite-pill">{selectedNode.type}</span>
                <span className="mono" style={{ color: 'var(--muted)' }}>{selectedNode.id}</span>
              </div>
              <h3 style={{ fontFamily: 'var(--font-serif)', fontSize: 22, margin: '4px 0 12px', color: 'var(--navy)' }}>
                {selectedNode.label}
              </h3>
              <div className="edge-list">
                {selectedEdges.slice(0, 8).map((ed: any, idx: number) => (
                  <div key={idx} className="edge-item">
                    <div className="edge-item-head">
                      <strong>{ed.relation}</strong>
                      <span className="cite-pill">{ed.document_id}</span>
                    </div>
                    {ed.evidence_quote && (
                      <p className="edge-quote">&ldquo;{String(ed.evidence_quote).slice(0, 130)}…&rdquo;</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {result ? (
            <div className="doc-reading-well">
              <div className="form-row" style={{ marginBottom: 10 }}>
                <span className="badge badge-teal">Graph: {result.graph_status}</span>
                <span className="badge badge-navy">Edges traversed: {result.graph_evidence?.total_traversed_edges ?? 0}</span>
              </div>
              <p className="legal-prose">{result.evidence_answer?.summary}</p>
            </div>
          ) : (
            <p className="ws-subtitle">Click <strong>Run GraphRAG</strong> to execute live Q09 traversal keeping passage text separate from graph evidence.</p>
          )}
        </section>
      </div>
    </div>
  );
}

import { useState } from 'react';
import { BookOpenCheck, Calendar, Search, Sparkles } from 'lucide-react';
import { apiFetch, ClientContext } from '../../api';
import { ServiceState } from '../../components/ServiceState';

interface SearchViewProps {
  ctx: ClientContext;
  lastSearch: any;
  onResult: (r: any) => void;
  onOpenEvidence: () => void;
}

export function SearchView({ ctx, lastSearch, onResult, onOpenEvidence }: SearchViewProps) {
  const [query, setQuery] = useState(
    lastSearch?.query || 'What reasonable compensation principles apply under Section 74 of the Contract Act?'
  );
  const [method, setMethod] = useState<'bm25' | 'dense' | 'hybrid' | 'hybrid_rerank'>('bm25');
  const [topK, setTopK] = useState(5);
  const [dateTo, setDateTo] = useState('');
  const [docType, setDocType] = useState('');
  const [filtersOpen, setFiltersOpen] = useState(true);
  const [loading, setLoading] = useState(false);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [error, setError] = useState<unknown>(null);

  const runSearch = async (qOverride?: string) => {
    const q = (qOverride ?? query).trim();
    if (!q) return;
    setLoading(true);
    setError(null);
    const t0 = performance.now();
    try {
      const res = await apiFetch<any>(
        '/api/search',
        {
          method: 'POST',
          body: JSON.stringify({
            query: q,
            method,
            top_k: topK,
            decision_date_to: dateTo || null,
            document_type: docType || null,
          }),
        },
        ctx
      );
      setLatencyMs(Math.round(performance.now() - t0));
      onResult(res);
    } catch (e: unknown) {
      setError(e);
    } finally {
      setLoading(false);
    }
  };

  const loadQ10 = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<any>('/api/search/q10-derived', {}, ctx);
      setQuery(res.derived_question);
      await runSearch(res.derived_question);
    } catch (e: unknown) {
      setError(e);
      setLoading(false);
    }
  };

  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Legal Search</h1>
          <p className="ws-subtitle">
            Full public corpus coverage: <strong>244 documents · 1,000,000 words · 6,219 passages</strong>. Private client evidence excluded.
          </p>
        </div>
        {latencyMs !== null && <span className="date-pill">Last query: {latencyMs} ms</span>}
      </header>

      <section className="panel">
        <div className="form-row">
          <input
            className="field-input"
            style={{ flex: 1, minWidth: 240 }}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search judgments and statutory extracts…"
            aria-label="Legal search query"
            onKeyDown={(e) => e.key === 'Enter' && runSearch()}
          />
          <button className="btn btn-primary btn-sm" onClick={() => runSearch()} disabled={loading}>
            <Search size={13} /> {loading ? 'Searching…' : 'Search Corpus'}
          </button>
          <button className="btn btn-secondary btn-sm" onClick={loadQ10} disabled={loading}>
            <Sparkles size={13} /> Derive Q10
          </button>
        </div>

        <div className="search-filter-bar">
          <button
            className="btn btn-tertiary btn-sm mobile-filter-toggle"
            onClick={() => setFiltersOpen((v) => !v)}
            aria-expanded={filtersOpen}
          >
            {filtersOpen ? 'Hide Filters' : 'Show Filters'}
          </button>
          <div className={`form-row search-filter-fields ${filtersOpen ? 'open' : ''}`} style={{ marginBottom: 0 }}>
            <select className="field-select" value={method} onChange={(e) => setMethod(e.target.value as any)} aria-label="Retrieval method">
              <option value="bm25">BM25 Sparse (fast)</option>
              <option value="dense">Dense FAISS (bge-small-en-v1.5)</option>
              <option value="hybrid">Hybrid RRF (k=60)</option>
              <option value="hybrid_rerank">Hybrid + v3 Cross-Encoder Rerank</option>
            </select>
            <select className="field-select" value={topK} onChange={(e) => setTopK(Number(e.target.value))} aria-label="Top K results">
              <option value={5}>Top 5</option>
              <option value={10}>Top 10</option>
              <option value={20}>Top 20</option>
            </select>
            <select className="field-select" value={docType} onChange={(e) => setDocType(e.target.value)} aria-label="Document type">
              <option value="">All types</option>
              <option value="judgment">Judgments only</option>
              <option value="statutory_extract">Statutory extracts</option>
            </select>
            <input type="date" className="field-input" value={dateTo} onChange={(e) => setDateTo(e.target.value)} aria-label="Decision date to" />
            <button className="btn btn-tertiary btn-sm" onClick={() => { setDateTo(''); setDocType(''); }}>Clear</button>
          </div>
        </div>
      </section>

      {Boolean(error) && (
        <div style={{ marginBottom: 16 }}>
          <ServiceState compact label="SEARCH API" error={error} onRetry={() => runSearch()} />
        </div>
      )}

      {lastSearch && (
        <>
          <div className="evidence-ready-bar">
            <div>
              <div className="mono" style={{ color: 'var(--peacock-deep)', fontWeight: 600 }}>
                EXTRACTIVE SYNTHESIS READY · {String(lastSearch.evidence_answer.status).toUpperCase()}
              </div>
              <div style={{ fontSize: 13.5, color: 'var(--ink)', marginTop: 2 }}>
                {lastSearch.evidence_answer.statements?.length || 0} verbatim statements linked to exact character offsets.
              </div>
            </div>
            <button className="btn btn-navy btn-sm" onClick={onOpenEvidence}>
              <BookOpenCheck size={13} /> Read Cited Answer
            </button>
          </div>

          <section className="panel">
            <div className="panel-head">
              <h2 className="panel-title">Ranked Passages ({lastSearch.hits.length})</h2>
              <span className="cite-pill">{String(lastSearch.method).toUpperCase()}</span>
            </div>
            {lastSearch.hits.length === 0 ? (
              <p className="ws-subtitle">No passages matched the active filters. VAIDH abstains rather than fabricating hits.</p>
            ) : (
              <div className="passage-list">
                {lastSearch.hits.map((h: any) => (
                  <article key={h.chunk_id} className="passage-card">
                    <div className="passage-head">
                      <div className="passage-title-wrap">
                        <span className="passage-rank">#{h.rank}</span>
                        <h3 className="passage-title">{h.title}</h3>
                      </div>
                      <span className="badge badge-teal">score {h.score.toFixed(4)}</span>
                    </div>
                    <div className="passage-meta">
                      <span className="cite-pill">{h.document_id}</span>
                      <span className="badge badge-navy">{h.document_type}</span>
                      {h.decision_date && (
                        <span className="date-pill"><Calendar size={11} /> {h.decision_date}</span>
                      )}
                      <span className="mono" style={{ color: 'var(--muted)' }}>
                        offsets {h.offset_start}–{h.offset_end}
                        {h.bm25_rank ? ` · bm25 #${h.bm25_rank}` : ''}
                        {h.dense_rank ? ` · dense #${h.dense_rank}` : ''}
                      </span>
                    </div>
                    <p className="legal-prose">{h.text}</p>
                  </article>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

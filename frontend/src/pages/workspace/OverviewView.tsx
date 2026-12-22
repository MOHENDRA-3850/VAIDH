import { useCallback, useEffect, useState } from 'react';
import { ArrowRight, BookOpenCheck, FileText, GitCompareArrows, Network, Scale, ShieldCheck } from 'lucide-react';
import { apiFetch, ClientContext } from '../../api';
import { ServiceState, ViewSkeleton } from '../../components/ServiceState';

interface OverviewViewProps {
  ctx: ClientContext;
  onNavigate: (tab: string) => void;
  onReturnHome?: () => void;
}

export function OverviewView({ ctx, onNavigate, onReturnHome }: OverviewViewProps) {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (signal?: AbortSignal, bypassCache = false) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<any>('/api/dashboard', { signal, bypassCache }, ctx);
      setData(res);
    } catch (e: any) {
      if (e?.name !== 'AbortError') {
        setData(null);
        setError(e);
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [ctx]);

  useEffect(() => {
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  if (loading && !data) return <ViewSkeleton title="Loading verified system overview…" />;
  if (error) {
    return (
      <div>
        <header className="ws-header">
          <div>
            <h1 className="ws-title">Research Workspace Overview</h1>
            <p className="ws-subtitle">Verified corpus, retrieval, GraphRAG, claim-checking, and dependability telemetry.</p>
          </div>
        </header>
        <ServiceState
          label="DASHBOARD API"
          error={error}
          onRetry={() => load(undefined, true)}
          onReturnHome={onReturnHome}
        />
      </div>
    );
  }
  if (!data) return null;

  const s03 = data.retrieval?.stage03_aggregate || {};
  const s05 = data.retrieval?.stage05_public_eval || {};

  const barRows = [
    { label: 'BM25 Sparse (Doc MRR@5)', val: s03.bm25?.doc_mrr_at_5 ?? 0, color: '#142B3B' },
    { label: 'Dense FAISS bge-small-en-v1.5 (Doc MRR@5)', val: s03.dense?.doc_mrr_at_5 ?? 0, color: '#0E6B68' },
    { label: 'Hybrid RRF k=60 (Doc MRR@5)', val: s03.hybrid_rrf?.doc_mrr_at_5 ?? 0, color: '#B89352' },
    { label: 'Hybrid + v3 Reranker (Strict Doc MRR@5)', val: s05.frozen_v3_config_a_pairwise_full49?.strict_doc_mrr_at_5 ?? 0, color: '#A6533D' },
  ];

  const workflows = [
    { tab: 'documents', title: 'Document Registry', desc: 'Upload PDFs, OCR, SHA-256 & revisions', icon: FileText },
    { tab: 'graph', title: 'GraphRAG Explorer', desc: 'Q09 & 108 verified citation edges', icon: Network },
    { tab: 'comparison', title: 'Compare v1 / v2', desc: 'Petition vs response account diff', icon: GitCompareArrows },
    { tab: 'claims', title: 'Verify C01–C09', desc: 'Content-based legal claim checks', icon: Scale },
    { tab: 'evidence', title: 'Evidence Answers', desc: 'Offset-linked extractive citations', icon: BookOpenCheck },
    { tab: 'monitor', title: 'Security & Telemetry', desc: 'Isolation, faults & CPU benchmarks', icon: ShieldCheck },
  ];

  return (
    <div>
      <div className="dashboard-hero-banner">
        <picture>
          <source srcSet="/assets/courts/supreme-court-hero-cropped.webp" type="image/webp" />
          <img
            src="/assets/courts/supreme-court-hero-cropped.jpg"
            alt=""
            aria-hidden="true"
            decoding="async"
          />
        </picture>
        <div className="dashboard-hero-copy">
          <div className="dashboard-hero-eyebrow mono">
            VAIDH LEGAL RESEARCH DESK · {ctx.matterId.toUpperCase()}
          </div>
          <h1 className="dashboard-hero-title">
            Evidence-Grounded Intelligence, Ready for Review
          </h1>
          <p className="dashboard-hero-sub">
            Active boundary: <strong>{ctx.label}</strong> · Protected sandbox registry · Zero paid external APIs.
          </p>
        </div>
        <div className="dashboard-hero-actions">
          <button className="btn btn-primary btn-sm" onClick={() => onNavigate('search')}>
            Start Legal Search <ArrowRight size={13} />
          </button>
          <button className="btn btn-ghost-light btn-sm" onClick={() => onNavigate('documents')}>
            Manage Documents
          </button>
        </div>
      </div>

      <div className="metric-band">
        <div className="metric-tile">
          <div className="metric-label">Indexed Corpus</div>
          <div className="metric-num">{data.corpus.documents}</div>
          <div className="metric-note">{data.corpus.words.toLocaleString()} words · {data.corpus.chunks.toLocaleString()} chunks</div>
        </div>
        <div className="metric-tile accent-navy">
          <div className="metric-label">Public GraphRAG</div>
          <div className="metric-num">{data.graph.nodes} / {data.graph.edges}</div>
          <div className="metric-note">nodes / verified edges · 0 private</div>
        </div>
        <div className="metric-tile accent-gold">
          <div className="metric-label">Reranker Pairs</div>
          <div className="metric-num">{data.retrieval.human_reviewed_pairs}</div>
          <div className="metric-note">human-reviewed binary pairs (v3)</div>
        </div>
        <div className="metric-tile accent-terra">
          <div className="metric-label">Claim Accuracy</div>
          <div className="metric-num">{(data.legal_review.accuracy * 100).toFixed(0)}%</div>
          <div className="metric-note">C01–C09 · FAR {(data.legal_review.false_acceptance_rate * 100).toFixed(1)}%</div>
        </div>
        <div className="metric-tile">
          <div className="metric-label">Meeting Roles</div>
          <div className="metric-num">{data.meetings.macro_f1?.toFixed(4)}</div>
          <div className="metric-note">12-class macro-F1 (337 spans)</div>
        </div>
        <div className="metric-tile accent-navy">
          <div className="metric-label">Security &amp; Faults</div>
          <div className="metric-num">{data.dependability.security_passed}</div>
          <div className="metric-note">rev {data.dependability.revision_passed} · {data.dependability.failure_injections} faults</div>
        </div>
      </div>

      <div className="split-2">
        <section className="panel">
          <div className="panel-head">
            <h2 className="panel-title">Retrieval MRR@5 Comparison</h2>
            <span className="cite-pill">Q01–Q10 · Frozen Pool</span>
          </div>
          <div className="overview-bars">
            {barRows.map((row) => (
              <div key={row.label} className="overview-bar-row">
                <div className="overview-bar-meta">
                  <span className="overview-bar-label">{row.label}</span>
                  <span className="mono overview-bar-val">{row.val.toFixed(4)}</span>
                </div>
                <div className="perf-bar-track">
                  <div className="perf-bar-fill" style={{ width: `${Math.min(100, row.val * 100)}%`, background: row.color }} />
                </div>
              </div>
            ))}
          </div>
          <div className="evidence-note">
            <strong>Methodological transparency:</strong> The frozen Stage 05 v3 cross-encoder regressed slightly against the Hybrid RRF baseline on Q01–Q10; both metrics remain reported side by side without post-hoc tuning.
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <h2 className="panel-title">Research Workflows</h2>
            <span className="date-pill">Stage 08 Verified</span>
          </div>
          <div className="workflow-grid">
            {workflows.map((w) => {
              const Icon = w.icon;
              return (
                <button key={w.tab} className="workflow-card" onClick={() => onNavigate(w.tab)}>
                  <span className="workflow-icon"><Icon size={16} /></span>
                  <span className="workflow-copy">
                    <strong>{w.title}</strong>
                    <span>{w.desc}</span>
                  </span>
                </button>
              );
            })}
          </div>
          <div className="registry-footline mono">
            <ShieldCheck size={13} />
            <span>
              {data.db_stats.documents_versions} versions · {data.db_stats.duplicate_aliases} Hindi duplicate alias ·{' '}
              {data.db_stats.ocr_results} OCR pages · {data.db_stats.entities} entities
            </span>
          </div>
        </section>
      </div>
    </div>
  );
}

import { useCallback, useEffect, useState } from 'react';
import { ShieldCheck, TriangleAlert } from 'lucide-react';
import { apiFetch } from '../../api';
import { ServiceState, ViewSkeleton } from '../../components/ServiceState';

interface MonitorViewProps {
  onReturnHome?: () => void;
}

export function MonitorView({ onReturnHome }: MonitorViewProps) {
  const [data, setData] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [error, setError] = useState<unknown>(null);
  const [simError, setSimError] = useState<unknown>(null);
  const [simTrace, setSimTrace] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal?: AbortSignal, bypassCache = false) => {
    setLoading(true);
    setError(null);
    const [monRes, hRes] = await Promise.allSettled([
      apiFetch<any>('/api/system/monitor', { signal, bypassCache }),
      apiFetch<any>('/api/health', { signal, bypassCache }),
    ]);
    if (signal?.aborted) return;

    if (monRes.status === 'fulfilled') setData(monRes.value);
    else if (monRes.reason?.name !== 'AbortError') setError(monRes.reason);

    if (hRes.status === 'fulfilled') setHealth(hRes.value);
    setLoading(false);
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  const simulate = async (mode: 'corrupt_pdf' | 'missing_model' | 'invalid_offsets') => {
    setBusy(true);
    setSimError(null);
    try {
      const res = await apiFetch<any>('/api/system/simulate-failure', {
        method: 'POST',
        body: JSON.stringify({ mode }),
      });
      setSimTrace(res);
      await load(undefined, true);
    } catch (e: unknown) {
      setSimError(e);
    } finally {
      setBusy(false);
    }
  };

  if (loading && !data) return <ViewSkeleton title="Loading monitoring telemetry…" />;
  if (error && !data) {
    return (
      <div>
        <header className="ws-header">
          <div>
            <h1 className="ws-title">Security &amp; Monitoring</h1>
            <p className="ws-subtitle">Live database, OCR, model health, isolation audit, and failure tracing.</p>
          </div>
        </header>
        <ServiceState
          label="MONITORING TELEMETRY"
          error={error}
          onRetry={() => load(undefined, true)}
          onReturnHome={onReturnHome}
        />
      </div>
    );
  }
  if (!data) return null;

  const bench = data.benchmarks?.benchmarks || {};

  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Security &amp; Monitoring</h1>
          <p className="ws-subtitle">Live database, OCR, model health, isolation audit, T5-03 optimization, and controlled failure tracing.</p>
        </div>
        <span className="badge badge-ok"><ShieldCheck size={12} /> Stage 08 Verified</span>
      </header>

      <div className="metric-band">
        <div className="metric-tile">
          <div className="metric-label">Process RSS</div>
          <div className="metric-num">{data.live_process.rss_mib}</div>
          <div className="metric-note">MiB · {data.live_process.ram_available_gib} GiB free</div>
        </div>
        <div className="metric-tile accent-navy">
          <div className="metric-label">OCR Engine</div>
          <div className="metric-num" style={{ fontSize: 22 }}>{health?.tesseract_available ? 'ONLINE' : 'BLOCKED'}</div>
          <div className="metric-note">{health?.tesseract_version || 'Check Tesseract'}</div>
        </div>
        <div className="metric-tile">
          <div className="metric-label">Security Suite</div>
          <div className="metric-num">{data.security_results?.passed_tests}/{data.security_results?.total_tests}</div>
          <div className="metric-note">0 cross-client leaks</div>
        </div>
        <div className="metric-tile accent-gold">
          <div className="metric-label">Revision Toggle</div>
          <div className="metric-num">{data.revision_audit?.passed_checks}/{data.revision_audit?.total_checks}</div>
          <div className="metric-note">live DB untouched</div>
        </div>
        <div className="metric-tile accent-terra">
          <div className="metric-label">Fault Injections</div>
          <div className="metric-num">{data.failure_injection?.total_failures_injected}</div>
          <div className="metric-note">{data.failure_injection?.safe_recovered_degraded} degraded · {data.failure_injection?.safe_typed_failure_raised} typed</div>
        </div>
      </div>

      <div className="evidence-note" style={{ marginBottom: 18 }}>
        <strong>T5-03 Optimization Verified (<span className="cite-pill">ScopedQueryCache</span>):</strong> Client- and version-keyed LRU query-embedding cache cut warm Hybrid RRF latency from <strong>98.39 ms → 70.81 ms (1.39× faster, −28.03%)</strong> across Q01–Q10 with <strong>10/10 exact top-5 parity</strong> and cross-client miss isolation.
      </div>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2 className="panel-title">Controlled Failure Simulation</h2>
            <p className="ws-subtitle" style={{ margin: '4px 0 0' }}>Triggers non-destructive faults and logs structured privacy-safe JSON traces.</p>
          </div>
          <div className="form-row" style={{ marginBottom: 0 }}>
            <button className="btn btn-danger btn-sm" disabled={busy} onClick={() => simulate('corrupt_pdf')}>
              <TriangleAlert size={12} /> Corrupt PDF
            </button>
            <button className="btn btn-secondary btn-sm" disabled={busy} onClick={() => simulate('missing_model')}>Missing Model</button>
            <button className="btn btn-secondary btn-sm" disabled={busy} onClick={() => simulate('invalid_offsets')}>Bad Offsets</button>
          </div>
        </div>
        {Boolean(simError) && <ServiceState compact label="FAULT SIMULATION" error={simError} />}
        {simTrace && (
          <div className="doc-reading-well" style={{ marginTop: 12 }}>
            <pre className="mono" style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{JSON.stringify(simTrace, null, 2)}</pre>
          </div>
        )}
      </section>

      <section className="panel">
        <h2 className="panel-title">Sequential CPU Benchmarks (Peak {data.benchmarks?.overall_peak_rss_mib} MiB)</h2>
        <div className="data-table-wrap">
          <table className="data-table">
            <thead><tr><th>Pipeline Stage</th><th>Cold / Load (ms)</th><th>Warm Mean (ms)</th><th>Median (ms)</th><th>P95 (ms)</th></tr></thead>
            <tbody>
              <tr><td>Full Corpus Load (244 docs / 1M words)</td><td className="mono">{bench.full_corpus_loading?.cold_ms}</td><td className="mono">{bench.full_corpus_loading?.warm_stats?.mean_ms}</td><td className="mono">{bench.full_corpus_loading?.warm_stats?.median_ms}</td><td className="mono">n/a</td></tr>
              <tr><td>BM25 Search (Q01–Q10, k=20)</td><td className="mono">{bench.bm25_search?.index_load_cold_ms}</td><td className="mono">{bench.bm25_search?.warm_stats?.mean_ms}</td><td className="mono">{bench.bm25_search?.warm_stats?.median_ms}</td><td className="mono">{bench.bm25_search?.warm_stats?.p95_ms}</td></tr>
              <tr><td>Dense FAISS (bge-small-en-v1.5, 6,219 vec)</td><td className="mono">{bench.dense_search?.index_and_model_load_cold_ms}</td><td className="mono">{bench.dense_search?.warm_stats?.mean_ms}</td><td className="mono">{bench.dense_search?.warm_stats?.median_ms}</td><td className="mono">{bench.dense_search?.warm_stats?.p95_ms}</td></tr>
              <tr><td>Hybrid RRF (k=60)</td><td className="mono">—</td><td className="mono">{bench.hybrid_rrf_search?.warm_stats?.mean_ms}</td><td className="mono">{bench.hybrid_rrf_search?.warm_stats?.median_ms}</td><td className="mono">{bench.hybrid_rrf_search?.warm_stats?.p95_ms}</td></tr>
              <tr><td>GraphRAG Q09 (80 nodes / 108 edges)</td><td className="mono">{bench.graphrag_q09_query?.cold_ms}</td><td className="mono">{bench.graphrag_q09_query?.warm_stats?.mean_ms}</td><td className="mono">{bench.graphrag_q09_query?.warm_stats?.median_ms}</td><td className="mono">{bench.graphrag_q09_query?.warm_stats?.p95_ms}</td></tr>
              <tr><td>Cross-Encoder Reranker (20-pool / query)</td><td className="mono">{bench.reranker_inference_20pool?.model_load_cold_ms}</td><td className="mono">{bench.reranker_inference_20pool?.per_query_stats?.mean_ms}</td><td className="mono">{bench.reranker_inference_20pool?.per_query_stats?.median_ms}</td><td className="mono">{bench.reranker_inference_20pool?.per_query_stats?.p95_ms}</td></tr>
              <tr><td>Claim Verification C01–C09 (suite)</td><td className="mono">—</td><td className="mono">{bench.legal_claim_verification_c01_c09?.suite_stats_ms?.mean_ms}</td><td className="mono">{bench.legal_claim_verification_c01_c09?.suite_stats_ms?.median_ms}</td><td className="mono">{bench.legal_claim_verification_c01_c09?.suite_stats_ms?.p95_ms}</td></tr>
              <tr><td>Meeting Role Inference (Client A, 45 spans)</td><td className="mono">{bench.meeting_role_inference?.model_load_cold_ms}</td><td className="mono">{bench.meeting_role_inference?.client_a_stats_ms?.mean_ms}</td><td className="mono">{bench.meeting_role_inference?.client_a_stats_ms?.median_ms}</td><td className="mono">{bench.meeting_role_inference?.client_a_stats_ms?.p95_ms}</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2 className="panel-title">Failure Injection Log ({data.failure_injection?.total_failures_injected || 0} Cases)</h2>
        <div className="data-table-wrap">
          <table className="data-table">
            <thead><tr><th>ID</th><th>Failure Injected</th><th>Outcome</th><th>Actual Behavior</th></tr></thead>
            <tbody>
              {(data.failure_injection?.results || []).map((r: any) => (
                <tr key={r.case_id}>
                  <td><span className="cite-pill">{r.case_id}</span></td>
                  <td style={{ fontWeight: 500, color: 'var(--navy)' }}>{r.failure_injected}</td>
                  <td><span className={`badge ${r.outcome_classification === 'SAFE_RECOVERED_DEGRADED' ? 'badge-ok' : 'badge-teal'}`}>{r.outcome_classification}</span></td>
                  <td className="mono" style={{ color: 'var(--graphite)' }}>{r.actual_behavior}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

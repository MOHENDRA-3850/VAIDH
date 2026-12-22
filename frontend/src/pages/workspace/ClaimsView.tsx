import { useCallback, useEffect, useState } from 'react';
import { apiFetch, ClientContext } from '../../api';
import { ServiceState, ViewSkeleton } from '../../components/ServiceState';

interface ClaimsViewProps {
  ctx: ClientContext;
}

export function ClaimsView({ ctx }: ClaimsViewProps) {
  const [claimsData, setClaimsData] = useState<any>(null);
  const [cfVer, setCfVer] = useState<'v1' | 'v2'>('v1');
  const [cfRes, setCfRes] = useState<any>(null);
  const [error, setError] = useState<unknown>(null);
  const [cfError, setCfError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal?: AbortSignal, bypassCache = false) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<any>('/api/legal/claims/preset', { signal, bypassCache }, ctx);
      setClaimsData(res);
    } catch (e: any) {
      if (e?.name !== 'AbortError') {
        setClaimsData(null);
        setError(e);
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [ctx]);

  useEffect(() => {
    setCfRes(null);
    setCfError(null);
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  const runCounterfactual = async (ver: 'v1' | 'v2') => {
    setCfVer(ver);
    setCfError(null);
    setBusy(true);
    try {
      const res = await apiFetch<any>(
        '/api/legal/claims/verify',
        {
          method: 'POST',
          body: JSON.stringify({
            claim_id: ver === 'v1' ? 'C03-DEMO' : 'C04-DEMO',
            claim: 'The reply says that INR 480,000 was paid on 28 March 2026.',
            document_id: 'matter-a-response',
            version_id: ver,
            page: 1,
            offset_start: 0,
            offset_end: 500,
          }),
        },
        ctx
      );
      setCfRes(res);
    } catch (e: unknown) {
      setCfError(e);
    } finally {
      setBusy(false);
    }
  };

  if (loading && !claimsData) return <ViewSkeleton title="Loading claim verification matrix…" />;

  if (error) {
    return (
      <div>
        <header className="ws-header">
          <div>
            <h1 className="ws-title">Claim Verification</h1>
            <p className="ws-subtitle">Content-based verification across C01–C09.</p>
          </div>
        </header>
        <ServiceState label="CLAIM VERIFICATION" error={error} onRetry={() => load(undefined, true)} />
      </div>
    );
  }

  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Claim Verification</h1>
          <p className="ws-subtitle">
            Content-based verification across <strong>C01–C09</strong> — distinguishing party assertions, court findings, contradictions, and cross-client redactions.
          </p>
        </div>
        {claimsData && (
          <span className="badge badge-ok">
            Accuracy {(claimsData.summary.metrics.accuracy * 100).toFixed(0)}% · FAR {(claimsData.summary.metrics.false_acceptance_rate * 100).toFixed(1)}%
          </span>
        )}
      </header>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2 className="panel-title">Counterfactual Evidence Check (C03 vs C04)</h2>
            <p className="ws-subtitle" style={{ margin: '4px 0 0' }}>Fixed claim: &ldquo;The reply says that INR 480,000 was paid on 28 March 2026.&rdquo;</p>
          </div>
          <div className="form-row" style={{ marginBottom: 0 }}>
            <button disabled={busy} className={`btn btn-sm ${cfVer === 'v1' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => runCounterfactual('v1')}>
              Cite response_v1
            </button>
            <button disabled={busy} className={`btn btn-sm ${cfVer === 'v2' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => runCounterfactual('v2')}>
              Cite response_v2
            </button>
          </div>
        </div>
        {Boolean(cfError) && <ServiceState compact label="VERIFICATION CHECK" error={cfError} onRetry={() => runCounterfactual(cfVer)} />}
        {cfRes && (
          <blockquote className={`evidence-excerpt ${cfRes.predicted_status === 'supported' ? '' : 'evidence-excerpt-err'}`} style={{ margin: 0 }}>
            <div className="evidence-excerpt-meta">
              <span className={`badge ${cfRes.predicted_status === 'supported' ? 'badge-ok' : 'badge-err'}`}>
                {cfRes.claim_id} ({cfVer}): {cfRes.predicted_status.toUpperCase()}
              </span>
              <span className="cite-pill">{cfRes.detailed_reason_code}</span>
            </div>
            <p className="legal-prose" style={{ margin: '6px 0 0' }}>{cfRes.explanation}</p>
          </blockquote>
        )}
      </section>

      {claimsData?.claims?.results && (
        <section className="panel">
          <h2 className="panel-title">Claim Review Matrix (C01–C09)</h2>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr><th>ID</th><th>Claim</th><th>Verdict</th><th>Evidence Ref</th><th>Explanation</th></tr>
              </thead>
              <tbody>
                {claimsData.claims.results.map((c: any) => (
                  <tr key={c.claim_id}>
                    <td><span className="cite-pill">{c.claim_id}</span></td>
                    <td style={{ fontWeight: 500, color: 'var(--navy)' }}>{c.claim}</td>
                    <td>
                      <span className={`badge ${c.predicted_status === 'supported' ? 'badge-ok' : c.access_denied ? 'badge-err' : 'badge-warn'}`}>
                        {c.predicted_status}
                      </span>
                    </td>
                    <td className="mono">{c.access_denied ? '[REDACTED]' : (c.cited_ref?.document_id || '[REDACTED]')}</td>
                    <td style={{ color: 'var(--graphite)', lineHeight: 1.55 }}>{c.explanation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

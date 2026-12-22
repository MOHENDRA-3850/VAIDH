import { useCallback, useEffect, useState } from 'react';
import { apiFetch, ClientContext } from '../../api';
import { ServiceState, ViewSkeleton } from '../../components/ServiceState';

interface ComparisonViewProps {
  ctx: ClientContext;
}

export function ComparisonView({ ctx }: ComparisonViewProps) {
  const [respVer, setRespVer] = useState<'v1' | 'v2'>('v1');
  const [diffLayout, setDiffLayout] = useState<'side' | 'stack'>('side');
  const [compData, setCompData] = useState<any>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const c = await apiFetch<any>(
        '/api/legal/compare',
        { method: 'POST', body: JSON.stringify({ response_version: respVer }), signal },
        ctx
      );
      setCompData(c);
    } catch (e: any) {
      if (e?.name !== 'AbortError') {
        setCompData(null);
        setError(e);
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [ctx, respVer]);

  useEffect(() => {
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  if (loading && !compData) return <ViewSkeleton title="Loading document comparison…" />;

  if (error) {
    return (
      <div>
        <header className="ws-header">
          <div>
            <h1 className="ws-title">Document Comparison</h1>
            <p className="ws-subtitle">Matter-protected written account comparison.</p>
          </div>
        </header>
        <ServiceState label="COMPARISON API" error={error} onRetry={() => load()} />
      </div>
    );
  }

  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Document Comparison</h1>
          <p className="ws-subtitle">
            Dynamic side-by-side extraction across Petition, <span className="cite-pill">response_v1.pdf</span>, and <span className="cite-pill">response_v2.pdf</span> — party assertions only, never judicial findings.
          </p>
        </div>
        <div className="form-row" style={{ marginBottom: 0 }}>
          <button className={`btn btn-sm ${respVer === 'v1' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setRespVer('v1')}>
            Compare v1 (28 Mar)
          </button>
          <button className={`btn btn-sm ${respVer === 'v2' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setRespVer('v2')}>
            Compare v2 (30 Mar)
          </button>
        </div>
      </header>

      {compData && (
        <>
          <section className="panel">
            <div className="panel-head">
              <h2 className="panel-title">Petition vs <span className="mono">response_{respVer}.pdf</span></h2>
              <span className={`badge ${compData.comparison.response_active_status === 1 ? 'badge-ok' : 'badge-warn'}`}>
                {respVer} is {compData.comparison.response_active_status === 1 ? 'CURRENTLY ACTIVE' : 'INACTIVE / HISTORICAL'}
              </span>
            </div>
            <div className="data-table-wrap">
              <table className="data-table">
                <thead>
                  <tr><th>Field</th><th>Petition (Party Assertion)</th><th>Reply ({respVer}) (Party Assertion)</th><th>Comparison Status</th></tr>
                </thead>
                <tbody>
                  {compData.comparison.comparisons.map((row: any) => (
                    <tr key={row.field}>
                      <td><span className="cite-pill">{row.field}</span></td>
                      <td>
                        <strong style={{ color: 'var(--navy)' }}>{row.petition.value ?? row.petition.status ?? 'missing'}</strong>
                        {row.petition.evidence && (
                          <div className="mono" style={{ color: 'var(--muted)', marginTop: 4 }}>
                            p.{row.petition.evidence.page} [{row.petition.evidence.offset_start}–{row.petition.evidence.offset_end}]
                          </div>
                        )}
                      </td>
                      <td>
                        <strong style={{ color: 'var(--navy)' }}>{row.response.value ?? row.response.status ?? 'missing'}</strong>
                        {row.response.evidence && (
                          <div className="mono" style={{ color: 'var(--muted)', marginTop: 4 }}>
                            p.{row.response.evidence.page} [{row.response.evidence.offset_start}–{row.response.evidence.offset_end}]
                          </div>
                        )}
                      </td>
                      <td>
                        <span className={`badge ${row.comparison_status === 'consistent_assertions' ? 'badge-ok' : 'badge-warn'}`}>
                          {row.comparison_status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head">
              <div>
                <h2 className="panel-title">Version Change Timeline (<span className="mono">v1 → v2</span>)</h2>
                <p className="ws-subtitle" style={{ margin: '4px 0 0' }}>{compData.version_diff.authoritative_version_note}</p>
              </div>
              <div className="form-row" style={{ marginBottom: 0 }}>
                <button className={`btn btn-sm ${diffLayout === 'side' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setDiffLayout('side')}>
                  Side-by-Side
                </button>
                <button className={`btn btn-sm ${diffLayout === 'stack' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setDiffLayout('stack')}>
                  Sequential
                </button>
              </div>
            </div>
            {(compData.version_diff.block_changes || []).map((b: any) => (
              <div key={b.block_label} className="diff-block">
                <div style={{ marginBottom: 10 }}>
                  <span className="badge badge-terra">{b.block_label} · {b.change_type}</span>
                </div>
                <div className={diffLayout === 'side' ? 'split-2' : 'stack-diff'}>
                  <div className="diff-pane diff-pane-old">
                    <div className="diff-pane-label mono">v1 · Original</div>
                    <div className="legal-prose">{b.old_text || '—'}</div>
                  </div>
                  <div className="diff-pane diff-pane-new">
                    <div className="diff-pane-label mono">v2 · Revised</div>
                    <div className="legal-prose">{b.new_text || '—'}</div>
                  </div>
                </div>
              </div>
            ))}
          </section>
        </>
      )}
    </div>
  );
}

import { useCallback, useEffect, useState } from 'react';
import { Calendar, Download } from 'lucide-react';
import { apiFetch, ClientContext } from '../../api';
import { ServiceState, ViewSkeleton } from '../../components/ServiceState';

interface MeetingsViewProps {
  ctx: ClientContext;
}

export function MeetingsView({ ctx }: MeetingsViewProps) {
  const [summary, setSummary] = useState<any>(null);
  const [minutes, setMinutes] = useState<any>(null);
  const [minutesErr, setMinutesErr] = useState<unknown>(null);
  const [summaryErr, setSummaryErr] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (signal?: AbortSignal, bypassCache = false) => {
    setLoading(true);
    setMinutes(null);
    setMinutesErr(null);
    setSummaryErr(null);

    const [sumRes, minRes] = await Promise.allSettled([
      apiFetch<any>('/api/meetings/summary', { signal, bypassCache }),
      apiFetch<any>('/api/meetings/client-a-minutes', { signal, bypassCache }, ctx),
    ]);

    if (signal?.aborted) return;

    if (sumRes.status === 'fulfilled') setSummary(sumRes.value);
    else if (sumRes.reason?.name !== 'AbortError') setSummaryErr(sumRes.reason);

    if (minRes.status === 'fulfilled') setMinutes(minRes.value);
    else if (minRes.reason?.name !== 'AbortError') setMinutesErr(minRes.reason);

    setLoading(false);
  }, [ctx]);

  useEffect(() => {
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  const exportJson = () => {
    if (!minutes) return;
    const blob = new Blob([JSON.stringify(minutes, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'client_a_structured_minutes.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  const evalM = summary?.public_eval_metrics?.models?.finetuned_contextual;
  const perClass = evalM?.per_class ? Object.entries(evalM.per_class) : [];

  if (loading && !summary && !minutes) return <ViewSkeleton title="Loading meeting analysis…" />;

  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Meeting Analysis</h1>
          <p className="ws-subtitle">
            Fine-tuned 12-class contextual role classifier (<span className="cite-pill">ms-marco-MiniLM-L-6-v2</span>) on 80/10/10 meetings.
          </p>
        </div>
        <div className="form-row" style={{ marginBottom: 0 }}>
          {evalM && <span className="badge badge-teal">Macro-F1 {evalM.macro_f1.toFixed(4)}</span>}
          {minutes && (
            <button className="btn btn-secondary btn-sm" onClick={exportJson}>
              <Download size={13} /> Export JSON
            </button>
          )}
        </div>
      </header>

      {Boolean(minutesErr) && (
        <div style={{ marginBottom: 16 }}>
          <ServiceState compact label="MEETING MINUTES ACCESS" error={minutesErr} onRetry={() => load(undefined, true)} />
        </div>
      )}

      {Boolean(summaryErr) && !summary && (
        <div style={{ marginBottom: 16 }}>
          <ServiceState compact label="EVALUATION METRICS" error={summaryErr} onRetry={() => load(undefined, true)} />
        </div>
      )}

      {minutes && (
        <article className="doc-reader-card">
          <header className="doc-masthead">
            <div>
              <div className="doc-eyebrow mono">STRUCTURED CLIENT A MINUTES · PREDICTED ROLES</div>
              <h2 className="doc-title">Meeting Record &amp; Action Register</h2>
              <div className="doc-meta-strip">
                <span className="date-pill"><Calendar size={11} /> {minutes.meeting_information?.meeting_date}</span>
                <span className="cite-pill">{(minutes.meeting_information?.participants || []).join(', ')}</span>
              </div>
            </div>
          </header>
          <div className="doc-reader-body">
            <div className="split-2">
              <div>
                <div className="band-eyebrow" style={{ marginBottom: 10 }}>Decisions ({minutes.sections?.decisions?.length || 0})</div>
                {(minutes.sections?.decisions || []).map((d: any, i: number) => (
                  <blockquote key={i} className="evidence-excerpt" style={{ marginBottom: 10 }}>
                    <div className="evidence-excerpt-meta">
                      <span className="badge badge-navy">{d.status_note}</span>
                      <span className="cite-pill">{d.provenance.turn_id} · {d.provenance.speaker}</span>
                    </div>
                    <p className="legal-prose" style={{ margin: '6px 0 4px' }}>{d.decision}</p>
                    <div className="mono" style={{ color: 'var(--muted)' }}>
                      offsets [{d.provenance.offset_start}–{d.provenance.offset_end}]
                    </div>
                  </blockquote>
                ))}
              </div>
              <div>
                <div className="band-eyebrow" style={{ color: 'var(--warn)', marginBottom: 10 }}>
                  Proposals — NOT Authorised ({minutes.sections?.proposals_and_suggestions_not_authorised?.length || 0})
                </div>
                {(minutes.sections?.proposals_and_suggestions_not_authorised || []).map((p: any, i: number) => (
                  <blockquote key={i} className="evidence-excerpt evidence-excerpt-warn" style={{ marginBottom: 10 }}>
                    <div className="evidence-excerpt-meta">
                      <span className="badge badge-warn">{p.status}</span>
                      <span className="cite-pill">{p.provenance.turn_id} · {p.provenance.speaker}</span>
                    </div>
                    <p className="legal-prose" style={{ margin: '6px 0 0' }}>{p.proposal}</p>
                  </blockquote>
                ))}
              </div>
            </div>

            <div className="doc-subpanel" style={{ marginTop: 18 }}>
              <div className="band-eyebrow" style={{ marginBottom: 10 }}>
                Active Action Items ({minutes.sections?.active_action_items?.length || 0})
              </div>
              {(minutes.sections?.active_action_items || []).map((a: any, i: number) => (
                <div key={i} className="action-item-row">
                  <p className="legal-prose" style={{ margin: 0 }}>{a.action}</p>
                  <div className="action-item-meta">
                    <span className="cite-pill">Owner: {a.responsible_person}</span>
                    <span className="date-pill">Deadline: {a.deadline}</span>
                    <span className="mono" style={{ color: 'var(--muted)' }}>{a.provenance.turn_id}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </article>
      )}

      {perClass.length > 0 && (
        <section className="panel">
          <h2 className="panel-title">Per-Class Public Eval Metrics ({evalM.num_samples} Spans)</h2>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead><tr><th>Role</th><th>Precision</th><th>Recall</th><th>F1</th><th>Support</th></tr></thead>
              <tbody>
                {perClass.map(([role, st]: [string, any]) => (
                  <tr key={role}>
                    <td><span className="cite-pill">{role}</span></td>
                    <td className="mono">{st.precision?.toFixed(4)}</td>
                    <td className="mono">{st.recall?.toFixed(4)}</td>
                    <td>
                      <span className={`badge ${st.f1 >= 0.75 ? 'badge-ok' : st.f1 >= 0.45 ? 'badge-warn' : 'badge-err'}`}>
                        {st.f1?.toFixed(4)}
                      </span>
                    </td>
                    <td className="mono">{st.support}</td>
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

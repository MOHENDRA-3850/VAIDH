import { BookOpenCheck, Search } from 'lucide-react';

interface EvidenceViewProps {
  lastSearch: any;
  onOpenSearch: () => void;
}

export function EvidenceView({ lastSearch, onOpenSearch }: EvidenceViewProps) {
  return (
    <div>
      <header className="ws-header">
        <div>
          <h1 className="ws-title">Evidence Answers</h1>
          <p className="ws-subtitle">
            Every substantive statement is linked verbatim to a retrieved passage, character offset, and evidence classification — zero paid LLM hallucination.
          </p>
        </div>
        <button className="btn btn-secondary btn-sm" onClick={onOpenSearch}>
          <Search size={13} /> New Search Query
        </button>
      </header>

      {!lastSearch ? (
        <div className="doc-reader-card" style={{ textAlign: 'center', padding: '56px 28px' }}>
          <BookOpenCheck size={32} style={{ color: 'var(--peacock)', margin: '0 auto 14px' }} />
          <h2 className="panel-title">No Active Query Yet</h2>
          <p className="ws-subtitle" style={{ maxWidth: 480, margin: '8px auto 22px', fontSize: 14.5 }}>
            Run a query in <strong>Legal Search</strong> (or derive Q10 from Client A&rsquo;s petition) to inspect a structured, citation-grounded research brief with limiting cues and abstention checks.
          </p>
          <button className="btn btn-primary btn-sm" onClick={onOpenSearch}>Open Legal Search</button>
        </div>
      ) : (
        <>
          <article className="doc-reader-card">
            <header className="doc-masthead">
              <div>
                <div className="doc-eyebrow mono">EXTRACTIVE RESEARCH BRIEF · {String(lastSearch.method).toUpperCase()}</div>
                <h2 className="doc-title">{lastSearch.query}</h2>
              </div>
              <span className={`badge ${lastSearch.evidence_answer.status === 'insufficient_evidence' ? 'badge-warn' : 'badge-ok'}`}>
                {lastSearch.evidence_answer.status}
              </span>
            </header>
            <div className="doc-reader-body">
              <div className="doc-reading-well">
                <p className="legal-prose legal-prose-lead">{lastSearch.evidence_answer.summary}</p>
              </div>
            </div>
          </article>

          <section className="panel">
            <div className="panel-head">
              <h2 className="panel-title">Linked Source Statements</h2>
              <span className="cite-pill">{lastSearch.evidence_answer.statements?.length || 0} Citations</span>
            </div>
            {(lastSearch.evidence_answer.statements || []).length === 0 ? (
              <p className="ws-subtitle">Abstained: insufficient lexical/evidence support in the retrieved passages.</p>
            ) : (
              <div className="evidence-list">
                {(lastSearch.evidence_answer.statements || []).map((st: any) => (
                  <blockquote key={st.index} className={`evidence-excerpt ${st.is_limiting_or_qualifying ? 'evidence-excerpt-warn' : ''}`}>
                    <div className="evidence-excerpt-meta">
                      <span className="cite-pill">[{st.index}] {st.document_id}</span>
                      <span className="date-pill">offsets {st.offset_start}–{st.offset_end}</span>
                      <span className="badge badge-teal">{st.evidence_kind}</span>
                      {st.is_limiting_or_qualifying && <span className="badge badge-warn">LIMITING / QUALIFYING</span>}
                    </div>
                    <p className="evidence-quote">&ldquo;{st.quote}&rdquo;</p>
                  </blockquote>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

interface CreatorCreditProps {
  variant?: 'rail' | 'landing' | 'workspace';
}

/**
 * Shared persistent author identity component rendered across EVERY cinematic
 * scene (compact translucent rail), landing footer, and every workspace route.
 * Never implies official Government of India or Supreme Court affiliation.
 */
export function CreatorCredit({ variant = 'workspace' }: CreatorCreditProps) {
  if (variant === 'rail') {
    return (
      <div className="author-rail" aria-label="Project authorship">
        <span className="author-rail-name">MOHENDRA DEY</span>
        <span className="author-rail-sep" aria-hidden="true">|</span>
        <span className="author-rail-role">Research &amp; Development | VAIDH</span>
      </div>
    );
  }

  return (
    <div
      className={`creator-credit creator-credit-${variant}`}
      role="contentinfo"
      aria-label="Project creator credit"
    >
      <span className="creator-brand">VAIDH</span>
      <span className="creator-divider" aria-hidden="true" />
      <div className="creator-meta">
        <span className="creator-name">MOHENDRA DEY</span>
        <span className="creator-role">Research &amp; Development | VAIDH</span>
      </div>
    </div>
  );
}

import React from 'react';
import { AlertCircle, ArrowLeft, RefreshCw, ShieldAlert, WifiOff } from 'lucide-react';
import { formatApiError, isApiError } from '../api';

interface ServiceStateProps {
  error: unknown;
  onRetry?: () => void;
  onReturnHome?: () => void;
  compact?: boolean;
  label?: string;
}

/**
 * Clean, user-friendly service/API error panel.
 * Guarantees raw HTML, stack traces, or hosting 404 pages are never rendered.
 */
export function ServiceState({ error, onRetry, onReturnHome, compact = false, label }: ServiceStateProps) {
  const info = formatApiError(error);
  const apiErr = isApiError(error) ? error : null;
  const isOffline =
    apiErr?.kind === 'html_response' ||
    apiErr?.kind === 'backend_unreachable' ||
    apiErr?.kind === 'timeout';
  const isRestricted = apiErr?.kind === 'unauthorized';

  const Icon = isRestricted ? ShieldAlert : isOffline ? WifiOff : AlertCircle;
  const toneClass = isRestricted ? 'service-state-restricted' : isOffline ? 'service-state-offline' : 'service-state-err';

  return (
    <div className={`service-state ${toneClass} ${compact ? 'service-state-compact' : ''}`} role="alert">
      <div className="service-state-icon" aria-hidden="true">
        <Icon size={compact ? 18 : 24} />
      </div>
      <div className="service-state-body">
        {label && <div className="service-state-eyebrow mono">{label}</div>}
        <h3 className="service-state-title">{info.title}</h3>
        <p className="service-state-msg">{info.message}</p>
        {info.hint && <p className="service-state-hint">{info.hint}</p>}
        {(onRetry || onReturnHome) && (
          <div className="service-state-actions">
            {onRetry && (
              <button className="btn btn-primary btn-sm" onClick={onRetry}>
                <RefreshCw size={13} /> Retry Request
              </button>
            )}
            {onReturnHome && (
              <button className="btn btn-secondary btn-sm" onClick={onReturnHome}>
                <ArrowLeft size={13} /> Return to Exhibition
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/** Crisp skeleton shimmer loader preventing layout shift during lazy chunk/API fetches. */
export function ViewSkeleton({ title = 'Loading workspace view…' }: { title?: string }) {
  return (
    <div className="skeleton-wrap" aria-busy="true" aria-label={title}>
      <div className="skeleton-line skeleton-title" />
      <div className="skeleton-line skeleton-sub" />
      <div className="skeleton-grid">
        <div className="skeleton-card" />
        <div className="skeleton-card" />
        <div className="skeleton-card" />
      </div>
      <div className="skeleton-panel" />
    </div>
  );
}

interface ErrorBoundaryState {
  hasError: boolean;
}

export class AppErrorBoundary extends React.Component<{ children: React.ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(): void {
    // Intentionally swallow internal render details from user UI.
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="boundary-fallback">
          <div className="boundary-card">
            <div className="band-eyebrow">VAIDH RECOVERY</div>
            <h1 className="ws-title">This view encountered an unexpected interruption.</h1>
            <p className="ws-subtitle" style={{ marginTop: 10 }}>
              No research records or client documents were altered. Reloading the workspace will restore normal operation.
            </p>
            <div className="form-row" style={{ marginTop: 22, marginBottom: 0 }}>
              <button
                className="btn btn-primary btn-sm"
                onClick={() => {
                  this.setState({ hasError: false });
                  window.location.assign('/');
                }}
              >
                <ArrowLeft size={13} /> Return Home
              </button>
              <button className="btn btn-secondary btn-sm" onClick={() => window.location.reload()}>
                <RefreshCw size={13} /> Reload Page
              </button>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

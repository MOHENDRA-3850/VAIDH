import { lazy, Suspense, useCallback, useEffect, useState } from 'react';
import { CLIENTS, ClientContext } from './api';
import { AppErrorBoundary, ViewSkeleton } from './components/ServiceState';

const LandingPage = lazy(() => import('./pages/LandingPage').then((m) => ({ default: m.LandingPage })));
const WorkspacePage = lazy(() => import('./pages/WorkspacePage').then((m) => ({ default: m.WorkspacePage })));

const VALID_TABS = new Set([
  'overview',
  'documents',
  'search',
  'evidence',
  'graph',
  'comparison',
  'claims',
  'meetings',
  'monitor',
]);

function parseRoute(pathname: string): { mode: 'landing' | 'workspace'; tab: string } {
  const clean = pathname.replace(/\/+$/, '') || '/';
  if (clean === '/' || clean === '/landing' || clean === '/exhibition') {
    return { mode: 'landing', tab: 'overview' };
  }
  if (clean === '/workspace' || clean === '/dashboard') {
    return { mode: 'workspace', tab: 'overview' };
  }
  const m = clean.match(/^\/(?:workspace|dashboard)\/([a-z-]+)$/i);
  if (m && VALID_TABS.has(m[1].toLowerCase())) {
    return { mode: 'workspace', tab: m[1].toLowerCase() };
  }
  const direct = clean.slice(1).toLowerCase();
  if (VALID_TABS.has(direct)) {
    return { mode: 'workspace', tab: direct };
  }
  // Safe SPA fallback for unknown paths: render landing cleanly instead of 404 HTML
  return { mode: 'landing', tab: 'overview' };
}

function buildPath(mode: 'landing' | 'workspace', tab: string): string {
  if (mode === 'landing') return '/';
  return `/workspace/${VALID_TABS.has(tab) ? tab : 'overview'}`;
}

export function App() {
  const [route, setRoute] = useState<{ mode: 'landing' | 'workspace'; tab: string }>(() =>
    parseRoute(window.location.pathname)
  );
  const [ctx, setCtx] = useState<ClientContext>(CLIENTS[0]);

  useEffect(() => {
    const onPop = () => {
      setRoute(parseRoute(window.location.pathname));
    };
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const navigate = useCallback((mode: 'landing' | 'workspace', targetTab?: string) => {
    const tab = targetTab && VALID_TABS.has(targetTab) ? targetTab : 'overview';
    const nextPath = buildPath(mode, tab);
    if (window.location.pathname !== nextPath) {
      window.history.pushState({ mode, tab }, '', nextPath);
    }
    setRoute({ mode, tab });
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  const enterWorkspace = useCallback((targetTab?: string) => {
    navigate('workspace', targetTab || 'overview');
  }, [navigate]);

  const handleTabChange = useCallback((nextTab: string) => {
    navigate('workspace', nextTab);
  }, [navigate]);

  const handleReturnIntro = useCallback(() => {
    navigate('landing', 'overview');
  }, [navigate]);

  return (
    <AppErrorBoundary>
      <Suspense
        fallback={
          <div style={{ minHeight: '100svh', background: '#0B161E', padding: '80px 24px' }}>
            <ViewSkeleton title="Loading VAIDH…" />
          </div>
        }
      >
        {route.mode === 'landing' ? (
          <LandingPage onEnterWorkspace={enterWorkspace} />
        ) : (
          <WorkspacePage
            tab={route.tab}
            onTabChange={handleTabChange}
            ctx={ctx}
            onClientChange={setCtx}
            onReturnIntro={handleReturnIntro}
          />
        )}
      </Suspense>
    </AppErrorBoundary>
  );
}

export default App;

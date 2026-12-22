import { lazy, Suspense, useCallback, useRef, useState } from 'react';
import {
  Activity,
  ArrowLeft,
  BookOpenCheck,
  FileText,
  GitCompareArrows,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  Network,
  Scale,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react';
import { CLIENTS, ClientContext } from '../api';
import { VaidhMark } from '../components/VaidhMark';
import { CreatorCredit } from '../components/CreatorCredit';
import { ViewSkeleton } from '../components/ServiceState';

const OverviewView = lazy(() => import('./workspace/OverviewView').then((m) => ({ default: m.OverviewView })));
const DocumentsView = lazy(() => import('./workspace/DocumentsView').then((m) => ({ default: m.DocumentsView })));
const SearchView = lazy(() => import('./workspace/SearchView').then((m) => ({ default: m.SearchView })));
const EvidenceView = lazy(() => import('./workspace/EvidenceView').then((m) => ({ default: m.EvidenceView })));
const GraphView = lazy(() => import('./workspace/GraphView').then((m) => ({ default: m.GraphView })));
const ComparisonView = lazy(() => import('./workspace/ComparisonView').then((m) => ({ default: m.ComparisonView })));
const ClaimsView = lazy(() => import('./workspace/ClaimsView').then((m) => ({ default: m.ClaimsView })));
const MeetingsView = lazy(() => import('./workspace/MeetingsView').then((m) => ({ default: m.MeetingsView })));
const MonitorView = lazy(() => import('./workspace/MonitorView').then((m) => ({ default: m.MonitorView })));

interface WorkspacePageProps {
  tab: string;
  onTabChange: (tab: string) => void;
  ctx: ClientContext;
  onClientChange: (ctx: ClientContext) => void;
  onReturnIntro: () => void;
}

const NAV_GROUPS = ['Workspace', 'Research', 'Verification', 'Dependability'] as const;

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard, group: 'Workspace' },
  { id: 'documents', label: 'Documents', icon: FileText, group: 'Workspace' },
  { id: 'search', label: 'Legal Search', icon: Search, group: 'Research' },
  { id: 'evidence', label: 'Evidence Answers', icon: BookOpenCheck, group: 'Research' },
  { id: 'graph', label: 'Graph Explorer', icon: Network, group: 'Research' },
  { id: 'comparison', label: 'Document Comparison', icon: GitCompareArrows, group: 'Verification' },
  { id: 'claims', label: 'Claim Verification', icon: Scale, group: 'Verification' },
  { id: 'meetings', label: 'Meeting Analysis', icon: MessageSquareText, group: 'Verification' },
  { id: 'monitor', label: 'Security & Monitoring', icon: Activity, group: 'Dependability' },
];

export function WorkspacePage({
  tab,
  onTabChange,
  ctx,
  onClientChange,
  onReturnIntro,
}: WorkspacePageProps) {
  const [lastSearch, setLastSearch] = useState<any>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawerRef = useRef<HTMLDialogElement | null>(null);

  const openDrawer = useCallback(() => {
    drawerRef.current?.showModal();
    setDrawerOpen(true);
  }, []);

  const closeDrawer = useCallback(() => {
    drawerRef.current?.close();
    setDrawerOpen(false);
  }, []);

  const selectTab = useCallback((id: string) => {
    onTabChange(id);
    if (drawerRef.current?.open) {
      drawerRef.current.close();
      setDrawerOpen(false);
    }
  }, [onTabChange]);

  const activeItem = NAV_ITEMS.find((i) => i.id === tab) || NAV_ITEMS[0];

  return (
    <div className="ws-shell">
      <header className="ws-topbar">
        <div className="ws-topbar-left">
          <button
            className="ws-mobile-burger"
            onClick={openDrawer}
            aria-label="Open workspace navigation"
            aria-expanded={drawerOpen}
            aria-controls="ws-mobile-drawer"
          >
            <Menu size={20} />
          </button>
          <button className="brand-btn" onClick={onReturnIntro} title="Return to exhibition landing page">
            <VaidhMark size={26} variant="horizontal" tone="dark" />
          </button>
          <span className="ws-topbar-sep" aria-hidden="true" />
          <span className="ws-topbar-crumb mono">{activeItem.group} / <strong>{activeItem.label}</strong></span>
        </div>

        <div className="ws-topbar-right">
          <label className="mono ws-matter-lbl" htmlFor="matter-switcher">
            ACTIVE MATTER
          </label>
          <select
            id="matter-switcher"
            className="ws-matter-select"
            value={ctx.matterId}
            onChange={(e) => {
              const next = CLIENTS.find((c) => c.matterId === e.target.value) || CLIENTS[0];
              onClientChange(next);
            }}
          >
            {CLIENTS.map((c) => (
              <option key={c.matterId} value={c.matterId}>
                {c.label}
              </option>
            ))}
          </select>
          <button
            className="btn btn-ghost-light btn-sm ws-landing-btn"
            onClick={onReturnIntro}
          >
            <ArrowLeft size={12} /> Exhibition
          </button>
        </div>
      </header>

      {/* Mobile Workspace Navigation Drawer (<dialog>) */}
      <dialog
        id="ws-mobile-drawer"
        ref={drawerRef}
        className="mobile-dialog"
        aria-label="Workspace sections"
        onClick={(e) => {
          if (e.target === drawerRef.current) closeDrawer();
        }}
        onClose={() => setDrawerOpen(false)}
      >
        <div className="mobile-dialog-sheet">
          <div className="mobile-dialog-head">
            <VaidhMark size={26} variant="horizontal" tone="dark" subtitle="Workspace" />
            <button
              className="icon-close-btn"
              onClick={closeDrawer}
              aria-label="Close workspace navigation"
              autoFocus
            >
              <X size={20} />
            </button>
          </div>
          <div className="ws-drawer-groups">
            {NAV_GROUPS.map((group) => (
              <div key={group}>
                <div className="ws-group-label ws-group-label-dark">{group}</div>
                {NAV_ITEMS.filter((it) => it.group === group).map((item) => {
                  const Icon = item.icon;
                  const active = tab === item.id;
                  return (
                    <button
                      key={item.id}
                      className={`ws-drawer-item ${active ? 'active' : ''}`}
                      aria-current={active ? 'page' : undefined}
                      onClick={() => selectTab(item.id)}
                    >
                      <Icon size={16} />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </div>
            ))}
          </div>
          <div className="mobile-dialog-footer">
            <button
              className="btn btn-ghost-light"
              style={{ width: '100%' }}
              onClick={() => {
                closeDrawer();
                onReturnIntro();
              }}
            >
              <ArrowLeft size={14} /> Return to Exhibition
            </button>
          </div>
        </div>
      </dialog>

      <div className="ws-body">
        <nav className="ws-sidebar" aria-label="Workspace navigation">
          <div className="ws-sidebar-context">
            <div className="ws-context-pill">
              <ShieldCheck size={13} />
              <span>Isolated Matter Boundary</span>
            </div>
            <div className="ws-context-name">{ctx.label}</div>
          </div>

          <div className="ws-sidebar-groups">
            {NAV_GROUPS.map((group) => (
              <div key={group} className="ws-nav-group">
                <div className="ws-group-label">{group}</div>
                {NAV_ITEMS.filter((it) => it.group === group).map((item) => {
                  const Icon = item.icon;
                  const active = tab === item.id;
                  return (
                    <button
                      key={item.id}
                      className={`ws-nav-item ${active ? 'active' : ''}`}
                      aria-current={active ? 'page' : undefined}
                      onClick={() => selectTab(item.id)}
                    >
                      <Icon size={15} />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </div>
            ))}
          </div>

          <div className="ws-sidebar-footer mono">
            <div>Corpus: 244 public records</div>
            <div>Local CPU · Zero paid APIs</div>
          </div>
        </nav>

        <main className="ws-main">
          <Suspense fallback={<ViewSkeleton title={`Loading ${activeItem.label}…`} />}>
            {tab === 'overview' && <OverviewView ctx={ctx} onNavigate={selectTab} onReturnHome={onReturnIntro} />}
            {tab === 'documents' && <DocumentsView ctx={ctx} />}
            {tab === 'search' && (
              <SearchView
                ctx={ctx}
                lastSearch={lastSearch}
                onResult={setLastSearch}
                onOpenEvidence={() => selectTab('evidence')}
              />
            )}
            {tab === 'evidence' && (
              <EvidenceView lastSearch={lastSearch} onOpenSearch={() => selectTab('search')} />
            )}
            {tab === 'graph' && <GraphView />}
            {tab === 'comparison' && <ComparisonView ctx={ctx} />}
            {tab === 'claims' && <ClaimsView ctx={ctx} />}
            {tab === 'meetings' && <MeetingsView ctx={ctx} />}
            {tab === 'monitor' && <MonitorView onReturnHome={onReturnIntro} />}
          </Suspense>
          <CreatorCredit variant="workspace" />
        </main>
      </div>

      {/* Bottom compact mobile tab bar for instant thumb access */}
      <nav className="ws-bottom-tabs" aria-label="Quick workspace tabs">
        {[
          { id: 'overview', label: 'Home', icon: LayoutDashboard },
          { id: 'documents', label: 'Docs', icon: FileText },
          { id: 'search', label: 'Search', icon: Search },
          { id: 'graph', label: 'Graph', icon: Network },
          { id: 'comparison', label: 'Diff', icon: GitCompareArrows },
        ].map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              className={`ws-bottom-tab ${active ? 'active' : ''}`}
              aria-current={active ? 'page' : undefined}
              onClick={() => selectTab(item.id)}
            >
              <Icon size={17} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}

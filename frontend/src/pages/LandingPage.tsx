import { useEffect, useRef, useState } from 'react';
import {
  ArrowDown,
  ArrowRight,
  BookOpenCheck,
  GitCompareArrows,
  Menu,
  MessageSquareText,
  Network,
  Pause,
  Play,
  RotateCcw,
  Scale,
  Search,
  ShieldCheck,
  Sparkles,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { VaidhMark } from '../components/VaidhMark';
import { CreatorCredit } from '../components/CreatorCredit';
import { AshokaCornerEmblem } from '../components/AshokaCornerEmblem';
import { IndiaMapExhibit } from '../components/IndiaMapExhibit';
import { AshokaChamberCanvas } from '../components/chambers/AshokaChamberCanvas';
import { InteractiveChamber3D } from '../components/chambers/InteractiveChamber3D';
import {
  QUALITY_PRESETS,
  QualityTier,
  detectDefaultQuality,
} from '../components/experience/assetLoader';

interface LandingPageProps {
  onEnterWorkspace: (tab?: string) => void;
}

const ARCH_METRICS = [
  { label: 'BM25 Sparse (Doc MRR@5)', value: 0.775, note: '244 docs · 6,219 chunks' },
  { label: 'Dense FAISS bge-small-en-v1.5', value: 0.8667, note: '384-d cosine vectors' },
  { label: 'Hybrid RRF k=60 (Doc MRR@5)', value: 0.8167, note: 'Stage 03 baseline · Passage MRR@5 0.4033' },
  { label: 'Hybrid + v3 Reranker (Strict)', value: 0.7333, note: 'Disclosed regression vs Hybrid (0.7833 strict)' },
];

export function LandingPage({ onEnterWorkspace }: LandingPageProps) {
  const mobileDrawerRef = useRef<HTMLDialogElement | null>(null);
  const c1Ref = useRef<HTMLElement | null>(null);
  const c2Ref = useRef<HTMLElement | null>(null);
  const c3Ref = useRef<HTMLElement | null>(null);
  const c4Ref = useRef<HTMLElement | null>(null);

  const [quality, setQuality] = useState<QualityTier>(() => detectDefaultQuality());
  const [paused, setPaused] = useState<boolean>(false);
  const [scrolled, setScrolled] = useState<boolean>(false);
  const [menuOpen, setMenuOpen] = useState<boolean>(false);

  const visRef = useRef({ ashoka: true, court: false, lady: false });
  const [vis, setVis] = useState({ ashoka: true, court: false, lady: false });
  const [activeSlide, setActiveSlide] = useState<'ashoka' | 'court' | 'lady' | 'vaidh'>('ashoka');

  // Forward-only formation triggers (NEVER reverses into disintegration on scroll!)
  const courtVisStateRef = useRef<'hidden' | 'shown'>('hidden');
  const ladyVisStateRef = useRef<'hidden' | 'shown'>('hidden');
  const [courtReplay, setCourtReplay] = useState(0);
  const [ladyReplay, setLadyReplay] = useState(0);

  // Independent Pause/Resume rotation controls beside each 3D sculpture
  const [courtSpinPaused, setCourtSpinPaused] = useState(false);
  const [ladySpinPaused, setLadySpinPaused] = useState(false);

  const [courtReset, setCourtReset] = useState(0);
  const [courtZoom, setCourtZoom] = useState({ delta: 0, tick: 0 });
  const [ladyReset, setLadyReset] = useState(0);
  const [ladyZoom, setLadyZoom] = useState({ delta: 0, tick: 0 });

  // Single rAF-coalesced scroll coordinator:
  //   - Drives continuous --enter-p / --cover-p for silky line-by-line text reveals
  //   - Triggers FORWARD-ONLY formation when Supreme Court or Lady Justice enters
  //     (scrolling DOWN or back UP), NEVER disintegrating on exit!
  useEffect(() => {
    let rafId = 0;

    const clamp01 = (v: number) => Math.max(0, Math.min(1, v));

    const updateScrollChoreography = () => {
      rafId = 0;
      const vh = Math.max(1, window.innerHeight);
      setScrolled(window.scrollY > 36);

      const c1 = c1Ref.current;
      const c2 = c2Ref.current;
      const c3 = c3Ref.current;
      const c4 = c4Ref.current;

      // Compute continuous entry progress [0..1] for each sliding chamber
      const pCourt = c2 ? clamp01((vh - c2.getBoundingClientRect().top) / (vh * 0.92)) : 0;
      const pLady = c3 ? clamp01((vh - c3.getBoundingClientRect().top) / (vh * 0.92)) : 0;
      const pVaidh = c4 ? clamp01((vh - c4.getBoundingClientRect().top) / (vh * 0.88)) : 0;

      // Gently scale/fade outgoing chamber text as the next chamber slides cleanly over it
      const pAshokaOut = clamp01(1 - pCourt * 1.35);
      const pCourtHold = clamp01(Math.min(pCourt, 1 - pLady * 1.35));
      const pLadyHold = clamp01(Math.min(pLady, 1 - pVaidh * 1.35));

      if (c1) {
        c1.style.setProperty('--enter-p', pAshokaOut.toFixed(4));
        c1.style.setProperty('--cover-p', pCourt.toFixed(4));
      }
      if (c2) {
        c2.style.setProperty('--enter-p', pCourtHold.toFixed(4));
        c2.style.setProperty('--cover-p', pLady.toFixed(4));
        // Forward-only formation trigger: fires ONCE on enter from below OR back from above!
        // While covered by Lady Justice (pLady < 0.96), sculpture stays 100% intact.
        if (courtVisStateRef.current === 'hidden' && pCourt > 0.14 && pLady < 0.86) {
          courtVisStateRef.current = 'shown';
          setCourtReplay((n) => n + 1);
        } else if (courtVisStateRef.current === 'shown' && (pCourt <= 0.02 || pLady >= 0.96)) {
          courtVisStateRef.current = 'hidden';
        }
      }
      if (c3) {
        c3.style.setProperty('--enter-p', pLadyHold.toFixed(4));
        c3.style.setProperty('--cover-p', pVaidh.toFixed(4));
        // Forward-only formation trigger: fires ONCE on enter from below OR back from above!
        // While covered by VAIDH Reveal (pVaidh < 0.96), sculpture stays 100% intact.
        if (ladyVisStateRef.current === 'hidden' && pLady > 0.14 && pVaidh < 0.86) {
          ladyVisStateRef.current = 'shown';
          setLadyReplay((n) => n + 1);
        } else if (ladyVisStateRef.current === 'shown' && (pLady <= 0.02 || pVaidh >= 0.96)) {
          ladyVisStateRef.current = 'hidden';
        }
      }
      if (c4) {
        c4.style.setProperty('--enter-p', pVaidh.toFixed(4));
      }

      // Single active slide label for accessibility & pointer-event hygiene
      const refY = vh * 0.50;
      const slides: Array<{ id: 'ashoka' | 'court' | 'lady' | 'vaidh'; el: HTMLElement | null }> = [
        { id: 'vaidh', el: c4 },
        { id: 'lady', el: c3 },
        { id: 'court', el: c2 },
        { id: 'ashoka', el: c1 },
      ];
      let chosen: 'ashoka' | 'court' | 'lady' | 'vaidh' = 'ashoka';
      for (const s of slides) {
        if (!s.el) continue;
        if (s.el.getBoundingClientRect().top <= refY) {
          chosen = s.id;
          break;
        }
      }
      setActiveSlide((prev) => (prev === chosen ? prev : chosen));
    };

    const onScroll = () => {
      if (!rafId) rafId = requestAnimationFrame(updateScrollChoreography);
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    updateScrollChoreography();

    const io = new IntersectionObserver(
      (entries) => {
        let changed = false;
        const next = { ...visRef.current };
        for (const e of entries) {
          const id = e.target.getAttribute('data-chamber');
          if (id === 'ashoka' && next.ashoka !== e.isIntersecting) { next.ashoka = e.isIntersecting; changed = true; }
          if (id === 'court' && next.court !== e.isIntersecting) { next.court = e.isIntersecting; changed = true; }
          if (id === 'lady' && next.lady !== e.isIntersecting) { next.lady = e.isIntersecting; changed = true; }
        }
        if (changed) {
          visRef.current = next;
          setVis(next);
        }
      },
      { threshold: 0.02 }
    );
    [c1Ref.current, c2Ref.current, c3Ref.current].forEach((el) => el && io.observe(el));

    return () => {
      if (rafId) cancelAnimationFrame(rafId);
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
      io.disconnect();
    };
  }, []);

  const skipIntro = () => {
    document.getElementById('chamber-vaidh')?.scrollIntoView({ behavior: 'smooth' });
  };

  const openDrawer = () => {
    mobileDrawerRef.current?.showModal();
    setMenuOpen(true);
  };

  const closeDrawer = () => {
    mobileDrawerRef.current?.close();
    setMenuOpen(false);
  };

  const lowPower = quality === 'LOW';

  return (
    <div className="landing-root">
      {/* Persistent Top Navigation Bar */}
      <header className={`site-nav ${scrolled ? 'site-nav-scrolled' : ''}`}>
        <div className="site-nav-inner">
          <a href="#top" className="brand-link" aria-label="VAIDH Home">
            <VaidhMark size={30} variant="horizontal" tone="dark" />
          </a>

          <nav className="desktop-nav-links" aria-label="Primary navigation">
            <a href="#chamber-court">Supreme Court</a>
            <a href="#chamber-lady">Lady Justice</a>
            <a href="#section-heritage">Heritage</a>
            <a href="#section-atlas">India Atlas</a>
            <a href="#section-retrieval">Retrieval</a>
          </nav>

          <div className="site-nav-actions">
            <button className="btn-skip" onClick={skipIntro}>
              Skip Intro
            </button>
            <button className="btn btn-peacock btn-sm" onClick={() => onEnterWorkspace('overview')}>
              Enter Workspace
            </button>
            <button
              className="mobile-menu-trigger"
              onClick={openDrawer}
              aria-label="Open navigation menu"
              aria-expanded={menuOpen}
              aria-controls="mobile-nav-drawer"
            >
              <Menu size={20} />
            </button>
          </div>
        </div>
      </header>

      {/* Native accessible mobile <dialog> navigation drawer */}
      <dialog
        id="mobile-nav-drawer"
        ref={mobileDrawerRef}
        className="mobile-dialog"
        aria-label="Navigation menu"
        onClick={(e) => {
          if (e.target === mobileDrawerRef.current) closeDrawer();
        }}
        onClose={() => setMenuOpen(false)}
      >
        <div className="mobile-dialog-sheet">
          <div className="mobile-dialog-head">
            <VaidhMark size={26} variant="horizontal" tone="dark" />
            <button
              className="icon-close-btn"
              onClick={closeDrawer}
              aria-label="Close navigation menu"
              autoFocus
            >
              <X size={20} />
            </button>
          </div>
          <nav className="mobile-dialog-links" aria-label="Mobile navigation">
            <a href="#top" onClick={closeDrawer}>Ashoka Lion Capital</a>
            <a href="#chamber-court" onClick={closeDrawer}>Supreme Court of India</a>
            <a href="#chamber-lady" onClick={closeDrawer}>Lady Justice</a>
            <a href="#chamber-vaidh" onClick={closeDrawer}>VAIDH Platform</a>
            <a href="#section-heritage" onClick={closeDrawer}>Indian Judicial Heritage</a>
            <a href="#section-atlas" onClick={closeDrawer}>Interactive India Atlas</a>
            <a href="#section-retrieval" onClick={closeDrawer}>Retrieval Intelligence</a>
            <a href="#section-graph" onClick={closeDrawer}>GraphRAG Explorer</a>
            <a href="#section-security" onClick={closeDrawer}>Security &amp; Privacy</a>
          </nav>
          <div className="mobile-dialog-footer">
            <button
              className="btn btn-peacock"
              style={{ width: '100%' }}
              onClick={() => {
                closeDrawer();
                onEnterWorkspace('overview');
              }}
            >
              Enter VAIDH Workspace <ArrowRight size={15} />
            </button>
            <button
              className="btn btn-ghost-light"
              style={{ width: '100%' }}
              onClick={() => {
                closeDrawer();
                skipIntro();
              }}
            >
              Jump to VAIDH Reveal
            </button>
          </div>
        </div>
      </dialog>

      {/* ============================================================
          CINEMATIC LAYERED MULTI-SCENE EXHIBITION (4 ARCHITECTURAL CHAMBERS)
          Each panel smoothly slides up over the previous chamber.
          ============================================================ */}
      <div id="top" className="chambers-stack">
        {/* CHAMBER 1 — ASHOKA LION CAPITAL (INTACT 2D DOT-ART, OPENING SCREEN) */}
        <section
          ref={c1Ref}
          data-chamber="ashoka"
          className={`chamber chamber-ashoka ${activeSlide === 'ashoka' ? 'slide-active' : 'slide-inactive'}`}
          aria-label="Ashoka Lion Capital heritage opening scene"
        >
          <div className="chamber-atmosphere chamber-atmo-ashoka" aria-hidden="true" />
          <div className="chamber-inner chamber-split">
            <div className="chamber-copy">
              <div className="chamber-eyebrow mono reveal-line rl-1">INDIAN CONSTITUTIONAL HERITAGE</div>
              <h1 className="chamber-headline reveal-line rl-2">
                Foundations of Justice, Rendered in Light.
              </h1>
              <p className="chamber-sub reveal-line rl-3">
                A serene 2D point-cloud illustration of the Sarnath Lion Capital generated from a
                clean public-domain vector source — remaining respectfully intact throughout the
                exhibition.
              </p>
              <div className="cinema-cta-row reveal-line rl-4">
                <a className="btn btn-peacock" href="#chamber-court">
                  Begin Exhibition <ArrowDown size={15} />
                </a>
                <button className="btn btn-ghost-light" onClick={() => onEnterWorkspace('overview')}>
                  Enter Workspace
                </button>
              </div>
              <div className="chamber-controls-inline">
                <div className="quality-group" role="group" aria-label="Point-cloud quality">
                  {(['HIGH', 'BALANCED', 'LOW'] as QualityTier[]).map((t) => (
                    <button
                      key={t}
                      className={`quality-btn ${quality === t ? 'active' : ''}`}
                      onClick={() => setQuality(t)}
                      title={QUALITY_PRESETS[t].description}
                    >
                      {QUALITY_PRESETS[t].label}
                    </button>
                  ))}
                </div>
                <button
                  className="pause-btn"
                  onClick={() => setPaused((v) => !v)}
                  aria-label={paused ? 'Play ambient illumination' : 'Pause ambient illumination'}
                >
                  {paused ? <Play size={13} /> : <Pause size={13} />}
                  <span>{paused ? 'Play' : 'Pause'}</span>
                </button>
              </div>
              <p className="chamber-disclosure mono">
                Educational heritage visual only · Zero motto or government wording · Not affiliated
                with the Government of India or Supreme Court.
              </p>
            </div>

            <div className="chamber-stage chamber-stage-ashoka">
              <AshokaChamberCanvas visible={vis.ashoka} paused={paused} lowPower={lowPower} />
            </div>
          </div>
        </section>

        {/* CHAMBER 2 — THE SUPREME COURT OF INDIA (SLIDES OVER CHAMBER 1) */}
        <section
          id="chamber-court"
          ref={c2Ref}
          data-chamber="court"
          className={`chamber chamber-court ${activeSlide === 'court' ? 'slide-active' : 'slide-inactive'}`}
          aria-label="Supreme Court of India interactive 3D architecture"
        >
          <div className="chamber-atmosphere chamber-atmo-court" aria-hidden="true" />
          <div className="chamber-inner chamber-split chamber-split-reverse-mobile">
            <div className="chamber-stage chamber-stage-3d">
              <InteractiveChamber3D
                kind="court"
                quality={quality}
                visible={vis.court}
                paused={paused || courtSpinPaused}
                replayTick={courtReplay}
                resetTick={courtReset}
                zoomDelta={courtZoom}
              />
              <button
                type="button"
                className="stage-spin-toggle"
                onClick={() => setCourtSpinPaused((v) => !v)}
                aria-pressed={courtSpinPaused}
                aria-label={courtSpinPaused ? 'Resume Supreme Court rotation' : 'Pause Supreme Court rotation'}
                title={courtSpinPaused ? 'Resume automatic rotation' : 'Pause automatic rotation'}
              >
                {courtSpinPaused ? <Play size={11} /> : <Pause size={11} />}
                <span>{courtSpinPaused ? 'Resume' : 'Pause'}</span>
              </button>
            </div>

            <div className="chamber-copy chamber-copy-glass">
              <div className="chamber-eyebrow mono reveal-line rl-1">ARCHITECTURAL AUTHORITY</div>
              <h2 className="chamber-headline-sm reveal-line rl-2">The Supreme Court of India</h2>
              <p className="chamber-sub reveal-line rl-3">
                Dense surface-sampled points assemble the central dome, semicircular colonnade,
                pilasters, chhatris, and ceremonial steps directly in 3D space. Drag to explore the
                monument from any angle.
              </p>

              <div className="orbit-hint-bar reveal-line rl-4" role="group" aria-label="Supreme Court 3D controls">
                <span className="orbit-hint-label mono">INTERACT · DRAG TO ROTATE</span>
                <button
                  className="orbit-ctrl-btn"
                  onClick={() => setCourtZoom((z) => ({ delta: -0.14, tick: z.tick + 1 }))}
                  aria-label="Zoom in Supreme Court"
                >
                  <ZoomIn size={13} />
                </button>
                <button
                  className="orbit-ctrl-btn"
                  onClick={() => setCourtZoom((z) => ({ delta: 0.14, tick: z.tick + 1 }))}
                  aria-label="Zoom out Supreme Court"
                >
                  <ZoomOut size={13} />
                </button>
                <button
                  className="orbit-ctrl-btn"
                  onClick={() => setCourtReset((t) => t + 1)}
                  aria-label="Reset Supreme Court view"
                >
                  <RotateCcw size={13} /> Reset
                </button>
              </div>

              <figure className="chamber-ref-feature">
                <div className="chamber-ref-media chamber-ref-landscape">
                  <img
                    src="/assets/courts/supreme-court-hero-cropped.webp"
                    alt="Supreme Court of India reference photograph"
                    loading="lazy"
                    style={{ objectPosition: '58% 36%' }}
                  />
                </div>
                <figcaption className="chamber-ref-caption">
                  <span className="chamber-ref-label mono">ARCHITECTURAL REFERENCE</span>
                  <strong>Supreme Court of India</strong>
                  <span className="chamber-ref-credit mono">Photo · Pinakpani · CC BY-SA 4.0</span>
                </figcaption>
              </figure>
            </div>
          </div>
        </section>

        {/* CHAMBER 3 — LADY JUSTICE (SLIDES OVER CHAMBER 2) */}
        <section
          id="chamber-lady"
          ref={c3Ref}
          data-chamber="lady"
          className={`chamber chamber-lady ${activeSlide === 'lady' ? 'slide-active' : 'slide-inactive'}`}
          aria-label="Lady Justice interactive 3D sculpture"
        >
          <div className="chamber-atmosphere chamber-atmo-lady" aria-hidden="true" />
          <div className="chamber-inner chamber-split">
            <div className="chamber-copy chamber-copy-glass">
              <div className="chamber-eyebrow mono reveal-line rl-1">IMPARTIALITY &amp; EVIDENCE</div>
              <h2 className="chamber-headline-sm reveal-line rl-2">Lady Justice</h2>
              <p className="chamber-sub reveal-line rl-3">
                Balanced twin scales, draped classical robes, and an upright double-edged sword —
                echoing VAIDH&rsquo;s commitment to weighing every claim strictly against verifiable,
                source-linked evidence.
              </p>

              <div className="orbit-hint-bar reveal-line rl-4" role="group" aria-label="Lady Justice 3D controls">
                <span className="orbit-hint-label mono">INTERACT · DRAG TO ROTATE</span>
                <button
                  className="orbit-ctrl-btn"
                  onClick={() => setLadyZoom((z) => ({ delta: -0.14, tick: z.tick + 1 }))}
                  aria-label="Zoom in Lady Justice"
                >
                  <ZoomIn size={13} />
                </button>
                <button
                  className="orbit-ctrl-btn"
                  onClick={() => setLadyZoom((z) => ({ delta: 0.14, tick: z.tick + 1 }))}
                  aria-label="Zoom out Lady Justice"
                >
                  <ZoomOut size={13} />
                </button>
                <button
                  className="orbit-ctrl-btn"
                  onClick={() => setLadyReset((t) => t + 1)}
                  aria-label="Reset Lady Justice view"
                >
                  <RotateCcw size={13} /> Reset
                </button>
              </div>

              <figure className="chamber-ref-feature">
                <div className="chamber-ref-media chamber-ref-portrait">
                  <img
                    src="/assets/justice/lady-justice-detail.webp"
                    alt="Sculpture of Lady Justice reference"
                    loading="lazy"
                    style={{ objectPosition: '50% 18%' }}
                  />
                </div>
                <figcaption className="chamber-ref-caption">
                  <span className="chamber-ref-label mono">SCULPTURAL REFERENCE</span>
                  <strong>Lady Justice (Justicia)</strong>
                  <span className="chamber-ref-credit mono">Photo · iMahesh · CC BY-SA 4.0</span>
                </figcaption>
              </figure>
            </div>

            <div className="chamber-stage chamber-stage-3d">
              <InteractiveChamber3D
                kind="lady"
                quality={quality}
                visible={vis.lady}
                paused={paused || ladySpinPaused}
                replayTick={ladyReplay}
                resetTick={ladyReset}
                zoomDelta={ladyZoom}
              />
              <button
                type="button"
                className="stage-spin-toggle"
                onClick={() => setLadySpinPaused((v) => !v)}
                aria-pressed={ladySpinPaused}
                aria-label={ladySpinPaused ? 'Resume Lady Justice rotation' : 'Pause Lady Justice rotation'}
                title={ladySpinPaused ? 'Resume automatic rotation' : 'Pause automatic rotation'}
              >
                {ladySpinPaused ? <Play size={11} /> : <Pause size={11} />}
                <span>{ladySpinPaused ? 'Resume' : 'Pause'}</span>
              </button>
            </div>
          </div>
        </section>

        {/* CHAMBER 4 — THE VAIDH REVEAL (ARCHITECTURAL GATEWAY TO WORKSPACE) */}
        <section
          id="chamber-vaidh"
          ref={c4Ref}
          className={`chamber chamber-vaidh ${activeSlide === 'vaidh' ? 'slide-active' : 'slide-inactive'}`}
          aria-label="VAIDH legal technology platform reveal"
        >
          <div className="chamber-atmosphere chamber-atmo-vaidh" aria-hidden="true" />
          <div className="vaidh-reveal-shell">
            <div className="reveal-line rl-1">
              <VaidhMark
                size={76}
                variant="stacked"
                tone="dark"
                subtitle="Legal Research · Evidence Analysis · Applied AI"
                animate
              />
            </div>
            <h2 className="vaidh-reveal-title reveal-line rl-2">
              Intelligence for Justice. Evidence for Truth.
            </h2>
            <p className="vaidh-reveal-sub reveal-line rl-3">
              The exhibition opens directly into a live, privacy-preserving, CPU-first legal
              research workspace backed by 244 public records, GraphRAG provenance, claim checking,
              and client-isolated matter governance.
            </p>

            <div className="vaidh-portal-grid reveal-line rl-4">
              <button className="portal-tile" onClick={() => onEnterWorkspace('overview')}>
                <Sparkles size={18} />
                <strong>Workspace Overview</strong>
                <span>Live metrics &amp; system integrity</span>
              </button>
              <button className="portal-tile" onClick={() => onEnterWorkspace('search')}>
                <Search size={18} />
                <strong>Legal Search</strong>
                <span>BM25, Dense, Hybrid &amp; Reranker</span>
              </button>
              <button className="portal-tile" onClick={() => onEnterWorkspace('comparison')}>
                <GitCompareArrows size={18} />
                <strong>Evidence Comparison</strong>
                <span>Petition vs response v1 &amp; v2</span>
              </button>
              <button className="portal-tile" onClick={() => onEnterWorkspace('claims')}>
                <Scale size={18} />
                <strong>Claim Verification</strong>
                <span>C01–C09 content-based verdicts</span>
              </button>
              <button className="portal-tile" onClick={() => onEnterWorkspace('graph')}>
                <Network size={18} />
                <strong>GraphRAG Explorer</strong>
                <span>80 nodes · 108 verified edges</span>
              </button>
              <button className="portal-tile" onClick={() => onEnterWorkspace('meetings')}>
                <MessageSquareText size={18} />
                <strong>Meeting Analysis</strong>
                <span>12-class role classifier &amp; minutes</span>
              </button>
            </div>

            <div className="cinema-cta-row" style={{ justifyContent: 'center' }}>
              <button className="btn btn-peacock" onClick={() => onEnterWorkspace('overview')}>
                Enter VAIDH Workspace <ArrowRight size={15} />
              </button>
              <a className="btn btn-ghost-light" href="#section-heritage">
                Explore Heritage Gallery
              </a>
            </div>
          </div>
        </section>
      </div>

      {/* ============================================================
          INDIAN JUDICIAL HERITAGE — 12-COLUMN EDITORIAL GRID
          ============================================================ */}
      <section id="section-heritage" className="band band-ivory">
        <div className="band-inner">
          <div className="band-header">
            <div>
              <div className="band-eyebrow">Indian Judicial Heritage</div>
              <h2 className="band-title">Rooted in Constitutional Craft, Engineered for Verification</h2>
            </div>
            <p className="band-lead">
              Every visual plate below is an authenticated local photograph — preserving architectural
              dignity without distorting national emblems or implying official government endorsement.
            </p>
          </div>

          <div className="heritage-grid-12">
            <figure className="heritage-card heritage-span-7 heritage-row-1">
              <div className="heritage-media">
                <picture>
                  <source srcSet="/assets/courts/supreme-court-dome-sky.webp" type="image/webp" />
                  <img
                    src="/assets/courts/supreme-court-dome-sky.jpg"
                    alt="Supreme Court of India central dome against open sky"
                    loading="lazy"
                    decoding="async"
                    style={{ objectPosition: '62% 36%' }}
                  />
                </picture>
              </div>
              <figcaption>
                <span className="mono">Supreme Court of India</span>
                <strong>Indo-British architectural symmetry informing VAIDH&rsquo;s calm visual rhythm.</strong>
              </figcaption>
            </figure>

            <figure className="heritage-card heritage-span-5 heritage-row-1">
              <div className="heritage-media">
                <picture>
                  <source srcSet="/assets/heritage/ashoka-lion-capital-exhibit.webp" type="image/webp" />
                  <img
                    src="/assets/heritage/ashoka-lion-capital-exhibit.jpg"
                    alt="Complete Sarnath Lion Capital of Ashoka at Sarnath Museum"
                    loading="lazy"
                    decoding="async"
                    style={{ objectPosition: '50% 42%' }}
                  />
                </picture>
              </div>
              <figcaption>
                <span className="mono">Sarnath Lion Capital · Heritage</span>
                <strong>Original museum photograph — framed respectfully, never altered.</strong>
              </figcaption>
            </figure>

            <figure className="heritage-card heritage-span-4 heritage-row-2">
              <div className="heritage-media">
                <picture>
                  <source srcSet="/assets/backgrounds/constitution-of-india.webp" type="image/webp" />
                  <img
                    src="/assets/backgrounds/constitution-of-india.jpg"
                    alt="Illuminated Preamble of the Constitution of India"
                    loading="lazy"
                    decoding="async"
                    style={{ objectPosition: '50% 18%' }}
                  />
                </picture>
              </div>
              <figcaption>
                <span className="mono">Constitution of India · Public Domain</span>
                <strong>Calligraphic illumination reminding us that legal AI serves written law.</strong>
              </figcaption>
            </figure>

            <figure className="heritage-card heritage-span-4 heritage-row-2">
              <div className="heritage-media">
                <picture>
                  <source srcSet="/assets/justice/lady-justice-statue.webp" type="image/webp" />
                  <img
                    src="/assets/justice/lady-justice-statue.jpg"
                    alt="Sculpture of Lady Justice holding scales and sword"
                    loading="lazy"
                    decoding="async"
                    style={{ objectPosition: '50% 24%' }}
                  />
                </picture>
              </div>
              <figcaption>
                <span className="mono">Lady Justice · Fountain of Justice</span>
                <strong>Bronze symbol of impartiality balancing every claim against verifiable proof.</strong>
              </figcaption>
            </figure>

            <figure className="heritage-card heritage-span-4 heritage-row-2">
              <div className="heritage-media">
                <picture>
                  <source srcSet="/assets/backgrounds/law-library-interior.webp" type="image/webp" />
                  <img
                    src="/assets/backgrounds/law-library-interior.jpg"
                    alt="Classical law library reading room with wooden bookshelves"
                    loading="lazy"
                    decoding="async"
                    style={{ objectPosition: '50% 42%' }}
                    onError={(e) => {
                      const img = e.currentTarget;
                      if (!img.src.includes('supreme-court-interior.jpg')) {
                        img.src = '/assets/courts/supreme-court-interior.jpg';
                      }
                    }}
                  />
                </picture>
              </div>
              <figcaption>
                <span className="mono">Legal Research Archive</span>
                <strong>From printed reporters to 6,219 indexed passages with exact character offsets.</strong>
              </figcaption>
            </figure>
          </div>
        </div>
      </section>

      {/* INTERACTIVE INDIA ATLAS */}
      <section id="section-atlas" className="band band-midnight">
        <div className="band-inner">
          <div className="band-header band-header-dark">
            <div>
              <div className="band-eyebrow eyebrow-peacock-light">Geographic Context</div>
              <h2 className="band-title" style={{ color: 'var(--ivory)' }}>
                Interactive Map of India — High Court Jurisdictions
              </h2>
            </div>
            <p className="band-lead" style={{ color: 'rgba(242,238,229,0.78)' }}>
              Built from an accurate Wikimedia Commons vector outline (34 mainland states &amp; UTs).
              Active selections highlight in VAIDH&rsquo;s signature Peacock Green.
            </p>
          </div>
          <IndiaMapExhibit />
        </div>
      </section>

      {/* TECHNOLOGY OVERVIEW */}
      <section id="section-tech" className="band band-white">
        <div className="band-inner">
          <div className="band-header">
            <div>
              <div className="band-eyebrow">Technology Overview</div>
              <h2 className="band-title">Eight Tested Engineering Stages, Zero Paid APIs</h2>
            </div>
            <p className="band-lead">
              Every retrieval score, graph edge, claim verdict, and meeting-role prediction executes
              locally inside a strict privacy boundary with verifiable SHA-256 provenance.
            </p>
          </div>

          <div className="kpi-strip">
            <div className="kpi-card">
              <div className="kpi-val">244</div>
              <div className="kpi-lbl">Legal Records</div>
              <div className="kpi-sub">1,000,000 words · 6,219 chunks</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-val">80 / 108</div>
              <div className="kpi-lbl">GraphRAG Public</div>
              <div className="kpi-sub">nodes / verified edges · 0 private</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-val">65</div>
              <div className="kpi-lbl">Human-Reviewed</div>
              <div className="kpi-sub">Stage 05 v3 binary pairs</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-val">100%</div>
              <div className="kpi-lbl">Claim Accuracy</div>
              <div className="kpi-sub">C01–C09 (9/9) · 0.0% FAR</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-val">0.7349</div>
              <div className="kpi-lbl">Meeting Macro-F1</div>
              <div className="kpi-sub">12-class contextual MiniLM</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-val">−28.0%</div>
              <div className="kpi-lbl">Latency Cut</div>
              <div className="kpi-sub">T5-03 ScopedQueryCache</div>
            </div>
          </div>
        </div>
      </section>

      {/* RETRIEVAL INTELLIGENCE */}
      <section id="section-retrieval" className="band band-ivory">
        <div className="band-inner split-showcase">
          <div>
            <div className="band-eyebrow">Retrieval Intelligence</div>
            <h2 className="band-title">Sparse, Dense &amp; Hybrid RRF Over One Million Words</h2>
            <p className="band-lead">
              BM25 preserves exact statutory citations like <em>Section 74</em> while{' '}
              <code className="inline-code">BAAI/bge-small-en-v1.5</code> FAISS vectors capture
              semantic intent. Reciprocal Rank Fusion (<code className="inline-code">k=60</code>)
              unifies both transparently — and we publish our Stage 05 v3 reranker regression honestly.
            </p>
            <div className="metric-bars-stack">
              {ARCH_METRICS.map((m) => (
                <div key={m.label} className="metric-bar-row">
                  <div className="metric-bar-head">
                    <span>{m.label}</span>
                    <strong className="mono">{m.value.toFixed(4)}</strong>
                  </div>
                  <div className="perf-bar-track">
                    <div
                      className="perf-bar-fill"
                      style={{ width: `${Math.round(m.value * 100)}%` }}
                    />
                  </div>
                  <span className="mono metric-bar-note">{m.note}</span>
                </div>
              ))}
            </div>
            <button
              className="btn btn-peacock"
              style={{ marginTop: 22 }}
              onClick={() => onEnterWorkspace('search')}
            >
              <Search size={15} /> Open Legal Search
            </button>
          </div>

          <div className="showcase-card showcase-photo-panel">
            <picture>
              <source srcSet="/assets/courts/supreme-court-interior.webp" type="image/webp" />
              <img
                src="/assets/courts/supreme-court-interior.jpg"
                alt="Supreme Court of India interior corridor architecture"
                loading="lazy"
              />
            </picture>
            <div className="showcase-overlay-card">
              <span className="badge badge-peacock">T5-03 OPTIMIZED</span>
              <h3>98.39 ms → 70.81 ms</h3>
              <p>
                Warm Hybrid RRF query latency across Q01–Q10 with client- &amp; version-scoped
                LRU caching and <strong>10/10 exact top-5 parity</strong>.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* EVIDENCE & GRAPHRAG */}
      <section id="section-graph" className="band band-midnight">
        <div className="band-inner split-showcase">
          <div>
            <div className="band-eyebrow eyebrow-peacock-light">Public GraphRAG</div>
            <h2 className="band-title" style={{ color: 'var(--ivory)' }}>
              MultiDiGraph Reasoning Grounded in Verified Edges
            </h2>
            <p className="band-lead" style={{ color: 'rgba(242,238,229,0.78)' }}>
              13 public authorities form a traceable NetworkX knowledge graph with 80 entities and
              108 quote-backed relationships — strictly excluding private Client A and Client B
              matter files.
            </p>
            <div className="badge-row" style={{ marginBottom: 20 }}>
              <span className="badge badge-peacock-dark">80 Nodes</span>
              <span className="badge badge-peacock-dark">108 Verified Edges</span>
              <span className="badge badge-peacock-dark">Exact Source Quotes</span>
            </div>
            <button className="btn btn-peacock" onClick={() => onEnterWorkspace('graph')}>
              <Network size={15} /> Explore GraphRAG
            </button>
          </div>

          <div className="graph-preview-card" aria-hidden="true">
            <svg viewBox="0 0 420 280" className="graph-preview-svg">
              <line x1="210" y1="140" x2="88" y2="66" stroke="#2C9E9E" strokeWidth="1.5" opacity="0.7" />
              <line x1="210" y1="140" x2="334" y2="72" stroke="#2C9E9E" strokeWidth="1.5" opacity="0.7" />
              <line x1="210" y1="140" x2="94" y2="218" stroke="#C5A27A" strokeWidth="1.5" opacity="0.65" />
              <line x1="210" y1="140" x2="332" y2="212" stroke="#C5A27A" strokeWidth="1.5" opacity="0.65" />
              <circle cx="210" cy="140" r="28" fill="#176B6B" stroke="#9CE0DC" strokeWidth="2" />
              <text x="210" y="144" textAnchor="middle" fill="#F2EEE5" fontSize="11" fontWeight="600">Sec. 74</text>
              <circle cx="88" cy="66" r="18" fill="#111C2D" stroke="#2C9E9E" strokeWidth="2" />
              <text x="88" y="70" textAnchor="middle" fill="#F2EEE5" fontSize="8.5">Fateh</text>
              <circle cx="334" cy="72" r="18" fill="#111C2D" stroke="#2C9E9E" strokeWidth="2" />
              <text x="334" y="76" textAnchor="middle" fill="#F2EEE5" fontSize="8.5">Maula</text>
              <circle cx="94" cy="218" r="18" fill="#111C2D" stroke="#C5A27A" strokeWidth="2" />
              <text x="94" y="222" textAnchor="middle" fill="#F2EEE5" fontSize="8.5">Contract</text>
              <circle cx="332" cy="212" r="18" fill="#111C2D" stroke="#B8654D" strokeWidth="2" />
              <text x="332" y="216" textAnchor="middle" fill="#F2EEE5" fontSize="8.5">Penalty</text>
            </svg>
          </div>
        </div>
      </section>

      {/* COMPARISON, MEETINGS & SECURITY */}
      <section id="section-security" className="band band-ivory">
        <div className="band-inner two-feature-grid" style={{ marginBottom: 24 }}>
          <article className="feature-slab">
            <div className="feature-icon-wrap"><GitCompareArrows size={20} /></div>
            <div className="band-eyebrow">Document Comparison</div>
            <h3>Side-by-Side Petition, v1 &amp; v2 Diffing</h3>
            <p>
              Separates party assertions from judicial findings while tracking revision switches
              between <code className="inline-code">response_v1.pdf</code> and{' '}
              <code className="inline-code">response_v2.pdf</code> with counterfactual checks.
            </p>
            <div className="feature-actions">
              <button className="btn btn-peacock btn-sm" onClick={() => onEnterWorkspace('comparison')}>Compare Revisions</button>
              <button className="btn btn-outline-peacock btn-sm" onClick={() => onEnterWorkspace('evidence')}>
                <BookOpenCheck size={13} /> Evidence Answers
              </button>
            </div>
          </article>

          <article className="feature-slab">
            <div className="feature-icon-wrap"><MessageSquareText size={20} /></div>
            <div className="band-eyebrow">Meeting Analysis</div>
            <h3>12-Class Semantic Role Classification</h3>
            <p>
              Fine-tuned contextual <code className="inline-code">ms-marco-MiniLM-L-6-v2</code>{' '}
              distinguishes authorised decisions, unapproved proposals, action items, and missing
              deadlines inside Client A&rsquo;s protected transcripts.
            </p>
            <div className="feature-actions">
              <button className="btn btn-peacock btn-sm" onClick={() => onEnterWorkspace('meetings')}>Open Meeting Minutes</button>
            </div>
          </article>
        </div>

        <div className="band-inner security-pillars">
          <div className="security-pillar">
            <ShieldCheck size={22} className="icon-peacock" />
            <h3>12 / 12 Isolation Tests</h3>
            <p>Uniform sanitized 403 errors eliminate cross-client document existence oracles.</p>
          </div>
          <div className="security-pillar">
            <Sparkles size={22} className="icon-peacock" />
            <h3>10 / 10 Revision Audits</h3>
            <p>Optimistic concurrency locking preserves immutable historical versions forever.</p>
          </div>
          <div className="security-pillar">
            <Scale size={22} className="icon-peacock" />
            <h3>12 Fault Injections</h3>
            <p>5 graceful degraded recoveries + 7 typed failures. Zero silent corruptions.</p>
          </div>
        </div>
      </section>

      {/* EDITORIAL FOOTER */}
      <footer className="site-footer">
        <div className="footer-inner">
          <div className="footer-brand">
            <VaidhMark size={32} variant="horizontal" tone="dark" />
            <p style={{ marginTop: 14 }}>
              Independent applied AI legal research assistant prototype. Not affiliated with,
              endorsed by, or operating as the Supreme Court of India or any government authority.
            </p>
          </div>
          <div className="footer-cols">
            <div>
              <h4>Visual Sources &amp; Licenses</h4>
              <ul>
                <li>Ashoka 2D Dot Art: Wikimedia Commons <span className="mono">File:Emblem_of_India.svg</span> (Public Domain; motto excluded)</li>
                <li>Supreme Court photos: Pinakpani (Wikimedia Commons, CC BY-SA 4.0)</li>
                <li>Reading Room: Library of Congress, Main Reading Room (Wikimedia Commons)</li>
                <li>Lady Justice: iMahesh &amp; Paul Colin Hennig (CC BY-SA 4.0)</li>
                <li>Constitution Preamble: Public Domain · India Map: Saravask &amp; KCVelaga (CC BY-SA 4.0)</li>
              </ul>
            </div>
            <div>
              <h4>Identity &amp; Engineering Note</h4>
              <ul>
                <li>Supreme Court &amp; Lady Justice 3D point clouds are multi-part Three.js geometries sampled via MeshSurfaceSampler.</li>
                <li>Ashoka Lion Capital remains intact as an un-rotated 2D heritage dot-art visual.</li>
                <li>AI-assisted engineering tools were used alongside human project research &amp; direction.</li>
              </ul>
            </div>
          </div>
        </div>
        <CreatorCredit variant="landing" />
        <div className="footer-bottom mono">
          VAIDH · Architectural Keystone Brand Edition · Local CPU-First Stack · Zero Paid APIs
        </div>
      </footer>

      {/* Refined Ashoka Lion Capital heritage insignia in upper-right corner */}
      <AshokaCornerEmblem />

      {/* Shared Persistent Bottom Authorship Rail visible across EVERY layered scene */}
      <CreatorCredit variant="rail" />
    </div>
  );
}

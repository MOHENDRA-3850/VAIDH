/**
 * VAIDH Refinement QA Script — Single-Pass Morphing, Ashoka 3D Point Cloud,
 * 12-Column Heritage Grid (1440/1280/768/390), Decorative Number Audit &
 * Permanent Global CreatorCredit Verification Across Every Route.
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('artifacts/stage09/refinement_screenshots');
const OUT_JSON = path.resolve('artifacts/stage09/refinement_qa.json');

fs.mkdirSync(OUT_DIR, { recursive: true });

async function settle(page, ms = 500) {
  await page.waitForTimeout(ms);
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
}

async function snap(page, p) {
  await page.evaluate((v) => {
    window.scrollTo({ top: 0, behavior: 'instant' });
    if (window.__vaidhSetCinemaProgress) window.__vaidhSetCinemaProgress(v);
  }, p);
  await settle(page, 460);
}

async function checkCredit(page, routeLabel) {
  return page.evaluate((label) => {
    const el = document.querySelector('.creator-credit');
    if (!el) return { route: label, found: false };
    const text = el.textContent || '';
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return {
      route: label,
      found: true,
      hasName: text.includes('MOHENDRA DEY'),
      hasRole: text.includes('PROJECT CREATOR & RESEARCH LEAD'),
      position: style.position,
      isFixed: style.position === 'fixed',
      bottomBelowTop: rect.bottom > 0,
      height: Math.round(rect.height),
    };
  }, routeLabel);
}

async function main() {
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--use-gl=angle',
      '--use-angle=swiftshader-webgl',
      '--enable-unsafe-swiftshader',
      '--ignore-gpu-blocklist',
    ],
  });

  const qa = {
    timestamp: new Date().toISOString(),
    screenshots: [],
    particleSequence: [],
    gridAudits: [],
    creditChecks: [],
    decorativeNumberLeaks: [],
    backwardScrollCheck: {},
    consoleErrors: [],
    pageErrors: [],
  };

  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('console', (m) => { if (m.type() === 'error') qa.consoleErrors.push(m.text()); });
    page.on('pageerror', (e) => qa.pageErrors.push(String(e)));

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await settle(page, 1000);

    const shot = async (name) => {
      await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: false });
      qa.screenshots.push(name);
      console.log('SHOT:', name);
    };

    // 1. All 10 Particle Stages (single-pass monotonic sequence!)
    const stages = [
      [0.00, '01_initial_particles.png', 'Initial particle state'],
      [0.09, '02_court_formation.png', 'Supreme Court formation'],
      [0.23, '03_court_complete.png', 'Supreme Court complete hold'],
      [0.39, '04_court_disintegration.png', 'Supreme Court disintegration'],
      [0.50, '05_lady_justice_formation.png', 'Lady Justice formation'],
      [0.61, '06_lady_justice_complete.png', 'Lady Justice complete hold'],
      [0.71, '07_lady_justice_disintegration.png', 'Lady Justice disintegration'],
      [0.79, '08_ashoka_formation.png', 'Ashoka Lion Capital formation'],
      [0.87, '09_ashoka_complete.png', 'Ashoka Lion Capital complete hold'],
      [0.98, '10_vaidh_reveal.png', 'VAIDH final reveal'],
    ];
    for (const [p, fname, label] of stages) {
      await snap(page, p);
      await shot(fname);
      qa.particleSequence.push({ progress: p, file: fname, label });
    }

    // 2. Verify reverse scrolling cleanly restores earlier stage
    await snap(page, 0.23);
    const reverseText = await page.locator('.cinema-eyebrow').textContent();
    qa.backwardScrollCheck = { returnedToCourt: /SUPREME COURT/i.test(reverseText || ''), eyebrow: reverseText };
    console.log('REVERSE_CHECK:', JSON.stringify(qa.backwardScrollCheck));

    // 3. Audit decorative number leaks on visible landing eyebrows/headings
    qa.decorativeNumberLeaks = await page.evaluate(() => {
      const nodes = [...document.querySelectorAll('.band-eyebrow, .cinema-eyebrow, .chapter-pill, h1, h2, h3')];
      return nodes
        .map((n) => (n.textContent || '').trim())
        .filter((t) => /^\s*(0[1-9]|1[0-5])\s*[·\.]|SCENE\s*0[1-9]/i.test(t));
    });
    console.log('DECORATIVE_NUMBER_LEAKS:', qa.decorativeNumberLeaks.length);

    // 4. Landing CreatorCredit check
    await page.evaluate(() => document.querySelector('.site-footer')?.scrollIntoView({ behavior: 'instant' }));
    await settle(page, 400);
    await shot('15_landing_footer_credit.png');
    qa.creditChecks.push(await checkCredit(page, 'landing'));

    // 5. Indian Judicial Heritage 12-Column Grid across 1440 / 1280 / 768 / 390
    const gridViewports = [
      [1440, 900, '11_heritage_grid_1440.png'],
      [1280, 800, '12_heritage_grid_1280.png'],
      [768, 1024, '13_heritage_grid_768.png'],
      [390, 844, '14_heritage_grid_390.png'],
    ];
    for (const [w, h, fname] of gridViewports) {
      await page.setViewportSize({ width: w, height: h });
      await page.evaluate(async () => {
        document.getElementById('section-heritage')?.scrollIntoView({ behavior: 'instant' });
        const imgs = [...document.querySelectorAll('.heritage-grid-12 img')];
        imgs.forEach((im) => { im.loading = 'eager'; });
        await Promise.all(imgs.map((im) => im.complete ? null : new Promise((r) => { im.addEventListener('load', r, { once: true }); im.addEventListener('error', r, { once: true }); })));
      });
      await settle(page, 600);
      const metrics = await page.evaluate(() => {
        const cards = [...document.querySelectorAll('.heritage-grid-12 .heritage-card')].map((c) => {
          const r = c.getBoundingClientRect();
          return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), bottom: Math.round(r.bottom) };
        });
        const imgs = [...document.querySelectorAll('.heritage-grid-12 img')];
        const broken = imgs.filter((i) => i.complete && i.naturalWidth === 0).length;
        return {
          innerWidth: window.innerWidth,
          scrollWidth: document.documentElement.scrollWidth,
          overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
          brokenImgs: broken,
          cardCount: cards.length,
          cards,
        };
      });
      qa.gridAudits.push({ viewport: `${w}x${h}`, ...metrics });
      await shot(fname);
      console.log(`GRID ${w}x${h}: overflow=${metrics.overflowPx}px broken=${metrics.brokenImgs} cards=${metrics.cardCount}`);
    }

    // 6. Visit ALL 9 Workspace routes at 1440x900 & verify permanent CreatorCredit
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.locator('button:has-text("Enter Workspace")').first().click();
    await settle(page, 800);
    const routes = [
      'Overview',
      'Documents',
      'Legal Search',
      'Evidence Answers',
      'Graph Explorer',
      'Document Comparison',
      'Claim Verification',
      'Meeting Analysis',
      'Security & Monitoring',
    ];
    for (const label of routes) {
      await page.locator(`.ws-sidebar .ws-nav-item:has-text("${label}")`).click();
      await settle(page, 500);
      const c = await checkCredit(page, `workspace:${label}`);
      qa.creditChecks.push(c);
      if (label === 'Overview') {
        await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'instant' }));
        await settle(page, 300);
        await shot('16_workspace_footer_credit.png');
      }
      console.log(`CREDIT ${label}: found=${c.found} name=${c.hasName} role=${c.hasRole} fixed=${c.isFixed}`);
    }

    // 7. Mobile Workspace CreatorCredit check (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await settle(page, 500);
    await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'instant' }));
    await settle(page, 300);
    const mc = await checkCredit(page, 'mobile_workspace:Security');
    qa.creditChecks.push(mc);
    await shot('17_mobile_footer_credit_390.png');
    await ctx.close();
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_JSON, JSON.stringify(qa, null, 2), 'utf-8');
  console.log('SAVED_REFINEMENT_QA:', OUT_JSON);
  console.log(`SHOTS=${qa.screenshots.length} LEAKS=${qa.decorativeNumberLeaks.length} CONSOLE_ERRS=${qa.consoleErrors.length} PAGE_ERRS=${qa.pageErrors.length}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

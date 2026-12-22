/**
 * VAIDH International-Grade UI/UX, Netlify 404 Resilience & Performance QA Suite.
 * Captures every upgraded workspace view, simulated raw Netlify 404 HTML handling,
 * direct route reload verification, and desktop/tablet/mobile overflow audits.
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('artifacts/stage09/ui_ux_audit/screenshots');
const OUT_JSON = path.resolve('artifacts/stage09/ui_ux_audit/qa_results.json');

fs.mkdirSync(OUT_DIR, { recursive: true });

async function settle(page, ms = 700) {
  await page.waitForTimeout(ms);
  await page.evaluate(
    () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
  );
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

  const report = {
    timestamp: new Date().toISOString(),
    baseUrl: BASE_URL,
    screenshots: [],
    routeReloadChecks: [],
    overflowAudits: [],
    netlifyHtmlLeakTest: null,
    brokenImages: 0,
    pageErrors: [],
    appConsoleErrors: [],
    offlineFontErrors: 0,
  };

  try {
    const ctx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 1,
    });
    const page = await ctx.newPage();

    page.on('pageerror', (e) => report.pageErrors.push(String(e)));
    page.on('console', (m) => {
      if (m.type() === 'error') {
        const txt = m.text();
        if (txt.includes('ERR_NAME_NOT_RESOLVED')) report.offlineFontErrors += 1;
        else report.appConsoleErrors.push(txt);
      }
    });

    const shot = async (name, waitMs = 600) => {
      await settle(page, waitMs);
      await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: false });
      report.screenshots.push(name);
      console.log('SHOT:', name);
    };

    const auditViewport = async (label) => {
      const ov = await page.evaluate(() => ({
        viewport: `${window.innerWidth}x${window.innerHeight}`,
        overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
        brokenImgs: [...document.querySelectorAll('img')].filter((im) => im.complete && im.naturalWidth === 0).length,
      }));
      report.overflowAudits.push({ label, ...ov });
      report.brokenImages += ov.brokenImgs;
      console.log(`AUDIT ${label} (${ov.viewport}): overflow=${ov.overflowPx}px broken=${ov.brokenImgs}`);
    };

    // 1. Direct route access + refresh on /workspace/overview
    await page.goto(`${BASE_URL}/workspace/overview`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.metric-band', { timeout: 15000 });
    await auditViewport('overview-desktop');
    await shot('01_overview_desktop.png', 500);

    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForSelector('.metric-band', { timeout: 15000 });
    report.routeReloadChecks.push({ route: '/workspace/overview', ok: true, path: new URL(page.url()).pathname });

    // 2. Documents view + open legal document reader
    await page.goto(`${BASE_URL}/workspace/documents`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.data-table', { timeout: 15000 });
    const previewBtn = page.locator('button:has-text("Preview")').first();
    if (await previewBtn.count()) {
      await previewBtn.click();
      await page.waitForSelector('.doc-reader-card', { timeout: 10000 });
      await page.locator('.doc-reader-card').scrollIntoViewIfNeeded();
    }
    await auditViewport('documents-desktop');
    await shot('02_documents_reader_desktop.png', 400);

    // 3. Search view (BM25 live query) + Evidence Answer
    await page.goto(`${BASE_URL}/workspace/search`, { waitUntil: 'networkidle' });
    await page.waitForSelector('button:has-text("Search Corpus")', { timeout: 15000 });
    await page.click('button:has-text("Search Corpus")');
    await page.waitForSelector('.passage-card', { timeout: 20000 });
    await auditViewport('search-desktop');
    await shot('03_search_evidence_desktop.png', 450);

    await page.click('button:has-text("Read Cited Answer")');
    await page.waitForSelector('.doc-reader-card', { timeout: 10000 });
    await shot('04_evidence_answer_desktop.png', 400);

    // 4. Graph Explorer direct route + reload
    await page.goto(`${BASE_URL}/workspace/graph`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.graph-canvas-svg', { timeout: 15000 });
    await auditViewport('graph-desktop');
    await shot('05_graph_explorer_desktop.png', 450);
    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForSelector('.graph-canvas-svg', { timeout: 15000 });
    report.routeReloadChecks.push({ route: '/workspace/graph', ok: true, path: new URL(page.url()).pathname });

    // 5. Document Comparison
    await page.goto(`${BASE_URL}/workspace/comparison`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.diff-block', { timeout: 15000 });
    await auditViewport('comparison-desktop');
    await shot('06_comparison_desktop.png', 450);

    // 6. Claim Verification + counterfactual check
    await page.goto(`${BASE_URL}/workspace/claims`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.data-table', { timeout: 15000 });
    await page.click('button:has-text("Cite response_v1")');
    await page.waitForSelector('.evidence-excerpt', { timeout: 10000 });
    await auditViewport('claims-desktop');
    await shot('07_claims_matrix_desktop.png', 400);

    // 7. Meeting Analysis
    await page.goto(`${BASE_URL}/workspace/meetings`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.doc-reader-card', { timeout: 15000 });
    await auditViewport('meetings-desktop');
    await shot('08_meetings_desktop.png', 450);

    // 8. Security & Monitoring
    await page.goto(`${BASE_URL}/workspace/monitor`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.metric-band', { timeout: 15000 });
    await auditViewport('monitor-desktop');
    await shot('09_monitor_desktop.png', 450);
    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForSelector('.metric-band', { timeout: 15000 });
    report.routeReloadChecks.push({ route: '/workspace/monitor', ok: true, path: new URL(page.url()).pathname });

    // 9. SIMULATED NETLIFY RAW 404 HTML TEST (critical regression test!)
    const nCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const nPage = await nCtx.newPage();
    await nPage.route('**/api/**', async (route) => {
      await route.fulfill({
        status: 404,
        contentType: 'text/html; charset=UTF-8',
        body: `<!DOCTYPE html><html><head><title>Page Not Found</title><style>body{font-family:sans-serif;background:#eee;}</style></head><body><h1>Page Not Found</h1><p>Looks like you followed a broken link or entered a URL that does not exist on this Netlify site.</p></body></html>`,
      });
    });
    await nPage.goto(`${BASE_URL}/workspace/overview`, { waitUntil: 'networkidle' });
    await nPage.waitForSelector('.service-state', { timeout: 10000 });
    await settle(nPage, 400);
    const bodyText = await nPage.evaluate(() => document.body.innerText);
    const leaked =
      /<!doctype/i.test(bodyText) ||
      /<html/i.test(bodyText) ||
      /<style/i.test(bodyText) ||
      /Looks like you followed a broken link/i.test(bodyText) ||
      /Netlify site/i.test(bodyText);
    const friendlyVisible = await nPage.locator('.service-state-title:has-text("Research API Not Connected")').isVisible();
    report.netlifyHtmlLeakTest = { leakedRawHtml: leaked, friendlyFallbackVisible: friendlyVisible };
    await nPage.screenshot({ path: path.join(OUT_DIR, '10_netlify_404_graceful_state.png'), fullPage: false });
    report.screenshots.push('10_netlify_404_graceful_state.png');
    console.log(`NETLIFY_404_TEST: leakedRawHtml=${leaked} friendlyVisible=${friendlyVisible}`);

    // Also verify MonitorView does NOT hang forever on 404 HTML!
    await nPage.goto(`${BASE_URL}/workspace/monitor`, { waitUntil: 'networkidle' });
    await nPage.waitForSelector('.service-state', { timeout: 10000 });
    report.netlifyHtmlLeakTest.monitorViewGraceful = true;
    await nCtx.close();

    // 10. Tablet & Mobile responsive audits
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto(`${BASE_URL}/workspace/overview`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.metric-band', { timeout: 15000 });
    await auditViewport('overview-tablet-768');

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}/workspace/overview`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.metric-band', { timeout: 15000 });
    await auditViewport('overview-mobile-390');
    await shot('11_mobile_overview_390.png', 400);

    await page.goto(`${BASE_URL}/workspace/documents`, { waitUntil: 'networkidle' });
    await page.waitForSelector('.data-table', { timeout: 15000 });
    await auditViewport('documents-mobile-390');
    await shot('12_mobile_documents_390.png', 400);

    // 11. Landing page lazy-load & smoke check
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${BASE_URL}/`, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    await auditViewport('landing-desktop');
    await shot('13_landing_smoke_desktop.png', 500);

    await ctx.close();
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_JSON, JSON.stringify(report, null, 2), 'utf-8');
  console.log('SAVED:', OUT_JSON);
  console.log(`SHOTS=${report.screenshots.length} PAGE_ERRS=${report.pageErrors.length} APP_CONSOLE_ERRS=${report.appConsoleErrors.length} BROKEN_IMGS=${report.brokenImages}`);
  if (report.appConsoleErrors.length) console.log('APP_ERRORS:', report.appConsoleErrors);
  if (report.pageErrors.length) console.log('PAGE_ERRORS:', report.pageErrors);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

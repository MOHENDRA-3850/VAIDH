/**
 * VAIDH Cinematic Landing Visual Enhancement & API/CORS Verification QA Script.
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('artifacts/stage09/landing_enhanced/screenshots');
const OUT_JSON = path.resolve('artifacts/stage09/landing_enhanced/qa_results.json');

fs.mkdirSync(OUT_DIR, { recursive: true });

async function settle(page, ms = 900) {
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
    screenshots: [],
    crossedFlagsRemoved: false,
    ashokaCornerPresent: false,
    overflowAudits: [],
    apiEndpointChecks: [],
    pageErrors: [],
    appConsoleErrors: [],
    offlineFontErrors: 0,
  };

  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => report.pageErrors.push(String(e)));
    page.on('console', (m) => {
      if (m.type() === 'error') {
        const txt = m.text();
        if (txt.includes('ERR_NAME_NOT_RESOLVED')) report.offlineFontErrors += 1;
        else report.appConsoleErrors.push(txt);
      }
    });

    await page.goto(`${BASE_URL}/`, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    await settle(page, 1300);

    report.crossedFlagsRemoved = (await page.locator('.crossed-flags-badge').count()) === 0;
    report.ashokaCornerPresent = await page.locator('.ashoka-corner-insignia').isVisible();

    const shot = async (name, ms = 700) => {
      await settle(page, ms);
      const ov = await page.evaluate(() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth));
      report.overflowAudits.push({ file: name, overflowPx: ov });
      await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: false });
      report.screenshots.push(name);
      console.log(`SHOT ${name} overflow=${ov}px`);
    };

    // 1. Chamber 1 — Ashoka Lion Capital
    await page.evaluate(() => window.__vaidhSnapAshokaChamber && window.__vaidhSnapAshokaChamber(1.0));
    await shot('enh_01_ashoka_opening.png', 500);

    // Get chamber positions
    const tops = await page.evaluate(() => ({
      c2: Math.round(document.getElementById('chamber-court').offsetTop),
      c3: Math.round(document.getElementById('chamber-lady').offsetTop),
      c4: Math.round(document.getElementById('chamber-vaidh').offsetTop),
      atlas: Math.round(document.getElementById('section-atlas').offsetTop),
    }));

    // 2. Mid-transition check (Chamber 1 -> 2)
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c2 - 360));
    await shot('enh_06_transition_mid.png', 950);

    // 3. Chamber 2 — Supreme Court complete
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c2);
    await shot('enh_02_court_complete.png', 1100);

    // 4. Chamber 3 — Lady Justice complete
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c3);
    await shot('enh_03_lady_complete.png', 1100);

    // 5. Chamber 4 — VAIDH Reveal Gateway
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c4);
    await shot('enh_04_vaidh_reveal.png', 750);

    // 6. Midnight Teal India Atlas band
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.atlas);
    await shot('enh_05_atlas_band.png', 700);

    // 7. Live local API + CORS checks from same origin
    const apiChecks = await page.evaluate(async () => {
      const endpoints = [
        '/api/health',
        '/api/dashboard',
        '/api/graph/summary',
        '/api/meetings/summary',
        '/api/system/monitor',
        '/api/nonexistent-endpoint-check',
      ];
      const results = [];
      for (const ep of endpoints) {
        const res = await fetch(ep, { headers: { Accept: 'application/json' } });
        results.push({
          endpoint: ep,
          status: res.status,
          contentType: res.headers.get('content-type') || '',
          acao: res.headers.get('access-control-allow-origin') || null,
          isJson: (res.headers.get('content-type') || '').includes('application/json'),
        });
      }
      // Also probe CORS preflight header behavior for an external Netlify-style origin
      const corsRes = await fetch('/api/health', {
        method: 'OPTIONS',
        headers: {
          Origin: 'https://example-vaidh.netlify.app',
          'Access-Control-Request-Method': 'GET',
        },
      });
      results.push({
        endpoint: 'OPTIONS /api/health (Origin: netlify.app)',
        status: corsRes.status,
        contentType: corsRes.headers.get('content-type') || '',
        acao: corsRes.headers.get('access-control-allow-origin') || null,
        isJson: false,
      });
      return results;
    });
    report.apiEndpointChecks = apiChecks;

    // 8. Mobile 390x844
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}/`, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    await page.evaluate(() => window.__vaidhSnapAshokaChamber && window.__vaidhSnapAshokaChamber(1.0));
    await shot('enh_07_mobile_ashoka_390.png', 900);

    await ctx.close();
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_JSON, JSON.stringify(report, null, 2), 'utf-8');
  console.log('SAVED:', OUT_JSON);
  console.log(`FLAGS_REMOVED=${report.crossedFlagsRemoved} ASHOKA_CORNER=${report.ashokaCornerPresent} PAGE_ERRS=${report.pageErrors.length} APP_CONSOLE_ERRS=${report.appConsoleErrors.length}`);
  console.log('API_CHECKS:', JSON.stringify(report.apiEndpointChecks, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

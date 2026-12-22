/**
 * Comprehensive Desktop + Tablet + Mobile WebGL & UI Visual QA Capture Script.
 * Uses playwright-core driving local Google Chrome with SwiftShader WebGL enabled.
 *
 * Captures:
 *   - 20 desktop/tablet states -> artifacts/stage09/redesign_screenshots/
 *   - 14 mobile/landscape states -> artifacts/stage09/mobile_screenshots/
 *   - Multi-viewport overflow, broken image, WebGL canvas & error audit -> artifacts/stage09/redesign_qa.json
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const DESKTOP_DIR = path.resolve('artifacts/stage09/redesign_screenshots');
const MOBILE_DIR = path.resolve('artifacts/stage09/mobile_screenshots');
const REPORT_JSON = path.resolve('artifacts/stage09/redesign_qa.json');

fs.mkdirSync(DESKTOP_DIR, { recursive: true });
fs.mkdirSync(MOBILE_DIR, { recursive: true });

async function waitSettle(page, ms = 650) {
  await page.waitForTimeout(ms);
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
}

async function snapCinema(page, p) {
  await page.evaluate((val) => {
    window.scrollTo({ top: 0, behavior: 'instant' });
    if (window.__vaidhSetCinemaProgress) window.__vaidhSetCinemaProgress(val);
  }, p);
  await waitSettle(page, 480);
}

async function runOverflowAudit(page) {
  return page.evaluate(() => {
    const sw = document.documentElement.scrollWidth;
    const iw = window.innerWidth;
    const imgs = [...document.querySelectorAll('img')];
    const brokenImgs = imgs
      .filter((im) => im.complete && im.naturalWidth === 0)
      .map((im) => im.getAttribute('src'));
    const hasCanvas = !!document.querySelector('canvas');
    return {
      innerWidth: iw,
      scrollWidth: sw,
      overflowPx: Math.max(0, sw - iw),
      brokenImgs,
      imgCount: imgs.length,
      hasCanvas,
    };
  });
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
    baseUrl: BASE_URL,
    timestamp: new Date().toISOString(),
    desktopScreenshots: [],
    mobileScreenshots: [],
    viewportAudits: [],
    consoleErrors: [],
    pageErrors: [],
    webglDetected: false,
  };

  try {
    // 1. Desktop Suite (1440x900)
    const dCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const dPage = await dCtx.newPage();
    dPage.on('console', (m) => {
      if (m.type() === 'error') qa.consoleErrors.push(m.text());
    });
    dPage.on('pageerror', (e) => qa.pageErrors.push(String(e)));

    await dPage.goto(BASE_URL, { waitUntil: 'networkidle' });
    await waitSettle(dPage, 1200);
    qa.webglDetected = await dPage.evaluate(() => !!document.querySelector('canvas'));

    const dShot = async (name, fullPage = false) => {
      const fp = path.join(DESKTOP_DIR, name);
      await dPage.screenshot({ path: fp, fullPage });
      qa.desktopScreenshots.push(name);
      console.log('DESKTOP:', name);
    };

    await dShot('01_hero_initial.png');
    await snapCinema(dPage, 0.06);
    await dShot('02_court_assembly.png');
    await snapCinema(dPage, 0.20);
    await dShot('03_court_completed.png');
    await snapCinema(dPage, 0.39);
    await dShot('04_disintegration_morph.png');
    await snapCinema(dPage, 0.47);
    await dShot('05_lady_justice_assembly.png');
    await snapCinema(dPage, 0.56);
    await dShot('06_lady_justice_completed.png');
    await snapCinema(dPage, 0.72);
    await dShot('07_ashoka_heritage_reveal.png');
    await snapCinema(dPage, 0.94);
    await dShot('08_vaidh_reveal.png');

    await dPage.evaluate(() => document.getElementById('section-heritage')?.scrollIntoView({ behavior: 'instant' }));
    await waitSettle(dPage, 800);
    await dShot('09_heritage_gallery.png');

    await dPage.evaluate(() => document.getElementById('section-atlas')?.scrollIntoView({ behavior: 'instant' }));
    await waitSettle(dPage, 600);
    // Click Maharashtra to show Peacock Green selection
    await dPage.locator('button.map-chip:has-text("Maharashtra")').click();
    await waitSettle(dPage, 350);
    await dShot('10_india_map_peacock.png');

    await dPage.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
    await waitSettle(dPage, 400);
    await dShot('11_full_landing_desktop.png', true);

    // Enter Workspace
    await dPage.locator('button:has-text("Enter Workspace")').first().click();
    await waitSettle(dPage, 1000);
    await dShot('12_workspace_overview.png');

    const wsTabs = [
      ['Documents', '13_workspace_documents.png'],
      ['Legal Search', '14_workspace_search.png'],
      ['Graph Explorer', '15_workspace_graphrag.png'],
      ['Document Comparison', '16_workspace_comparison.png'],
      ['Claim Verification', '17_workspace_claims.png'],
      ['Meeting Analysis', '18_workspace_meetings.png'],
      ['Security & Monitoring', '19_workspace_security.png'],
    ];
    for (const [label, fname] of wsTabs) {
      await dPage.locator(`.ws-sidebar .ws-nav-item:has-text("${label}")`).click();
      await waitSettle(dPage, 800);
      if (label === 'Legal Search') {
        await dPage.locator('button:has-text("Search Corpus")').click();
        await waitSettle(dPage, 1200);
      }
      await dShot(fname);
    }

    // Tablet portrait snapshot
    await dPage.setViewportSize({ width: 768, height: 1024 });
    await dPage.locator('.ws-mobile-burger').click();
    await waitSettle(dPage, 300);
    await dPage.locator('.ws-drawer-item:has-text("Overview")').click();
    await waitSettle(dPage, 650);
    await dShot('20_tablet_768x1024.png');
    await dCtx.close();

    // 2. Mobile Suite (390x844 portrait primary + landscape)
    const mCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, deviceScaleFactor: 2 });
    const mPage = await mCtx.newPage();
    mPage.on('pageerror', (e) => qa.pageErrors.push('mobile:' + String(e)));

    await mPage.goto(BASE_URL, { waitUntil: 'networkidle' });
    await waitSettle(mPage, 1100);

    const mShot = async (name) => {
      const fp = path.join(MOBILE_DIR, name);
      await mPage.screenshot({ path: fp, fullPage: false });
      qa.mobileScreenshots.push(name);
      console.log('MOBILE:', name);
    };

    await snapCinema(mPage, 0.20);
    await mShot('01_mobile_hero_court_390x844.png');
    await snapCinema(mPage, 0.39);
    await mShot('02_mobile_morph_stream_390x844.png');
    await snapCinema(mPage, 0.56);
    await mShot('03_mobile_lady_justice_390x844.png');
    await snapCinema(mPage, 0.72);
    await mShot('04_mobile_ashoka_heritage_390x844.png');
    await snapCinema(mPage, 0.94);
    await mShot('05_mobile_vaidh_reveal_390x844.png');

    // Open mobile navigation drawer
    await mPage.locator('.mobile-menu-trigger').click();
    await waitSettle(mPage, 350);
    await mShot('06_mobile_drawer_open_390x844.png');
    await mPage.locator('.icon-close-btn').click();
    await waitSettle(mPage, 250);

    await mPage.evaluate(() => document.getElementById('section-heritage')?.scrollIntoView({ behavior: 'instant' }));
    await waitSettle(mPage, 650);
    await mShot('07_mobile_heritage_gallery_390x844.png');

    await mPage.evaluate(() => document.getElementById('section-atlas')?.scrollIntoView({ behavior: 'instant' }));
    await waitSettle(mPage, 550);
    await mShot('08_mobile_india_map_390x844.png');

    // Enter mobile workspace
    await mPage.locator('button:has-text("Enter Workspace")').first().click();
    await waitSettle(mPage, 900);
    await mShot('09_mobile_workspace_overview_390x844.png');

    await mPage.locator('.ws-mobile-burger').click();
    await waitSettle(mPage, 350);
    await mShot('10_mobile_workspace_drawer_390x844.png');
    await mPage.locator('.ws-drawer-item:has-text("Legal Search")').click();
    await waitSettle(mPage, 700);
    await mShot('11_mobile_workspace_search_390x844.png');

    await mPage.locator('.ws-bottom-tab:has-text("Diff")').click();
    await waitSettle(mPage, 700);
    await mPage.locator('button:has-text("Sequential")').click();
    await waitSettle(mPage, 300);
    await mShot('12_mobile_workspace_comparison_390x844.png');

    // Landscape phone & tablet
    await mPage.goto(BASE_URL, { waitUntil: 'networkidle' });
    await mPage.setViewportSize({ width: 844, height: 390 });
    await snapCinema(mPage, 0.20);
    await mShot('13_mobile_landscape_844x390.png');

    await mPage.setViewportSize({ width: 1024, height: 768 });
    await snapCinema(mPage, 0.56);
    await mShot('14_tablet_landscape_1024x768.png');
    await mCtx.close();

    // 3. Multi-Viewport Overflow & Image Audit (all 9 mandated sizes)
    const vCtx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const vPage = await vCtx.newPage();
    await vPage.goto(BASE_URL, { waitUntil: 'networkidle' });
    const viewports = [
      [360, 800],
      [375, 812],
      [390, 844],
      [393, 873],
      [430, 932],
      [768, 1024],
      [1024, 768],
      [1280, 800],
      [1440, 900],
    ];
    for (const [w, h] of viewports) {
      await vPage.setViewportSize({ width: w, height: h });
      await waitSettle(vPage, 400);
      const res = await runOverflowAudit(vPage);
      qa.viewportAudits.push({ viewport: `${w}x${h}`, ...res });
      console.log(`AUDIT ${w}x${h}: overflow=${res.overflowPx}px broken=${res.brokenImgs.length} canvas=${res.hasCanvas}`);
    }
    await vCtx.close();
  } finally {
    await browser.close();
  }

  fs.writeFileSync(REPORT_JSON, JSON.stringify(qa, null, 2), 'utf-8');
  console.log('SAVED_QA_JSON:', REPORT_JSON);
  console.log(`DESKTOP: ${qa.desktopScreenshots.length} | MOBILE: ${qa.mobileScreenshots.length} | CONSOLE_ERRS: ${qa.consoleErrors.length} | PAGE_ERRS: ${qa.pageErrors.length}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

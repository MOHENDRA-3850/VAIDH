/**
 * VAIDH Cinematic Layered Scroll Exhibition & Brand Identity QA Script.
 * Captures every chamber, interactive 3D rotation, VAIDH reveal, logo scale/tone
 * comparison sheet, tablet, mobile, and reduced-motion checks under:
 *   artifacts/stage09/cinematic_scroll/screenshots/
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('artifacts/stage09/cinematic_scroll/screenshots');
const OUT_JSON = path.resolve('artifacts/stage09/cinematic_scroll/qa_results.json');

fs.mkdirSync(OUT_DIR, { recursive: true });

async function settle(page, ms = 550) {
  await page.waitForTimeout(ms);
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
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
    baseUrl: BASE_URL,
    screenshots: [],
    ashokaLoaded: false,
    authorRailVisible: false,
    overflowAudits: [],
    reverseScrollOk: false,
    reducedMotionOk: false,
    consoleErrors: [],
    pageErrors: [],
  };

  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('console', (m) => { if (m.type() === 'error') qa.consoleErrors.push(m.text()); });
    page.on('pageerror', (e) => qa.pageErrors.push(String(e)));

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 10000 });
    qa.ashokaLoaded = true;
    await settle(page, 1200);

    const shot = async (name) => {
      await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: false });
      qa.screenshots.push(name);
      console.log('SHOT:', name);
    };

    // 1. Opening Scene — Intact Ashoka Lion Capital 2D dot-art!
    await page.evaluate(() => window.__vaidhSnapAshokaChamber && window.__vaidhSnapAshokaChamber(1.0));
    await settle(page, 400);
    qa.authorRailVisible = await page.locator('.author-rail').isVisible();
    await shot('01_chamber_ashoka_opening.png');

    // 2. Chamber 2 — Supreme Court slides over Chamber 1
    await page.evaluate(() => document.getElementById('chamber-court')?.scrollIntoView({ behavior: 'instant' }));
    await settle(page, 800);
    await page.evaluate(() => window.__vaidhChamberSnap_court && window.__vaidhChamberSnap_court(1.0, 0.14, 0.10, 1.0));
    await settle(page, 450);
    await shot('02_chamber_supreme_court.png');

    // 3. Supreme Court rotated interactively
    await page.evaluate(() => window.__vaidhChamberSnap_court && window.__vaidhChamberSnap_court(1.0, -0.72, 0.22, 0.96));
    await settle(page, 450);
    await shot('03_chamber_supreme_court_rotated.png');

    // 4. Chamber 3 — Lady Justice slides over Chamber 2
    await page.evaluate(() => document.getElementById('chamber-lady')?.scrollIntoView({ behavior: 'instant' }));
    await settle(page, 800);
    await page.evaluate(() => window.__vaidhChamberSnap_lady && window.__vaidhChamberSnap_lady(1.0, -0.10, 0.04, 1.0));
    await settle(page, 450);
    await shot('04_chamber_lady_justice.png');

    // 5. Lady Justice rotated interactively
    await page.evaluate(() => window.__vaidhChamberSnap_lady && window.__vaidhChamberSnap_lady(1.0, 0.62, 0.12, 1.0));
    await settle(page, 450);
    await shot('05_chamber_lady_justice_rotated.png');

    // 6. Chamber 4 — Grand VAIDH Reveal + New Keystone Brand Logo
    await page.evaluate(() => document.getElementById('chamber-vaidh')?.scrollIntoView({ behavior: 'instant' }));
    await settle(page, 700);
    await shot('06_chamber_vaidh_reveal.png');

    // 7. Reverse scroll back to Chamber 1 — confirm Ashoka remains 100% intact!
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
    await settle(page, 500);
    qa.reverseScrollOk = await page.locator('.chamber-ashoka .ashoka-chamber-canvas').isVisible();
    await shot('07_reverse_scroll_ashoka_intact.png');

    // 8. Brand identity workspace view check
    await page.locator('button:has-text("Enter Workspace")').first().click();
    await settle(page, 900);
    await shot('08_workspace_new_brand.png');

    // 9. Overflow audit on Desktop, Tablet, Mobile
    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    for (const [w, h, fname] of [
      [1440, 900, null],
      [768, 1024, '09_tablet_layered_768.png'],
      [390, 844, '10_mobile_ashoka_390.png'],
    ]) {
      await page.setViewportSize({ width: w, height: h });
      await settle(page, 600);
      await page.evaluate(() => window.__vaidhSnapAshokaChamber && window.__vaidhSnapAshokaChamber(1.0));
      await settle(page, 350);
      const ov = await page.evaluate(() => ({
        viewport: `${window.innerWidth}x${window.innerHeight}`,
        overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
        brokenImgs: [...document.querySelectorAll('img')].filter((im) => im.complete && im.naturalWidth === 0).length,
      }));
      qa.overflowAudits.push(ov);
      console.log(`AUDIT ${ov.viewport}: overflow=${ov.overflowPx}px broken=${ov.brokenImgs}`);
      if (fname) await shot(fname);
    }

    // Mobile Supreme Court & VAIDH reveal
    await page.evaluate(() => document.getElementById('chamber-court')?.scrollIntoView({ behavior: 'instant' }));
    await settle(page, 700);
    await page.evaluate(() => window.__vaidhChamberSnap_court && window.__vaidhChamberSnap_court(1.0, 0.14, 0.10, 1.0));
    await settle(page, 350);
    await shot('11_mobile_court_390.png');

    await page.evaluate(() => document.getElementById('chamber-vaidh')?.scrollIntoView({ behavior: 'instant' }));
    await settle(page, 600);
    await shot('12_mobile_vaidh_reveal_390.png');
    await ctx.close();

    // 10. Reduced-motion test
    const rCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
    const rPage = await rCtx.newPage();
    await rPage.goto(BASE_URL, { waitUntil: 'networkidle' });
    await rPage.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 10000 });
    await settle(rPage, 500);
    qa.reducedMotionOk = await rPage.locator('.ashoka-chamber-canvas').isVisible();
    await rCtx.close();

    // 11. Render standalone Brand Identity System specimen sheet
    const bCtx = await browser.newContext({ viewport: { width: 1200, height: 720 }, deviceScaleFactor: 2 });
    const bPage = await bCtx.newPage();
    const emblemSvg = fs.readFileSync('frontend/public/assets/brand/vaidh-emblem.svg', 'utf-8');
    const hDark = fs.readFileSync('frontend/public/assets/brand/vaidh-horizontal-dark.svg', 'utf-8');
    const hLight = fs.readFileSync('frontend/public/assets/brand/vaidh-horizontal-light.svg', 'utf-8');
    const mono = fs.readFileSync('frontend/public/assets/brand/vaidh-mono-dark.svg', 'utf-8');
    const fav = fs.readFileSync('frontend/public/assets/brand/vaidh-favicon.svg', 'utf-8');
    await bPage.setContent(`<!doctype html><html><body style="margin:0;font-family:Inter,system-ui,sans-serif;background:#F2EEE5;padding:36px;color:#17283E">
      <div style="font-size:11px;letter-spacing:.18em;color:#176B6B;font-weight:700;margin-bottom:6px">VAIDH BRAND IDENTITY SYSTEM</div>
      <h1 style="font-family:Georgia,serif;font-weight:500;margin:0 0 24px;font-size:32px">The Architectural Keystone</h1>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-bottom:20px">
        <div style="background:#111C2D;padding:36px;border-radius:12px;display:flex;align-items:center;justify-content:center">${hDark}</div>
        <div style="background:#FBFAF7;border:1px solid #E5DFD2;padding:36px;border-radius:12px;display:flex;align-items:center;justify-content:center">${hLight}</div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:20px">
        <div style="background:#fff;border:1px solid #E5DFD2;padding:24px;border-radius:12px;text-align:center"><div style="width:72px;height:72px;margin:0 auto 10px">${emblemSvg}</div><div style="font-size:11px;color:#525B66">Full Color Emblem</div></div>
        <div style="background:#fff;border:1px solid #E5DFD2;padding:24px;border-radius:12px;text-align:center"><div style="width:72px;height:72px;margin:0 auto 10px">${mono}</div><div style="font-size:11px;color:#525B66">Monochrome Print</div></div>
        <div style="background:#fff;border:1px solid #E5DFD2;padding:24px;border-radius:12px;text-align:center"><div style="display:flex;align-items:flex-end;justify-content:center;gap:14px;height:72px;margin-bottom:10px"><div style="width:64px;height:64px">${fav}</div><div style="width:32px;height:32px">${fav}</div><div style="width:16px;height:16px">${fav}</div></div><div style="font-size:11px;color:#525B66">Favicon 64 / 32 / 16</div></div>
        <div style="background:#105653;color:#F2EEE5;padding:24px;border-radius:12px;display:flex;flex-direction:column;justify-content:center;gap:6px"><div style="font-size:11px;letter-spacing:.14em;color:#9CE0DC">PRIMARY PALETTE</div><div style="font-size:12px">#176B6B Peacock Green</div><div style="font-size:12px">#105653 Deep Peacock</div><div style="font-size:12px">#F2EEE5 Warm Ivory</div><div style="font-size:12px">#C5A27A Sandstone</div></div>
      </div>
    </body></html>`);
    await settle(bPage, 300);
    await bPage.screenshot({ path: path.join(OUT_DIR, '13_brand_identity_sheet.png') });
    qa.screenshots.push('13_brand_identity_sheet.png');
    await bCtx.close();
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_JSON, JSON.stringify(qa, null, 2), 'utf-8');
  console.log('SAVED_QA:', OUT_JSON);
  console.log(`SHOTS=${qa.screenshots.length} ASHOKA=${qa.ashokaLoaded} RAIL=${qa.authorRailVisible} REVERSE=${qa.reverseScrollOk} REDUCED=${qa.reducedMotionOk} CONSOLE_ERRS=${qa.consoleErrors.length} PAGE_ERRS=${qa.pageErrors.length}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

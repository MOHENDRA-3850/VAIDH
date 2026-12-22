/**
 * VAIDH Particle Accuracy & Interaction QA Script.
 * Captures all 13 requested states under artifacts/stage09/particle_corrections/
 * and saves machine-readable verification to qa_results.json.
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('artifacts/stage09/particle_corrections');
const OUT_JSON = path.join(OUT_DIR, 'qa_results.json');

fs.mkdirSync(OUT_DIR, { recursive: true });

async function settle(page, ms = 500) {
  await page.waitForTimeout(ms);
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
}

async function snap(page, p, yaw = null, pitch = 0, zoom = 1) {
  await page.evaluate(({ val, y, pt, z }) => {
    window.scrollTo({ top: 0, behavior: 'instant' });
    if (window.__vaidhSetCinemaProgress) window.__vaidhSetCinemaProgress(val);
    if (y !== null && window.__vaidhSetOrbit) window.__vaidhSetOrbit(y, pt, z);
  }, { val: p, y: yaw, pt: pitch, z: zoom });
  await settle(page, 460);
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
    ashokaBinaryLoaded: false,
    screenshots: [],
    mouseDragTested: false,
    resetButtonVisible: false,
    ashokaOrbitHidden: false,
    reverseScrollOk: false,
    consoleErrors: [],
    pageErrors: [],
  };

  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('console', (m) => { if (m.type() === 'error') qa.consoleErrors.push(m.text()); });
    page.on('pageerror', (e) => qa.pageErrors.push(String(e)));

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaLoaded === true, { timeout: 10000 });
    qa.ashokaBinaryLoaded = true;
    await settle(page, 700);

    const shot = async (name) => {
      await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: false });
      qa.screenshots.push(name);
      console.log('SHOT:', name);
    };

    // 1. Clean initial frame (no scattered dots across screen!)
    await snap(page, 0.0);
    await shot('01_clean_initial_frame.png');

    // 2. Supreme Court formation
    await snap(page, 0.09);
    await shot('02_court_formation.png');

    // 3. Fully formed Supreme Court (interactive orbit active!)
    await snap(page, 0.23, 0, 0, 1);
    qa.resetButtonVisible = await page.locator('.orbit-hint-bar button:has-text("Reset")').isVisible();
    await shot('03_court_complete.png');

    // 4. Test real mouse drag on Supreme Court canvas + angle 1
    await page.mouse.move(960, 420);
    await page.mouse.down();
    await page.mouse.move(820, 390, { steps: 8 });
    await page.mouse.up();
    await settle(page, 350);
    qa.mouseDragTested = true;
    await snap(page, 0.23, 0.62, 0.14, 1.0);
    await shot('04_court_rotated_angle_1.png');

    // 5. Supreme Court rotated opposite angle
    await snap(page, 0.23, -0.78, 0.24, 0.96);
    await shot('05_court_rotated_angle_2.png');

    // 6. Supreme Court disintegration
    await snap(page, 0.39);
    await shot('06_court_disintegration.png');

    // 7. Midpoint Supreme Court -> Lady Justice transition
    await snap(page, 0.48);
    await shot('07_court_to_lady_midpoint.png');

    // 8. Fully formed Lady Justice
    await snap(page, 0.61, 0, 0, 1);
    await shot('08_lady_justice_complete.png');

    // 9. Lady Justice rotated angle
    await snap(page, 0.61, 0.58, 0.10, 1.0);
    await shot('09_lady_justice_rotated.png');

    // 10. Lady Justice disintegration
    await snap(page, 0.70);
    await shot('10_lady_justice_disintegration.png');

    // 11. Ashoka 2D dot-art formation
    await snap(page, 0.79);
    await shot('11_ashoka_2d_formation.png');

    // 12. Fully formed EXACT 2D Ashoka Lion Capital dot-art (orbit controls MUST be hidden!)
    await snap(page, 0.87);
    qa.ashokaOrbitHidden = !(await page.locator('.orbit-hint-bar').isVisible());
    await shot('12_ashoka_2d_complete.png');

    // 13. Final VAIDH reveal
    await snap(page, 0.98);
    await shot('13_vaidh_reveal.png');

    // Reverse scroll check back to Supreme Court
    await snap(page, 0.23, 0, 0, 1);
    const eyebrow = await page.locator('.cinema-eyebrow').textContent();
    qa.reverseScrollOk = /SUPREME COURT/i.test(eyebrow || '');

    // Mobile touch scroll/render check
    await page.setViewportSize({ width: 390, height: 844 });
    await snap(page, 0.87);
    await shot('14_mobile_ashoka_2d_390.png');
    await ctx.close();
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_JSON, JSON.stringify(qa, null, 2), 'utf-8');
  console.log('SAVED_QA:', OUT_JSON);
  console.log(`SHOTS=${qa.screenshots.length} ASHOKA_BIN=${qa.ashokaBinaryLoaded} ORBIT_BTN=${qa.resetButtonVisible} ASHOKA_NO_ORBIT=${qa.ashokaOrbitHidden} REVERSE=${qa.reverseScrollOk} CONSOLE_ERRS=${qa.consoleErrors.length} PAGE_ERRS=${qa.pageErrors.length}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

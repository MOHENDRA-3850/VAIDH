/**
 * VAIDH — Interactive 3D Rotation, Pause/Resume & Intact-Exit QA Suite.
 * Proves quantitatively and visually:
 *   1. Continuous automatic Y-axis rotation on Supreme Court & Lady Justice.
 *   2. Independent Pause/Resume controls halt/resume rotation immediately.
 *   3. Manual drag rotates smoothly while paused AND while auto-rotating.
 *   4. Scrolling DOWN keeps outgoing sculpture 100% INTACT (formation === 1.0).
 *   5. Scrolling back UP replays FORWARD formation smoothly (0.08 -> 1.0).
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('artifacts/stage09/rotation_integrity/screenshots');
const OUT_JSON = path.resolve('artifacts/stage09/rotation_integrity/qa_results.json');

fs.mkdirSync(OUT_DIR, { recursive: true });

async function settle(page, ms = 700) {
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

  const report = {
    timestamp: new Date().toISOString(),
    courtAutoRotate: null,
    courtPauseStops: null,
    courtDragWhilePaused: null,
    courtResumeContinues: null,
    courtIntactOnScrollDownExit: null,
    courtReplayOnScrollUp: null,
    ladyAutoRotate: null,
    overflowAudits: [],
    screenshots: [],
    pageErrors: [],
  };

  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => report.pageErrors.push(String(e)));

    await page.goto(`${BASE_URL}/`, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    await settle(page, 600);

    const tops = await page.evaluate(() => ({
      c2: Math.round(document.getElementById('chamber-court').offsetTop),
      c3: Math.round(document.getElementById('chamber-lady').offsetTop),
      c4: Math.round(document.getElementById('chamber-vaidh').offsetTop),
    }));

    // 1. Scroll DOWN into Supreme Court and wait for full formation (~1.3s)
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c2);
    await settle(page, 1800);
    const stC1 = await page.evaluate(() => window.__vaidhChamberState_court());
    await settle(page, 1100);
    const stC2 = await page.evaluate(() => window.__vaidhChamberState_court());
    report.courtAutoRotate = { yaw1: stC1.yaw, yaw2: stC2.yaw, delta: +(stC2.yaw - stC1.yaw).toFixed(4), formation: stC2.formation };
    await page.screenshot({ path: path.join(OUT_DIR, 'rot_01_court_rotating.png') });
    report.screenshots.push('rot_01_court_rotating.png');
    console.log('COURT_AUTO_ROTATE:', report.courtAutoRotate);

    // 2. Click Pause beside Supreme Court and verify rotation stops immediately
    const courtBtn = page.locator('#chamber-court .stage-spin-toggle');
    await courtBtn.click();
    await settle(page, 350);
    const stP1 = await page.evaluate(() => window.__vaidhChamberState_court());
    await settle(page, 850);
    const stP2 = await page.evaluate(() => window.__vaidhChamberState_court());
    report.courtPauseStops = { paused: stP2.paused, yaw1: stP1.yaw, yaw2: stP2.yaw, delta: +(stP2.yaw - stP1.yaw).toFixed(4) };
    await page.screenshot({ path: path.join(OUT_DIR, 'rot_02_court_paused.png') });
    report.screenshots.push('rot_02_court_paused.png');
    console.log('COURT_PAUSE:', report.courtPauseStops);

    // 3. Manual drag while paused
    const courtCanvasBox = await page.locator('#chamber-court .interactive-chamber-host').boundingBox();
    const y0 = courtCanvasBox.y + courtCanvasBox.height / 2;
    const x0 = courtCanvasBox.x + courtCanvasBox.width / 2;
    await page.mouse.move(x0, y0);
    await page.mouse.down();
    await page.mouse.move(x0 + 130, y0 - 20, { steps: 6 });
    await page.mouse.up();
    await settle(page, 500);
    const stD = await page.evaluate(() => window.__vaidhChamberState_court());
    report.courtDragWhilePaused = { beforeYaw: stP2.yaw, afterYaw: stD.yaw, delta: +(stD.yaw - stP2.yaw).toFixed(4) };
    console.log('COURT_DRAG_PAUSED:', report.courtDragWhilePaused);

    // 4. Resume and verify rotation continues seamlessly from dragged angle
    await courtBtn.click();
    await settle(page, 1000);
    const stR = await page.evaluate(() => window.__vaidhChamberState_court());
    report.courtResumeContinues = { afterDragYaw: stD.yaw, resumedYaw: stR.yaw, delta: +(stR.yaw - stD.yaw).toFixed(4) };
    console.log('COURT_RESUME:', report.courtResumeContinues);

    // 5. Scroll DOWN halfway into Lady Justice — Supreme Court MUST remain 100% INTACT (formation === 1.0)!
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c3 - 380));
    await settle(page, 550);
    const stExit = await page.evaluate(() => window.__vaidhChamberState_court());
    report.courtIntactOnScrollDownExit = stExit;
    await page.screenshot({ path: path.join(OUT_DIR, 'rot_03_exit_down_court_intact.png') });
    report.screenshots.push('rot_03_exit_down_court_intact.png');
    console.log('COURT_INTACT_ON_EXIT:', stExit);

    // 6. Scroll all the way into Lady Justice and confirm auto-rotation!
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c3);
    await settle(page, 1600);
    const stL1 = await page.evaluate(() => window.__vaidhChamberState_lady());
    await settle(page, 1000);
    const stL2 = await page.evaluate(() => window.__vaidhChamberState_lady());
    report.ladyAutoRotate = { yaw1: stL1.yaw, yaw2: stL2.yaw, delta: +(stL2.yaw - stL1.yaw).toFixed(4), formation: stL2.formation };
    await page.screenshot({ path: path.join(OUT_DIR, 'rot_04_lady_rotating.png') });
    report.screenshots.push('rot_04_lady_rotating.png');
    console.log('LADY_AUTO_ROTATE:', report.ladyAutoRotate);

    // 7. Reverse scroll UP back from Lady Justice -> Supreme Court and confirm FORWARD re-assembly!
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c3 - 260));
    await page.waitForTimeout(160);
    const stUpEarly = await page.evaluate(() => window.__vaidhChamberState_court());
    await page.screenshot({ path: path.join(OUT_DIR, 'rot_05_scroll_up_court_replay.png') });
    report.screenshots.push('rot_05_scroll_up_court_replay.png');
    await settle(page, 1400);
    const stUpLate = await page.evaluate(() => window.__vaidhChamberState_court());
    report.courtReplayOnScrollUp = { earlyFormation: stUpEarly.formation, lateFormation: stUpLate.formation };
    console.log('COURT_SCROLL_UP_REPLAY:', report.courtReplayOnScrollUp);

    // 8. Mobile 390x844 check
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}/`, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    const mTops = await page.evaluate(() => ({ c2: Math.round(document.getElementById('chamber-court').offsetTop) }));
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), mTops.c2);
    await settle(page, 1400);
    const ov = await page.evaluate(() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth));
    report.overflowAudits.push({ viewport: '390x844', overflowPx: ov });
    await page.screenshot({ path: path.join(OUT_DIR, 'rot_06_mobile_court_390.png') });
    report.screenshots.push('rot_06_mobile_court_390.png');
    console.log(`MOBILE_COURT overflow=${ov}px`);

    await ctx.close();
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_JSON, JSON.stringify(report, null, 2), 'utf-8');
  console.log('SAVED:', OUT_JSON);
  console.log(`PAGE_ERRS=${report.pageErrors.length} SHOTS=${report.screenshots.length}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

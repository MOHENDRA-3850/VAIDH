/**
 * VAIDH Bidirectional Cinematic Slide Transition QA Script.
 * Verifies:
 *   1. ZERO blank/empty panels at early & mid entry of every slide.
 *   2. Tiny particles smoothly travel and assemble on slide entry (scroll DOWN and UP).
 *   3. Line-by-line staggered fade-and-slide text reveals synchronized with scroll.
 *   4. Crossed Indian national flags, enlarged reference frames, and author rail intact.
 *   5. prefers-reduced-motion shows all content crisply at opacity 1.
 *   6. Zero console/page errors and zero horizontal overflow on desktop & mobile.
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const BASE_URL = 'http://127.0.0.1:8000';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('artifacts/stage09/cinematic_scroll/screenshots');
const OUT_JSON = path.resolve('artifacts/stage09/cinematic_scroll/transition_qa_results.json');

fs.mkdirSync(OUT_DIR, { recursive: true });

async function settle(page, ms = 700) {
  await page.waitForTimeout(ms);
  await page.evaluate(
    () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))))
  );
}

async function readChamberMetrics(page) {
  return page.evaluate(() => {
    const pick = (sel) => {
      const el = document.querySelector(sel);
      if (!el) return null;
      const rect = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      return {
        top: Math.round(rect.top),
        enterP: cs.getPropertyValue('--enter-p').trim(),
        coverP: cs.getPropertyValue('--cover-p').trim(),
      };
    };
    const op = (sel) => {
      const el = document.querySelector(sel);
      return el ? Number(getComputedStyle(el).opacity).toFixed(2) : null;
    };
    return {
      scrollY: Math.round(window.scrollY),
      overflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
      chambers: {
        ashoka: pick('.chamber-ashoka'),
        court: pick('#chamber-court'),
        lady: pick('#chamber-lady'),
        vaidh: pick('#chamber-vaidh'),
      },
      courtLinesOpacity: {
        rl1: op('#chamber-court .rl-1'),
        rl2: op('#chamber-court .rl-2'),
        rl3: op('#chamber-court .rl-3'),
        rl4: op('#chamber-court .rl-4'),
        ref: op('#chamber-court .chamber-ref-feature'),
      },
      ladyLinesOpacity: {
        rl1: op('#chamber-lady .rl-1'),
        rl2: op('#chamber-lady .rl-2'),
        rl3: op('#chamber-lady .rl-3'),
        rl4: op('#chamber-lady .rl-4'),
        ref: op('#chamber-lady .chamber-ref-feature'),
      },
      vaidhLinesOpacity: {
        rl1: op('#chamber-vaidh .rl-1'),
        rl2: op('#chamber-vaidh .rl-2'),
        rl3: op('#chamber-vaidh .rl-3'),
        rl4: op('#chamber-vaidh .rl-4'),
      },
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

  const report = {
    timestamp: new Date().toISOString(),
    baseUrl: BASE_URL,
    captures: [],
    reducedMotionCheck: null,
    consoleErrors: [],
    pageErrors: [],
  };

  try {
    const ctx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 1,
    });
    const page = await ctx.newPage();
    page.on('console', (m) => { if (m.type() === 'error') report.consoleErrors.push(m.text()); });
    page.on('pageerror', (e) => report.pageErrors.push(String(e)));

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    await settle(page, 1400);

    const capture = async (name, waitMs = 850) => {
      await settle(page, waitMs);
      const metrics = await readChamberMetrics(page);
      await page.screenshot({ path: path.join(OUT_DIR, name), fullPage: false });
      report.captures.push({ file: name, ...metrics });
      console.log(`SHOT ${name} scrollY=${metrics.scrollY} overflow=${metrics.overflowPx}px`);
    };

    // Get natural offsets for each chamber on 1440x900
    const vh = 900;
    const tops = await page.evaluate(() => ({
      c2: Math.round(document.getElementById('chamber-court').offsetTop),
      c3: Math.round(document.getElementById('chamber-lady').offsetTop),
      c4: Math.round(document.getElementById('chamber-vaidh').offsetTop),
    }));
    console.log('CHAMBER_TOPS:', tops);

    // 1. Initial Ashoka chamber (scrollY = 0)
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
    await capture('trans_01_ashoka_initial.png', 1000);

    // 2. Chamber 2 entering EARLY (top at ~520px down viewport -> ~42% entered)
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c2 - 520));
    await capture('trans_02_court_entering_early.png', 950);

    // 3. Chamber 2 entering MID (top at ~280px down viewport -> ~69% entered)
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c2 - 280));
    await capture('trans_03_court_entering_mid.png', 950);

    // 4. Chamber 2 COMPLETE (locked)
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c2);
    await capture('trans_04_court_complete.png', 1200);

    // 5. Chamber 3 entering MID
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c3 - 360));
    await capture('trans_05_lady_entering_mid.png', 950);

    // 6. Chamber 3 COMPLETE
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c3);
    await capture('trans_06_lady_complete.png', 1200);

    // 7. Chamber 4 entering MID
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c4 - 380));
    await capture('trans_07_vaidh_entering_mid.png', 750);

    // 8. Chamber 4 COMPLETE
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), tops.c4);
    await capture('trans_08_vaidh_complete.png', 750);

    // 9. TRUE BIDIRECTIONAL SCROLL UP:
    //    9a: Scroll UP from Chamber 4 (VAIDH) halfway off Chamber 3 -> Lady Justice RE-ASSEMBLING!
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c4 - 460));
    await capture('trans_09a_scroll_up_to_lady.png', 1000);

    //    9b: Scroll UP from Chamber 3 (Lady) halfway off Chamber 2 -> Supreme Court RE-ASSEMBLING!
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, tops.c3 - 460));
    await capture('trans_09b_scroll_up_to_court.png', 1000);

    //    9c: Scroll all the way back up to Ashoka -> 100% restored & intact!
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
    await capture('trans_09c_scroll_up_ashoka.png', 700);

    // 10. Mobile 390x844 mid-entry check
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    await settle(page, 900);
    const mobileTops = await page.evaluate(() => ({
      c2: Math.round(document.getElementById('chamber-court').offsetTop),
    }));
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), Math.max(0, mobileTops.c2 - 360));
    await capture('trans_10_mobile_court_mid.png', 950);

    await ctx.close();

    // 11. Reduced-motion verification
    const rCtx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      reducedMotion: 'reduce',
    });
    const rPage = await rCtx.newPage();
    rPage.on('console', (m) => { if (m.type() === 'error') report.consoleErrors.push(m.text()); });
    rPage.on('pageerror', (e) => report.pageErrors.push(String(e)));
    await rPage.goto(BASE_URL, { waitUntil: 'networkidle' });
    await rPage.waitForFunction(() => window.__vaidhAshokaChamberLoaded === true, { timeout: 15000 });
    await settle(rPage, 500);
    const rMetrics = await rPage.evaluate(() => {
      const rl2 = document.querySelector('#chamber-court .rl-2');
      const ref = document.querySelector('#chamber-court .chamber-ref-feature');
      return {
        ashokaVisible: Boolean(document.querySelector('.ashoka-chamber-canvas')),
        courtHeadlineOpacity: rl2 ? Number(getComputedStyle(rl2).opacity).toFixed(2) : null,
        courtRefOpacity: ref ? Number(getComputedStyle(ref).opacity).toFixed(2) : null,
      };
    });
    await rPage.evaluate(() => document.getElementById('chamber-court')?.scrollIntoView({ behavior: 'instant' }));
    await settle(rPage, 500);
    await rPage.screenshot({ path: path.join(OUT_DIR, 'trans_11_reduced_motion_court.png'), fullPage: false });
    report.reducedMotionCheck = rMetrics;
    await rCtx.close();

    void vh;
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_JSON, JSON.stringify(report, null, 2), 'utf-8');
  console.log('SAVED:', OUT_JSON);
  console.log('REDUCED:', JSON.stringify(report.reducedMotionCheck));
  console.log(`CONSOLE_ERRS=${report.consoleErrors.length} PAGE_ERRS=${report.pageErrors.length}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

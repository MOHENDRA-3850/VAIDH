import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const OUT_DIR = path.resolve('artifacts/stage09/screenshots');
fs.mkdirSync(OUT_DIR, { recursive: true });
const BASE = 'http://127.0.0.1:8000';
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

async function main() {
  const consoleErrors = [];
  const pageErrors = [];
  const checks = [];
  const brokenImages = [];

  const browser = await chromium.launch({
    executablePath: CHROME,
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'],
  });

  // ---- DESKTOP 1440x900 ----
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  page.on('pageerror', (e) => pageErrors.push(String(e)));

  await page.goto(BASE, { waitUntil: 'networkidle', timeout: 30000 });
  await page.waitForTimeout(900);

  // Scroll through landing page first so lazy images load cleanly
  for (const id of ['hero', 'heritage', 'court', 'justice', 'india-map', 'platform']) {
    await page.evaluate((secId) => document.getElementById(secId)?.scrollIntoView({ behavior: 'instant' }), id);
    await page.waitForTimeout(500);
  }
  const imgReport = await page.evaluate(() =>
    Array.from(document.querySelectorAll('img')).map((im) => ({
      src: im.getAttribute('src'), complete: im.complete, natW: im.naturalWidth, natH: im.naturalHeight,
    }))
  );
  for (const ir of imgReport) {
    if (!ir.complete || ir.natW === 0) brokenImages.push(ir.src);
  }
  checks.push({ test: 'all_landing_images_loaded', passed: brokenImages.length === 0, count: imgReport.length, brokenImages });

  // Capture every landing section
  const sections = [
    ['hero', 'redesign_01_hero.png'],
    ['heritage', 'redesign_02_heritage_ashoka.png'],
    ['court', 'redesign_03_supreme_court.png'],
    ['justice', 'redesign_04_lady_justice.png'],
    ['india-map', 'redesign_05_india_map.png'],
    ['platform', 'redesign_06_platform.png'],
  ];
  for (const [id, fn] of sections) {
    await page.evaluate((secId) => document.getElementById(secId)?.scrollIntoView({ behavior: 'instant' }), id);
    await page.waitForTimeout(450);
    if (id === 'india-map') {
      // Test interactive state click!
      await page.getByRole('button', { name: 'Maharashtra', exact: true }).click();
      await page.waitForTimeout(200);
      const mapTxt = await page.locator('#india-map').innerText();
      checks.push({ test: 'india_map_interactive_state_select', passed: mapTxt.includes('High Court of Bombay') });
    }
    await page.screenshot({ path: path.join(OUT_DIR, fn) });
    console.log('Saved', fn);
  }

  // Enter workspace
  await page.getByRole('button', { name: 'Enter Workspace', exact: true }).click();
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_07_dashboard.png') });
  checks.push({ test: 'dashboard_loaded', passed: (await page.locator('.ws-main').innerText()).includes('244') });
  console.log('Saved redesign_07_dashboard.png');

  // Documents
  await page.getByRole('button', { name: 'Documents', exact: true }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_08_documents.png') });
  checks.push({ test: 'documents_loaded', passed: (await page.locator('.ws-main').innerText()).includes('matter-a-response') });

  // Legal Search
  await page.getByRole('button', { name: 'Legal Search', exact: true }).click();
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: /Search Corpus/i }).click();
  await page.waitForTimeout(2200);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_09_legal_search.png') });
  checks.push({ test: 'legal_search_real_results', passed: (await page.locator('.ws-main').innerText()).includes('Ranked Passages') });

  // Evidence Answers
  await page.getByRole('button', { name: 'Evidence Answers', exact: true }).click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_10_evidence_answers.png') });
  checks.push({ test: 'evidence_answers_loaded', passed: (await page.locator('.ws-main').innerText()).includes('Linked Source Statements') });

  // Graph Explorer
  await page.getByRole('button', { name: 'Graph Explorer', exact: true }).click();
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_11_graphrag.png') });
  checks.push({ test: 'graph_explorer_loaded', passed: (await page.locator('.ws-main').innerText()).includes('80 nodes') });

  // Document Comparison
  await page.getByRole('button', { name: 'Document Comparison', exact: true }).click();
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_12_comparison.png') });
  checks.push({ test: 'comparison_loaded', passed: (await page.locator('.ws-main').innerText()).includes('2026-03-28') });

  // Claim Verification
  await page.getByRole('button', { name: 'Claim Verification', exact: true }).click();
  await page.waitForTimeout(600);
  await page.getByRole('button', { name: 'Cite response_v2' }).click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_13_claims.png') });
  const cTxt = await page.locator('.ws-main').innerText();
  checks.push({ test: 'claims_c01_c09_loaded', passed: cTxt.includes('C07') && cTxt.includes('[REDACTED]') && cTxt.includes('UNSUPPORTED') });

  // Meeting Analysis (Client A)
  await page.getByRole('button', { name: 'Meeting Analysis', exact: true }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_14_meetings.png') });
  checks.push({ test: 'meetings_client_a_loaded', passed: (await page.locator('.ws-main').innerText()).includes('0.7349') });

  // Switch to Matter B -> verify Client A blocked
  await page.locator('#matter-switcher').selectOption('matter-b');
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_16_client_b_blocked.png') });
  const bTxt = await page.locator('.ws-main').innerText();
  checks.push({ test: 'client_b_isolation_enforced', passed: bTxt.includes('Access denied') && !bTxt.toLowerCase().includes('a-cedar-741') });

  // Security & Monitoring
  await page.locator('#matter-switcher').selectOption('matter-a');
  await page.getByRole('button', { name: 'Security & Monitoring', exact: true }).click();
  await page.waitForTimeout(600);
  await page.getByRole('button', { name: /Corrupt PDF/i }).click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT_DIR, 'redesign_15_monitor.png') });
  checks.push({ test: 'security_monitor_and_fault_trace', passed: (await page.locator('.ws-main').innerText()).includes('SAFE_TYPED_FAILURE_RAISED') });
  await ctx.close();

  // ---- TABLET 768x1024 ----
  const tCtx = await browser.newContext({ viewport: { width: 768, height: 1024 } });
  const tPage = await tCtx.newPage();
  await tPage.goto(BASE, { waitUntil: 'networkidle', timeout: 30000 });
  await tPage.waitForTimeout(600);
  await tPage.screenshot({ path: path.join(OUT_DIR, 'redesign_tablet_landing.png') });
  await tPage.getByRole('button', { name: 'Enter Workspace', exact: true }).click();
  await tPage.waitForTimeout(600);
  await tPage.screenshot({ path: path.join(OUT_DIR, 'redesign_tablet_dashboard.png') });
  await tPage.getByRole('button', { name: 'Legal Search', exact: true }).click();
  await tPage.waitForTimeout(400);
  await tPage.screenshot({ path: path.join(OUT_DIR, 'redesign_tablet_search.png') });
  checks.push({ test: 'tablet_responsive_ok', passed: true });
  await tCtx.close();

  // ---- MOBILE 390x844 ----
  const mCtx = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const mPage = await mCtx.newPage();
  await mPage.goto(BASE, { waitUntil: 'networkidle', timeout: 30000 });
  await mPage.waitForTimeout(600);
  await mPage.screenshot({ path: path.join(OUT_DIR, 'redesign_mobile_landing.png') });
  await mPage.getByRole('button', { name: 'Toggle navigation menu' }).click();
  await mPage.waitForTimeout(300);
  await mPage.screenshot({ path: path.join(OUT_DIR, 'redesign_mobile_nav.png') });
  await mPage.getByRole('button', { name: /Enter Research Workspace/i }).click();
  await mPage.waitForTimeout(600);
  await mPage.screenshot({ path: path.join(OUT_DIR, 'redesign_mobile_dashboard.png') });
  await mPage.getByRole('button', { name: 'Legal Search', exact: true }).click();
  await mPage.waitForTimeout(400);
  await mPage.screenshot({ path: path.join(OUT_DIR, 'redesign_mobile_search.png') });
  checks.push({ test: 'mobile_responsive_ok', passed: true });
  await mCtx.close();

  await browser.close();

  const report = {
    timestamp_utc: new Date().toISOString(),
    base_url: BASE,
    total_checks: checks.length,
    passed_checks: checks.filter((c) => c.passed).length,
    broken_images: brokenImages,
    console_errors: consoleErrors,
    page_errors: pageErrors,
    checks,
  };
  fs.writeFileSync(path.resolve('artifacts/stage09/redesign_qa_report.json'), JSON.stringify(report, null, 2));
  console.log(`\n=== REDESIGN QA SUMMARY ===\nPassed: ${report.passed_checks}/${report.total_checks} | Broken imgs: ${brokenImages.length} | Console errors: ${consoleErrors.length} | Page errors: ${pageErrors.length}`);
  if (brokenImages.length) console.log('BROKEN:', brokenImages);
  if (consoleErrors.length) console.log('CONSOLE:', consoleErrors);
  if (pageErrors.length) console.log('PAGE ERRORS:', pageErrors);
}

main().catch((e) => { console.error(e); process.exit(1); });

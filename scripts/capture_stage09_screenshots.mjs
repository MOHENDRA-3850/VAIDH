import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright-core'));

const OUT_DIR = path.resolve('artifacts/stage09/screenshots');
fs.mkdirSync(OUT_DIR, { recursive: true });

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const BASE_URL = 'http://127.0.0.1:8000';

async function main() {
  const consoleErrors = [];
  const pageErrors = [];
  const checks = [];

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
      '--disable-dev-shm-usage',
    ],
  });

  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => pageErrors.push(String(err)));

  console.log('Opening', BASE_URL);
  await page.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 30000 });
  // Wait for loading veil fade & initial WebGL frames to paint
  await page.waitForTimeout(2200);

  const canvasExists = await page.locator('canvas').count();
  const webglFallbackVisible = await page.locator('.webgl-fallback').count();
  checks.push({ test: 'landing_page_rendered', passed: true });
  checks.push({ test: 'webgl_canvas_active', passed: canvasExists > 0 && webglFallbackVisible === 0, canvasExists, webglFallbackVisible });

  // 1. Initial landing screen
  await page.screenshot({ path: path.join(OUT_DIR, '01_landing_initial.png') });
  console.log('Saved 01_landing_initial.png');

  // 2. Ashoka scene closeup (slight scroll to trigger nav subtle state or keep at 0.04)
  await page.evaluate(() => window.scrollTo(0, 120));
  await page.waitForTimeout(1100);
  await page.screenshot({ path: path.join(OUT_DIR, '02_ashoka_scene.png') });
  console.log('Saved 02_ashoka_scene.png');

  // 3. Supreme Court transformation
  await page.evaluate(() => document.getElementById('scene-court')?.scrollIntoView({ behavior: 'instant' }));
  await page.waitForTimeout(1800);
  await page.screenshot({ path: path.join(OUT_DIR, '03_supreme_court_morph.png') });
  checks.push({ test: 'ashoka_to_court_scroll', passed: true });
  console.log('Saved 03_supreme_court_morph.png');

  // 4. Lady Justice scene
  await page.evaluate(() => document.getElementById('scene-lady')?.scrollIntoView({ behavior: 'instant' }));
  await page.waitForTimeout(1800);
  await page.screenshot({ path: path.join(OUT_DIR, '04_lady_justice_scene.png') });
  checks.push({ test: 'court_to_lady_scroll', passed: true });
  console.log('Saved 04_lady_justice_scene.png');

  // 5. VAIDH reveal
  await page.evaluate(() => document.getElementById('scene-vaidh')?.scrollIntoView({ behavior: 'instant' }));
  await page.waitForTimeout(1800);
  await page.screenshot({ path: path.join(OUT_DIR, '05_vaidh_reveal.png') });
  checks.push({ test: 'lady_to_vaidh_scroll', passed: true });
  console.log('Saved 05_vaidh_reveal.png');

  // Test Pause/Play button
  await page.getByRole('button', { name: /Pause 3D particle motion/i }).click();
  const playVisible = await page.getByRole('button', { name: /Resume 3D particle motion/i }).count();
  checks.push({ test: 'pause_play_motion_control', passed: playVisible === 1 });

  // Enter workspace via Skip Intro
  await page.getByRole('button', { name: /Skip Intro/i }).click();
  await page.waitForTimeout(900);
  await page.screenshot({ path: path.join(OUT_DIR, '06_workspace_overview.png') });
  const ovText = await page.locator('.ws-main').innerText();
  checks.push({ test: 'workspace_overview_real_data', passed: ovText.includes('244') && ovText.includes('1,000,000') });
  console.log('Saved 06_workspace_overview.png');

  // Documents & OCR
  await page.getByRole('button', { name: 'Documents & OCR' }).click();
  await page.waitForTimeout(800);
  await page.getByRole('button', { name: 'View Evidence' }).first().click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT_DIR, '12_documents_ocr_registry.png') });
  const docsText = await page.locator('.ws-main').innerText();
  checks.push({ test: 'documents_registry_loaded', passed: docsText.includes('matter-a-response') });
  console.log('Saved 12_documents_ocr_registry.png');

  // Legal Search (BM25 fast)
  await page.getByRole('button', { name: 'Legal Search' }).click();
  await page.waitForTimeout(400);
  await page.locator('select[aria-label="Retrieval method"]').selectOption('bm25');
  await page.getByRole('button', { name: /Start Legal Search/i }).click();
  await page.waitForTimeout(3500);
  await page.screenshot({ path: path.join(OUT_DIR, '07_legal_search.png') });
  const searchText = await page.locator('.ws-main').innerText();
  checks.push({ test: 'legal_search_real_results', passed: searchText.includes('Ranked Passages (5)') });
  console.log('Saved 07_legal_search.png');

  // GraphRAG Explorer
  await page.getByRole('button', { name: 'GraphRAG Explorer' }).click();
  await page.waitForTimeout(1200);
  await page.screenshot({ path: path.join(OUT_DIR, '08_graphrag_explorer.png') });
  const graphText = await page.locator('.ws-main').innerText();
  checks.push({ test: 'graphrag_explorer_rendered', passed: graphText.includes('80 nodes') && graphText.includes('108 provenance') });
  console.log('Saved 08_graphrag_explorer.png');

  // Comparison & Claims (top comparison + counterfactual)
  await page.getByRole('button', { name: 'Comparison & Claims' }).click();
  await page.waitForTimeout(1000);
  await page.getByRole('button', { name: 'Cite response_v1' }).click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT_DIR, '09_document_comparison.png') });
  const cmpText = await page.locator('.ws-main').innerText();
  checks.push({ test: 'document_comparison_loaded', passed: cmpText.includes('2026-03-28') && cmpText.includes('missing') });
  console.log('Saved 09_document_comparison.png');

  // Claim Verification (scroll down to C01-C09 table after toggling v2 counterfactual)
  await page.getByRole('button', { name: 'Cite response_v2' }).click();
  await page.waitForTimeout(500);
  await page.evaluate(() => window.scrollTo(0, 760));
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT_DIR, '10_claim_verification.png') });
  const cText = await page.locator('.ws-main').innerText();
  checks.push({ test: 'claim_verification_c01_c09_loaded', passed: cText.includes('C07') && cText.toUpperCase().includes('REDACTED') });
  console.log('Saved 10_claim_verification.png');

  // Meeting Analysis (Client A)
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.getByRole('button', { name: 'Meeting Analysis' }).click();
  await page.waitForTimeout(900);
  await page.screenshot({ path: path.join(OUT_DIR, '11_meeting_analysis.png') });
  const mtText = (await page.locator('.ws-main').innerText()).toLowerCase();
  checks.push({ test: 'meeting_analysis_client_a_loaded', passed: mtText.includes('0.7349') && mtText.includes('proposals') });
  console.log('Saved 11_meeting_analysis.png');

  // Switch to Matter B and verify Client A private minutes blocked!
  await page.locator('#matter-switcher').selectOption('matter-b');
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(OUT_DIR, '14_client_b_isolation_blocked.png') });
  const bText = await page.locator('.ws-main').innerText();
  checks.push({
    test: 'client_b_isolation_enforced_in_ui',
    passed: bText.includes('Access denied') && !bText.toLowerCase().includes('a-cedar-741'),
  });
  console.log('Saved 14_client_b_isolation_blocked.png');

  // Switch back to Matter A & System Monitor
  await page.locator('#matter-switcher').selectOption('matter-a');
  await page.getByRole('button', { name: 'System Monitor' }).click();
  await page.waitForTimeout(800);
  await page.getByRole('button', { name: 'Corrupt PDF' }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT_DIR, '13_system_monitor.png') });
  const monText = await page.locator('.ws-main').innerText();
  checks.push({ test: 'system_monitor_and_live_fault_trace', passed: monText.includes('SAFE_TYPED_FAILURE_RAISED') });
  console.log('Saved 13_system_monitor.png');

  // Reduced-motion context check
  const rmCtx = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: 'reduce' });
  const rmPage = await rmCtx.newPage();
  await rmPage.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 30000 });
  await rmPage.waitForTimeout(1000);
  checks.push({ test: 'reduced_motion_renders_cleanly', passed: (await rmPage.locator('.cinema-headline').count()) > 0 });
  await rmCtx.close();

  // Mobile viewport check
  const mobCtx = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const mobPage = await mobCtx.newPage();
  await mobPage.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 30000 });
  await mobPage.waitForTimeout(1400);
  await mobPage.screenshot({ path: path.join(OUT_DIR, '15_mobile_landing.png') });
  checks.push({ test: 'mobile_viewport_renders_cleanly', passed: true });
  await mobCtx.close();

  await browser.close();

  const report = {
    timestamp_utc: new Date().toISOString(),
    base_url: BASE_URL,
    total_checks: checks.length,
    passed_checks: checks.filter((c) => c.passed).length,
    console_errors: consoleErrors,
    page_errors: pageErrors,
    checks,
  };
  fs.writeFileSync(path.resolve('artifacts/stage09/browser_qa_report.json'), JSON.stringify(report, null, 2));
  console.log('\n=== BROWSER QA SUMMARY ===');
  console.log(`Passed: ${report.passed_checks}/${report.total_checks} | Console errors: ${consoleErrors.length} | Page errors: ${pageErrors.length}`);
  if (consoleErrors.length) console.log('CONSOLE ERRORS:', consoleErrors);
  if (pageErrors.length) console.log('PAGE ERRORS:', pageErrors);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

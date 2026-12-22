// Opens the built site for each area in headless Chrome, takes a screenshot, reports load time, heights and errors.
// Run from the repo root: node tools/site_shots.mjs <page URL, may end with ?data=...> [output folder]
import { chromium } from '../work/ext/plugin/node_modules/playwright/index.mjs';
import { mkdirSync } from 'node:fs';

const url = process.argv[2], outDir = process.argv[3] ?? 'work/shots';
mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const probes = { yotei: [140.8114, 42.8266], chikyu: [140.983, 42.313], shiripa: [140.725, 43.22] };
for (const [area, probe] of Object.entries(probes)) {
  const page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e.message).slice(0, 200)));
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errors.push(m.text().slice(0, 200)); });
  page.on('requestfailed', (r) => errors.push(`failed ${r.url()} ${r.failure()?.errorText}`));
  await page.goto(`${url}#${area}`);
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 120000 }).catch(() => errors.push('not ready in 120 s'));
  await page.waitForTimeout(2500);
  const r = await page.evaluate((p) => ({ idleMs: window.__idleMs, info: document.getElementById('info').textContent,
    height: window.__map?.queryTerrainElevation(p), mapErrors: (window.__log ?? []).slice(0, 3) }), probe);
  await page.screenshot({ path: `${outDir}/site_${area}.png` });
  console.log(area, JSON.stringify({ ...r, errors: errors.slice(0, 4) }));
  await page.close();
}
await browser.close();

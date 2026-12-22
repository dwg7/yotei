// S1 / C8 check: opens viewer-maplibre in the system Chrome (headless, via playwright from the plugin's dev dependencies),
// waits for the map to be idle, collects console messages and map errors, reads terrain elevations at known places and
// takes screenshots. Needs tools/serve_viewer.mjs running. Run from the repo root:
//   node tools/s1_check.mjs <maplibre version> [name]      e.g. node tools/s1_check.mjs 6.11.1
import { chromium } from '../work/ext/plugin/node_modules/playwright/index.mjs';
import { mkdirSync } from 'node:fs';

const ver = process.argv[2] ?? '6.11.1';
const name = process.argv[3] ?? `ml${ver}`;
const base = process.env.BASE ?? 'http://127.0.0.1:8788';
mkdirSync('work/shots', { recursive: true });

const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
const consoleLines = [];
page.on('console', (m) => consoleLines.push(`[${m.type()}] ${m.text().slice(0, 300)}`));
page.on('pageerror', (e) => consoleLines.push(`[pageerror] ${String(e.message).slice(0, 300)}`));
const failed = [];
page.on('requestfailed', (r) => failed.push(`${r.url().slice(0, 120)} ${r.failure()?.errorText}`));
const bad = [];
page.on('response', (r) => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url().slice(0, 120)}`); });

const url = `${base}/?ml=${ver}${process.env.EXTRA ?? ''}`;
await page.goto(url);
let ok = true;
try { await page.waitForFunction(() => window.__ready === true, null, { timeout: 120000 }); } catch { ok = false; }
const out = await page.evaluate(() => {
  const m = window.__map;
  const q = (lng, lat) => m ? m.queryTerrainElevation([lng, lat]) : null;
  return {
    ready: window.__ready, idleMs: window.__idleMs, firstTerrainMs: window.__firstTerrainMs, log: window.__log,
    summit: q(140.8115, 42.8266), crater: q(140.8113, 42.8262), foot: q(140.7600, 42.8900), center: m?.getCenter(),
    terrain: m?.getTerrain(), loaded: m?.loaded(), zoom: m?.getZoom(),
  };
});
await page.screenshot({ path: `work/shots/${name}_oblique.png` });
// top-down view for the hillshade
await page.evaluate(() => { window.__map.jumpTo({ pitch: 0, bearing: 0, zoom: 12.3 }); });
await page.waitForFunction(() => window.__map.loaded(), null, { timeout: 60000 }).catch(() => {});
await page.waitForTimeout(1500);
await page.screenshot({ path: `work/shots/${name}_top.png` });
// transect across the east edge of the bundle (window east edge is lon 140.9412): heights inside and outside
await page.evaluate(() => { window.__map.jumpTo({ center: [140.9412, 42.83], zoom: 13, pitch: 0, bearing: 0 }); });
await page.waitForFunction(() => window.__map.loaded(), null, { timeout: 60000 }).catch(() => {});
await page.waitForTimeout(1500);
const edge = await page.evaluate(() => [140.930, 140.935, 140.938, 140.940, 140.9405, 140.941, 140.9415, 140.942, 140.943, 140.945, 140.950].map((lng) => [lng, Math.round(window.__map.queryTerrainElevation([lng, 42.83]) ?? -9999)]));
await page.screenshot({ path: `work/shots/${name}_edge.png` });
console.log(JSON.stringify({ url, edgeTransect: edge, waited: ok, ...out, consoleErrors: consoleLines.filter((l) => /^\[(error|pageerror|warning)\]/.test(l)).slice(0, 12), requestFailed: failed.slice(0, 6), http4xx5xx: bad.slice(0, 6) }, null, 1));
await browser.close();

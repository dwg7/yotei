// C9f: oblique view at the sea cliff of a coastal site, per sea variant, in MapLibre 6.11.1 with the plugin (demorderoffset 0);
// also reads the terrain height along a line from the cliff out to sea. Needs tools/serve_viewer.mjs running.
// Run from the repo root: node tools/c9f_shots.mjs   (camera points from work/c9f_points.json, see tools/c9f_view_points.py)
import { chromium } from '../work/ext/plugin/node_modules/playwright/index.mjs';
import { readFileSync, mkdirSync } from 'node:fs';
const base = 'http://127.0.0.1:8788';
const pts = JSON.parse(readFileSync('work/c9f_points.json', 'utf8'));
mkdirSync('work/shots', { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const out = {};
for (const site of Object.keys(pts)) for (const v of ['S', 'A', 'B']) {
  const p = pts[site];
  const page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
  const errs = []; page.on('pageerror', (e) => errs.push(String(e.message).slice(0, 200)));
  page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text().slice(0, 200)); });
  const url = `${base}/?ml=6.11.1&lng=${p.lon}&lat=${p.lat}&z=15&pitch=72&bearing=${p.bearing_look_landward}&bundle=${base}/b/${site}_${v}&demorderoffset=0`;
  await page.goto(url);
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 120000 }).catch(() => {});
  await page.waitForFunction(() => window.__map.loaded(), null, { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(2500);
  const line = await page.evaluate(({ p }) => {
    const b = p.bearing_to_sea * Math.PI / 180, res = [];
    for (const d of [-60, -30, 0, 30, 60, 100, 150, 250, 400, 600]) {
      const lat = p.lat + d * Math.cos(b) / 110574, lon = p.lon + d * Math.sin(b) / (111320 * Math.cos(p.lat * Math.PI / 180));
      res.push([d, Math.round((window.__map.queryTerrainElevation([lon, lat]) ?? -9999) * 10) / 10]);
    }
    return res;
  }, { p });
  await page.screenshot({ path: `work/shots/c9f_${site}_${v}.png` });
  out[`${site}_${v}`] = { ready: await page.evaluate(() => window.__ready === true), heightsAlongLineToSea_m: line, errors: errs.filter((e) => !/404/.test(e)).slice(0, 3) };
  await page.close();
}
console.log(JSON.stringify(out));
await browser.close();

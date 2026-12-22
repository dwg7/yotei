// Builds Web Mercator Terrarium PNGs with the plugin's DemArchive (built plugin, in Node) from one of our bundles and writes
// work/mtiles/<tag>/<z>/<x>/<y>.png. Default site: the Yotei pilot (a 5 x 5 block of tiles around the summit). With a
// site name (e.g. chikyu_A) it uses out_<site>/index.json, work_<site>/hpxd and every tile that touches the site's window
// (documentation/reports/<site>_inventory.json, window_lonlat).
// Run from the repo root: node --experimental-transform-types tools/plugin_tiles.mjs <z> <orderOffset> <tag> [site]
import { readFileSync, existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { DemArchive } from '../work/ext/plugin/build/index.js';

const [z, off, tag, site] = [Number(process.argv[2] ?? 12), Number(process.argv[3] ?? -1), process.argv[4] ?? 'ours', process.argv[5]];
const sfx = site ? '_' + site : '';
const index = JSON.parse(readFileSync(`out${sfx}/index.json`, 'utf8'));
const read = async (face, order, ix, iy) => {
  const p = `work${sfx}/hpxd/${order}/${ix}_${iy}.bin`;
  return existsSync(p) ? new Uint8Array(readFileSync(p)) : undefined;
};
const arch = new DemArchive(read, Promise.resolve(index), { orderOffset: off, cacheOutput: 4000, cacheTiles: 100000 });
const n = 2 ** z;
const tx = (lon) => Math.floor((lon + 180) / 360 * n);
const ty = (lat) => Math.floor((1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * n);
let x0, x1, y0, y1;
if (site) {
  const inv = JSON.parse(readFileSync(`documentation/reports/${site}_inventory.json`, 'utf8'));
  const [w, s, e, nn] = inv.window_lonlat;
  [x0, x1, y0, y1] = [tx(w), tx(e), ty(nn), ty(s)];
} else {
  const cx = tx(140.8115), cy = ty(42.8266); [x0, x1, y0, y1] = [cx - 2, cx + 2, cy - 2, cy + 2];
}
let count = 0;
for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) {
  const png = await arch.mercatorTile(z, x, y);
  const d = `work/mtiles/${tag}/${z}/${x}`; mkdirSync(d, { recursive: true });
  writeFileSync(`${d}/${y}.png`, png); count++;
}
console.log(JSON.stringify({ tag, z, off, x: [x0, x1], y: [y0, y1], tiles: count }));

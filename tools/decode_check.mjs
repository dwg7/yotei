// C10: decode our hpxd v2 tiles with the plugin's own decoder (vendor/plugin/dem.ts, class DemArchive) and compare the
// result with the values the Python encoder model expects (work/dec/*.f32). Exact equality is required.
// Run from the repo root: node --experimental-transform-types tools/decode_check.mjs
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { DemArchive } from '../vendor/plugin/dem.ts';

const index = JSON.parse(readFileSync('out/index.json', 'utf8'));
const read = async (face, order, ix, iy) => {
  const p = `work/hpxd/${order}/${ix}_${iy}.bin`;
  return existsSync(p) ? new Uint8Array(readFileSync(p)) : undefined;
};
const arch = new DemArchive(read, Promise.resolve(index), { cacheTiles: 100000 });
let tiles = 0, pixels = 0, bad = 0, badTiles = 0, maxdiff = 0, nanMismatch = 0, validMismatch = 0;
for (let order = index.minOrder; order <= index.maxOrder; order++) {
  for (const f of readdirSync(`work/hpxd/${order}`)) {
    const [ix, iy] = f.slice(0, -4).split('_').map(Number);
    const g = await arch.grid(1, order, ix, iy);
    if (!g) { badTiles++; console.log('NULL tile', order, ix, iy); continue; }
    const exp = new Float32Array(readFileSync(`work/dec/${order}/${ix}_${iy}.f32`).buffer.slice(0));
    const vp = `work/dec/${order}/${ix}_${iy}.v`;
    const expValid = existsSync(vp) ? new Uint8Array(readFileSync(vp)) : null;
    let b = 0;
    for (let i = 0; i < exp.length; i++) {
      const d = Math.abs(g.fill[i] - exp[i]);
      if (!(d === 0)) { b++; if (d > maxdiff || Number.isNaN(d)) maxdiff = Number.isNaN(d) ? 1e9 : d; }
      if (expValid ? !g.valid || g.valid[i] !== expValid[i] : g.valid && g.valid[i] !== 1) validMismatch++;
    }
    tiles++; pixels += exp.length; bad += b; if (b) badTiles++;
  }
}
console.log(`tiles decoded ${tiles}, pixels ${pixels}, differing pixels ${bad} (in ${badTiles} tiles), max abs difference ${maxdiff}, validity mismatches ${validMismatch}`);
process.exit(bad || badTiles || validMismatch ? 1 : 0);

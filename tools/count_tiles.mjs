// Phase 0 survey (2026-12-22): EqualTiles tiles covering the Hokkaido source files, per Norder. Read-only.
// Run: node --experimental-strip-types tools/count_tiles.mjs   (paths below point at slate's source-store)
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { locToXYF, nestOf } from '../vendor/healpix.ts';

const R = 6378137, D2R = Math.PI / 180;
const e2 = 0.00669437999014, e = Math.sqrt(e2);
const q = (p) => (1 - e2) * (Math.sin(p) / (1 - e2 * Math.sin(p) ** 2) + Math.atanh(e * Math.sin(p)) / e);
const qp = q(Math.PI / 2);
const authalicZ = (latDeg) => q(latDeg * D2R) / qp; // sin(authalic latitude)
const merc = (x, y) => [x / R / D2R, Math.atan(Math.sinh(y / R)) / D2R];

const BBOX = { w: 139.2, e: 146.0, s: 41.3, n: 45.6 }; // Hokkaido main island, generous
const ROOT = '/Volumes/Migrate-2025-04/github/hfu-mapterhorn/pipelines/source-store';
const ORDERS = [9, 10, 11, 12, 13, 14];
const out = {};

for (const src of ['jpnational1', 'jpnational5', 'jpnational10', 'jpnationalsea']) {
  const rows = readFileSync(`${ROOT}/${src}/bounds.csv`, 'utf8').trim().split('\n').slice(1);
  const sets = Object.fromEntries(ORDERS.map((k) => [k, new Set()]));
  const faces = {};
  let n = 0, px = 0, minLat = 90, maxLat = -90, areaKm2 = 0;
  const pxSize = [];
  for (const line of rows) {
    const [name, l, b, r, t, w, h] = line.split(',');
    const [lon0, lat0] = merc(+l, +b), [lon1, lat1] = merc(+r, +t);
    const clon = (lon0 + lon1) / 2, clat = (lat0 + lat1) / 2;
    if (clon < BBOX.w || clon > BBOX.e || clat < BBOX.s || clat > BBOX.n) continue;
    n++; px += +w * +h;
    minLat = Math.min(minLat, lat0); maxLat = Math.max(maxLat, lat1);
    if (pxSize.length < 3) pxSize.push([name, ((lon1 - lon0) / +w * 3600).toFixed(4), ((lat1 - lat0) / +h * 3600).toFixed(4)]);
    areaKm2 += (lon1 - lon0) * D2R * R * Math.cos(clat * D2R) / 1000 * ((lat1 - lat0) * D2R * R / 1000) / Math.cos(clat * D2R) * Math.cos(clat * D2R);
    for (const [lo, la] of [[lon0, lat0], [lon1, lat0], [lon0, lat1], [lon1, lat1], [clon, clat]]) {
      const f = locToXYF(authalicZ(la), lo * D2R);
      faces[f.face] = (faces[f.face] ?? 0) + 1;
      for (const k of ORDERS) {
        const s = 2 ** k;
        const ix = Math.floor(f.x * s), iy = Math.floor(f.y * s);
        sets[k].add(nestOf(k, f.face, ix, iy));
      }
    }
  }
  out[src] = { files: n, sourcePixels: px, approxAreaKm2: Math.round(areaKm2), latRange: [minLat.toFixed(2), maxLat.toFixed(2)], faceHits: faces, sampleCellArcsec: pxSize, tiles: Object.fromEntries(ORDERS.map((k) => [k, sets[k].size])) };
}
console.log(JSON.stringify(out, null, 1));

// Where the polar cap / equatorial belt boundary (z = 2/3) sits in geodetic latitude, and which faces Hokkaido landmarks fall in.
let lo = 40, hi = 44;
for (let i = 0; i < 60; i++) { const m = (lo + hi) / 2; authalicZ(m) < 2 / 3 ? (lo = m) : (hi = m); }
console.log('cap/belt boundary geodetic latitude =', lo.toFixed(4));
for (const [name, lon, lat] of [['Yotei', 140.811, 42.827], ['Hakodate', 140.729, 41.769], ['Matsumae', 140.108, 41.431], ['Sapporo', 141.35, 43.06], ['Wakkanai', 141.67, 45.42], ['Nemuro', 145.58, 43.33], ['Nagasaki', 129.49, 33.64]]) {
  const f = locToXYF(authalicZ(lat), lon * D2R); console.log(name, 'face', f.face);
}

// Local static server for the S1 viewer check: HTTP Range support, CORS, bound to 127.0.0.1 only.
//   /bundle/*   -> out/                              (our pilot bundle: index.json, face1.pmtiles)
//   /b/<site_variant>/* -> out_<site_variant>/       (coastal pilot bundles, e.g. /b/chikyu_A/)
//   /plugin/*   -> work/ext/plugin/build/            (maplibre-gl-equaltiles, built from yuiseki's repository)
//   /ml/<ver>/* -> work/ext/ml/<ver>/node_modules/maplibre-gl/dist/
//   everything else -> viewer-maplibre/
// Run from the repo root: node tools/serve_viewer.mjs [port]
import { createServer } from 'node:http';
import { createReadStream, statSync } from 'node:fs';
import { extname, join, normalize, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..');
const port = Number(process.argv[2] ?? 8788);
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.map': 'application/json', '.png': 'image/png', '.pmtiles': 'application/octet-stream' };

function target(url) {
  const p = decodeURIComponent(url.split('?')[0]);
  let base, rest;
  let m;
  if ((m = p.match(/^\/bundle\/(.*)$/))) { base = join(root, 'out'); rest = m[1]; }
  else if ((m = p.match(/^\/b\/([A-Za-z0-9_]+)\/(.*)$/))) { base = join(root, 'out_' + m[1]); rest = m[2]; }
  else if ((m = p.match(/^\/plugin\/(.*)$/))) { base = join(root, 'work/ext/plugin/build'); rest = m[1]; }
  else if ((m = p.match(/^\/ml\/([0-9.]+)\/(.*)$/))) { base = join(root, 'work/ext/ml', m[1], 'node_modules/maplibre-gl/dist'); rest = m[2]; }
  else { base = join(root, 'viewer-maplibre'); rest = p === '/' ? 'index.html' : p.slice(1); }
  const full = normalize(join(base, rest));
  return full.startsWith(base) ? full : null;
}

createServer((req, res) => {
  const f = target(req.url);
  let st;
  try { st = f && statSync(f); } catch { st = null; }
  if (!st || !st.isFile()) { console.log('404', req.url); res.writeHead(404, { 'Access-Control-Allow-Origin': '*' }); res.end('not found'); return; }
  const h = { 'Content-Type': types[extname(f)] ?? 'application/octet-stream', 'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store' };
  const range = req.headers.range?.match(/^bytes=(\d*)-(\d*)$/);
  if (range) {
    const start = range[1] === '' ? Math.max(0, st.size - Number(range[2])) : Number(range[1]);
    const end = range[1] === '' || range[2] === '' ? st.size - 1 : Math.min(Number(range[2]), st.size - 1);
    if (start > end || start >= st.size) { res.writeHead(416, { ...h, 'Content-Range': `bytes */${st.size}` }); res.end(); return; }
    res.writeHead(206, { ...h, 'Content-Range': `bytes ${start}-${end}/${st.size}`, 'Content-Length': end - start + 1 });
    if (req.method === 'HEAD') { res.end(); return; }
    createReadStream(f, { start, end }).pipe(res);
  } else {
    res.writeHead(200, { ...h, 'Content-Length': st.size });
    if (req.method === 'HEAD') { res.end(); return; }
    createReadStream(f).pipe(res);
  }
}).listen(port, '127.0.0.1', () => console.log(`serving on http://127.0.0.1:${port}`));

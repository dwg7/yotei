// Local check of the site: docs/ and dist/ on 127.0.0.1:8789, with Range support. Open
// http://127.0.0.1:8789/?data=http://127.0.0.1:8789/dist/
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const types = { '.html': 'text/html; charset=utf-8', '.mjs': 'text/javascript', '.md': 'text/plain; charset=utf-8' };
http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (p === '/') p = '/index.html';
  const m = /^\/dist\/([A-Za-z0-9_-]+\.equat)$/.exec(p);
  const file = m ? path.join(process.env.DIST ?? path.join(root, 'dist'), m[1]) : /^\/[A-Za-z0-9_.-]+$/.test(p) ? path.join(root, 'docs', p.slice(1)) : null;
  if (!file || !fs.existsSync(file)) { res.writeHead(404).end(); return; }
  const size = fs.statSync(file).size;
  const head = { 'content-type': types[path.extname(file)] ?? 'application/octet-stream', 'accept-ranges': 'bytes' };
  const r = /^bytes=(\d+)-(\d*)$/.exec(req.headers.range ?? '');
  if (!r) { res.writeHead(200, { ...head, 'content-length': size }); fs.createReadStream(file).pipe(res); return; }
  const from = Number(r[1]), to = Math.min(r[2] ? Number(r[2]) : size - 1, size - 1);
  res.writeHead(206, { ...head, 'content-range': `bytes ${from}-${to}/${size}`, 'content-length': to - from + 1 });
  fs.createReadStream(file, { start: from, end: to }).pipe(res);
}).listen(8789, '127.0.0.1', () => console.log('http://127.0.0.1:8789/?data=http://127.0.0.1:8789/dist/'));

// Builds docs/ (GitHub Pages): one index.html with MapLibre, the EqualTiles plugin, the equat reader and the styles
// inline; MapLibre's worker file beside it. Needs tools/fetch_ext.sh first. Run: node tools/build_docs.mjs
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const ext = path.join(root, 'work/ext');
const { build } = await import(path.join(ext, 'equat/node_modules/esbuild/lib/main.js'));
const ml = path.join(ext, 'equat/node_modules/maplibre-gl');
const docs = path.join(root, 'docs');
fs.mkdirSync(docs, { recursive: true });

const out = await build({
  entryPoints: [path.join(root, 'demo/main.ts')], outdir: path.join(root, 'work/docs-build'), write: false,
  bundle: true, metafile: true, format: 'esm', platform: 'browser', target: 'es2022', minify: true, legalComments: 'none',
  loader: { '.css': 'css' }, external: ['node:*'],
  alias: { '@equat/reader': path.join(ext, 'equat/packages/reader/src/index.ts'), '@equat/core': path.join(ext, 'equat/packages/core/src/index.ts'),
    'maplibre-gl-scale-hash': path.join(ext, 'scale-hash/src/index.ts') },
  nodePaths: [path.join(ext, 'equat/node_modules')],
});
const js = out.outputFiles.find((f) => f.path.endsWith('.js')).text;
const css = (out.outputFiles.find((f) => f.path.endsWith('.css'))?.text ?? '') + fs.readFileSync(path.join(root, 'demo/site.css'), 'utf8');
const html = fs.readFileSync(path.join(root, 'demo/index.html'), 'utf8')
  .replace('/*CSS*/', () => css.replaceAll('</style', '<\\/style'))
  .replace('/*JS*/', () => js.replaceAll('</script', '<\\/script'));
fs.writeFileSync(path.join(docs, 'index.html'), html);
fs.copyFileSync(path.join(ml, 'dist/maplibre-gl-worker.mjs'), path.join(docs, 'maplibre-gl-worker.mjs'));
fs.writeFileSync(path.join(docs, '.nojekyll'), '');

const version = (d) => JSON.parse(fs.readFileSync(path.join(d, 'package.json'), 'utf8')).version;
const licence = (d) => { const f = fs.readdirSync(d).find((n) => /^(licen[sc]e|copying)/i.test(n)); return f ? fs.readFileSync(path.join(d, f), 'utf8').trim() : null; };
let notice = '# Third-party notices\n\n`index.html` and `maplibre-gl-worker.mjs` contain the software below. Their licences are their own.\n\n' +
  '- maplibre-gl-equaltiles (CC0-1.0) by yuiseki, commit 2d8c7ed\n- equat reader and core (CC0-1.0) by hfu, commit 08b47a1\n- maplibre-gl-scale-hash (CC0-1.0) by hfu, commit c3be88d\n- maplibre-gl-scale-denominator-control (CC0-1.0) by hfu, commit f3dd909\n\n';
// every npm package that esbuild actually put into the file (MapLibre's own bundled libraries are listed in its licence file)
const dirs = new Map();
for (const input of Object.keys(out.metafile.inputs)) {
  const m = /^(.*node_modules\/(?:@[^/]+\/)?[^/]+)\//.exec(input);
  if (m) dirs.set(m[1].split('node_modules/').pop(), path.resolve(m[1]));
}
for (const [name, d] of [...dirs].sort()) {
  const pj = JSON.parse(fs.readFileSync(path.join(d, 'package.json'), 'utf8')); const text = licence(d);
  notice += `## ${name} ${pj.version} (${pj.license})\n\n` + (text ? `\`\`\`\n${text}\n\`\`\`\n\n` : `No licence file in the package; see ${pj.homepage ?? pj.repository?.url ?? name}.\n\n`);
}
// The plugin comes as one built file, so esbuild cannot see inside it: its own source map names what it carries.
const plugin = path.join(ext, 'plugin');
const carried = JSON.parse(fs.readFileSync(path.join(plugin, 'build/index.js.map'), 'utf8')).sources;
const packages = new Set(carried.map((s) => /node_modules\/((?:@[^/]+\/)?[^/]+)\//.exec(s)?.[1]).filter(Boolean));
notice += '# Inside maplibre-gl-equaltiles\n\n';
for (const name of [...packages].sort()) {
  const d = path.join(plugin, 'node_modules', name);
  const pj = JSON.parse(fs.readFileSync(path.join(d, 'package.json'), 'utf8')); const text = licence(d);
  if (dirs.has(name) && version(dirs.get(name)) === pj.version) continue;      // already listed above
  notice += `## ${name} ${pj.version} (${pj.license})\n\n` + (text ? `\`\`\`\n${text}\n\`\`\`\n\n` : `No licence file in the package; see ${pj.homepage ?? pj.repository?.url ?? name}.\n\n`);
}
const vendored = carried.filter((s) => s.includes('/vendor/')).map((s) => path.basename(s));
if (vendored.length) notice += `## ${vendored.join(', ')}, copied from EqualTiles\n\n\`\`\`\n${fs.readFileSync(path.join(plugin, 'src/vendor/LICENSE'), 'utf8').trim()}\n\`\`\`\n\n`;
fs.writeFileSync(path.join(docs, 'THIRD_PARTY_NOTICES.md'), notice);
console.log(`docs/index.html ${(html.length / 1e6).toFixed(2)} MB, MapLibre ${version(ml)}`);

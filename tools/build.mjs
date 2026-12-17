// Build step: packs the bundled base textures into one zip and assembles dist/, a self-contained
// static copy of the viewer (about 25 files) for private hosting. Never copies local-packs.
// Usage: node tools/build.mjs
import { readdirSync, readFileSync, writeFileSync, mkdirSync, rmSync, statSync, copyFileSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { writeZip } from '../src/zip.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const walk = (d) => readdirSync(d).flatMap((n) => { const p = join(d, n); return statSync(p).isDirectory() ? walk(p) : [p]; });

// 1. assets/base-pack.zip (store-only: PNGs are already compressed)
const baseDir = join(ROOT, 'assets', 'base-pack');
const files = walk(baseDir).filter((p) => !p.endsWith('manifest.json')).sort()
  .map((p) => [relative(baseDir, p).split('\\').join('/'), readFileSync(p)]);
const zip = writeZip(files);
writeFileSync(join(ROOT, 'assets', 'base-pack.zip'), zip);
console.log(`assets/base-pack.zip: ${files.length} files, ${(zip.length / 1024).toFixed(0)} KiB`);

// 2. dist/
const dist = join(ROOT, 'dist');
rmSync(dist, { recursive: true, force: true });
const copy = (rel) => { const to = join(dist, rel); mkdirSync(dirname(to), { recursive: true }); copyFileSync(join(ROOT, rel), to); };
const list = [
  'index.html', 'styles.css',
  ...readdirSync(join(ROOT, 'src')).filter((n) => n.endsWith('.js')).map((n) => `src/${n}`),
  ...readdirSync(join(ROOT, 'vendor', 'three')).map((n) => `vendor/three/${n}`),
  'assets/base-pack.zip', 'assets/base-pack/LICENSE.md', 'assets/base-pack/CREDITS.md',
  ...readdirSync(join(ROOT, 'examples')).filter((n) => /\.(schem|litematic|nbt|json)$/.test(n)).map((n) => `examples/${n}`),
  'baseline/rs_v1/archive_catalog.json',
];
for (const f of list) copy(f);
// bundle.json: the binary files again, base64-encoded, for hosts that only serve text and image types.
const binary = list.filter((f) => /\.(zip|schem|litematic|nbt)$/.test(f));
writeFileSync(join(dist, 'bundle.json'), JSON.stringify(Object.fromEntries(binary.map((f) => [f, readFileSync(join(ROOT, f)).toString('base64')]))));
console.log(`dist/: ${list.length + 1} files (bundle.json carries ${binary.length} binaries)`);

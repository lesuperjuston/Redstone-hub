// Render schematics to PNGs with the viewer page in headless Chromium.
// usage: node tools/shot.mjs out_dir file.schem[:view[:fill=X,Y,Z=V[+X,Y,Z=V...]]] ...
//   view: iso | front | side | top | back (default iso). Optional fill sets a comparator-test
//   block's fill (the sim reads it) and runs the sim to stable before the shot.
//   press=X,Y,Z[*N][+...] in its place uses a button or lever N times, running to stable after each.
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { join, extname, dirname, basename, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png' };
const [out, ...jobs] = process.argv.slice(2);
const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  try { const body = await readFile(join(ROOT, path === '/' ? 'index.html' : path)); res.writeHead(200, { 'content-type': TYPES[extname(path)] ?? 'application/octet-stream' }); res.end(body); } catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await (await browser.newContext({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 2 })).newPage();
await page.goto(`http://127.0.0.1:${server.address().port}/index.html`);
await page.waitForFunction(() => window.__rv?.sim && window.__rv.renderer.stats().triangles > 0, null, { timeout: 60000 });
let loaded = '';
for (const job of jobs) {
  const [file, view = 'iso', fill] = job.split(':');
  if (file !== loaded) {
    await page.setInputFiles('#fileInput', resolve(file));
    await page.waitForFunction((n) => window.__rv.fileName === n && window.__rv.renderer.stats().triangles > 0, basename(file), { timeout: 60000 });
    await page.waitForTimeout(5000);                 // let refreshWorld finish its own refit
    loaded = file;
  }
  if (fill?.startsWith('press=')) {
    const uses = fill.slice(6).split('+').map((f) => f.split('*'));
    await page.evaluate(async (uses) => {
      const { packPos } = await import('./src/sim.js');
      const a = window.__rv;
      for (const [p, n = 1] of uses) for (let i = 0; i < n; i++) { a.sim.press(packPos(...p.split(',').map(Number))); a.tl.runUntilStable({ maxTicks: 2000 }); }
    }, uses);
  } else if (fill) {
    const sets = fill.replace('fill=', '').split('+').map((f) => f.split('='));   // x,y,z=V[+x,y,z=V]
    await page.evaluate(async (sets) => {
      const { packPos } = await import('./src/sim.js');
      const a = window.__rv;
      for (const [p, v] of sets) a.sim.props(packPos(...p.split(',').map(Number))).fill = v;
      a.sim.settle(); a.tl.runUntilStable({ maxTicks: 2000 });
    }, sets);
  }
  await page.evaluate((v) => {
    const r = window.__rv.renderer;
    r.fit(null, v);
  }, view);
  await page.waitForTimeout(800);
  const name = `${basename(file, '.schem')}_${view}${fill?.startsWith('press=') ? '_example' : fill ? '_' + fill.split('+').map((f) => f.split('=').pop()).join('_') : ''}.png`;
  await page.locator('#canvas').screenshot({ path: join(out, name) });
  console.log(join(out, name));
}
await browser.close(); server.close();

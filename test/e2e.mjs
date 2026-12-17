// Browser test for the viewer page (M5). Needs Chromium + Playwright; not part of `npm test`.
// Usage: npm run build && npm run e2e
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { join, extname, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { test, before, after } from 'node:test';

const require = createRequire(import.meta.url);
const { chromium, devices } = require('playwright');
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png' };

let server, base, browser;
before(async () => {
  server = createServer(async (req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    try {
      const body = await readFile(join(ROOT, path === '/' ? 'index.html' : path));
      res.writeHead(200, { 'content-type': TYPES[extname(path)] ?? 'application/octet-stream' }); res.end(body);
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  base = `http://127.0.0.1:${server.address().port}/index.html`;
  browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
});
after(async () => { await browser?.close(); server?.close(); });

async function open(opts = { viewport: { width: 1440, height: 900 } }) {
  const ctx = await browser.newContext(opts);
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error' && !/404/.test(m.text())) errors.push(m.text()); });
  await page.goto(base);
  await page.waitForFunction(() => window.__rv?.sim && window.__rv.renderer.stats().triangles > 0, null, { timeout: 30000 });
  return { ctx, page, errors };
}

const PLUS = [13, 2, 8], LO = [7, 3, 7]; // hex counter ports (test/parity/sim/hex_counter_255.ports.json)

test('loads, renders the default example, no page errors', async () => {
  const { ctx, page, errors } = await open();
  const s = await page.evaluate(() => ({ name: window.__rv.fileName, ...window.__rv.renderer.stats() }));
  assert.equal(s.name, 'hex_counter_255_v1.schem');
  assert.ok(s.triangles > 1000);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('tapping the +1 button with the mouse drives the counter', async () => {
  const { ctx, page, errors } = await open();
  const at = await page.evaluate((target) => {
    const a = window.__rv, r = document.querySelector('#canvas').getBoundingClientRect();
    for (let y = 2; y < r.height; y += 3) for (let x = 2; x < r.width; x += 3) {
      const h = a.renderer.pick(x, y);
      if (h && h.join() === target.join()) return [x + r.left, y + r.top];
    }
    return null;
  }, PLUS);
  assert.ok(at, '+1 button visible in the default view');
  for (let i = 0; i < 3; i++) {
    await page.mouse.click(...at);
    await page.evaluate(() => window.__rv.tl.runUntilStable({ maxTicks: 400 }));
  }
  const lo = await page.evaluate(async (p) => { const { packPos } = await import('./src/sim.js'); return window.__rv.sim.signalAt(packPos(...p)); }, LO);
  assert.equal(lo, 3);
  // rewind with the keyboard
  const t0 = await page.evaluate(() => window.__rv.tl.t);
  await page.keyboard.press(',');
  assert.equal(await page.evaluate(() => window.__rv.tl.t), t0 - 1);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('single-layer slice draws fewer triangles and All restores', async () => {
  const { ctx, page } = await open();
  const all = await page.evaluate(() => window.__rv.renderer.stats().triangles);
  await page.click('#sliceOne'); await page.waitForTimeout(150);
  const one = await page.evaluate(() => window.__rv.renderer.stats().triangles);
  await page.click('#sliceAll'); await page.waitForTimeout(150);
  const back = await page.evaluate(() => window.__rv.renderer.stats().triangles);
  assert.ok(one > 0 && one < all, `${one} < ${all}`);
  assert.equal(back, all);
  await ctx.close();
});

test('every example opens', async () => {
  const { ctx, page, errors } = await open();
  const opts = await page.$$eval('#selExample option', (os) => os.map((o) => o.value).filter(Boolean));
  assert.ok(opts.length >= 4);
  for (const o of opts) {
    await page.selectOption('#selExample', o);
    await page.waitForFunction((n) => window.__rv.fileName === n.split('/').pop(), o, { timeout: 15000 });
  }
  assert.deepEqual(errors, []);
  await ctx.close();
});

test('overlay pack import is stored and stacked', async () => {
  const { ctx, page, errors } = await open();
  await page.click('[data-tab="packs"]');
  await page.setInputFiles('#packInput', join(ROOT, 'test/fixtures/packs/overlay_pack.zip'));
  await page.waitForFunction(() => window.__rv.layers?.length >= 2, null, { timeout: 15000 });
  assert.equal(await page.locator('#tab-packs .pack[data-id]').count(), 1);
  assert.deepEqual(errors, []);
  await ctx.close();
});

for (const [name, dev] of [['phone', devices['iPhone 14']], ['tablet portrait', devices['iPad Pro 11']]]) {
  test(`${name}: no horizontal overflow, timeline on screen, panel toggle reachable`, async () => {
    const { ctx, page } = await open({ ...dev });
    const m = await page.evaluate(() => {
      const r = (s) => document.querySelector(s).getBoundingClientRect();
      return { w: innerWidth, sw: document.documentElement.scrollWidth, h: innerHeight, tl: r('.timeline').bottom, btn: r('#btnPanel').right };
    });
    assert.equal(m.sw, m.w);
    assert.ok(m.tl <= m.h + 1);
    assert.ok(m.btn <= m.w + 1);
    await ctx.close();
  });
}

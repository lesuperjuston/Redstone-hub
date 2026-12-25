// Render a schematic as a picture with vanilla (or any) textures and a true-to-scale player in it.
// usage: node tools/scene.mjs out.png file.schem --pack vanilla.zip [options]
//   --player x,y,z[,facing[,pitch]]  feet position in blocks; facing north|south|east|west; pitch = head down, degrees. Repeatable.
//   --from x,y,z --to x,y,z          camera position and the point it looks at
//   --eyes                           first person: the camera is the first --player's eyes (that player is not drawn), aimed at --to
//   --fov 45  --size 1600x1000  --background '#8fb7e8'  --grid
//   --click x,y,z                    click a note block/button/lever and let the machine settle first. Repeatable.
//   --slice-y min,max                show only these layers
// Only the --pack textures are used: the bundled base pack sits underneath and a warning lists anything taken from it.
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { readFile, writeFile } from 'node:fs/promises';
import { join, extname, dirname, basename, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png' };

const [out, file, ...rest] = process.argv.slice(2);
const o = { player: [], click: [], fov: '45', size: '1600x1000', background: '#8fb7e8' };
for (let i = 0; i < rest.length; i++) {
  const k = rest[i].replace(/^--/, '');
  if (k === 'eyes' || k === 'grid') o[k] = true;
  else if (Array.isArray(o[k])) o[k].push(rest[++i]);
  else o[k] = rest[++i];
}
if (!file || !o.pack) { console.error('usage: node tools/scene.mjs out.png file.schem --pack vanilla.zip [options]'); process.exit(2); }
const nums = (s) => s.split(',').map(Number);
const players = o.player.map((s) => { const [x, y, z, facing = 'north', pitch = 0] = s.split(','); return { x: +x, y: +y, z: +z, facing, pitch: +pitch }; });
const EYE = 1.62;

const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  try { const body = await readFile(path === '/__pack.zip' ? resolve(o.pack) : join(ROOT, path === '/' ? 'index.html' : path)); res.writeHead(200, { 'content-type': TYPES[extname(path)] ?? 'application/octet-stream' }); res.end(body); } catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const page = await (await browser.newContext({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 2 })).newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/index.html`);
  await page.waitForFunction(() => window.__rv?.sim && window.__rv.renderer.stats().triangles > 0, null, { timeout: 60000 });
  await page.evaluate(async () => {
    const { Layer, Resources } = await import('./src/resources.js');
    const a = window.__rv;
    const bytes = new Uint8Array(await (await fetch('/__pack.zip')).arrayBuffer());
    a.packLayer = Layer.fromZip('scene pack', 'overlay', bytes);
    a.layers = [a.base, a.packLayer].filter(Boolean);
    a.res = new Resources(a.layers);
    a.stateCache.clear();
  });
  await page.setInputFiles('#fileInput', resolve(file));
  await page.waitForFunction((n) => window.__rv.fileName === n && window.__rv.renderer.stats().triangles > 0, basename(file), { timeout: 60000 });
  await page.waitForTimeout(3000); // let refreshWorld finish its own refit
  const [w, h] = o.size.split('x').map(Number);
  const r = await page.evaluate(async ({ players, clicks, o, w, h, from, to, slice }) => {
    const a = window.__rv, g = a.renderer;
    const { packPos } = await import('./src/sim.js');
    for (const c of clicks) { a.tl.press(packPos(...c)); a.tl.runUntilStable({ maxTicks: 4000 }); }
    // Blocks with no block model (signs are drawn by other code in the game) would show as plain cubes: leave them out.
    const hidden = new Set();
    a.baked.forEach((b, i) => { if (b?.source === 'flat') { hidden.add(b.name); a.baked[i] = undefined; } });
    if (clicks.length) await new Promise((res) => setTimeout(res, 1500));
    g.stop();
    if (slice) { g.setSlice('y', ...slice); await new Promise((res) => setTimeout(res, 200)); }
    const skin = await a.packLayer.read('assets/minecraft/textures/entity/player/wide/steve.png');
    if (players.length && !skin) throw new Error('the pack has no player skin (textures/entity/player/wide/steve.png)');
    g.setGameShading(true);
    g.setBackground(o.background);
    g.showGrid(!!o.grid);
    if (skin) {
      const bmp = await createImageBitmap(new Blob([skin], { type: 'image/png' }));
      const cv = Object.assign(document.createElement('canvas'), { width: 64, height: 64 });
      cv.getContext('2d').drawImage(bmp, 0, 0);
      g.setPlayers(o.eyes ? players.slice(1) : players, cv);
    }
    g.resize(w / 2, h / 2);
    if (from) g.lookFrom(from, to, +o.fov); else g.fit(null, o.view ?? 'iso');
    g.renderNow();
    // Which layer each block's look came from
    const other = new Set();
    for (const b of a.baked) if (b) { if (b.source !== 'scene pack') other.add(`${b.name} (${b.source})`); for (const q of b.quads) if (q.texture) { const [ns, p] = q.texture.split(':'); if (!a.packLayer.has(`assets/${ns}/textures/${p}.png`)) other.add(q.texture); } }
    return { png: document.querySelector('#canvas').toDataURL('image/png'), other: [...other], hidden: [...hidden] };
  }, {
    players, clicks: o.click.map(nums), o, w, h, slice: o['slice-y'] && nums(o['slice-y']),
    from: o.eyes ? [players[0].x, players[0].y + EYE, players[0].z] : o.from && nums(o.from), to: o.to && nums(o.to),
  });
  await writeFile(out, Buffer.from(r.png.split(',')[1], 'base64'));
  if (r.other.length) console.warn('not from the pack:', r.other.join(', '));
  if (r.hidden.length) console.warn('left out (no block model):', r.hidden.join(', '));
  console.log(out);
} finally { await browser.close(); server.close(); }

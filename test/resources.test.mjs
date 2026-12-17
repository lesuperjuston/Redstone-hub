// M4 acceptance: a fake jar resolves models; the fallback covers the demo blocks; overlays layer
// correctly; IndexedDB-style cache; compact-pack export/import; material list and dimensions.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { ZipReader, writeZip, crc32, ZipError } from '../src/zip.js';
import { Layer, Resources, identifyArchive, compactPackFiles, selectParts, ResourceError } from '../src/resources.js';
import { MemoryStore, PackLibrary } from '../src/cache.js';
import { materialList, dimensions, canvasPreset, stacks } from '../src/materials.js';
import { parseBlockState, BlockMap } from '../src/blockmap.js';
import { loadSchematic } from '../src/formats.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const PACKS = join(ROOT, 'test', 'fixtures', 'packs');
const BASE = join(ROOT, 'assets', 'base-pack');
const read = (p) => new Uint8Array(readFileSync(p));

function baseLayer() {
  const manifest = JSON.parse(readFileSync(join(BASE, 'manifest.json'), 'utf8'));
  const files = new Map(manifest.map((p) => [p, null]));
  return new Layer('base', 'base', {
    has: (p) => files.has(p),
    read: async (p) => (files.has(p) ? read(join(BASE, p)) : null),
    list: (d) => manifest.filter((p) => p.startsWith(d)),
  });
}
const S = (s) => parseBlockState(s);

// ------------------------------------------------------------------ zip
test('zip: reads deflated and stored entries, verifies CRC, round-trips the writer', async () => {
  const z = new ZipReader(read(join(PACKS, 'fake_client.jar')));
  const v = await z.readJson('version.json');
  assert.equal(v.id, '9.99-test');
  const png = await z.read('assets/minecraft/textures/block/stone.png');
  assert.deepEqual([...png.subarray(1, 4)], [80, 78, 71]); // "PNG"
  const s = new ZipReader(read(join(PACKS, 'stored_only.zip')));
  assert.equal((await s.read('assets/minecraft/textures/block/a.png')).length > 0, true);
  const out = writeZip([['a.txt', 'héllo'], ['dir/b.bin', Uint8Array.of(1, 2, 3)]]);
  const back = new ZipReader(out);
  assert.equal(await back.readText('a.txt'), 'héllo');
  assert.deepEqual([...(await back.read('dir/b.bin'))], [1, 2, 3]);
  assert.equal(crc32(new TextEncoder().encode('123456789')), 0xcbf43926);
});

test('zip: refuses non-zips, truncated files and corrupted data', async () => {
  assert.throws(() => new ZipReader(new TextEncoder().encode('not a zip at all, sorry')), ZipError);
  const good = read(join(PACKS, 'fake_client.jar'));
  assert.throws(() => new ZipReader(good.subarray(0, good.length - 30)), ZipError);
  const bad = writeZip([['x.txt', 'abcdef']]);
  bad[30 + 5 + 2] ^= 0xff; // flip a data byte
  await assert.rejects(new ZipReader(bad).read('x.txt'), /checksum/);
});

test('identifyArchive tells a jar from a pack and rejects other zips', async () => {
  assert.deepEqual(await identifyArchive(read(join(PACKS, 'fake_client.jar'))), { kind: 'jar', version: '9.99-test', packFormat: 99 });
  const p = await identifyArchive(read(join(PACKS, 'overlay_pack.zip')));
  assert.equal(p.kind, 'pack'); assert.equal(p.description, 'Test overlay');
  await assert.rejects(identifyArchive(read(join(PACKS, 'not_minecraft.zip'))), ResourceError);
});

// ------------------------------------------------------------------ model resolution
test('fake jar: blockstates and parent models resolve; textures come from the jar', async () => {
  const res = new Resources([baseLayer(), Layer.fromZip('jar', 'jar', read(join(PACKS, 'fake_client.jar')))]);
  const stone = await res.bake(S('stone'));
  assert.equal(stone.source, 'jar');
  assert.equal(stone.quads.length, 6);
  assert.ok(stone.quads.every((q) => q.texture === 'minecraft:block/stone'));
  assert.equal((await res.readTexture('minecraft:block/stone')).layer, 'jar');
  // y-rotation: the pin element sits near z=2..4 (north); facing=south rotates it to the south half.
  const rep = await res.bake(S('repeater[facing=south,delay=1,locked=false,powered=false]'));
  assert.equal(rep.source, 'jar');
  const pinTop = rep.quads.find((q) => q.face === 'up' && q.positions[1] > 0.4);
  assert.ok(pinTop.positions.filter((_, i) => i % 3 === 2).every((z) => z > 0.7), 'pin moved to the south side');
  // Animated texture metadata is surfaced.
  assert.equal((await res.readTexture('minecraft:block/sea_lantern')).animation.frametime, 5);
});

test('a broken jar blockstate falls back to built-in or automatic models, never throws', async () => {
  const res = new Resources([baseLayer(), Layer.fromZip('jar', 'jar', read(join(PACKS, 'fake_client.jar')))]);
  const b = await res.bake(S('broken'));
  assert.equal(b.source, 'flat');
  assert.ok(b.notes.some((n) => n.includes('does_not_exist')));
  assert.ok(res.missing.has('minecraft:broken'));
});

test('overlay pack (nested folder) overrides the jar and base, layer order respected', async () => {
  const jar = Layer.fromZip('jar', 'jar', read(join(PACKS, 'fake_client.jar')));
  const vt = Layer.fromZip('vt', 'overlay', read(join(PACKS, 'overlay_pack.zip')));
  const res = new Resources([baseLayer(), jar, vt]);
  const stone = await res.bake(S('stone'));
  assert.equal(stone.source, 'vt');
  assert.equal(stone.quads[0].texture, 'minecraft:block/test_overlay_stone'); // overlay model, parent from the jar
  assert.equal((await res.readTexture('minecraft:block/redstone_dust_dot')).layer, 'vt');
  assert.equal((await res.readTexture('minecraft:block/repeater')).layer, 'jar');
  assert.equal((await res.readTexture('minecraft:block/comparator')).layer, 'base');
});

test('with only the bundled base pack, every block in the demo circuits renders (no flat fallbacks except known)', async () => {
  const res = new Resources([baseLayer()]);
  const names = new Set();
  for (const f of readdirSync(join(ROOT, 'test', 'parity')).filter((n) => n.endsWith('.schem'))) {
    const m = await loadSchematic(readFileSync(join(ROOT, 'test', 'parity', f)));
    for (const s of m.palette) if (!s.isAir) names.add(s.key);
  }
  const flat = [];
  for (const k of names) {
    const r = await res.bake(S(k));
    assert.ok(r.quads.length > 0, k);
    if (r.source === 'flat') flat.push(k.split('[')[0]);
  }
  assert.deepEqual([...new Set(flat)].sort(), ['minecraft:waxed_copper_bulb'], 'only post-1.16 blocks fall back to flat colour');
  assert.deepEqual([...res.missing].filter((t) => !t.includes('copper_bulb')), [], 'no missing textures');
});

test('built-in redstone models: orientation and state variants', async () => {
  const res = new Resources([baseLayer()]);
  const centreZ = (q) => q.positions.filter((_, i) => i % 3 === 2).reduce((a, b) => a + b) / 4;
  const centreX = (q) => q.positions.filter((_, i) => i % 3 === 0).reduce((a, b) => a + b) / 4;
  // Repeater facing=north takes input from the north, so its fixed (output) torch is at the south end.
  const rep = await res.bake(S('repeater[delay=1,facing=north,locked=false,powered=false]'));
  const pins = rep.quads.filter((q) => q.face === 'up' && q.positions[1] > 0.3);
  assert.equal(pins.length, 2);
  assert.ok(Math.max(...pins.map(centreZ)) > 0.75, 'output torch near the south edge');
  const rep4 = await res.bake(S('repeater[delay=4,facing=north,locked=false,powered=false]'));
  const pins4 = rep4.quads.filter((q) => q.face === 'up' && q.positions[1] > 0.3).map(centreZ).sort();
  assert.ok(pins4[1] - pins4[0] > 0.5, 'delay 4 moves the second torch further back');
  const on = await res.bake(S('repeater[delay=1,facing=north,locked=false,powered=true]'));
  assert.ok(on.quads.some((q) => q.texture === 'minecraft:block/repeater_on'));
  const locked = await res.bake(S('repeater[delay=2,facing=east,locked=true,powered=false]'));
  assert.ok(locked.quads.some((q) => q.texture === 'minecraft:block/bedrock'));
  // Wall torch facing east leans away from the block on its west.
  const wt = await res.bake(S('redstone_wall_torch[facing=east,lit=true]'));
  const top = wt.quads.find((q) => q.face === 'up');
  assert.ok(centreX(top) > 0.0, 'torch head east of the wall');
  // Dust: dot plus arms; tinted.
  const dust = await res.bake(S('redstone_wire[east=side,north=none,power=7,south=up,west=none]'));
  assert.ok(dust.quads.every((q) => q.tint === 0));
  assert.equal(dust.quads.filter((q) => q.texture === 'minecraft:block/redstone_dust_line0').length, 2 * 2 + 2);
  // Comparator subtract lights the front torch.
  const sub = await res.bake(S('comparator[facing=west,mode=subtract,powered=false]'));
  assert.ok(sub.quads.some((q) => q.texture === 'minecraft:block/redstone_torch'));
  // Lamps, pistons, observers, barrels use the right faces.
  const lamp = await res.bake(S('redstone_lamp[lit=true]'));
  assert.ok(lamp.quads.every((q) => q.texture === 'minecraft:block/redstone_lamp_on'));
  const piston = await res.bake(S('sticky_piston[extended=false,facing=east]'));
  assert.equal(piston.quads.find((q) => q.face === 'east').texture, 'minecraft:block/piston_top_sticky');
  const obs = await res.bake(S('observer[facing=up,powered=false]'));
  assert.equal(obs.quads.find((q) => q.face === 'up').texture, 'minecraft:block/observer_front');
  const barrel = await res.bake(S('barrel[facing=north,open=false]'));
  assert.equal(barrel.quads.find((q) => q.face === 'north').texture, 'minecraft:block/barrel_top');
  const slab = await res.bake(S('smooth_stone_slab[type=top,waterlogged=false]'));
  assert.ok(slab.quads.every((q) => q.positions.filter((_, i) => i % 3 === 1).every((y) => y >= 0.5)));
  const btn = await res.bake(S('birch_button[face=wall,facing=north,powered=false]'));
  assert.ok(btn.quads.every((q) => q.texture === 'minecraft:block/birch_planks'));
  assert.ok(btn.quads.every((q) => q.positions.filter((_, i) => i % 3 === 2).every((z) => z >= 0.8)), 'wall button sits against the south wall');
});

test('overlay dust with game-jar parent models resolves via stand-ins; a missing part is skipped, not fatal', async () => {
  const vt = Layer.fromZip('vt', 'overlay', read(join(PACKS, 'overlay_pack.zip')));
  const res = new Resources([baseLayer(), vt]);
  const d = await res.bake(S('redstone_wire[east=side,north=up,power=9,south=none,west=none]'));
  assert.equal(d.source, 'vt');
  const tex = new Set(d.quads.map((q) => q.texture));
  assert.ok(tex.has('minecraft:block/test_level_09') && !tex.has('minecraft:block/test_level_08'));
  assert.ok(tex.has('minecraft:block/redstone_dust_dot') && tex.has('minecraft:block/redstone_dust_line1'));
  assert.ok(res.shimmed.has('minecraft:block/redstone_dust_side_alt1'));
  assert.ok(d.notes.some((n) => n.includes('not_in_any_pack')));
  // The east arm (south-half part rotated 270°) lies in the east half.
  const arm = d.quads.filter((q) => q.texture === 'minecraft:block/redstone_dust_line1');
  assert.ok(arm.every((q) => q.positions.filter((_, i) => i % 3 === 0).every((x) => x >= 0.5)));
});

test('states saved without some properties still match built-in variants', async () => {
  const res = new Resources([baseLayer()]);
  for (const k of ['comparator[facing=east,mode=compare]', 'repeater[facing=west]', 'redstone_wall_torch[facing=south]', 'lever']) {
    const r = await res.bake(S(k));
    assert.equal(r.source, 'built-in', k);
  }
});

test('selectParts: variants, multipart OR/AND and pipe values', () => {
  const def = { multipart: [{ apply: { model: 'a' } }, { when: { OR: [{ north: 'side' }, { east: 'up|side' }] }, apply: { model: 'b' } }, { when: { AND: [{ north: 'side' }, { east: 'side' }] }, apply: { model: 'c' } }] };
  assert.deepEqual(selectParts(def, { north: 'none', east: 'up' }).map((p) => p.model), ['a', 'b']);
  assert.deepEqual(selectParts(def, { north: 'side', east: 'side' }).map((p) => p.model), ['a', 'b', 'c']);
  assert.deepEqual(selectParts({ variants: { 'facing=north': [{ model: 'w1' }, { model: 'w2' }] } }, { facing: 'north', lit: 'x' }), [{ model: 'w1' }]);
});

// ------------------------------------------------------------------ compact pack and cache
test('compact pack: export from a jar, import on another device, bakes identically', async () => {
  const jar = Layer.fromZip('jar', 'jar', read(join(PACKS, 'fake_client.jar')));
  const res = new Resources([jar]);
  const files = await compactPackFiles(res, ['minecraft:stone', 'minecraft:repeater'], { version: '9.99-test' });
  const names = files.map(([n]) => n);
  assert.ok(names.includes('assets/minecraft/models/block/test_cube_all.json'), 'parent models included');
  assert.ok(names.includes('assets/minecraft/textures/block/stone.png'));
  assert.ok(!names.some((n) => n.endsWith('.class')), 'no game code');
  const zip = writeZip(files);
  assert.ok(zip.length < 10_000, `small (${zip.length} bytes)`);
  const phone = new Resources([Layer.fromZip('compact', 'jar-compact', zip)]);
  for (const k of ['stone', 'repeater[delay=1,facing=east,locked=false,powered=false]']) {
    assert.deepEqual((await phone.bake(S(k))).quads, (await res.bake(S(k))).quads, k);
  }
  assert.equal((await identifyArchive(zip)).kind, 'pack');
});

test('pack library: add, cache hit on re-add, order, enable, remove', async () => {
  const lib = new PackLibrary(new MemoryStore());
  const vt = read(join(PACKS, 'overlay_pack.zip'));
  const a = await lib.add({ name: 'VT', kind: 'overlay', bytes: vt });
  assert.equal(a.cached, false);
  assert.equal((await lib.add({ name: 'VT again', kind: 'overlay', bytes: vt })).cached, true);
  const b = await lib.add({ name: 'Jar', kind: 'jar-compact', bytes: writeZip([['pack.mcmeta', '{}']]), version: '9.99' });
  assert.deepEqual((await lib.list()).map((p) => p.name), ['VT', 'Jar']);
  await lib.move(b.id, -1);
  assert.deepEqual((await lib.list()).map((p) => p.name), ['Jar', 'VT']);
  await lib.setEnabled(a.id, false);
  assert.equal((await lib.list()).find((p) => p.id === a.id).enabled, false);
  assert.deepEqual(await lib.bytes(a.id), vt);
  await lib.remove(a.id);
  assert.deepEqual((await lib.list()).map((p) => p.name), ['Jar']);
});

// ------------------------------------------------------------------ materials
test('material list and dimensions for the hex counter', async () => {
  const m = await loadSchematic(readFileSync(join(ROOT, 'test', 'parity', 'hex_counter_255_v1.schem')));
  const mats = materialList(m);
  const total = mats.reduce((s, r) => s + r.count, 0);
  assert.equal(total, 296);
  const get = (i) => mats.find((r) => r.item === i)?.count ?? 0;
  assert.ok(get('redstone') > 0 && get('comparator') === 18 && get('barrel') === 8);
  assert.equal(get('redstone_wall_torch'), 0, 'wall torches count as redstone torches');
  assert.ok(mats.find((r) => r.item === 'comparator').component);
  const d = dimensions(m);
  assert.deepEqual(d.WLH, [13, 14, 10]);
  assert.equal(d.axisLabel, '14×10×13');
  assert.equal(d.footprint, 182);
  assert.equal(d.nonAir, 296);
  assert.ok(Math.abs(d.shape - 1.4) < 1e-9);
  assert.deepEqual(canvasPreset(m), { preset: 16, longest: 14 });
});

test('materials: double slabs count twice, air-like blocks excluded; oversize canvases warn, not truncate', () => {
  const m = new BlockMap(300, 1, 1);
  m.data[0] = m.intern(S('smooth_stone_slab[type=double,waterlogged=false]'));
  m.data[1] = m.intern(S('cave_air'));
  m.data[2] = m.intern(S('piston_head[facing=up,short=false,type=normal]'));
  m.data[299] = m.intern(S('redstone_wall_torch[facing=east,lit=true]'));
  assert.deepEqual(materialList(m).map((r) => [r.item, r.count]), [['smooth_stone_slab', 2], ['redstone_torch', 1]]);
  const c = canvasPreset(m);
  assert.equal(c.preset, null); assert.match(c.warning, /300/);
  assert.equal(stacks(130), '2 st + 2'); assert.equal(stacks(64), '1 st'); assert.equal(stacks(5), '5');
});

test('base pack ships its licence and credits', () => {
  assert.match(readFileSync(join(BASE, 'CREDITS.md'), 'utf8'), /XSSheep/);
  assert.match(readFileSync(join(BASE, 'LICENSE.md'), 'utf8'), /Attribution-ShareAlike 4\.0/);
});

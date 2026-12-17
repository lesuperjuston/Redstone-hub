// M1 acceptance tests: format readers against independently generated fixtures,
// bit unpacking against a BigInt reference, and malformed-input handling.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

import { loadSchematic, unpackLongBits, unpackLongBitsBigInt, litematicBits, FormatError } from '../src/formats.js';
import { readNbt, parseNbt, decodeMutf8, LongArray, NbtError, TAG } from '../src/nbt.js';
import { parseBlockState } from '../src/blockmap.js';
import { t, encode, varints } from './helpers/nbtwrite.mjs';

const FIX = join(dirname(fileURLToPath(import.meta.url)), 'fixtures');
const fixtures = readdirSync(FIX).filter((f) => /\.(schem|litematic|nbt)$/.test(f));

// ------------------------------------------------------------------ fixture parity

for (const file of fixtures) {
  test(`fixture ${file} matches its expected block map`, async () => {
    const base = file.replace(/\.(schem|litematic|nbt)$/, '');
    const exp = JSON.parse(readFileSync(join(FIX, base + '.expected.json'), 'utf8'));
    const map = await loadSchematic(readFileSync(join(FIX, file)), { filename: file });

    assert.deepEqual(map.size, exp.size, 'size');
    assert.deepEqual(map.origin, exp.origin, 'origin');
    const got = [...map.blocks()].map(([x, y, z, s]) => [x, y, z, s.key]).sort(cmpRow);
    const want = exp.blocks.sort(cmpRow);
    assert.equal(got.length, want.length, 'non-air block count');
    for (let i = 0; i < want.length; i++) assert.deepEqual(got[i], want[i], `block ${i}`);
    assert.equal(map.stats().nonAir, want.length);

    const bes = [...map.blockEntities.values()].map((b) => [...b.pos, b.id]).sort(cmpRow);
    assert.deepEqual(bes, exp.blockEntities.sort(cmpRow), 'block entities');

    for (const [k, v] of Object.entries(exp.meta)) {
      if (k === 'regionCount') assert.equal(map.meta.regions.length, v);
      else if (k === 'structureVoidCells') assert.equal(map.meta.extra.structureVoidCells, v);
      else assert.equal(map.meta[k], v, `meta.${k}`);
    }
    for (const w of exp.warningsContain) {
      assert.ok(map.warnings.some((m) => m.includes(w)), `expected a warning containing "${w}", got ${JSON.stringify(map.warnings)}`);
    }
    if (exp.warningsContain.length === 0) assert.deepEqual(map.warnings, [], 'no unexpected warnings');
  });
}

function cmpRow(a, b) {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
  return 0;
}

test('Sponge v2 and v3 encodings of the same circuit give identical block maps', async () => {
  const a = await loadSchematic(readFileSync(join(FIX, 'sponge_v2_redstone.schem')));
  const b = await loadSchematic(readFileSync(join(FIX, 'sponge_v3_redstone.schem')));
  assert.deepEqual([...a.blocks()].map((r) => r[3].key + r.slice(0, 3)), [...b.blocks()].map((r) => r[3].key + r.slice(0, 3)));
});

test('block entity data survives import (comparator OutputSignal, barrel items)', async () => {
  for (const f of ['sponge_v2_redstone.schem', 'sponge_v3_redstone.schem']) {
    const m = await loadSchematic(readFileSync(join(FIX, f)));
    assert.equal(m.blockEntityAt(3, 1, 0).nbt.OutputSignal, 7, f);
    assert.equal(m.blockEntityAt(0, 0, 3).nbt.Items[0].id, 'minecraft:redstone', f);
    assert.equal(m.get(3, 1, 0).properties.mode, 'subtract');
  }
  const s = await loadSchematic(readFileSync(join(FIX, 'structure_basic.nbt')));
  assert.equal(s.blockEntityAt(1, 1, 0).nbt.OutputSignal, 3);
  assert.equal(s.entities.length, 1);
  assert.equal(s.entities[0].id, 'minecraft:armor_stand');
});

test('litematic negative-size region lands at the right absolute coordinates', async () => {
  const m = await loadSchematic(readFileSync(join(FIX, 'litematic_two_regions_negative.litematic')));
  const neg = m.meta.regions.find((r) => r.name === 'Negative');
  assert.deepEqual(neg.size, [-3, -2, -4]);
  assert.deepEqual(neg.min, [8, 1, 5]);
  assert.deepEqual(m.size, [11, 3, 9]);
});

test('litematic bit widths cover 2..10 bits', () => {
  assert.deepEqual([1, 2, 3, 4, 5, 17, 33, 257, 513, 700].map(litematicBits), [2, 2, 2, 2, 3, 5, 6, 9, 10, 10]);
});

// ------------------------------------------------------------------ bit unpacking

test('fast 32-bit unpacking matches the BigInt reference for every width 1..32', () => {
  let seed = 12345;
  const rnd = () => (seed = (seed * 1103515245 + 12345) >>> 0);
  for (let bits = 1; bits <= 32; bits++) {
    const count = 517;
    const n = Math.ceil((count * bits) / 64);
    const vals = Array.from({ length: n }, () => (BigInt(rnd()) << 32n) | BigInt(rnd()));
    vals[0] = -1n; // all ones, signed negative
    if (n > 1) vals[n - 1] = -(2n ** 63n); // minimum long
    const longs = LongArray.fromBigInts(vals);
    assert.deepEqual(unpackLongBits(longs, bits, count), unpackLongBitsBigInt(longs, bits, count), `bits=${bits}`);
  }
});

test('LongArray preserves exact signed 64-bit values', async () => {
  const vals = [0n, 1n, -1n, 2n ** 63n - 1n, -(2n ** 63n), 0x0123456789abcdefn];
  const nbt = parseNbt(encode({ L: t.longs(vals), S: t.long(-5n) }));
  assert.deepEqual(Array.from(nbt.value.L.toBigInt64Array()), vals);
  assert.equal(nbt.value.S, -5n);
});

// ------------------------------------------------------------------ NBT details

test('modified UTF-8: encoded NUL and surrogate pairs decode correctly', () => {
  // "A\0" + U+1F9F1 (brick) as CESU-8 surrogates
  const bytes = Uint8Array.from([0x41, 0xc0, 0x80, 0xed, 0xa0, 0xbe, 0xed, 0xb7, 0xb1]);
  assert.equal(decodeMutf8(bytes, 0, bytes.length), 'A\u0000\u{1F9F1}');
});

test('compound keys cannot pollute prototypes', () => {
  const nbt = parseNbt(encode({ ['__proto__']: t.comp({ polluted: t.byte(1) }) }));
  assert.equal({}.polluted, undefined);
  assert.equal(nbt.value.__proto__.polluted, 1);
});

test('gzip and uncompressed inputs are both accepted', async () => {
  const raw = encode({ a: t.int(1) });
  assert.equal((await readNbt(raw)).compression, 'none');
  const gz = await readNbt(encode({ a: t.int(1) }, { gzip: true }));
  assert.equal(gz.compression, 'gzip');
  assert.equal(gz.value.a, 1);
});

test('block state strings parse with or without namespace and sort properties', () => {
  const s = parseBlockState('repeater[facing=west,delay=2]');
  assert.equal(s.key, 'minecraft:repeater[delay=2,facing=west]');
  assert.throws(() => parseBlockState('repeater[delay'), FormatError);
});

// ------------------------------------------------------------------ malformed files

const sponge2 = (over = {}) => ({
  Version: t.int(2), DataVersion: t.int(4189), Width: t.short(2), Height: t.short(1), Length: t.short(1),
  Palette: t.comp({ 'minecraft:air': t.int(0), 'minecraft:stone': t.int(1) }), PaletteMax: t.int(2),
  BlockData: t.bytes(varints([1, 0])), ...over,
});

async function rejects(bytes, code, re) {
  await assert.rejects(loadSchematic(bytes), (e) => {
    assert.ok(e instanceof FormatError, `expected FormatError, got ${e}`);
    if (code) assert.equal(e.code, code, e.message);
    if (re) assert.match(e.message, re);
    return true;
  });
}

test('a minimal valid Sponge v2 sanity case loads', async () => {
  const m = await loadSchematic(encode(sponge2(), { name: 'Schematic' }));
  assert.equal(m.get(0, 0, 0).name, 'minecraft:stone');
  assert.deepEqual(m.warnings, []);
});

test('malformed: empty, garbage, truncated and corrupt gzip', async () => {
  await rejects(new Uint8Array(0), 'MALFORMED', /Empty/);
  await rejects(Buffer.from('hello world, not nbt'), 'MALFORMED');
  const good = encode(sponge2(), { name: 'Schematic' });
  await rejects(good.subarray(0, good.length - 7), 'MALFORMED', /end of data/);
  const gz = encode(sponge2(), { name: 'Schematic', gzip: true });
  await rejects(gz.subarray(0, gz.length - 10), 'MALFORMED', /gzip/);
});

test('malformed: unknown tag types, negative and oversized lengths, deep nesting', async () => {
  await rejects(Uint8Array.from([10, 0, 0, 99, 0, 1, 0x41, 0]), 'MALFORMED', /Unknown tag type 99/);
  await rejects(Uint8Array.from([10, 0, 0, 7, 0, 1, 0x41, 0xff, 0xff, 0xff, 0xff, 0]), 'MALFORMED', /Negative/);
  await rejects(Uint8Array.from([10, 0, 0, 11, 0, 1, 0x41, 0x10, 0, 0, 0, 0]), 'MALFORMED', /exceeds remaining/);
  await rejects(Uint8Array.from([8, 0, 0]), 'MALFORMED', /Root tag must be a compound/);
  // 600 nested compounds
  const deep = [10, 0, 0];
  for (let i = 0; i < 600; i++) deep.push(10, 0, 1, 0x61);
  await rejects(Uint8Array.from(deep), 'MALFORMED', /Nesting deeper/);
});

test('malformed: valid NBT that is not a schematic, and legacy MCEdit', async () => {
  await rejects(encode({ Level: t.comp({}) }), 'UNKNOWN_FORMAT');
  await rejects(encode({ Width: t.short(1), Height: t.short(1), Length: t.short(1), Materials: t.str('Alpha'), Blocks: t.bytes([1]) }), 'UNSUPPORTED', /MCEdit/);
});

test('malformed Sponge: missing palette, unknown palette id, short/overlong varints, bad version', async () => {
  const { Palette, ...noPal } = sponge2();
  await rejects(encode(noPal, { name: 'Schematic' }), 'MALFORMED', /Palette/);
  await rejects(encode(sponge2({ BlockData: t.bytes(varints([1, 5])) }), { name: 'Schematic' }), 'MALFORMED', /palette id 5/);
  await rejects(encode(sponge2({ BlockData: t.bytes(varints([1])) }), { name: 'Schematic' }), 'MALFORMED', /ends after 1 of 2/);
  await rejects(encode(sponge2({ BlockData: t.bytes([-1, -1, -1, -1, -1, 1]) }), { name: 'Schematic' }), 'MALFORMED', /Varint too long/);
  await rejects(encode(sponge2({ Version: t.int(9) }), { name: 'Schematic' }), 'UNSUPPORTED');
  await rejects(encode(sponge2({ Palette: t.comp({ 'minecraft:air': t.int(0), 'minecraft:stone': t.int(0) }) }), { name: 'Schematic' }), 'MALFORMED', /used twice/);
});

test('Sponge recoverable problems are warnings, not silent drops', async () => {
  const m = await loadSchematic(encode(sponge2({
    BlockData: t.bytes([...varints([1, 0]), 0, 0]),
    PaletteMax: t.int(7),
    BlockEntities: t.list(TAG.Compound, [{ Pos: t.ints([5, 0, 0]), Id: t.str('minecraft:chest') }]),
  }), { name: 'Schematic' }));
  assert.equal(m.warnings.length, 3, JSON.stringify(m.warnings));
  assert.ok(m.warnings.some((w) => /outside the schematic/.test(w)));
  assert.ok(m.warnings.some((w) => /extra bytes/.test(w)));
  assert.ok(m.warnings.some((w) => /PaletteMax/.test(w)));
});

test('Sponge width/height/length are read as unsigned shorts', async () => {
  // Width 40000 stored as a negative short; must be refused as too large, not parsed as negative.
  await rejects(encode(sponge2({ Width: t.short(40000 - 65536), Height: t.short(1000), Length: t.short(1) }), { name: 'Schematic' }), 'TOO_LARGE', /not truncated/);
});

const litematic = (region, over = {}) => ({
  Version: t.int(6), MinecraftDataVersion: t.int(4189),
  Metadata: t.comp({ Name: t.str('x') }),
  Regions: t.comp({ R: t.comp(region) }), ...over,
});
const region = (over = {}) => ({
  Position: t.comp({ x: t.int(0), y: t.int(0), z: t.int(0) }),
  Size: t.comp({ x: t.int(2), y: t.int(1), z: t.int(1) }),
  BlockStatePalette: t.list(TAG.Compound, [{ Name: t.str('minecraft:air') }, { Name: t.str('minecraft:stone') }]),
  BlockStates: t.longs([0b0101n]),
  ...over,
});

test('a minimal valid litematic sanity case loads', async () => {
  const m = await loadSchematic(encode(litematic(region())));
  assert.equal(m.get(0, 0, 0).name, 'minecraft:stone');
  assert.equal(m.get(1, 0, 0).name, 'minecraft:stone');
});

test('malformed litematic: no regions, zero size, short BlockStates, palette index out of range', async () => {
  await rejects(encode({ Version: t.int(6), Regions: t.comp({}) }), 'MALFORMED', /no regions/);
  await rejects(encode(litematic(region({ Size: t.comp({ x: t.int(0), y: t.int(1), z: t.int(1) }) }))), 'MALFORMED', /zero dimension/);
  await rejects(encode(litematic(region({ Size: t.comp({ x: t.int(40), y: t.int(1), z: t.int(1) }) }))), 'MALFORMED', /longs/);
  await rejects(encode(litematic(region({ BlockStates: t.longs([0b1101n]) }))), 'MALFORMED', /palette index 3/);
  await rejects(encode(litematic(region({ BlockStatePalette: t.list(TAG.Compound, [{ Nom: t.str('x') }]) }))), 'MALFORMED', /without Name/);
});

test('litematic metadata mismatches and pending ticks become warnings', async () => {
  const m = await loadSchematic(encode(litematic(region({
    PendingBlockTicks: t.list(TAG.Compound, [{ x: t.int(0) }]),
    TileEntities: t.list(TAG.Compound, [{ x: t.int(9), y: t.int(0), z: t.int(0), id: t.str('minecraft:chest') }]),
  }), { Metadata: t.comp({ EnclosingSize: t.comp({ x: t.int(3), y: t.int(1), z: t.int(1) }), RegionCount: t.int(2) }) })));
  assert.equal(m.warnings.length, 4, JSON.stringify(m.warnings));
});

test('malformed structure: palette index out of range, no palette; out-of-bounds and duplicate blocks warn', async () => {
  const base = (blocks, extra = {}) => encode({
    size: t.list(TAG.Int, [2, 1, 1]),
    palette: t.list(TAG.Compound, [{ Name: t.str('minecraft:stone') }]),
    blocks: t.list(TAG.Compound, blocks), ...extra,
  });
  const blk = (x, s = 0) => ({ pos: t.list(TAG.Int, [x, 0, 0]), state: t.int(s) });
  await rejects(base([blk(0, 4)]), 'MALFORMED', /palette index 4/);
  const m = await loadSchematic(base([blk(0), blk(0), blk(7)]));
  assert.equal(m.warnings.length, 2, JSON.stringify(m.warnings));
  assert.equal(m.meta.extra.structureVoidCells, 1);
});

test('custom maxVolume refuses rather than truncates', async () => {
  await assert.rejects(loadSchematic(encode(sponge2(), { name: 'Schematic' }), { maxVolume: 1 }),
    (e) => e instanceof FormatError && e.code === 'TOO_LARGE');
});

test('NbtError carries a byte offset', () => {
  assert.throws(() => parseNbt(Uint8Array.from([10, 0, 0, 1, 0, 1])), (e) => e instanceof NbtError && typeof e.offset === 'number');
});

// M2 behaviour tests for src/sim.js in its default ('fixed') mode.
//  1. Baseline circuits meet their functional contracts (assertions, not printouts).
//  2. The corrected mode gives identical results to sim.py on every baseline script.
//  3. Each confirmed sim.py bug is fixed, and python-v1 mode still reproduces it.
//  4. Unsupported mechanics produce explicit warnings.
// All results here are evidence level S1 (project simulation), never V3.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Sim, packPos, maxStack, BASE_WARNING } from '../src/sim.js';
import { digest, loadMap, replay } from './helpers/simtrace.mjs';
import { build } from './helpers/build.mjs';

const PAR = join(dirname(fileURLToPath(import.meta.url)), 'parity');
const SIMDIR = join(PAR, 'sim');
const P = (a) => packPos(...a);
const ports = (n) => JSON.parse(readFileSync(join(SIMDIR, n + '.ports.json'), 'utf8'));

// ------------------------------------------------------------ 1. functional contracts

test('copper bulb counter counts 0..15 and wraps', async () => {
  const sim = new Sim(await loadMap(PAR, 'copper_bulb_counter_4bit.schem'));
  const bulbs = [...sim.b].filter(([, b]) => b.kind === 'bulb').map(([k]) => k).sort((a, b) => a - b);
  const btn = [...sim.b].find(([, b]) => b.kind === 'button')[0];
  const val = () => bulbs.reduce((v, k, i) => v | ((sim.props(k).lit === 'true') << i), 0);
  const seq = [val()];
  for (let i = 0; i < 18; i++) { sim.press(btn); sim.runUntilStable(); seq.push(val()); }
  assert.deepEqual(seq, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0, 1, 2]);
});

test('hex memory cell: write, hold 200 gt, reset, write (stores 14, as in the baseline)', async () => {
  const sim = new Sim(await loadMap(PAR, 'hex_memory_cell.schem'));
  const buttons = [...sim.b].filter(([, b]) => b.kind === 'button');
  const write = buttons.find(([, b]) => b.props.face === 'floor')[0];
  const reset = buttons.find(([, b]) => b.props.face === 'wall')[0];
  const out = [...sim.b].filter(([, b]) => b.kind === 'comparator').sort((a, b) => (a[0] % 4096) - (b[0] % 4096)).pop()[0];
  const stored = () => Number(sim.props(out)._out ?? 0);
  const log = [stored()];
  sim.press(write); sim.runUntilStable(); log.push(stored());
  sim.tick(200); log.push(stored());
  sim.press(reset); sim.runUntilStable(); log.push(stored());
  sim.press(write); sim.runUntilStable(); log.push(stored());
  assert.deepEqual(log, [0, 14, 14, 0, 14]);
});

test('hex counter file: full up sweep (255→0), full down sweep (0→255), reset, 300 random presses', async () => {
  const pt = ports('hex_counter_255');
  const sim = new Sim(await loadMap(PAR, 'hex_counter_255_v1.schem'));
  sim.runUntilStable(300);
  const val = () => (sim.dust.get(P(pt.lo)) ?? 0) + 16 * (sim.dust.get(P(pt.hi)) ?? 0);
  const press = (b) => { sim.press(P(pt.buttons[b])); assert.ok(sim.runUntilStable(400) < 400, 'settles'); };
  assert.equal(val(), 0);
  let exp = 0; const bad = [];
  for (let i = 0; i < 258; i++) { press('plus'); exp = (exp + 1) % 256; if (val() !== exp) bad.push(['up', i, val()]); }
  for (let i = 0; i < 260; i++) { press('minus'); exp = (exp + 255) % 256; if (val() !== exp) bad.push(['down', i, val()]); }
  press('reset'); assert.equal(val(), 0);
  // Same deterministic sequence as the recorded parity script (Python random.Random(3)).
  const tr = JSON.parse(readFileSync(join(SIMDIR, 'hex_counter_255.json'), 'utf8'));
  const ops = tr.actions.slice(1 + 2 * 519).filter((a) => a[0] === 'press').map((a) => Object.keys(pt.buttons).find((k) => pt.buttons[k].join() === a[1].join()));
  assert.equal(ops.length, 300);
  exp = 0;
  for (const op of ops) {
    press(op);
    exp = op === 'plus' ? (exp + 1) % 256 : op === 'minus' ? (exp + 255) % 256 : 0;
    if (val() !== exp) { bad.push(['random', op, val(), exp]); exp = val(); }
  }
  assert.deepEqual(bad, []);
});

test('16-state hex cell: +1 to 15 then carry, −1 to 0 then borrow, set, reset', async () => {
  const pt = ports('hexcell');
  const sim = new Sim(await loadMap(PAR, 'sim/hexcell.schem'));
  sim.runUntilStable(200);
  const x = () => sim.dust.get(P(pt.x)) ?? 0;
  const step = (name) => {
    const seen = { c: 0, b: 0 };
    const watch = () => { seen.c |= (sim.dust.get(P(pt.carry)) ?? 0) > 0; seen.b |= (sim.dust.get(P(pt.borrow)) ?? 0) > 0; };
    sim.press(P(pt.levers[name]));
    for (let i = 0; i < 4; i++) { sim.tick(); watch(); }
    sim.press(P(pt.levers[name]));
    for (let i = 0; i < 60 && !sim.stable; i++) { sim.tick(); watch(); }
    return [x(), seen.c, seen.b];
  };
  const ups = Array.from({ length: 17 }, () => step('inc'));
  assert.deepEqual(ups, [...Array.from({ length: 15 }, (_, i) => [i + 1, 0, 0]), [15, 1, 0], [15, 1, 0]]);
  const downs = Array.from({ length: 17 }, () => step('dec'));
  assert.deepEqual(downs, [...Array.from({ length: 15 }, (_, i) => [14 - i, 0, 0]), [0, 0, 1], [0, 0, 1]]);
  for (let i = 0; i < 5; i++) step('inc');
  assert.deepEqual(step('set'), [15, 0, 0]);
  assert.deepEqual(step('reset'), [0, 0, 0]);
});

test('glass staircases carry signal up but not down; stone carries both ways', async () => {
  const got = {};
  for (const blk of ['stone', 'glass', 'lime_stained_glass']) {
    for (const end of ['low', 'high']) {
      const sim = new Sim(await loadMap(SIMDIR, `glass_${blk}_${end}.schem`));
      sim.runUntilStable();
      const ox = end === 'low' ? 1 : 0; // the low-end lever shifts the schematic one block east
      got[`${blk}_${end}`] = [0, 1, 2].map((x) => sim.dust.get(packPos(x + ox, x + 1, 0)) ?? 0);
    }
  }
  assert.deepEqual(got, {
    stone_low: [15, 14, 13], stone_high: [13, 14, 15],
    glass_low: [15, 14, 13], glass_high: [0, 0, 15],
    lime_stained_glass_low: [15, 14, 13], lime_stained_glass_high: [0, 0, 15],
  });
});

// ------------------------------------------------------------ 2. fixes leave the baseline unchanged

for (const f of readdirSync(SIMDIR).filter((n) => n.endsWith('.json') && !n.endsWith('.ports.json'))) {
  test(`fixed mode matches sim.py on baseline script ${f.replace('.json', '')}`, async () => {
    const tr = JSON.parse(readFileSync(join(SIMDIR, f), 'utf8'));
    const map = await loadMap(PAR, tr.schem);
    replay(map, tr.actions, 'fixed', (s, i) => assert.equal(digest(s), tr.digests[i], `step ${i}`));
  });
}

// ------------------------------------------------------------ 3. confirmed sim.py bugs

const both = (map, fn) => ({ legacy: fn(new Sim(map, { mode: 'python-v1' })), fixed: fn(new Sim(map)) });

test('bug 1: a repeater pointing into glass does not turn off a torch on that glass', () => {
  const { map, at } = build([
    [-2, -1, 0, 'stone'], [-2, 0, 0, 'lever[face=floor,facing=east,powered=false]'],
    [-1, 0, 0, 'repeater[delay=1,facing=west,locked=false,powered=false]'],
    [0, 0, 0, 'glass'], [0, 1, 0, 'redstone_torch[lit=true]'],
  ]);
  const r = both(map, (s) => { s.press(P(at(-2, 0, 0))); s.runUntilStable(); return s.props(P(at(0, 1, 0))).lit; });
  assert.deepEqual(r, { legacy: 'false', fixed: 'true' });
});

test('bug 2: a repeater locked mid-delay ignores the change it had scheduled', () => {
  const { map, at } = build([
    [-1, 0, 0, 'lever[face=floor,facing=east,powered=false]'],
    [0, 0, 0, 'repeater[delay=4,facing=west,locked=false,powered=false]'],
    [0, 0, 1, 'repeater[delay=1,facing=south,locked=false,powered=false]'],
    [0, 0, 2, 'lever[face=floor,facing=east,powered=false]'],
    [0, -1, 0, 'stone'], [0, -1, 1, 'stone'], [-1, -1, 0, 'stone'], [0, -1, 2, 'stone'],
  ]);
  const r = both(map, (s) => {
    s.press(P(at(-1, 0, 0))); s.tick(1);   // A scheduled to turn on at +8 gt
    s.press(P(at(0, 0, 2))); s.tick(12);   // B locks A at +3 gt
    return [s.props(P(at(0, 0, 0))).locked, s.props(P(at(0, 0, 0))).powered];
  });
  assert.deepEqual(r, { legacy: ['true', 'true'], fixed: ['true', 'false'] });
});

test('bug 3: every wooden button stays pressed 30 gt; stone and polished blackstone 20 gt', () => {
  const len = (name, mode) => {
    const { map, at } = build([[0, 0, 0, 'stone'], [0, 1, 0, `${name}[face=floor,facing=north,powered=false]`]]);
    const s = new Sim(map, { mode });
    s.press(P(at(0, 1, 0)));
    let t = 0;
    while (s.props(P(at(0, 1, 0))).powered === 'true') { s.tick(); t++; }
    return t;
  };
  assert.deepEqual(['stone_button', 'polished_blackstone_button', 'oak_button', 'birch_button', 'crimson_button', 'bamboo_button']
    .map((n) => len(n, 'fixed')), [20, 20, 30, 30, 30, 30]);
  assert.equal(len('birch_button', 'python-v1'), 20);
});

test('bug 4: cave_air and void_air are air, not conductors', () => {
  for (const air of ['cave_air', 'void_air']) {
    const { map, at } = build([
      [-2, 0, 0, 'lever[face=floor,facing=east,powered=true]'],
      [-1, 0, 0, 'repeater[delay=1,facing=west,locked=false,powered=true]'],
      [0, 0, 0, air], [1, 0, 0, 'redstone_wire'], [1, -1, 0, 'stone'], [-1, -1, 0, 'stone'], [-2, -1, 0, 'stone'],
    ]);
    const r = both(map, (s) => { s.runUntilStable(); return s.dust.get(P(at(1, 0, 0))) ?? 0; });
    assert.deepEqual(r, { legacy: 15, fixed: 0 }, air);
  }
});

test('bug 5: stack sizes match whole item names (bowl ≠ bow, spawn egg ≠ egg)', () => {
  assert.equal(maxStack('minecraft:bowl'), 64);
  assert.equal(maxStack('minecraft:bow'), 1);
  assert.equal(maxStack('minecraft:cow_spawn_egg'), 64);
  assert.equal(maxStack('minecraft:egg'), 16);
  assert.equal(maxStack('minecraft:wooden_shovel'), 1);
  assert.equal(maxStack('minecraft:oak_sign'), 16);
  assert.equal(maxStack('minecraft:bucket'), 16);
  assert.equal(maxStack('minecraft:water_bucket'), 1);
  assert.equal(maxStack('minecraft:music_disc_cat'), 1);
  assert.equal(maxStack('minecraft:redstone'), 64);
  const items = Array.from({ length: 27 }, (_, i) => ({ Slot: i, id: 'minecraft:bowl', count: 1 }));
  const { map, at } = build(
    [[0, 0, 0, 'barrel[facing=up,open=false]'], [1, 0, 0, 'comparator[facing=west,mode=compare,powered=false]']],
    [[0, 0, 0, { id: 'minecraft:barrel', Items: items }]]);
  const r = both(map, (s) => { s.runUntilStable(); return s.props(P(at(1, 0, 0)))._out; });
  assert.deepEqual(r, { legacy: 15, fixed: 1 });
});

test('container formula: 14 shovels in a barrel read as 8; empty reads 0', () => {
  const read = (items) => {
    const { map, at } = build(
      [[0, 0, 0, 'barrel[facing=up,open=false]'], [1, 0, 0, 'comparator[facing=west,mode=compare,powered=false]']],
      [[0, 0, 0, { id: 'minecraft:barrel', Items: items }]]);
    const s = new Sim(map); s.runUntilStable(); return s.props(P(at(1, 0, 0)))._out ?? 0;
  };
  assert.equal(read([]), 0);
  assert.equal(read(Array.from({ length: 14 }, (_, i) => ({ Slot: i, id: 'minecraft:wooden_shovel', count: 1 }))), 8);
  assert.equal(read(Array.from({ length: 27 }, (_, i) => ({ Slot: i, id: 'minecraft:redstone', count: 64 }))), 15);
});

// ------------------------------------------------------------ 4. warnings and inspection

test('every simulation carries the logic-check warning; unsupported parts are named', () => {
  const { map } = build([[0, 0, 0, 'observer[facing=up,powered=false]'], [1, 0, 0, 'sticky_piston[extended=false,facing=up]'],
    [2, 0, 0, 'note_block'], [3, 0, 0, 'stone']]);
  const s = new Sim(map);
  assert.equal(s.warnings[0], BASE_WARNING);
  assert.ok(s.warnings.some((w) => w.includes('sticky_piston')));
  assert.ok(!s.warnings.slice(1).some((w) => /observer|note_block/.test(w)));   // modelled since the selector panel
  assert.equal(new Sim(build([[0, 0, 0, 'stone']]).map).warnings.length, 1);
});

test('note block click -> observer: one 2 gt pulse, 2 gt later, out of its back only', () => {
  const { map, at } = build([[0, 3, 0, 'note_block[note=24]'], [0, 2, 0, 'observer[facing=up,powered=false]'], [0, 1, 0, 'stone'],
    [1, 1, 0, 'redstone_lamp[lit=false]'], [1, 2, 0, 'redstone_lamp[lit=false]']]);
  const s = new Sim(map);
  assert.ok(s.stable);                                   // loading fires nothing
  const lit = (x, y) => s.props(P(at(x, y, 0))).lit === 'true';
  assert.equal(s.press(P(at(0, 3, 0))), true);
  assert.equal(s.props(P(at(0, 3, 0))).note, '0');       // 24 wraps
  const trace = [];
  for (let i = 0; i < 6; i++) { s.tick(); trace.push(lit(1, 1)); assert.equal(lit(1, 2), false); }
  assert.deepEqual(trace, [false, true, true, false, false, false]);
  // legacy mode stays inert, like sim.py
  assert.equal(new Sim(map, { mode: 'python-v1' }).press(P(at(0, 3, 0))), false);
});

test('a lamp lit by a torch under it powers a neighbouring note block; one lit by a powered block does not', () => {
  const { map, at } = build([[0, 1, 0, 'redstone_lamp'], [0, 0, 0, 'redstone_torch[lit=true]'], [1, 1, 0, 'note_block[note=0,powered=false]']]);
  assert.equal(new Sim(map).props(P(at(1, 1, 0))).powered, 'true');
  const b = build([[0, 2, 0, 'redstone_lamp'], [0, 1, 0, 'stone'], [0, 0, 0, 'redstone_torch[lit=true]'], [1, 2, 0, 'note_block[note=0,powered=false]']]);
  const s = new Sim(b.map);
  assert.equal(s.props(P(b.at(0, 2, 0))).lit, 'true');
  assert.equal(s.props(P(b.at(1, 2, 0))).powered, 'false');
});

test('press only operates buttons and levers (the viewer is read-only)', () => {
  const { map, at } = build([[0, 0, 0, 'stone'], [1, 0, 0, 'repeater[delay=1,facing=west]']]);
  const s = new Sim(map);
  assert.equal(s.press(P(at(0, 0, 0))), false);
  assert.equal(s.press(P(at(1, 0, 0))), false);
  assert.equal(s.press(P(at(5, 5, 5))), false);
});

test('signalAt reports dust level, comparator output and power in a solid block', () => {
  const { map, at } = build([
    [0, 0, 0, 'redstone_block'], [1, 0, 0, 'redstone_wire'], [2, 0, 0, 'redstone_wire'], [3, 0, 0, 'redstone_wire'],
    [0, -1, 0, 'stone'], [1, -1, 0, 'stone'], [2, -1, 0, 'stone'], [3, -1, 0, 'stone'], [4, 0, 0, 'stone'],
  ]);
  const s = new Sim(map); s.runUntilStable();
  assert.deepEqual([1, 2, 3].map((x) => s.signalAt(P(at(x, 0, 0)))), [15, 14, 13]);
  assert.equal(s.signalAt(P(at(4, 0, 0))), 13);
  assert.equal(s.signalAt(P(at(0, 0, 0))), 15);
});

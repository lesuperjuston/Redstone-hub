// The floor-flush selector panel (builds/selector_panel): exactly one option on after any change.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Sim, packPos } from '../src/sim.js';
import { loadSchematic } from '../src/formats.js';

test('selector panel: one on, all others off, for all 16 changes', async () => {
  const base = new URL('../builds/selector_panel/selector_panel_4', import.meta.url).pathname;
  const { probes } = JSON.parse(readFileSync(base + '.json', 'utf8'));
  const sim = new Sim(await loadSchematic(readFileSync(base + '.schem')));
  const on = (k) => [0, 1, 2, 3].filter((i) => { const p = sim.props(packPos(...probes[k + i])); return (p.lit ?? p.powered) === 'true'; });
  assert.ok(sim.stable);
  assert.deepEqual(on('lamp'), [0]);
  for (const a of [0, 1, 2, 3]) for (const b of [0, 1, 2, 3]) for (const i of [a, b]) {
    sim.press(packPos(...probes['note' + i])); sim.runUntilStable();
    assert.deepEqual(on('lamp'), [i]); assert.deepEqual(on('out'), [i]);
  }
});

for (const name of ['selector_tile_6', 'selector_flush_6']) test(`tileable ${name}: exactly one on and the right number stored, for all 36 changes`, async () => {
  const base = new URL(`../builds/selector_panel/${name}`, import.meta.url).pathname;
  const { n, probes } = JSON.parse(readFileSync(base + '.json', 'utf8'));
  const sim = new Sim(await loadSchematic(readFileSync(base + '.schem')));
  const N = [...Array(n).keys()], at = (k) => packPos(...probes[k]);
  const on = () => N.filter((i) => sim.props(at('lamp' + i)).lit === 'true');
  assert.ok(sim.stable);
  assert.deepEqual(on(), [0]);
  for (const a of N) for (const b of N) for (const i of [a, b]) {
    sim.press(at('note' + i)); sim.runUntilStable();
    assert.deepEqual(on(), [i]); assert.equal(sim.dust.get(at('aline')), i + 1);
  }
});

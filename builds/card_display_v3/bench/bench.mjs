// Shared harness for v3 bench cells.
import { readFileSync } from 'node:fs';
import { Sim, packPos } from '../../../src/sim.js';
import { loadSchematic } from '../../../src/formats.js';
export async function load(name) {
  const dir = new URL('.', import.meta.url).pathname;
  const meta = JSON.parse(readFileSync(dir + name + '.json'));
  const sim = new Sim(await loadSchematic(readFileSync(dir + name + '.schem')));
  const P = (k) => { const [x, y, z] = meta.probes[k]; return packPos(x, y, z); };
  // signal level at a probe: comparator output, dust level, repeater/torch/lamp on (15) or off (0)
  const level = (k) => {
    const p = P(k), kind = sim.kind(p), pr = sim.props(p);
    if (kind === 'comparator') return Number(pr._out ?? 0);
    if (kind === 'redstone_wire') return sim.dust.get(p) ?? 0;
    if (kind === 'repeater') return pr.powered === 'true' ? 15 : 0;
    if (kind === 'torch' || kind === 'redstone_lamp') return pr.lit === 'true' ? 15 : 0;
    return sim.blockWeak ? sim.blockWeak(p) : 0;
  };
  sim.settle(); sim.runUntilStable(500);
  // apply a change, run to stable, return game ticks until the watched probes stopped changing
  const run = (change, watch) => {
    change();
    sim.settle();
    const t0 = sim.t, snap = () => watch.map(level).join(',');
    let last = t0, prev = snap();
    for (let i = 0; i < 2000 && !sim.stable; i++) { sim.tick(); const c = snap(); if (c !== prev) { prev = c; last = sim.t; } }
    return last - t0;
  };
  const setFill = (k, v) => { sim.props(P(k)).fill = String(v); };
  return { sim, meta, P, level, run, setFill };
}

// Sim harness: load a schematic + probes json, drive levers / hex test blocks, read levels.
import { readFileSync } from 'node:fs';
import { Sim, packPos } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';
export async function load(path) {
  const meta = JSON.parse(readFileSync(path.replace('.schem', '.json')));
  const sim = new Sim(await loadSchematic(readFileSync(path)));
  const P = (k) => { const v = meta.probes[k]; if (!v) throw new Error('no probe ' + k); return packPos(...v); };
  const level = (k) => {
    const p = P(k), kind = sim.kind(p), pr = sim.props(p);
    if (kind === 'comparator') return Number(pr._out ?? 0);
    if (kind === 'redstone_wire') return sim.dust.get(p) ?? 0;
    if (kind === 'repeater') return pr.powered === 'true' ? 15 : 0;
    if (kind === 'torch' || kind === 'redstone_lamp') return pr.lit === 'true' ? 15 : 0;
    if (kind === 'lever' || kind === 'button') return pr.powered === 'true' ? 15 : 0;
    return sim.blockWeak(p);
  };
  const on = (k) => level(k) > 0;
  const lever = (k, v) => { const p = P(k); if ((sim.props(p).powered === 'true') !== !!v) sim.press(p); };
  const fill = (k, v) => { sim.props(P(k)).fill = String(v); sim.settle(); };
  const settle = (max = 3000) => { const n = sim.runUntilStable(max); if (n >= max) throw new Error('not stable'); return n; };
  // run until stable, return ticks until the watched probes last changed
  const timed = (watch, max = 3000) => {
    const snap = () => watch.map(level).join(','); let prev = snap(), last = 0;
    for (let i = 1; i <= max && !sim.stable; i++) { sim.tick(); const c = snap(); if (c !== prev) { prev = c; last = i; } }
    if (!sim.stable) throw new Error('not stable');
    return last;
  };
  settle();
  return { sim, meta, P, level, on, lever, fill, settle, timed };
}

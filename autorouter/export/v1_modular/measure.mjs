// Worst input -> output delay of each V1 data cell, measured on its tested bench schematic.
// All hex test inputs (fill wools) and digital test levers change together at t0; in-cell op-gate
// levers (n*) stay off (gate open, as in V1). Usage: node measure.mjs <bench dir> <cell> <out,...>
import { load } from './harness_shim.mjs';
const [dir, cell, outs] = process.argv.slice(2);
const h = await load(`${dir}/${cell}.schem`);
const O = outs.split(',');
const names = Object.keys(h.meta.probes);
const kind = (k) => h.sim.kind(h.P(k));
const hexIn = names.filter((k) => !O.includes(k) && kind(k).endsWith('wool'));
const levs = names.filter((k) => kind(k) === 'lever');
const digIn = levs.filter((k) => !/^n(add|sub|dbl|half|half2|w)$/.test(k));
let seed = 7; const rnd = (m) => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) >> 16) % m;
const worst = Object.fromEntries(O.map((o) => [o, 0]));
// group hex inputs by net (L1,L2 -> L) so copies of one signal carry the same value
const net = (k) => (k.startsWith('H') ? 'H' : k.replace(/\d+$/, ''));
for (let t = 0; t < 400; t++) {
  const v = {}; for (const k of hexIn) { const n = net(k); if (!(n in v)) v[n] = rnd(16); h.sim.props(h.P(k)).fill = String(v[n]); }
  h.sim.settle();   // sim-internal: recompute dust + schedule diodes (does not tick)
  const dv = {}; for (const k of digIn) { const n = k.replace(/\d+$/, ''); if (!(n in dv)) dv[n] = rnd(2); h.lever(k, dv[n]); }
  // per-output time of the last change
  const snap = O.map(h.level); const last = O.map(() => 0);
  for (let i = 1; i <= 3000 && !h.sim.stable; i++) {
    h.sim.tick(); O.forEach((o, j) => { const x = h.level(o); if (x !== snap[j]) { snap[j] = x; last[j] = i; } });
  }
  O.forEach((o, j) => { worst[o] = Math.max(worst[o], last[j]); });
}
console.log(JSON.stringify({ cell, hexIn, digIn, worst_gt: worst }));

// Simulator check of a routed fixture (independent of the router's own model).
//   node route_check.mjs fixture.schem [--trials N] [--json out.json]
// 1. static: drive every source with values (each hex net sees all 16 values, others random at the same
//    time), settle, every sink must equal its source exactly (hex) or match on/off (digital).
// 2. transitions: for each net and each transition pair in a sample (0->15, 15->0, 7->8, 8->7, 0->1,
//    1->0, random...), measure ticks until its sinks stop changing (rise/fall latency) and check that no
//    other net's sink moved (isolation while switching).
import { readFileSync, writeFileSync } from 'node:fs';
import { load } from '../../builds/hex_counter/harness.mjs';

const args = process.argv.slice(2);
const file = args[0];
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const TRIALS = Number(opt('--trials', 48));
const ALLPAIRS = args.includes('--all-pairs');
const meta = JSON.parse(readFileSync(file.replace('.schem', '.json')));
const h = await load(file);
let seed = 12345; const rnd = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);

const nets = {};
for (const k of Object.keys(meta.probes)) {
  const [t, net, i] = k.split(':');
  nets[net] ??= { src: null, sinks: [], kind: meta.nets?.[net]?.kind ?? 'hex' };
  if (t === 'src') nets[net].src = k; else if (t === 'snk') nets[net].sinks.push(k);
}
const names = Object.keys(nets).filter((n) => nets[n].src);
const set = (n, v) => {
  const N = nets[n];
  if (N.kind === 'hex') h.sim.props(h.P(N.src)).fill = String(v); else h.lever(N.src, v > 0);
};
const want = (n, v) => (nets[n].kind === 'hex' ? v : (v > 0 ? 15 : 0));
const got = (k, kind) => { const v = h.level(k); return kind === 'hex' ? v : (v > 0 ? 15 : 0); };

const errors = []; const cur = {};
for (const n of names) { cur[n] = 0; set(n, 0); }
h.sim.settle(); h.settle(20000);
// ---------------------------------------------------------------- static
const offs = Object.fromEntries(names.map((n) => [n, Math.floor(rnd() * 16)]));
for (let t = 0; t < TRIALS; t++) {
  for (const n of names) {
    const v = t < 16 ? (t + offs[n]) % 16 : Math.floor(rnd() * 16);
    cur[n] = nets[n].kind === 'hex' ? v : (v & 1 ? 15 : 0); set(n, cur[n]);
  }
  h.sim.settle(); h.settle(20000);
  for (const n of names) for (const s of nets[n].sinks) {
    const g = got(s, nets[n].kind);
    if (g !== want(n, cur[n])) errors.push({ phase: 'static', trial: t, sink: s, want: want(n, cur[n]), got: g });
  }
}
// ---------------------------------------------------------------- transitions
const pairs = ALLPAIRS ? [...Array(256).keys()].map((i) => [i >> 4, i & 15])
  : [[0, 15], [15, 0], [7, 8], [8, 7], [0, 1], [1, 0], [14, 15], [15, 14], [3, 12], [12, 3]];
const lat = {};
const allSinks = names.flatMap((n) => nets[n].sinks.map((s) => [n, s]));
for (const n of names) {
  const P = nets[n].kind === 'hex' ? pairs : [[0, 15], [15, 0]];
  for (const [a, b] of P) {
    set(n, a); h.sim.settle(); h.settle(20000);
    const before = Object.fromEntries(allSinks.map(([m, s]) => [s, h.level(s)]));
    set(n, b); h.sim.settle();
    const last = {};
    for (let i = 1; i <= 20000 && !h.sim.stable; i++) {
      h.sim.tick();
      for (const [m, s] of allSinks) {
        const v = h.level(s);
        if (v !== before[s]) {
          if (m !== n) errors.push({ phase: 'isolation', net: n, pair: [a, b], disturbed: s, tick: i });
          else last[s] = i;
          before[s] = v;
        }
      }
    }
    for (const s of nets[n].sinks) {
      const g = got(s, nets[n].kind);
      if (g !== want(n, b)) errors.push({ phase: 'transition', net: n, pair: [a, b], sink: s, want: want(n, b), got: g });
      const key = s + (a < b ? ':rise' : ':fall');
      lat[key] = Math.max(lat[key] ?? 0, last[s] ?? 0);
    }
  }
  set(n, cur[n]);
}
// ---------------------------------------------------------------- short pulses (digital nets, F07)
const pulse = {};
for (const n of names.filter((m) => nets[m].kind !== 'hex')) {
  for (const [base, w] of [[15, 2], [0, 2]]) {
    set(n, base); h.sim.settle(); h.settle(20000);
    const seen = Object.fromEntries(nets[n].sinks.map((s) => [s, false]));
    set(n, 15 - base); h.sim.settle();
    for (let i = 1; i <= 2 * w; i++) { h.sim.tick(); for (const s of nets[n].sinks) if (got(s, 'dig') !== base) seen[s] = true; }
    set(n, base); h.sim.settle();
    for (let i = 1; i <= 4000 && !h.sim.stable; i++) { h.sim.tick(); for (const s of nets[n].sinks) if (got(s, 'dig') !== base) seen[s] = true; }
    for (const s of nets[n].sinks) {
      if (!seen[s]) errors.push({ phase: 'pulse', net: n, polarity: base ? 'low' : 'high', width_rt: w, sink: s });
      if (got(s, 'dig') !== base) errors.push({ phase: 'pulse-end', net: n, sink: s });
    }
    pulse[n + (base ? ':low2' : ':high2')] = 'ok';
  }
  set(n, cur[n]);
}
const perSink = {};
for (const [k, gt] of Object.entries(lat)) { const [, , net, i, dir] = ['', ...k.split(':')]; perSink[k] = gt / 2; }
const out = { file, trials: TRIALS, nets: names.length, sinks: allSinks.length, errors: errors.length,
  firstErrors: errors.slice(0, 10), latency_rt: perSink, pulse };
console.log(JSON.stringify(out, null, 1));
if (opt('--json')) writeFileSync(opt('--json'), JSON.stringify(out, null, 1));
process.exit(errors.length ? 1 : 0);

import { load } from '../bench/bench.mjs';
const dir = new URL('.', import.meta.url).pathname;
const c = await load('v3_decoders', dir);
const sel = Object.keys(c.meta.probes).filter((k) => /^(lo|up)\d/.test(k));
const want = (n) => (n >= 1 && n <= 7 ? `lo${n}` : n >= 8 && n <= 13 ? `up${n - 7}` : '');
let bad = 0, worst = 0;
const order = [...Array(16).keys(), 13, 1, 8, 7, 14, 0, 12, 2, 15, 9];
for (const n of order) {
  const dt = c.run(() => c.setFill('in', n), sel); worst = Math.max(worst, dt);
  const on = sel.filter((k) => c.level(k) > 0);
  const ok = on.join() === want(n);
  if (!ok) bad++;
  console.log(`n=${String(n).padStart(2)} -> ${on.join(',') || 'none'} ${dt} gt ${ok ? 'ok' : 'WRONG (want ' + (want(n) || 'none') + ')'}`);
}
console.log(bad ? `${bad} wrong` : `all correct, worst ${worst} gt incl. test comparator`);
// glitch scan: every transition a->b, record any select that turns on other than the target
let gl = 0;
for (let a = 0; a < 16; a++) for (let b2 = 0; b2 < 16; b2++) {
  if (a === b2) continue;
  c.setFill('in', a); c.sim.settle(); c.sim.runUntilStable(500);
  c.setFill('in', b2); c.sim.settle();
  const seen = new Set();
  for (let i = 0; i < 200 && !c.sim.stable; i++) { c.sim.tick(); sel.forEach((k) => { if (c.level(k) > 0) seen.add(k); }); }
  const extra = [...seen].filter((k) => k !== want(b2) && k !== want(a));
  if (extra.length) { gl++; if (gl < 12) console.log(`glitch ${a}->${b2}: ${extra.join(',')}`); }
}
console.log(`transitions with a stray select pulse: ${gl} of 240`);

// every value to every value on number_test.schem, lamp by lamp
import { load } from '../hex_counter/harness.mjs';
const h = await load(new URL(process.argv.find((a) => a.endsWith('.schem')) ?? 'number_test.schem', import.meta.url).pathname);
const OFF = { a: [1, 4], b: [5, 6], c: [2], d: [1, 4, 7], e: [1, 3, 4, 5, 7, 9], f: [1, 2, 3, 7], g: [0, 1, 7] };
const L = Object.keys(h.meta.probes).filter((k) => /^[a-gt]_/.test(k));
const want = (v, k) => k[0] === 't' ? v > 9 : !OFF[k[0]].includes(v % 10);
let bad = 0, n = 0, worst = 0; const seen = {};
const go = (v) => { h.sim.props(h.P('S')).fill = String(v); h.sim.settle(); worst = Math.max(worst, h.timed(L)); n++;
  const w = L.filter((k) => h.on(k) !== want(v, k)); if (w.length) { bad++; seen[v] = [...new Set(w.map((k) => k[0]))].join(''); } };
if (process.argv[2] === 'quick') for (let v = 0; v < 16; v++) go(v);
else for (let a = 0; a < 16; a++) for (let b = 0; b < 16; b++) { go(a); go(b); }
console.log(`number: ${n} checks, ${bad} wrong, ${worst / 2} rt`, seen);

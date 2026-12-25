// country_tile: every count x every key, checked lamp by lamp, then press spacing
// node run_tile.mjs [file] [part/parts]: parts are independent and can run side by side; together they cover everything
import { load } from '../hex_counter/harness.mjs';
const h = await load(new URL(process.argv[2] ?? 'country_tile.schem', import.meta.url).pathname);
const [part, parts] = (process.argv[3] ?? '0/1').split('/').map(Number), mine = (i) => i % parts === part;
const OFF = { a: [1, 4], b: [5, 6], c: [2], d: [1, 4, 7], e: [1, 3, 4, 5, 7, 9], f: [1, 2, 3, 7], g: [0, 1, 7] };
const L = Object.keys(h.meta.probes).filter((k) => /^[a-gt]_/.test(k));
const want = (v, k) => k[0] === 't' ? v > 9 : !OFF[k[0]].includes(v % 10);
const wrong = (v) => [...new Set(L.filter((k) => h.on(k) !== want(v, k)).map((k) => k[0]))].join('');
const DELTA = { M5: -5, M1: -1, P1: 1, P5: 5 }, clamp = (v) => Math.max(0, Math.min(15, v));
let bad = 0, n = 0, worst = 0, quiet = 0, v = 0;
const press = (k) => { h.sim.press(h.P(k)); worst = Math.max(worst, h.timed(L)); v = clamp(v + DELTA[k]); };
const check = (m) => { n++; const w = wrong(v), s = h.level('S'); if (w || s !== v) { if (bad++ < 10) console.log('BAD', m, 'want', v, 'S', s, 'segments', w); } };
const s0 = h.level('S'); for (let i = 0; i < 4; i++) press('M5'); v = 0; console.log('starts at', s0); check('clear');
for (let s = 0; s < 16; s++) if (mine(s)) for (const k of Object.keys(DELTA)) {
  while (v < s) press(s - v >= 5 ? 'P5' : 'P1'); while (v > s) press(v - s >= 5 ? 'M5' : 'M1');
  check('set ' + s); press(k); check(`${s} ${k}`);
  if (bad > 10) break;
}
console.log(`tile: ${n} checks, ${bad} wrong, key to number ${worst / 2} rt`);
if (!bad) { const r = []; const K = Object.keys(DELTA);
  for (let gap = 16; gap <= 80; gap += 4) { if (!mine(gap / 4)) continue; let seed = gap; h.settle(); v = h.level('S');
    for (let i = 0; i < 40; i++) { seed = (seed * 1103515245 + 12345) % 2147483648; const k = K[seed % 65536 % 4]; h.sim.press(h.P(k)); h.sim.tick(gap); v = clamp(v + DELTA[k]); }
    h.settle(); r.push(gap / 2 + (h.level('S') === v && !wrong(v) ? '.' : 'x')); }
  console.log('press spacing (rt):', r.join(' ')); }

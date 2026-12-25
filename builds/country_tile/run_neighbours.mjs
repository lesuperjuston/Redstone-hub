// four complete tiles, one empty block apart: after every press all four numbers and owners must be right, so no tile disturbs another
import { load } from '../hex_counter/harness.mjs';
const h = await load(new URL(`${process.env.FILE ?? 'country_tile_2x2'}.schem`, import.meta.url).pathname);
const seed0 = Number(process.argv[2] ?? 1), presses = Number(process.argv[3] ?? 25);
const OFF = { a: [1, 4], b: [5, 6], c: [2], d: [1, 4, 7], e: [1, 3, 4, 5, 7, 9], f: [1, 2, 3, 7], g: [0, 1, 7] };
const L = Object.keys(h.meta.probes).filter((k) => /^\d[a-gt]_/.test(k)), D = { M5: -5, M1: -1, P1: 1, P5: 5 }, v = [0, 0, 0, 0], o = [0, 0, 0, 0];
let seed = seed0 * 7919, bad = 0, n = 0; const rnd = (m) => (seed = (seed * 1103515245 + 12345) % 2147483648, (seed >> 16) % m);
const check = (m) => { for (let t = 0; t < 4; t++) { n++;
  const w = L.filter((k) => k[0] == t && h.on(k) !== (k[1] === 't' ? v[t] > 9 : !OFF[k[1]].includes(v[t] % 10)));
  const own = [0, 1, 2, 3, 4, 5].filter((i) => h.on(`${t}own_lamp${i}`)).join('+');
  if (own !== String(o[t]) || w.length || h.level(t + 'S') !== v[t]) { if (bad++ < 5) console.log('BAD', m, 'tile', t, 'want', v[t], 'S', h.level(t + 'S'), 'owner', own, 'want', o[t]); } } };
check('start');
for (let i = 0; i < presses; i++) {
  const ks = [0, 1, 2, 3].filter(() => rnd(2)); if (!ks.length) ks.push(rnd(4));     // one to four tiles pressed together
  for (const t of ks) { const k = Object.keys(D)[[2, 3, 2, 3, 0, 1][rnd(6)]]; h.sim.press(h.P(t + k)); v[t] = Math.max(0, Math.min(15, v[t] + D[k])); if (rnd(2)) { o[t] = rnd(6); h.sim.press(h.P(`${t}own_note${o[t]}`)); } }
  h.settle(); check('press ' + i);
}
console.log(`neighbours: ${n} checks, ${bad} wrong, ends at`, v.join(' '));

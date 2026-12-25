// The whole tile, number and owner row together.
// node run_owner.mjs [sim|java|random] [part/parts]: every count x every key with the owner changing in between,
// (add 'spacing' as a third argument to test quick presses on the number keys instead)
// then random use where a key and a colour are pressed together. After each press both displays must be right.
import { readFileSync } from 'node:fs';
import { Sim, packPos } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';
import { EventSim } from '../selector_panel/eventsim.mjs';
const FILE = process.env.FILE ?? 'country_tile_owner';        // or country_tile_front
const [model = 'sim', pp = '0/1'] = process.argv.slice(2), [part, parts] = pp.split('/').map(Number);
const f = new URL(`${FILE}.schem`, import.meta.url), { probes, origin } = JSON.parse(readFileSync(new URL(`${FILE}.json`, import.meta.url)));
const map = await loadSchematic(readFileSync(f)), sim = model === 'sim' ? new Sim(map) : new EventSim(map, model);
const P = Object.fromEntries(Object.entries(probes).map(([k, q]) => [k, packPos(...q)]));
const OFF = { a: [1, 4], b: [5, 6], c: [2], d: [1, 4, 7], e: [1, 3, 4, 5, 7, 9], f: [1, 2, 3, 7], g: [0, 1, 7] };
const L = Object.keys(P).filter((k) => /^[a-gt]_/.test(k)), D = { M5: -5, M1: -1, P1: 1, P5: 5 }, K = Object.keys(D);
const lit = (k) => sim.props(P[k]).lit === 'true', owners = () => [0, 1, 2, 3, 4, 5].filter((i) => lit('own_lamp' + i)).join('+');
let v = 0, o = 0, n = 0, bad = 0, wn = 0, wo = 0, seed = 99 + part;
const rnd = (m) => (seed = (seed * 1103515245 + 12345) % 2147483648, (seed >> 16) % m);
function rest(msg) {
  const t0 = sim.t; let a = 0, b = 0, prev = '', pown = owners();
  while (!sim.stable && sim.t < t0 + 800) { sim.tick(); const s = L.map((k) => +lit(k)).join(''), w = owners(); if (s !== prev) { prev = s; a = sim.t - t0; } if (w !== pown) { pown = w; b = sim.t - t0; } }
  wn = Math.max(wn, a); wo = Math.max(wo, b); n++;
  const w = L.filter((k) => lit(k) !== (k[0] === 't' ? v > 9 : !OFF[k[0]].includes(v % 10)));
  if (!sim.stable || w.length || sim.signalAt(P.S) !== v || owners() !== String(o)) if (bad++ < 6) console.log('BAD', msg, 'want', v, o, 'S', sim.signalAt(P.S), 'owner', owners(), 'lamps', w.length, sim.stable);
}
const key = (k) => { sim.press(P[k]); v = Math.max(0, Math.min(15, v + D[k])); }, own = (i) => { sim.press(P['own_note' + i]); o = i; };
if (!sim.stable) { bad++; console.log('BAD the pasted state is not at rest'); }
rest('pasted');
if (process.argv[4] === 'spacing') {
  const r = [];
  for (let gap = 16; gap <= 80; gap += 2) { if ((gap / 2) % parts !== part) continue; const b0 = bad;
    for (let i = 0; i < 40; i++) { key(K[rnd(4)]); sim.tick(gap); } const b = bad; bad = 99; rest(''); const ok = bad === 99; bad = b0; r.push(gap / 20 + (ok ? ' ok' : ' BAD'));
    v = sim.signalAt(P.S); if (v > 15 || !sim.stable) throw Error('stuck'); }
  console.log(`press spacing in s, ${model}: ${r.join(', ')}`); process.exit(0);
}
for (let s = 0; s < 16; s++) if (s % parts === part) for (const k of K) {
  while (v < s) { key(s - v >= 5 ? 'P5' : 'P1'); rest('set'); } while (v > s) { key(v - s >= 5 ? 'M5' : 'M1'); rest('set'); }
  own((o + 1 + rnd(5)) % 6); rest(`owner ${o} at ${v}`); key(k); rest(`${s} ${k}`);
}
for (let i = 0; i < 40; i++) { const k = K[rnd(4)], c = rnd(6), g = rnd(12); if (rnd(2)) { key(k); sim.tick(g); own(c); } else { own(c); sim.tick(g); key(k); } rest(`both ${k} ${c} gap ${g}`); }
console.log(`owner tile ${model} ${pp}: ${n} checks, ${bad} wrong, number ${wn / 20} s, owner ${wo / 20} s`);

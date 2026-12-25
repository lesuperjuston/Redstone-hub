// Every way to fill the five dice slots (7^5 = 16807, 0 = empty) on the wool version, in shuffled order so
// each case starts from an unrelated one, plus latency from the change to the last lamp change.
import { load } from '../hex_counter/harness.mjs';
const h = await load(new URL('risk_battle.schem', import.meta.url).pathname);
export const expect = (A, D) => {
  const s = (v) => v.filter(Boolean).sort((a, b) => b - a), a = s(A), d = s(D);
  const w = { ATT1: 0, DEF1: 0, ATT2: 0, DEF2: 0 };
  for (let i = 0; i < Math.min(a.length, d.length, 2); i++) w[(a[i] > d[i] ? 'DEF' : 'ATT') + (i + 1)] = 1;
  return w;
};
const cases = [];
for (let i = 0; i < 16807; i++) cases.push([0, 1, 2, 3, 4].map((k) => Math.floor(i / 7 ** k) % 7));
let seed = 7; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
for (let i = cases.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [cases[i], cases[j]] = [cases[j], cases[i]]; }
const lamps = ['ATT1', 'DEF1', 'ATT2', 'DEF2'];
let bad = 0, worst = 0;
// optional args: part, parts (run slices in parallel)
const [part = 0, parts = 1] = process.argv.slice(2).map(Number);
for (const [n, c] of cases.entries()) {
  if (n % parts !== part) continue;
  ['A1', 'A2', 'A3', 'D1', 'D2'].forEach((k, i) => { h.sim.props(h.P(k)).fill = String(c[i]); });
  h.sim.settle();
  try { worst = Math.max(worst, h.timed(lamps)); } catch (e) { console.log(c.join(','), e.message); process.exit(1); }
  const w = expect(c.slice(0, 3), c.slice(3));
  for (const k of lamps) if (h.on(k) !== !!w[k] && bad++ < 10) console.log(c.join(' '), k, 'want', w[k]);
}
console.log(bad ? `FAIL ${bad}` : `risk OK part ${part + 1}/${parts}`, `worst ${worst / 2} rt`);

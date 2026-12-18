// Decoder check: set the hex input (both bands) to each value, compare the face with the font.
import { readFileSync } from 'node:fs';
import { Sim, packPos as pp } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';
const L = JSON.parse(readFileSync(new URL('./test.json', import.meta.url)));
const file = process.argv[2] ?? new URL('./test.schem', import.meta.url).pathname;
const NT = +(process.argv[3] ?? 1), PITCH = 12;
const sim = new Sim(await loadSchematic(readFileSync(file)));
const Z = (z) => z + L.ZOFF; const P = (x, y, z) => pp(x, y - L.YMIN, Z(z));
function face(t) {
  const rows = []; let split = 0;
  for (let r = 0; r < 7; r++) {
    const row = [];
    for (let x = 0; x < 10; x++) {
      const a = sim.props(P(x + PITCH * t, L.Y0 + 2 * r, -2)).lit === 'true';
      const b = sim.props(P(x + PITCH * t, L.Y0 + 2 * r + 1, -2)).lit === 'true';
      if (a !== b) split++;
      row[x] = a;
    }
    rows.push(row);
  }
  return { rows, split };
}
const show = (rows) => rows.slice().reverse().map((r) => r.slice().reverse().map((b) => (b ? '#' : '.')).join('')).join('\n');
const fills = (t) => L.hubs.map((h) => P(8 + PITCH * t, L.YD, h[2] + 2));
for (let t = 0; t < NT; t++) for (const p of fills(t)) if (sim.kind(p) !== 'white_wool' && !sim.name?.(p)?.includes('wool')) { /* checked below */ }
const all = () => JSON.stringify(Array.from({ length: NT }, (_, t) => face(t).rows));
function setInput(vs) {
  vs.forEach((v, t) => fills(t).forEach((p) => { sim.props(p).fill = String(v); }));
  // poke the reading comparators so the sim re-evaluates them
  sim.settle();
  const t0 = sim.t; let last = t0, prev = all();
  for (let i = 0; i < 3000 && !sim.stable; i++) { sim.tick(); const c = all(); if (c !== prev) { prev = c; last = sim.t; } }
  return { gt: last - t0, stable: sim.stable };
}
sim.settle(); sim.runUntilStable(3000);
let fails = 0, worst = 0;
const order = [0, ...Array.from({ length: 15 }, (_, i) => i + 1), 0, 15, 1, 14, 2, 13, 3, 12, 4, 11, 5, 10, 6, 9, 7, 8, 0, 8];
for (let n = 0; n < order.length; n++) {
  const vs = Array.from({ length: NT }, (_, t) => order[(n + 5 * t) % order.length]);
  const { gt, stable } = setInput(vs);
  worst = Math.max(worst, gt);
  let ok = stable;
  for (let t = 0; t < NT; t++) {
    const { rows, split } = face(t);
    const exp = L.pix[vs[t]].map((r) => r.flatMap((b) => [b, b]));
    const good = split === 0 && JSON.stringify(rows) === JSON.stringify(exp);
    if (!good) { ok = false; console.log(`tile ${t} value ${vs[t]} wrong\n` + show(rows) + '\nexpected\n' + show(exp)); }
  }
  if (!ok) fails++;
  console.log(`step ${n} inputs ${vs.join(',')}: ${ok ? 'OK' : 'FAIL'} ${gt} gt${stable ? '' : ' UNSTABLE'}`);
}
console.log(`${fails} failures, worst ${worst} gt = ${(worst / 20).toFixed(2)} s`);

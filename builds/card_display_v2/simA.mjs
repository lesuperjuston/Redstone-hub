// Stage A check: press word levers one at a time, compare face with the font.
import { readFileSync } from 'node:fs';
import { Sim, packPos as pp } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';
const L = JSON.parse(readFileSync(new URL('./stageA.json', import.meta.url)));
const file = process.argv[2] ?? new URL('./stageA.schem', import.meta.url).pathname;
const sim = new Sim(await loadSchematic(readFileSync(file)));
const Z = (z) => z + L.ZOFF; const packPos = (x, y, z) => pp(x, y - L.YMIN, z);
function face() {
  const rows = []; let split = 0;
  for (let r = 0; r < 7; r++) {
    const row = [];
    for (let k = 0; k < 5; k++) for (const x of [2 * k, 2 * k + 1]) {
      const a = sim.props(packPos(x, L.Y0 + 2 * r, Z(-2))).lit === 'true';
      const b = sim.props(packPos(x, L.Y0 + 2 * r + 1, Z(-2))).lit === 'true';
      if (a !== b) split++;
      row[x] = a;
    }
    rows.push(row);
  }
  return { rows, split };
}
const show = (rows) => rows.slice().reverse().map((r) => r.slice().reverse().map((b) => (b ? '#' : '.')).join('')).join('\n');
const levers = (k) => L.planes.map((pz) => packPos(10, L.YB - 1, Z(pz[k])));
let cur = -1, fails = 0, worst = 0;
sim.settle(); sim.runUntilStable(2000);
function select(k) {
  if (cur >= 0) levers(cur).forEach((p) => sim.press(p));
  if (k >= 0) levers(k).forEach((p) => sim.press(p));
  cur = k;
  const t0 = sim.t; let last = t0, prev = JSON.stringify(face().rows);
  for (let i = 0; i < 2000 && !sim.stable; i++) { sim.tick(); const c = JSON.stringify(face().rows); if (c !== prev) { prev = c; last = sim.t; } }
  return last - t0;
}
for (const k of [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 8, 0, 15]) {
  const gt = select(k);
  const { rows, split } = face();
  const exp = L.pix[k].map((r) => r.flatMap((b) => [b, b]));
  const ok = split === 0 && JSON.stringify(rows) === JSON.stringify(exp) && sim.stable;
  worst = Math.max(worst, gt);
  console.log(`word ${k}: ${ok ? 'OK' : 'FAIL'} ${gt} gt${sim.stable ? '' : ' UNSTABLE'}`);
  if (!ok) { fails++; console.log(show(rows) + '\nexpected\n' + show(exp)); }
}
console.log(`${fails} failures, worst ${worst} gt = ${(worst / 20).toFixed(2)} s (levers only, no decoder)`);

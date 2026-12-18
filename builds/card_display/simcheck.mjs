// Drives the card display in src/sim.js: every input 0-15, from several previous inputs.
// Usage: node simcheck.mjs [file.schem]
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Sim, packPos } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';

const HERE = dirname(fileURLToPath(import.meta.url));
const file = process.argv[2] ?? join(HERE, 'card_rank_display.schem');
const TILES = Number(process.argv[3] ?? 1);
const LEVERS = process.argv.includes('--levers');
const sim = new Sim(await loadSchematic(readFileSync(file)));

const Y0 = 33, ZOFF = 2;
const glyphs = JSON.parse(execFileSync('python3', ['-c',
  `import sys,json; sys.path.insert(0, ${JSON.stringify(HERE)}); from glyphs import G, bits; print(json.dumps({k: bits(k) for k in G}))`]).toString());
const VG = { 1: 'A', 11: 'J', 12: 'Q', 13: 'K', 14: 'A', 15: 'X' };
for (let v = 2; v <= 10; v++) VG[v] = String(v);

const wools = Array.from({ length: TILES }, (_, k) => (LEVERS ? packPos(4 + 11 * k, 1, 43 + ZOFF) : packPos(8 + 11 * k, 1, 41 + ZOFF)));
for (const w of wools) if (sim.name(w) !== 'red_wool') throw new Error('input wool not found');

// screen[row from top][col from viewer's left]; pixel = both lamps
function screen(k = 0) {
  const out = [];
  let split = 0;
  for (let rt = 0; rt < 10; rt++) {
    const r = 9 - rt, row = [];
    for (let c = 0; c < 10; c++) {
      const x = 9 - c + 11 * k;
      const a = sim.props(packPos(x, Y0 + 2 * r, 0)).lit === 'true';
      const b = sim.props(packPos(x, Y0 + 2 * r + 1, 0)).lit === 'true';
      if (a !== b) split++;
      row.push(a);
    }
    out.push(row);
  }
  return { out, split };
}
const expected = (v) => (VG[v] ? glyphs[VG[v]] : Array.from({ length: 10 }, () => Array(10).fill(false)));
const show = (s) => s.map((r) => r.map((b) => (b ? '#' : '.')).join('')).join('\n');

const all = () => JSON.stringify(wools.map((_, k) => screen(k).out));
function setInput(vs) {
  vs.forEach((v, k) => {
    if (!LEVERS) { sim.props(wools[k]).fill = String(v); return; }
    for (let u = 1; u <= 15; u++) {   // exactly one lever on (none for 0)
      const lv = packPos(5 + 11 * k, 1, 43 + ZOFF + 15 - u);
      if (sim.kind(lv) !== 'lever') throw new Error('lever missing');
      if ((sim.props(lv).powered === 'true') !== (u === v)) sim.press(lv);
    }
  });
  sim.settle();
  const t0 = sim.t;
  let last = sim.t, prev = all();
  for (let i = 0; i < 1000 && !sim.stable; i++) {
    sim.tick();
    const cur = all();
    if (cur !== prev) { last = sim.t; prev = cur; }
  }
  return { gt: last - t0, stable: sim.stable };
}

let fails = 0, worst = 0;
const order = [0, ...Array.from({ length: 15 }, (_, i) => i + 1), 0, 15, 1, 14, 2, 13, 3, 12, 4, 11, 5, 10, 6, 9, 7, 8, 0, 8];
let prevV = null;
for (let n = 0; n < order.length; n++) {
  // tile k shows a different value each step so neighbours disagree
  const vs = wools.map((_, k) => order[(n + 5 * k) % order.length]);
  const { gt, stable } = setInput(vs);
  let ok = stable, msg = '';
  vs.forEach((v, k) => {
    const { out, split } = screen(k);
    const good = split === 0 && JSON.stringify(out) === JSON.stringify(expected(v));
    if (!good) { ok = false; msg += `\ntile ${k} (input ${v})\n${show(out)}\nexpected\n${show(expected(v))}`; }
  });
  worst = Math.max(worst, gt);
  console.log(`${prevV ?? '-'} -> ${vs.join(',')}: ${ok ? 'OK' : 'FAIL'}  settle ${gt} gt (${(gt / 20).toFixed(2)} s)${stable ? '' : ' NOT STABLE'}${msg}`);
  if (!ok) fails++;
  prevV = vs.join(',');
}
console.log(`\n${fails} failures, worst redraw ${worst} gt = ${(worst / 2)} rt = ${(worst / 20).toFixed(2)} s`);
process.exit(fails ? 1 : 0);

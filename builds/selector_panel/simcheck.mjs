// Drives the selector panel in src/sim.js. Usage: node simcheck.mjs [file.schem [parts]]
// parts: any of the digits 1-6 (default all); separate parts can run in parallel, e.g. 1246 / 3
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Sim, packPos } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';

const HERE = dirname(fileURLToPath(import.meta.url));
const file = process.argv[2] ?? join(HERE, 'selector_panel_4.schem');
const { n, probes } = JSON.parse(readFileSync(file.replace('.schem', '.json')));
const map = await loadSchematic(readFileSync(file));
const sim = new Sim(map);
const P = (k) => packPos(...probes[k]);
const N = [...Array(n).keys()];
const lit = () => N.filter((i) => sim.props(P('lamp' + i)).lit === 'true').join('');
const outs = () => N.filter((i) => sim.props(P('out' + i)).powered === 'true').join('');
const click = (i) => { if (!sim.press(P('note' + i))) throw new Error('note block not operable'); };
const parts = process.argv[3] ?? '123456';
const RETURN = 12; // A, B, A again with the last click under this many gt after the first: the same limit
const MIN_GAP = 3; // two different buttons closer together than this (gt) can both latch: known limit, reported not failed
let fails = 0, checks = 0;
const check = (ok, msg) => { checks++; if (!ok && fails++ < 15) console.log('FAIL', msg); };
const settled = (want, msg) => {
  const t = sim.runUntilStable(400);
  check(t < 400 && lit() === want && outs() === want, `${msg}: lamps [${lit()}] outputs [${outs()}] want [${want}]${t < 400 ? '' : ' NOT STABLE'}`);
};

check(sim.stable, 'pasted state is already at rest');
settled('0', 'starts with option 1 on');
const start = sim.snapshot();

// 1. every selection change, including re-clicking the one that is on; lamps never show two at once
if (parts.includes('1')) {
let worst = 0, dark = 0;
for (const a of N) for (const b of N) {
  click(a); sim.runUntilStable();
  const t0 = sim.t; click(b);
  let done = 0, off = 0;
  while (!sim.stable && sim.t - t0 < 400) {
    sim.tick(); const l = lit();
    if (l !== String(b)) { done = sim.t - t0 + 1; if (l === '') off++; }
    check(l.length <= 1, `${a}->${b} two lamps on at gt ${sim.t - t0}`);
    if (a === b) check(l === String(b), `re-click ${b} flickers at gt ${sim.t - t0}`);
  }
  if (a !== b) { worst = Math.max(worst, done); dark = Math.max(dark, off); }
  settled(String(b), `${a}->${b}`);
}
console.log(`changes ok, click to new lamp ${worst} gt = ${worst / 20} s, all-dark gap ${dark} gt`);
{ const t0 = sim.t; const b = lit() === '0' ? 1 : 0; click(b); while (outs() !== String(b)) sim.tick(); console.log(`click to output ${sim.t - t0} gt`); sim.runUntilStable(); }
}

// 2. two and three clicks at every spacing: the last click wins
if (parts.includes('2')) {
const pairFail = new Set();
for (const a of N) for (const b of N) for (let g = 1; g <= 40; g++) {
  sim.restore(start); click(a); sim.tick(g); click(b);
  sim.runUntilStable(400); const ok = lit() === String(b);
  if (!ok) pairFail.add(g);
  if (a === b || g >= MIN_GAP) settled(String(b), `${a} then ${b} after ${g} gt`);
}
console.log('2-click spacings that fail (gt):', [...pairFail].join(',') || 'none');
const triFail = new Set(), retFail = new Set();
for (const a of N) for (const b of N) for (const c of N) for (let g = 1; g <= 14; g++) for (let h = 1; h <= 14; h++) {
  sim.restore(start); click(a); sim.tick(g); click(b); sim.tick(h); click(c);
  sim.runUntilStable(400);
  const back = a === c && a !== b;
  if (lit() !== String(c)) { if (back) retFail.add(g + h); else triFail.add(`${g}/${h}`); }
  if (g >= MIN_GAP && h >= MIN_GAP && !(back && g + h < RETURN)) settled(String(c), `${a},${b},${c} gaps ${g},${h}`);
}
console.log('A,B,C spacings that fail with both gaps >= 3 gt:', [...triFail].filter((s) => s.split('/').every((v) => v >= MIN_GAP)).join(' ') || 'none');
console.log('A,B,A total time that fails (gt):', [...retFail].sort((p, q) => p - q).join(',') || 'none');
}

// 3. holding right-click (repeats every 4 gt), and every other steady repeat rate; count torch switch-offs
if (parts.includes('3')) {
let burn = 0;
for (const i of N) for (let g = 1; g <= 20; g++) for (let k = 1; k <= 30; k++) {
  sim.restore(start); const offs = []; let prev = 'true';
  const step = () => { sim.tick(); const v = sim.props(P('torch0')).lit; if (prev === 'true' && v === 'false') offs.push(sim.t); prev = v; };
  for (let c = 0; c < k; c++) { click(i); for (let q = 0; q < g; q++) step(); }
  settled(String(i), `hold ${i}: ${k} clicks every ${g} gt`);
  for (const t of offs) burn = Math.max(burn, offs.filter((u) => u >= t && u < t + 60).length);
}
console.log(`repeat clicks ok-check done; most torch switch-offs in any 60 gt: ${burn} (Java burns out at 8)`);
}

// 4. notes wrap after 25 clicks; random soak with one click at a time
if (parts.includes('4')) {
let x = 12345; const rnd = (m) => { x = (x * 1103515245 + 12345) % 2147483648; return Math.floor(x / 65536) % m; };
sim.restore(start); let last = 0;
for (let k = 0; k < 3000; k++) { last = rnd(n); click(last); sim.tick(MIN_GAP + rnd(30)); if (k % 10 === 9) settled(String(last), `soak ${k}`); }
}

// 5. for the record: two different buttons in the very same tick (needs two players)
if (parts.includes('5')) {
sim.restore(start); click(0); click(1); sim.runUntilStable(); console.log('same-tick double click leaves on:', lit() || 'none');
click(n - 1); settled(String(n - 1), 'recovers after same-tick double click');
}

// 6. note blocks never get powered (would sound the note and re-trigger the observer)
if (parts.includes('6')) {
sim.restore(start); for (const b of [1, 0, 1]) { click(b); for (let q = 0; q < 60; q++) { sim.tick(); for (const i of N) check(sim.props(P('note' + i)).powered !== 'true', `note ${i} powered`); } }
}

console.log(`${checks} checks, ${fails} failures`);
process.exit(fails ? 1 : 0);

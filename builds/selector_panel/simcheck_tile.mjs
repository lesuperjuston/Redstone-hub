// Checks the tileable selector. Usage: node simcheck_tile.mjs file.schem [sim|java|random] [parts, default 12345]
// The rule under test everywhere: once things settle, exactly one lamp is on and the number output matches it.
import { readFileSync } from 'node:fs';
import { Sim, packPos } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';
import { EventSim } from './eventsim.mjs';
const [, , file, model = 'sim', parts = '12345'] = process.argv;
const { n, probes } = JSON.parse(readFileSync(file.replace('.schem', '.json')));
const map = await loadSchematic(readFileSync(file));
const sim = model === 'sim' ? new Sim(map) : new EventSim(map, model);
const P = Object.fromEntries(Object.entries(probes).map(([k, v]) => [k, packPos(...v)]));
const N = [...Array(n).keys()];
const lit = () => N.filter((i) => sim.props(P['lamp' + i]).lit === 'true').join('+');
const num = () => sim.dust.get(P.aline) ?? 0;       // A line at option 1 = number of the selected option
const click = (i) => sim.press(P['note' + i]);
const GAP = Number(process.env.GAP ?? 20); // soak: quiet time (gt) before the click that must win
let fails = 0, checks = 0;
const check = (ok, msg) => { checks++; if (!ok && fails++ < 8) console.log('  FAIL', msg); };
const rest = (allowed, msg) => {               // allowed: options that may be the winner
  const t = sim.runUntilStable(600), l = lit(); checks++;
  const ok = t < 600 && allowed.map(String).includes(l) && num() === Number(l) + 1;
  if (!ok && fails++ < 8) console.log('  FAIL', msg, `lamps [${l}] number ${num()}${t < 600 ? '' : ' NOT STABLE'}`);
  return l;
};
check(sim.stable, 'pasted state at rest'); rest([0], 'pasted state');
const start = sim.snapshot(); const res = [];
if (parts.includes('1')) {
  let worst = 0, dark = 0;
  for (const a of N) for (const b of N) {
    click(a); sim.runUntilStable(); click(b); const t0 = sim.t; let l = 0, d = 0;
    while (!sim.stable && sim.t < t0 + 600) { sim.tick(); const s = lit(); if (s !== String(b)) l = sim.t - t0 + 1; if (!s) d++; check(!s.includes('+'), `${a}->${b}: two lamps at gt ${sim.t - t0}`); for (const i of N) check(sim.props(P['note' + i]).powered !== 'true', 'note block powered'); }
    worst = Math.max(worst, l); dark = Math.max(dark, d); rest([b], `${a}->${b}`);
  }
  res.push(`all ${n * n} changes, click to lamp ${worst / 20} s, dark ${dark / 20} s`);
}
if (parts.includes('2')) {                      // two clicks, any spacing, same tick included
  let lost = -1;
  for (const a of N) for (const b of N) for (let g = 0; g <= 40; g++) { sim.restore(start); click(a); sim.tick(g); click(b); if (rest([a, b], `${a},${b} gap ${g}`) !== String(b)) lost = Math.max(lost, g); }
  res.push(`2 clicks at 0-40 gt: last click can lose up to ${lost} gt apart`);
}
if (parts.includes('3')) {                      // three clicks
  let lost = 0; const S = n > 6 ? [0, 1, n - 2, n - 1] : N;
  for (const a of S) for (const b of S) for (const c of S) for (const g of [0, 1, 2, 4, 5, 7, 9, 12]) for (const h of [0, 1, 3, 4, 6, 8, 11, 14]) { sim.restore(start); click(a); sim.tick(g); click(b); sim.tick(h); click(c); if (rest([a, b, c], `${a},${b},${c} gaps ${g},${h}`) !== String(c)) lost = Math.max(lost, h); }
  res.push(`3 clicks: last click can lose up to ${lost} gt after the one before`);
}
if (parts.includes('4')) {                      // holding / steady clicking, torch burnout count
  const torches = Object.keys(P).filter((k) => /torch|inv/.test(k)); let burn = 0;
  for (const [i, j] of [[0, 0], [n - 1, n - 1], [0, n - 1], [1, 0]]) for (let g = 1; g <= 20; g++) {
    sim.restore(start); const prev = {}, offs = {}; for (const t of torches) { prev[t] = sim.props(P[t]).lit; offs[t] = []; }
    for (let c = 0; c < 24; c++) { click(c % 2 ? j : i); for (let q = 0; q < g; q++) { sim.tick(); for (const t of torches) { const v = sim.props(P[t]).lit; if (v === 'false' && prev[t] === 'true') offs[t].push(sim.t); prev[t] = v; } } }
    rest([i, j], `steady ${i}/${j} every ${g} gt`);
    for (const t of torches) for (const u of offs[t]) burn = Math.max(burn, offs[t].filter((v) => v >= u && v < u + 60).length);
  }
  res.push(`steady clicking 1-20 gt ok; most torch switch-offs in 60 gt: ${burn} (burnout is 8)`);
}
if (parts.includes('5')) {                      // random use
  let x = 4242; const rnd = (m) => { x = (x * 1103515245 + 12345) % 2147483648; return Math.floor(x / 65536) % m; };
  sim.restore(start); let last = 0, k = 0;
  for (; k < 1500; k++) { last = rnd(n); click(last); sim.tick(rnd(4) ? 5 + rnd(30) : rnd(5)); if (k % 5 === 4) { sim.tick(GAP); click(last); rest([last], `soak ${k}`); } }
  res.push(`${k} random clicks`);
}
console.log(`${file.split('/').pop()} ${model} [${parts}] ${checks} checks, ${fails} failures\n   ${res.join('\n   ')}`);
process.exit(fails ? 1 : 0);

import { load } from '../hex_counter/harness.mjs';
const at = (f) => new URL(f, import.meta.url).pathname;
const g = await load(at('bench_gauge.schem')); let bad = 0, n = 0, worst = 0;
const L = [...Array(15)].map((_, i) => 'L' + (i + 1));
for (let a = 0; a < 16; a++) for (let b = 0; b < 16; b++) for (const v of [a, b]) {
  g.fill('S', v); worst = Math.max(worst, g.timed(L)); n++;
  if (L.filter(g.on).length !== v || L.some((l, i) => g.on(l) !== i < v)) bad++;
}
console.log(`gauge: ${n} checks, ${bad} errors, ${worst / 2} rt`);
// needs a simulator with note blocks and observers (branch claude/project-thread-wyvyt4)
if (process.argv[2]) {
  const { readFileSync } = await import('node:fs');
  const { Sim, packPos } = await import(process.argv[2]); const { loadSchematic } = await import('../../src/formats.js');
  const meta = JSON.parse(readFileSync(at('bench_cross.json'))); const sim = new Sim(await loadSchematic(readFileSync(at('bench_cross.schem'))));
  const P = (k) => packPos(...meta.probes[k]); let pulses = 0;
  const run = (t) => { let was = false, c = 0; for (let i = 0; i < t; i++) { sim.tick(); const on = (sim.dust.get(P('pulse')) ?? 0) > 0; if (on && !was) c++; was = on; } return c; };
  run(20);
  for (let r = 0; r < 4; r++) { for (let k = 0; k < 4; k++) sim.press(P('O' + k)); pulses += run(20); const lit = [0, 1, 2, 3].map((k) => sim.props(P('A' + k)).lit); if (lit.some((x) => x !== String(r % 2 === 0))) console.log('arms wrong', r, lit); }
  sim.press(P('key')); console.log(`cross: ${pulses} false clicks from the lamps, ${run(20)} pulse from a real click`);
}

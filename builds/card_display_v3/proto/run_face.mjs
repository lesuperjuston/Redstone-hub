// Face test: for every rank, set each channel lever (lever ON = segment OFF) and compare lit lamps
// with glyphs.py. Also times each glyph change.
import { execFileSync } from 'node:child_process';
import { load } from '../bench/bench.mjs';
const dir = new URL('.', import.meta.url).pathname;
const g = JSON.parse(execFileSync('python3', ['-c', `
import json,sys; sys.path.insert(0,'${dir}..')
from glyphs import CH,MASK,lit
print(json.dumps({'CH':CH,'MASK':MASK,'lit':{v:sorted(lit(v)) for v in range(16)}}))`]));
const c = await load('v3_face_test', dir);
const lamps = Object.keys(c.meta.probes).filter((k) => k.startsWith('L'));
let bad = 0, worst = 0;
const seq = [8, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 0, 8, 13, 1, 10, 0];
for (const v of seq) {
  const want = new Set(g.lit[v].map(([x, y]) => `L${x}_${y}`));
  const dt = c.run(() => {
    g.CH.forEach((ch, i) => {
      const on = !((g.MASK[v] >> i) & 1);              // channel ON = segment OFF
      const p = c.P('lv_' + ch);
      if ((c.sim.props(p).powered === 'true') !== on) c.sim.press(p);
    });
  }, lamps);
  worst = Math.max(worst, dt);
  const wrong = lamps.filter((k) => (c.level(k) > 0) !== want.has(k));
  if (wrong.length) bad++;
  console.log(`rank ${String(v).padStart(2)}: ${dt} gt ${wrong.length ? 'WRONG ' + wrong.join(' ') : 'ok'}`);
}
console.log(bad ? `${bad} glyph(s) wrong` : `all glyphs correct, worst ${worst} gt`);
// isolation: each channel alone on, and each alone off
const L = JSON.parse(execFileSync('python3', ['-c', `
import json,sys; sys.path.insert(0,'${dir}..')
from glyphs import LAMPS; print(json.dumps(LAMPS))`]));
let iso = 0;
for (const mode of ['alone-lit', 'alone-dark']) for (const ch of g.CH) {
  c.run(() => g.CH.forEach((k) => {
    const segOn = mode === 'alone-lit' ? k === ch : k !== ch;
    const p = c.P('lv_' + k); if ((c.sim.props(p).powered === 'true') !== !segOn) c.sim.press(p);
  }), lamps);
  const want = new Set(); for (const k of g.CH) if ((mode === 'alone-lit') === (k === ch)) L[k].forEach(([x, y]) => want.add(`L${x}_${y}`));
  const wrong = lamps.filter((k) => (c.level(k) > 0) !== want.has(k));
  if (wrong.length) { iso++; console.log(`${mode} ${ch}: WRONG ${wrong.join(' ')}`); }
}
console.log(iso ? `${iso} isolation failures` : 'isolation: all 26 single-channel cases ok');

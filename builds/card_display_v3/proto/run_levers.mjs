// Lever-panel tile: flipping lever v (only one on) must show rank v; all off = blank.
import { execFileSync } from 'node:child_process';
import { load } from '../bench/bench.mjs';
const dir = new URL('.', import.meta.url).pathname;
const g = JSON.parse(execFileSync('python3', ['-c', `
import json,sys; sys.path.insert(0,'${dir}..')
from glyphs import lit
print(json.dumps({v:sorted(lit(v)) for v in range(16)}))`]));
const c = await load('card_display_v3_levers', dir);
const lamps = Object.keys(c.meta.probes).filter((k) => /^L\d/.test(k));
const isOn = (v) => c.sim.props(c.P('lever' + v)).powered === 'true';
const check = (n) => {
  const w = new Set(n >= 1 && n <= 13 ? g[n].map(([x, y]) => `L${x}_${y}`) : []);
  return lamps.filter((k) => (c.level(k) > 0) !== w.has(k));
};
let bad = 0, worst = 0, cur = 0;
const show = (v) => {                       // turn the current lever off, then lever v on
  if (cur) c.run(() => c.sim.press(c.P('lever' + cur)), lamps);
  const dt = v ? c.run(() => c.sim.press(c.P('lever' + v)), lamps) : 0;
  cur = v;
  return dt;
};
for (const v of [...Array(16).keys(), 13, 1, 8, 0, 10, 12, 2, 11]) {
  const dt = show(v); worst = Math.max(worst, dt);
  const w = check(v);
  if (w.length) bad++;
  console.log(`lever ${String(v || 'none').padStart(4)}: ${dt} gt ${w.length ? 'WRONG ' + w.join(' ') : 'ok'}`);
}
show(5); c.run(() => c.sim.press(c.P('lever9')), lamps);     // two on: nearest the tile (higher value) wins
const w2 = check(9); if (w2.length) bad++;
console.log(`levers 5+9 on -> shows 9: ${w2.length ? 'WRONG' : 'ok'}`);
console.log(bad ? `${bad} wrong` : `all correct, worst ${worst} gt = ${worst / 2} rt from lever flip`);

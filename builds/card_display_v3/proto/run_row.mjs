// Two tiles side by side (1-block gap): each must show its own rank with no cross-talk.
import { execFileSync } from 'node:child_process';
import { load } from '../bench/bench.mjs';
const dir = new URL('.', import.meta.url).pathname;
const g = JSON.parse(execFileSync('python3', ['-c', `
import json,sys; sys.path.insert(0,'${dir}..')
from glyphs import lit
print(json.dumps({v:sorted(lit(v)) for v in range(16)}))`]));
const c = await load('card_display_v3_row', dir);
const sfx = ['', '_1'];
const lamps = sfx.map((s) => Object.keys(c.meta.probes).filter((k) => /^L\d+_\d+/.test(k) && (s ? k.endsWith(s) && k.split('_').length === 3 : k.split('_').length === 2)));
const on = (t) => c.sim.props(c.P('screen_lever' + sfx[t])).powered === 'true';
const check = (t, n) => {
  const w = new Set(on(t) && n >= 1 && n <= 13 ? g[n].map(([x, y]) => `L${x}_${y}${sfx[t]}`) : []);
  return lamps[t].filter((k) => (c.level(k) > 0) !== w.has(k));
};
let bad = 0, cases = 0;
const all = [...lamps[0], ...lamps[1]];
for (let a = 0; a < 16; a++) for (let b2 = 0; b2 < 16; b2++) {
  c.run(() => { c.setFill('in', a); c.setFill('in_1', b2); }, all);
  cases++;
  const w = [...check(0, a), ...check(1, b2)];
  if (w.length) { bad++; if (bad < 6) console.log(`${a},${b2} WRONG ${w.join(' ')}`); }
}
c.run(() => { c.setFill('in', 8); c.setFill('in_1', 8); }, all);
c.run(() => c.sim.press(c.P('screen_lever_1')), all);
const w = [...check(0, 8), ...check(1, 8)];
console.log(`screen off on tile 2 only: ${w.length ? 'WRONG ' + w.join(' ') : 'ok'}`);
if (w.length) bad++;
console.log(`${lamps[0].length}+${lamps[1].length} lamps, ${cases} value pairs: ${bad ? bad + ' wrong' : 'all correct'}`);

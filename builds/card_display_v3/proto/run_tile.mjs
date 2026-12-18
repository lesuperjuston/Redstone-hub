// v3 full tile test: hex in -> decoder -> back-to-back ROM -> routing -> face.
// Every rank must light exactly glyphs.lit(n); 0/14/15 and screen-off must be dark.
import { execFileSync } from 'node:child_process';
import { load } from '../bench/bench.mjs';
const dir = new URL('.', import.meta.url).pathname;
const name = process.argv[2] || 'card_display_v3_tile';
const g = JSON.parse(execFileSync('python3', ['-c', `
import json,sys; sys.path.insert(0,'${dir}..')
from glyphs import lit
print(json.dumps({v:sorted(lit(v)) for v in range(16)}))`]));
const c = await load(name, dir);
const lamps = Object.keys(c.meta.probes).filter((k) => /^L\d/.test(k));
const screenOn = () => c.sim.props(c.P('screen_lever')).powered === 'true';
const want = (n) => new Set(screenOn() && n >= 1 && n <= 13 ? g[n].map(([x, y]) => `L${x}_${y}`) : []);
const check = (n) => { const w = want(n); return lamps.filter((k) => (c.level(k) > 0) !== w.has(k)); };
let bad = 0, worst = 0, worstN = '';
let prev = 0;
const runTo = (n) => {
  const dt = c.run(() => c.setFill('in', n), lamps);
  if (dt > worst) { worst = dt; worstN = `${prev}->${n}`; }
  prev = n;
  return dt;
};
for (const n of [...Array(16).keys()]) {
  const dt = runTo(n), wrong = check(n);
  if (wrong.length) bad++;
  console.log(`n=${String(n).padStart(2)} ${dt} gt ${wrong.length ? 'WRONG ' + wrong.join(' ') : 'ok'}`);
}
let tbad = 0;                                                    // all 256 transitions
for (let a = 0; a < 16; a++) for (let b2 = 0; b2 < 16; b2++) {
  runTo(a); runTo(b2);
  if (check(b2).length) { tbad++; if (tbad < 6) console.log(`transition ${a}->${b2} WRONG ${check(b2).join(' ')}`); }
}
console.log(`256 transitions: ${tbad} wrong`);
bad += tbad;
for (const n of [8, 1, 13, 0, 10]) for (const s of [0, 1]) {
  runTo(n);
  const dt = c.run(() => c.sim.press(c.P('screen_lever')), lamps);
  const wrong = check(n);
  if (wrong.length) bad++;
  console.log(`n=${n} screen ${screenOn() ? 'ON ' : 'OFF'} ${dt} gt ${wrong.length ? 'WRONG ' + wrong.join(' ') : 'ok'}`);
}
console.log(bad ? `${bad} wrong` : `all correct, worst ${worst} gt = ${worst / 2} rt (${worstN}) incl. test comparator`);

// v3 ROM test: for each n, every bank wire must be ON exactly where that rank's segment is OFF
// (inverted face), only in the bank that holds the rank; nothing for 0, 14, 15.
import { execFileSync } from 'node:child_process';
import { load } from '../bench/bench.mjs';
const dir = new URL('.', import.meta.url).pathname;
const g = JSON.parse(execFileSync('python3', ['-c', `
import json,sys; sys.path.insert(0,'${dir}..')
from glyphs import CH,MASK; print(json.dumps({'CH':CH,'MASK':MASK}))`]));
const c = await load('v3_rom', dir);
const wires = Object.keys(c.meta.probes).filter((k) => /^(lo|up)_/.test(k));
const sels = Object.keys(c.meta.probes).filter((k) => /^s(lo|up)\d/.test(k));
const want = (n, k) => {
  const [bank, ch] = k.split('_');
  const inBank = bank === 'lo' ? n >= 1 && n <= 7 : n >= 8 && n <= 13;
  return inBank && !((g.MASK[n] >> g.CH.indexOf(ch)) & 1);
};
let bad = 0, worst = 0, worstN = '';
const order = [...Array(16).keys(), 13, 1, 8, 7, 14, 0, 12, 2, 15, 9, 10, 11, 3];
let prev = 0;
for (const n of order) {
  const dt = c.run(() => c.setFill('in', n), wires);
  if (dt > worst) { worst = dt; worstN = `${prev}->${n}`; }
  prev = n;
  const wrong = wires.filter((k) => (c.level(k) > 0) !== want(n, k));
  const on = sels.filter((k) => c.level(k) > 0);
  if (wrong.length) bad++;
  console.log(`n=${String(n).padStart(2)} sel=${on.join(',') || '-'} ${dt} gt ${wrong.length ? 'WRONG ' + wrong.map((k) => k + '=' + c.level(k)).join(' ') : 'ok'}`);
}
console.log(bad ? `${bad} wrong` : `all wires correct, worst ${worst} gt (${worstN}) incl. test comparator`);

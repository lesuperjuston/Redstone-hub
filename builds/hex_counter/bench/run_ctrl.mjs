// Controller bench: single presses, held levers, presses during BUSY, two-press offset sweep.
import { load } from '../harness.mjs';
const h = await load(new URL('ctrl.schem', import.meta.url).pathname);
const OPS = ['add', 'sub', 'dbl', 'half', 'rst'];
const aset = () => OPS.filter((o) => h.level('a_' + o) > 0).join('+') || '-';
const naOk = () => OPS.every((o) => (h.level('a_' + o) > 0) === (h.level('na_' + o) === 0));
// run a scenario: events [[rt, op, on]], returns {writes:[{t,len,ops,stable}], idleAt, lastA}
function run(ev, T = 90) {
  for (const o of OPS) h.lever('in_' + o, 0);
  h.settle();
  const writes = []; let cur = null, lastChange = -1, prevA = aset(), firstA = null;
  for (let t = 0; t <= T; t++) {
    for (const [at, o, v] of ev) if (at === t) h.lever('in_' + o, v);
    const a = aset();
    if (a !== prevA) { lastChange = t; prevA = a; if (a !== '-' && firstA === null) firstA = t; }
    const w = h.level('nwl') === 0;
    if (w && !cur) cur = { t, ops: a, stable: true, sinceA: t - lastChange };
    if (cur) { if (a !== cur.ops) cur.stable = false; if (!w) { cur.len = t - cur.t; writes.push(cur); cur = null; } }
    h.sim.tick(2);
  }
  return { writes, end: aset(), lastChange };
}
let fails = 0;
const say = (ok, msg) => { if (!ok) { fails++; console.log('FAIL', msg); } };
// 1. single press per op, lever held
for (const o of OPS) {
  const r = run([[0, o, 1]]);
  say(r.writes.length === 1 && r.writes[0].ops === o && r.writes[0].stable && r.writes[0].len === 2 && r.end === '-', `single ${o} ${JSON.stringify(r)}`);
  if (o === 'add') console.log('single add: write at rt', r.writes[0].t, 'A stable for', r.writes[0].sinceA, 'rt before; idle at', r.lastChange);
}
// 2. pairs with offset d
const res = {};
for (const a of OPS) for (const b of OPS) if (a !== b) for (let d = 0; d <= 40; d++) {
  const r = run([[0, a, 1], [d, b, 1]], 110);
  const key = d;
  const kinds = r.writes.map((w) => (w.stable ? '' : '!') + w.ops + (w.len !== 2 ? `(len${w.len})` : '')).join(',');
  (res[key] ??= new Set()).add(kinds);
  for (const w of r.writes) say(w.stable && w.len === 2, `pair ${a},${b} d=${d} ${kinds}`);
  for (const w of r.writes) { const n = w.ops.split('+').filter((o) => o !== 'rst').length; say(n <= 1, `pair ${a},${b} d=${d} ambiguous write ${kinds}`); }
  const both = r.writes.some((w) => w.ops.includes('+'));
  if (!r.writes.length) say(a !== 'rst' && b !== 'rst', `pair ${a},${b} d=${d} rst rejected`);
  say(r.end === '-', `pair ${a},${b} d=${d} not idle at end: ${r.end}`);
}
// 3. three presses within the coincidence window
for (const a of OPS) for (const b of OPS) for (const c of OPS) if (a < b && b < c) for (const [db, dc] of [[0, 0], [1, 2], [2, 1], [0, 2]]) {
  const r = run([[0, a, 1], [db, b, 1], [dc, c, 1]], 90);
  const kinds = r.writes.map((w) => (w.stable ? '' : '!') + w.ops).join(',');
  // J chose speed: 3 coincident presses may be rejected even with RESET; if they write, RESET must be in it
  say(r.writes.length === 0 || ([a, b, c].includes('rst') && r.writes.length === 1 && r.writes[0].stable && r.writes[0].len === 2 && r.writes[0].ops.includes('rst')), `triple ${a},${b},${c} ${db},${dc}: ${kinds}`);
  say(r.end === '-', `triple ${a},${b},${c} not idle`);
}
for (const [d, s] of Object.entries(res)) console.log('d', d, [...s].join(' | '));
console.log(fails ? `FAIL ${fails}` : 'ctrl OK');

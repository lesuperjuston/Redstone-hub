// press -> last change anywhere in the datapath (z >= 36), i.e. when every precomputed candidate is stable
import { load } from '../../harness.mjs';
import { unpackPos } from '../../../../src/sim.js';
const h = await load(new URL('../../asm/v1.schem', import.meta.url).pathname);
const sim = h.sim;
['add','sub','dbl','half','rst'].forEach(o=>h.lever('in_'+o,0)); h.settle();
const val = () => h.level('hH.Q') * 16 + h.level('hL.Q');
const dp = [...sim.b.keys()].filter(p => unpackPos(p)[2] >= 42);
const snap = () => dp.map(p => sim.signalAt(p)).join(',');
function press(op, n) {
  h.fill('n', n); const nq = h.settle();
  // N-only settle measured separately: ticks until stable after N change (gt)
  let prev = snap(), last = -1, tBusyEnd = -1;
  h.lever('in_' + op, 1);
  for (let t = 0; t < 320; t++) {
    if (t === 3) h.lever('in_' + op, 0);
    h.sim.tick(2); const s = snap(); if (s !== prev) { last = t + 1; prev = s; }
    if (tBusyEnd < 0 && t > 40 && h.level('blk') === 0 && h.level('lock') === 0) tBusyEnd = t + 1;
  }
  return { op, n, v: val(), quiet: last, busyEnd: tBusyEnd, nSettleGt: nq };
}
const seq = [['rst',0],['add',15],['add',15],['dbl',0],['dbl',0],['dbl',0],['sub',13],['half',0],['add',13],['sub',1],['dbl',0],['half',0],['rst',0],['add',13],['sub',15],['add',7],['dbl',0],['dbl',0],['dbl',0],['dbl',0],['add',13],['half',0],['sub',9]];
let wq = 0, wn = 0;
for (const [op, n] of seq) { const r = press(op, n); wq = Math.max(wq, r.quiet); wn = Math.max(wn, r.nSettleGt); console.log(JSON.stringify(r)); }
console.log('worst press->datapath quiet', wq, 'rt; worst N-change settle', wn, 'gt =', wn / 2, 'rt');

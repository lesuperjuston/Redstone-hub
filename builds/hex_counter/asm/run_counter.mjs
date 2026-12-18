// Full machine: controller + datapath + latches. Press-to-result behaviour and timing.
import { load } from '../harness.mjs';
const h = await load(new URL(process.argv[2] || 'counter.schem', import.meta.url).pathname);
const OPS = ['add', 'sub', 'dbl', 'half', 'rst'];
const val = () => h.level('hH.Q') * 16 + h.level('hL.Q');
const busy = () => h.level('lock') > 0 || h.level('blk') > 0;   // LOCK = controller busy, BLK = settle hold
const model = (op, X, n) => ({ add: Math.min(255, X + n), sub: Math.max(0, X - n), dbl: Math.min(255, 2 * X), half: X >> 1, rst: 0 })[op];
let fails = 0; const say = (ok, m) => { if (!ok) { fails++; if (fails < 15) console.log('FAIL', m); } };
OPS.forEach((o) => h.lever('in_' + o, 0)); h.settle();
// press = lever on at t0, released after `hold` rt; run until idle + stable; returns timing
function press(ops, hold = 3, extra = []) {
  const v0 = val(); let t = 0, tVal = -1, tIdle = -1, tQuiet = -1, wasBusy = false, prev = v0, changes = 0;
  ops.forEach((o) => h.lever('in_' + o, 1));
  for (; t < 700; t++) {
    if (t === hold) ops.forEach((o) => h.lever('in_' + o, 0));
    for (const [at, o, v] of extra) if (at === t) h.lever('in_' + o, v);
    const v = val(); if (v !== prev) { tVal = t; prev = v; changes++; }
    if (!h.sim.stable) tQuiet = t;
    if (busy()) wasBusy = true; else if (wasBusy && tIdle < 0) tIdle = t;
    if (tIdle >= 0 && t > tIdle + 5 && t > hold + 2 && !extra.some(([at]) => at >= t) && h.sim.stable) break;
    h.sim.tick(2);
  }
  return { v0, v: val(), tVal, tIdle, tQuiet, changes };
}
let worstN = 0;   // N change -> everything quiet (game ticks); the test waits for it before pressing
const setN = (n) => { h.fill('n', n); worstN = Math.max(worstN, h.settle()); };
let worstVal = 0, worstIdle = 0, worstQuiet = 0, minMargin = 1e9;
// 1. reset, then a long random sequence + J's boundary cases
setN(0); let r = press(['rst']); say(val() === 0, 'reset ' + JSON.stringify(r));
let X = 0, seed = 5;
const rnd = (m) => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) >> 16) % m;
const seq = [];
for (const n of [15, 15, 15]) seq.push(['add', n]);              // 45
for (let i = 0; i < 6; i++) seq.push(['dbl', 0]);                // clamp 255
seq.push(['add', 1], ['add', 15], ['half', 0], ['half', 0], ['sub', 15], ['sub', 15], ['sub', 15]);
seq.push(['rst', 0], ['sub', 1], ['half', 0], ['dbl', 0], ['add', 0], ['add', 9], ['dbl', 0], ['half', 0]);
for (let i = 0; i < Number(process.env.RN ?? 250); i++) seq.push([OPS[rnd(5) === 4 && rnd(3) === 0 ? 4 : rnd(4)], rnd(16)]);
for (const [op, n] of seq) {
  setN(n); r = press([op]); X = model(op, X, n);
  // Q passes through 0 while the latch writes, so up to 3 visible changes; nothing may change after the write
  say(r.v === X && r.tVal <= 45, `${op} n=${n} want ${X} ${JSON.stringify(r)}`);
  worstQuiet = Math.max(worstQuiet, r.tQuiet); minMargin = Math.min(minMargin, r.tIdle - r.tQuiet);
  if (r.tVal >= 0) worstVal = Math.max(worstVal, r.tVal); worstIdle = Math.max(worstIdle, r.tIdle);
}
console.log('sequence', seq.length, 'ops; worst press->value', worstVal, 'rt; worst press->idle', worstIdle, 'rt; worst press->quiet', worstQuiet, 'rt; min idle-quiet margin', minMargin, 'rt; worst N settle', worstN / 2, 'rt');
// 2. held lever: hold 60 rt -> exactly one op
setN(3); X = val(); r = press(['add'], 60); say(r.v === model('add', X, 3), 'held add ' + JSON.stringify(r)); X = r.v;
// 3. presses while BUSY are ignored (sub pressed 5 rt after add, rst at 10 rt)
setN(2); X = val(); r = press(['add'], 3, [[5, 'sub', 1], [8, 'sub', 0], [10, 'rst', 1], [13, 'rst', 0]]);
say(r.v === model('add', X, 2), 'busy ignore ' + JSON.stringify(r)); X = r.v;
// 3b. presses during the settle hold (after LOCK fell, before BLK fell) are ignored too
setN(1); X = val(); r = press(['add'], 3, [[60, 'add', 1], [63, 'add', 0], [150, 'rst', 1], [153, 'rst', 0], [240, 'sub', 1], [243, 'sub', 0]]);
say(r.v === model('add', X, 1) && r.tVal <= 45, 'settle ignore ' + JSON.stringify(r)); X = r.v;
// 4. coincident arithmetic rejected; RESET wins over arithmetic
setN(4); X = val(); r = press(['add', 'sub']); say(r.v === X, 'coincident add+sub rejected ' + JSON.stringify(r));
r = press(['dbl', 'half']); say(r.v === X, 'coincident dbl+half rejected ' + JSON.stringify(r));
r = press(['add', 'dbl']); say(r.v === X, 'coincident add+dbl rejected ' + JSON.stringify(r));
r = press(['add', 'rst']); say(r.v === 0, 'rst+add -> reset ' + JSON.stringify(r));
// 5. next press right when idle (back-to-back)
setN(7); press(['add']); X = val();
r = press(['add']); say(r.v === Math.min(255, X + 7), 'back-to-back ' + JSON.stringify(r));
console.log(fails ? `FAIL ${fails}` : 'counter OK', `(2 s = 20 rt target; value at ${worstVal} rt, idle at ${worstIdle} rt)`);

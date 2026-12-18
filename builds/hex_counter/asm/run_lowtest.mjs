import { load } from '../harness.mjs';
const h = await load(new URL(process.argv[2] || 'lowtest.schem', import.meta.url).pathname);
const OPS = ['nadd', 'nsub', 'ndbl', 'nhalf'];
const want = (op, L, n, H) => [(L + n) % 16, (L - n + 16) % 16, (2 * L) % 16, (L >> 1) + 8 * (H & 1)][op];
let bad = 0, worst = 0;
for (let op = 0; op < 4; op++) {
  OPS.forEach((o, i) => h.lever(o, i !== op));
  for (let L = 0; L < 16; L++) for (let n = 0; n < 16; n++) for (const H of (op === 3 ? [0, 1, 6, 15] : [0])) {
    h.fill('L', L); h.fill('n', n); h.fill('n_b', n); h.fill('H', H);
    worst = Math.max(worst, h.timed(['db']));
    if (h.level('db') !== want(op, L, n, H)) { if (bad++ < 10) console.log({ op: OPS[op], L, n, H, got: h.level('db'), want: want(op, L, n, H) }); }
  }
}
// op select timing: change op with fixed inputs
h.fill('L', 9); h.fill('n', 5); h.fill('n_b', 5); h.fill('H', 3); OPS.forEach((o) => h.lever(o, 1)); h.settle();
let sel = 0;
for (let op = 0; op < 4; op++) { h.lever(OPS[op], 0); sel = Math.max(sel, h.timed(['db'])); h.lever(OPS[op], 1); h.settle(); }
console.log(bad ? `FAIL ${bad}` : 'low digit OK', 'worst settle', worst, 'gt; op-select ->db', sel, 'gt');

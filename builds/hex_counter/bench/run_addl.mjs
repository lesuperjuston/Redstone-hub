import { load } from '../harness.mjs';
const h = await load(new URL('addl.schem', import.meta.url).pathname);
let bad = 0, worst = 0;
for (const op of [1, 0]) {
  h.lever('nadd', !op);
  for (let L = 0; L < 16; L++) for (let n = 0; n < 16; n++) {
    for (const k of ['L1', 'L2', 'L3']) h.fill(k, L);
    for (const k of ['n1', 'n2', 'n3']) h.fill(k, n);
    worst = Math.max(worst, h.timed(['out', 'cA']));
    const want = op ? (L + n) % 16 : 0, wc = L + n >= 16;
    if (h.level('out') !== want || h.on('cA') !== wc) { if (bad++ < 8) console.log({ op, L, n, out: h.level('out'), want, cA: h.on('cA') }); }
  }
}
console.log(bad ? `FAIL ${bad}` : 'addL OK', 'worst', worst, 'gt');

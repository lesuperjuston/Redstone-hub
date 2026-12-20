import { load } from '../harness.mjs';
const h = await load(new URL('dbll.schem', import.meta.url).pathname);
let bad = 0, worst = 0;
for (const op of [1, 0]) {
  h.lever('ndbl', !op);
  for (let L = 0; L < 16; L++) {
    for (const k of ['L1', 'L2', 'L3', 'L4']) h.fill(k, L);
    h.lever('cDin', L >= 8);   // looped back by hand here (assembly routes cD)
    worst = Math.max(worst, h.timed(['out', 'cD', 'NcD']));
    const want = op ? (2 * L) % 16 : 0;
    if (h.level('out') !== want || h.on('cD') !== L >= 8 || h.on('NcD') === L >= 8) { if (bad++ < 8) console.log({ op, L, out: h.level('out'), want, cD: h.level('cD'), N: h.level('NcD') }); }
  }
}
console.log(bad ? `FAIL ${bad}` : 'dblL OK', 'worst', worst, 'gt');

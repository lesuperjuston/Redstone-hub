import { load } from '../harness.mjs';
const h = await load(new URL('halfc.schem', import.meta.url).pathname);
let bad = 0, worst = 0;
for (const op of [1, 0]) {
  h.lever('nhalf', !op); h.lever('nhalf2', !op);
  for (let H = 0; H < 16; H++) for (let L = 0; L < 16; L++) {
    h.fill('H1', H); h.fill('H2', H); h.fill('L1', L);
    worst = Math.max(worst, h.timed(['outH', 'outL']));
    const wH = op ? H >> 1 : 0, wL = op ? (L >> 1) + 8 * (H & 1) : 0;
    if (h.level('outH') !== wH || h.level('outL') !== wL) { if (bad++ < 8) console.log({ op, H, L, outH: h.level('outH'), wH, outL: h.level('outL'), wL, odd: h.level('odd') }); }
  }
}
console.log(bad ? `FAIL ${bad}` : 'HALF OK', 'worst', worst, 'gt');

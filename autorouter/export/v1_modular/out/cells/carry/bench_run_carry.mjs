import { load } from '../harness.mjs';
const h = await load(new URL('carry.schem', import.meta.url).pathname);
let bad = 0;
for (let L = 0; L < 16; L++) for (let n = 0; n < 16; n++) {
  h.fill('L1', L); h.fill('L2', L); h.fill('n1', n); h.fill('n2', n); h.settle();
  const w = { cA: L + n >= 16, NcA: L + n < 16, bS: n > L, NB: n <= L };
  for (const k in w) if (h.on(k) !== w[k]) { if (bad++ < 8) console.log({ L, n, k, got: h.level(k) }); }
}
console.log(bad ? `FAIL ${bad}` : 'carry OK');

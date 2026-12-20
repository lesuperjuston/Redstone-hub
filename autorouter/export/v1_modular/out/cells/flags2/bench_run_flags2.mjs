import { load } from '../harness.mjs';
const h = await load(new URL('flags2.schem', import.meta.url).pathname);
let bad = 0;
for (let H = 0; H < 16; H++) for (const cA of [0, 1]) for (const bS of [0, 1]) {
  for (const k of ['H1', 'H2', 'H3']) h.fill(k, H);
  h.lever('ncA', !cA); h.lever('bS', bS); h.settle();
  const w = { FA: H === 15 && cA, FD: H >= 8, ZC: H === 0 && bS };
  for (const k in w) if (h.on(k) !== !!w[k]) { if (bad++ < 8) console.log({ H, cA, bS, k, got: h.level(k) }); }
}
console.log(bad ? `FAIL ${bad}` : 'flags2 OK');

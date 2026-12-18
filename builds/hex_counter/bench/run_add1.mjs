import { load } from '../harness.mjs';
const h = await load(new URL('add1.schem', import.meta.url).pathname);
let bad = 0, worst = 0;
for (let a = 0; a < 16; a++) for (let b = 0; b < 16; b++) {
  h.fill('A1', a); h.fill('A2', a); h.fill('B', b);
  worst = Math.max(worst, h.timed(['t', 'u']));
  const t = h.level('t'), u = h.level('u');
  if (t !== Math.max(15 - a - b, 0) || u !== Math.max(a + b - 15, 0)) { if (bad++ < 8) console.log('a', a, 'b', b, 't', t, 'u', u); }
}
console.log(bad ? `FAIL ${bad}` : 'stage1 OK', 'worst', worst, 'gt');

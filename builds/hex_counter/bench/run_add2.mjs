import { load } from '../harness.mjs';
const h = await load(new URL('add2.schem', import.meta.url).pathname);
let bad = 0, worst = 0;
for (const cin of [0, 1]) {
  h.lever('cin', cin); h.lever('ncin', !cin);
  for (let a = 0; a < 16; a++) for (let b = 0; b < 16; b++) {
    for (const k of ['a1', 'a2']) h.fill(k, a);
    for (const k of ['b1', 'b2']) h.fill(k, b);
    const s = a + b + cin, carry = s >= 16 ? 1 : 0;
    h.lever('cin2', cin);
    worst = Math.max(worst, h.timed(['rn', 'rc', 'co']));
    const rn = h.level('rn'), rc = h.level('rc'), r = Math.max(rn, rc);
    const co = h.on('co');
    const t = Math.max(15 - a - b, 0), u = Math.max(a + b - 15, 0);
    const ok = r === s % 16 && co === !!carry;
    if (!ok && bad++ < 10) console.log({ cin, a, b, rn, rc, co, want: s % 16 });
  }
}
console.log(bad ? `FAIL ${bad}` : 'adder digit OK (sum + carry)', 'worst', worst, 'gt');

import { load } from '../harness.mjs';
const h = await load(new URL('merge.schem', import.meta.url).pathname);
h.lever('nw', 1); h.lever('nadd', 1); h.lever('nsub', 1); h.lever('ndbl', 1); h.settle();
let bad = 0, worst = 0, seed = 7;
const rnd = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) >> 16) % 16;
const ops = ['ADD', 'SUB', 'DBL', 'HALF', 'RST'];
for (let rep = 0; rep < 6; rep++) for (const op of ops) for (let v = 0; v < 16; v++) {
  const c = { a: rnd(), s: rnd(), d: rnd(), h: rnd() };
  const key = { ADD: 'a', SUB: 's', DBL: 'd', HALF: 'h' }[op];
  if (key) c[key] = v;
  for (const k of ['a', 's', 'd']) h.fill(k, c[k]);
  h.fill('h', op === 'HALF' ? c.h : 0);
  h.settle();
  // press: op line drops, then after 'gap' rt the write pulse
  const t0 = h.sim.t;
  h.lever('nadd', op !== 'ADD'); h.lever('nsub', op !== 'SUB'); h.lever('ndbl', op !== 'DBL');
  h.sim.tick(2 * 3);                       // wait 3 rt for gates -> DB
  h.lever('nw', 0); h.sim.tick(2 * 2); h.lever('nw', 1);   // 2 rt write pulse
  h.sim.tick(2 * 2);
  h.lever('nadd', 1); h.lever('nsub', 1); h.lever('ndbl', 1);
  h.settle();
  const want = key ? v : 0;
  if (h.level('q') !== want) { if (bad++ < 8) console.log({ op, v, c, q: h.level('q'), db: h.level('db') }); }
}
console.log(bad ? `FAIL ${bad}` : 'merge+latch OK');

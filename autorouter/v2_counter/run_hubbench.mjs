import { load } from '../../builds/hex_counter/harness.mjs';
const h = await load(new URL('out/hubbench/' + (process.env.HB_NAME || 'hub2') + '.schem', import.meta.url).pathname);
const G = ['nadd', 'nsub', 'ndbl', 'nhalf'];
const close = () => G.forEach((g) => h.lever(g, 1));
h.lever('nw', 1); close(); h.settle();
let bad = 0, seed = 11, worstSel = 0;
const rnd = (m = 16) => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) >> 16) % m;
const ops = ['ADD', 'SUB', 'DBL', 'HALF', 'RST'];
for (let rep = 0; rep < 8; rep++) for (const op of ops) for (let v = 0; v < 16; v++) {
  const c = { a: rnd(), s: rnd(), d: rnd(), h: rnd() };
  const key = { ADD: 'a', SUB: 's', DBL: 'd', HALF: 'h' }[op];
  if (key) c[key] = v;
  const FA = rnd(4) === 0, FD = rnd(4) === 0, ZC = rnd(4) === 0;
  for (const k of ['a', 's', 'd', 'h']) h.fill(k, c[k]);
  h.lever('FA', FA); h.lever('FD', FD); h.lever('ZC', ZC); h.settle();
  const g = { ADD: 'nadd', SUB: 'nsub', DBL: 'ndbl', HALF: 'nhalf' }[op];
  if (g) h.lever(g, 0);
  const t = h.timed(['db']); worstSel = Math.max(worstSel, t);
  h.settle();
  h.lever('nw', 0); h.sim.tick(4); h.lever('nw', 1); h.sim.tick(4); close(); h.settle();
  const want = { ADD: FA ? 15 : c.a, SUB: ZC ? 0 : c.s, DBL: FD ? 15 : c.d, HALF: c.h, RST: 0 }[op];
  if (h.level('q') !== want || h.level('Q') !== want) { if (bad++ < 8) console.log({ op, v, c, FA, FD, ZC, q: h.level('q'), Q: h.level('Q') }); }
}
console.log(bad ? `FAIL ${bad}` : 'hub OK', 'gate->db worst', worstSel, 'gt');

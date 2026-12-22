// V1 hub test (bench_run_hub.mjs) on both hubs of the hand-laid template at once.
import { load } from '../../builds/hex_counter/harness.mjs';
const h = await load(new URL('out/hubbench/' + (process.env.XB_NAME || 'crossbar') + '.schem', import.meta.url).pathname);
const G = ['nadd', 'nsub', 'ndbl', 'nhalf'];
const H = ['hL', 'hH'];
const close = () => G.forEach((g) => h.lever(g, 1));
h.lever('nw', 1); close(); h.settle();
let bad = 0, seed = 11, worstSel = 0;
const rnd = (m = 16) => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) >> 16) % m;
const ops = ['ADD', 'SUB', 'DBL', 'HALF', 'RST'];
for (let rep = 0; rep < 8; rep++) for (const op of ops) for (let v = 0; v < 16; v++) {
  const key = { ADD: 'a', SUB: 's', DBL: 'd', HALF: 'h' }[op];
  const c = {};
  for (const hb of H) {
    c[hb] = { a: rnd(), s: rnd(), d: rnd(), h: rnd() };
    if (key) c[hb][key] = hb === 'hL' ? v : 15 - v;
    for (const k of ['a', 's', 'd', 'h']) h.fill(`${hb}.${k}`, c[hb][k]);
  }
  const FA = rnd(4) === 0, FD = rnd(4) === 0, ZC = rnd(4) === 0;
  h.lever('FA', FA); h.lever('FD', FD); h.lever('ZC', ZC); h.settle();
  const g = { ADD: 'nadd', SUB: 'nsub', DBL: 'ndbl', HALF: 'nhalf' }[op];
  if (g) h.lever(g, 0);
  const t = h.timed(['hL.db', 'hH.db']); worstSel = Math.max(worstSel, t);
  h.settle();
  h.lever('nw', 0); h.sim.tick(4); h.lever('nw', 1); h.sim.tick(4); close(); h.settle();
  for (const hb of H) {
    const x = c[hb];
    const want = { ADD: FA ? 15 : x.a, SUB: ZC ? 0 : x.s, DBL: FD ? 15 : x.d, HALF: x.h, RST: 0 }[op];
    if (h.level(`${hb}.q`) !== want || h.level(`${hb}.Q`) !== want) {
      if (bad++ < 8) console.log({ hb, op, v, x, FA, FD, ZC, q: h.level(`${hb}.q`), Q: h.level(`${hb}.Q`) });
    }
  }
}
console.log(bad ? `FAIL ${bad}` : 'template hubs OK', 'gate->db worst', worstSel, 'gt');

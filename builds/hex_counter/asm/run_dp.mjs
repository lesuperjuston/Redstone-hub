// Exhaustive combinational test of the datapath: every X (0-255), n (0-15), op -> both hub D blocks.
import { load } from '../harness.mjs';
const h = await load(new URL(process.argv[2] || 'dp.schem', import.meta.url).pathname);
const G = ['nadd', 'nsub', 'ndbl', 'nhalf'];
const lv = (g, v) => { h.lever('hL.' + g, v); h.lever('hH.' + g, v); };
const want = (op, X, n) => [Math.min(255, X + n), Math.max(0, X - n), Math.min(255, 2 * X), X >> 1, 0][op];
G.forEach((g) => lv(g, 1)); lv('nw', 1); h.settle();
const fill = (k, v) => { h.sim.props(h.P(k)).fill = String(v); };
let bad = 0, worstQ = 0, worstSel = 0, cases = 0;
const step = Number(process.env.STEP || 1);
const X0 = Number(process.env.X0 || 0), X1 = Number(process.env.X1 || 256);
for (let X = X0; X < X1; X += step) for (let n = 0; n < 16; n++) {
  fill('hL.q', X & 15); fill('hH.q', X >> 4); fill('n', n); h.sim.settle();
  worstQ = Math.max(worstQ, h.timed(['hL.db', 'hH.db', 'hL.Q', 'hH.Q']));
  for (let op = 0; op < 5; op++) {
    if (op < 4) lv(G[op], 0);
    const t = h.timed(['hL.db', 'hH.db']); worstSel = Math.max(worstSel, t);
    const got = h.level('hH.db') * 16 + h.level('hL.db'); cases++;
    if (got !== want(op, X, n)) { if (bad++ < 12) console.log({ op: ['ADD', 'SUB', 'DBL', 'HALF', 'RST'][op], X, n, got, want: want(op, X, n) }); }
    if (op < 4) lv(G[op], 1);
  }
}
console.log(bad ? `FAIL ${bad}/${cases}` : `datapath OK ${cases} cases`, 'worst settle after Q/N change', worstQ, 'gt; op-select ->D', worstSel, 'gt');

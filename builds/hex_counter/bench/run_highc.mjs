import { load } from '../harness.mjs';
const h = await load(new URL('highc.schem', import.meta.url).pathname);
let bad = 0, worst = 0;
for (const f of [0, 1]) {
  h.lever('cA', f); h.lever('NcA', !f); h.lever('bS', f); h.lever('NB', !f); h.lever('cD', f); h.lever('NcD', !f);
  for (let H = 0; H < 16; H++) {
    for (const k of ['Ha','Hb','Hc','Hd','He','Hf','Hg','Hh']) h.fill(k, H);
    worst = Math.max(worst, h.timed(['add', 'sub', 'dbl']));
    const wa = Math.min(15, H + f), ws = Math.max(0, H - f), wd = H >= 8 ? 15 : 2 * H + f;
    const g = { add: h.level('add'), sub: h.level('sub'), dbl: h.level('dbl') };
    if (g.add !== wa || g.sub !== ws || g.dbl !== wd) { if (bad++ < 8) console.log({ f, H, ...g, wa, ws, wd }); }
  }
}
console.log(bad ? `FAIL ${bad}` : 'high candidates OK', 'worst', worst, 'gt');

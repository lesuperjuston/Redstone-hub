import { load } from '../harness.mjs';
const h = await load(new URL('latch1.schem', import.meta.url).pathname);
const res = {};
for (const w of [1, 2, 3, 4]) for (const k of [1, 2, 3, 4, 5, 6, 8]) {
  let bad = 0;
  for (const [q0, a, b] of [[0, 9, 3], [5, 0, 15], [15, 7, 0], [3, 12, 12], [9, 1, 14], [0, 15, 0], [15, 0, 15]]) {
    // load q0
    h.fill('d', q0); h.lever('w', 1); h.settle(); h.lever('w', 0); h.settle();
    if (h.level('q') !== q0) { console.log('preload fail', q0, h.level('q')); }
    h.fill('d', a); h.settle();
    h.lever('w', 1);
    for (let t = 1; t <= 40; t++) {
      if (t === 2 * k) { h.sim.props(h.P('d')).fill = String(b); h.sim.settle(); }
      if (t === 2 * w) h.lever('w', 0);
      h.sim.tick();
    }
    try { h.settle(); } catch (e) { bad += 100; h.lever("w",1); h.settle(); h.lever("w",0); h.settle(); }
    if (h.level('q') !== a) bad++;
  }
  res[`w${w}`] = (res[`w${w}`] || '') + (bad >= 100 ? 'U' : bad ? 'x' : '.');
}
console.log('k=1,2,3,4,5,6,8'); console.log(res);

import { load } from '../harness.mjs';
const h = await load(new URL('settle.schem', import.meta.url).pathname);
h.lever('nwl', 1); h.settle();
for (let rep = 0; rep < 3; rep++) {
  console.log('idle OUT', h.level('OUT'), 'TA', h.level('TA'));
  h.lever('nwl', 0); h.sim.tick(4); h.lever('nwl', 1);
  let on = -1, off = -1, prev = h.level('OUT') > 0;
  for (let t = 2; t < 400; t++) { const v = h.level('OUT') > 0; if (v && !prev) on = t; if (!v && prev) off = t; prev = v; h.sim.tick(2); }
  console.log('write pulse -> OUT on at', on, 'rt, off at', off, 'rt');
}

import { load } from '../builds/hex_counter/harness.mjs';
const h = await load(new URL((process.env.SCH||'m')+'.schem', import.meta.url).pathname);
const OPS = ['add','sub','dbl','half','rst'];
const val = () => h.level('hH.Q') * 16 + h.level('hL.Q');
const dp = Object.keys(h.meta.probes).filter(k => /^(a|s|d|g|f|c)\./.test(k) || /^h[LH]\.(Q|db)$/.test(k));
OPS.forEach(o => h.lever('in_' + o, 0)); h.settle();
let seed = 7; const rnd = (m) => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) >> 16) % m;
const res = { val: [], ready: [], nset: [] };
const snap = () => dp.map(h.level).join(',');
for (let i = 0; i < 40; i++) {
  const n = rnd(16), op = OPS[rnd(4)];
  // N change -> datapath quiet (N-ready contract), in rt
  h.fill('n', n); let s = snap(), lastN = 0;
  for (let t = 1; t <= 200; t++) { h.sim.tick(2); const c = snap(); if (c !== s) { s = c; lastN = t; } }
  res.nset.push(lastN);
  const v0 = val(); let tv = -1, tr = 0, prev = v0; s = snap();
  h.lever('in_' + op, 1);
  for (let t = 1; t <= 300; t++) { if (t === 3) h.lever('in_' + op, 0); h.sim.tick(2);
    const v = val(); if (v !== prev) { prev = v; tv = t; } const c = snap(); if (c !== s) { s = c; tr = t; } }
  res.val.push(tv); res.ready.push(tr);
  h.settle();
}
const st = (a) => { const b = a.filter(x => x >= 0); return { max: Math.max(...b), mean: +(b.reduce((x, y) => x + y, 0) / b.length).toFixed(1) }; };
console.log(JSON.stringify({ press_to_value_rt: st(res.val), press_to_datapath_quiet_rt: st(res.ready), n_change_to_quiet_rt: st(res.nset) }));

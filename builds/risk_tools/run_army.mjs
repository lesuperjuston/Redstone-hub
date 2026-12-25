// Army counter checks: node run_army.mjs [army_counter.schem]
import { load } from '../hex_counter/harness.mjs';
const file = process.argv[2] ?? 'army_counter.schem';
const h = await load(new URL(file, import.meta.url).pathname);
const tiles = Object.keys(h.meta.probes).filter((k) => k.endsWith('_S')).map((k) => k.slice(0, -2));
const N = [1, 2, 3, 4, 5, 10, 15];
const setN = (n) => { for (const v of N) if (v > 1) h.lever('N' + v, v === n); h.settle(); };
const val = (t) => h.level(t + '_S');
const bar = (t) => { let k = 0; for (let i = 1; i <= 15; i++) if (h.on(`${t}_L${i}`)) k += 1 << (i - 1); return k; };
let bad = 0, checks = 0, worst = 0, busy = 0;
const check = (msg, want) => {
  checks++;
  tiles.forEach((t, i) => { if (val(t) !== want[i] || bar(t) !== 2 ** want[i] - 1) if (bad++ < 12) console.log('BAD', msg, t, 'want', want[i], 'got', val(t), bar(t).toString(2)); });
};
const press = (t, op) => {
  h.sim.press(h.P(`${t}_${op}`));
  let last = 0, prev = tiles.map(bar).join();
  let i = 0; for (; !h.sim.stable && i < 2000; i++) { h.sim.tick(); const c = tiles.map(bar).join(); if (c !== prev) { prev = c; last = i + 1; } }
  if (i === 2000) { console.log('unstable'); process.exit(1); }
  worst = Math.max(worst, last); busy = Math.max(busy, i);
};
const f = (s, op, n) => op === 'ADD' ? Math.min(15, s + n) : Math.max(0, s - n);
setN(15); for (const t of tiles) press(t, 'SUB');
const st = tiles.map(() => 0); check('clear', st);
// every value, every amount, both buttons, on every tile
for (const [ti, t] of tiles.entries()) for (let s = 0; s <= 15; s++) for (const n of N) for (const op of ['ADD', 'SUB']) {
  // bring the tile to s
  setN(15); press(t, 'SUB');
  let left = s; for (const k of [15, 10, 5, 4, 3, 2, 1]) if (left >= k) { setN(k); press(t, 'ADD'); left -= k; }
  if (left) { setN(left); press(t, 'ADD'); }
  st[ti] = s; check(`set ${s}`, st);
  setN(n); press(t, op); st[ti] = f(s, op, n); check(`${s} ${op} ${n}`, st);
}
console.log(bad ? `FAIL ${bad}` : 'army OK', `checks ${checks}, bar settles <= ${worst / 2} rt, quiet <= ${busy / 2} rt`);
// repeat-press spacing: 60 random presses at a fixed interval, no settling between
let seed = 3; const rnd = (k) => (seed = (seed * 1103515245 + 12345) % 2147483648) % 65536 % k;
for (const n of [1, 3]) { setN(n); const r = [];
  for (let gap = 20; gap <= 60; gap += 2) {
    h.settle(); let s = val(tiles[0]), ok = true;
    for (let i = 0; i < 60; i++) { const op = rnd(2) ? 'ADD' : 'SUB'; h.sim.press(h.P(`${tiles[0]}_${op}`)); h.sim.tick(gap); s = f(s, op, n); }
    h.settle(); if (val(tiles[0]) !== s) ok = false; r.push(`${gap / 2}${ok ? '.' : 'x'}`); }
  console.log('press spacing (rt), amount', n, r.join(' ')); }

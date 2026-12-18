import { load } from './bench.mjs';
// T2 fork
{
  const c = await load('t2_fork'); let ok = true, worst = 0;
  for (const n of [0, 15, 7, 8, 1, 13, 0, ...Array.from({ length: 16 }, (_, i) => i), 15, 0]) {
    const gt = c.run(() => c.setFill('in', n), ['outA', 'outB', 'loadA', 'loadB']);
    worst = Math.max(worst, gt);
    const r = ['outA', 'outB', 'loadA', 'loadB'].map(c.level);
    if (r[0] !== n || r[1] !== n || r[2] !== n || r[3] !== n) { ok = false; console.log('fork n', n, r); }
  }
  console.log(`T2 fork: ${ok ? 'both outputs = n for all n' : 'FAIL'}; worst ${worst} gt (${worst / 2} rt); size ${c.meta.size}`);
}
// T5a vertical ACW
{
  const c = await load('t5_vertical_acw'); let ok = true, worst = 0;
  for (const n of [15, 0, 7, 8, ...Array.from({ length: 16 }, (_, i) => i), 0]) {
    const gt = c.run(() => c.setFill('in', n), ['out']);
    worst = Math.max(worst, gt);
    if (c.level('out') !== n) { ok = false; console.log('vacw n', n, c.level('out')); }
  }
  console.log(`T5a vertical ACW (16 up): ${ok ? 'top = n for all n' : 'FAIL'}; worst ${worst} gt for 16 blocks rise (${worst / 2 / 16} rt per block); footprint ${c.meta.size}`);
}
// T5b glass tower
{
  const c = await load('t5_glass_tower');
  const up = c.run(() => c.sim.press(c.P('lever')), ['top']);
  const on = c.level('top');
  const dn = c.run(() => c.sim.press(c.P('lever')), ['top']);
  console.log(`T5b glass tower (${c.meta.size[1]} tall): top ${on ? 'on' : 'OFF'} after ${up} gt, off after ${dn} gt; footprint ${c.meta.size[0]}x${c.meta.size[2]}`);
}

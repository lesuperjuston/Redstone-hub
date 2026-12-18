import { load } from './bench.mjs';
// T6 ASW pair
{
  const c = await load('t6_asw_pair'); const rows = []; let worst = 0;
  for (let n = 0; n < 16; n++) { worst = Math.max(worst, c.run(() => c.setFill('in', n), ['out'])); rows.push(c.level('out')); }
  console.log('T6 ASW pair d=7: out for n=0..15 =', rows.join(' '), `| worst ${worst} gt`);
}
// T7 fold
{
  const c = await load('t7_fold'); const rows = []; let worst = 0, ok = true;
  for (let n = 0; n < 16; n++) {
    worst = Math.max(worst, c.run(() => c.setFill('in', n), ['m', 'b', 'm_far']));
    const m = c.level('m'), b = c.level('b') > 0, mf = c.level('m_far');
    const em = Math.max(n, 15 - n), rec = b ? mf : 15 - mf;
    if (m !== em || b !== (n >= 8) || mf !== em || rec !== n) ok = false;
    rows.push(`${n}:m${m}/b${+b}/far${mf}`);
  }
  console.log(`T7 fold: ${ok ? 'all 16 recover n' : 'FAIL'} | worst ${worst} gt |`, rows.join(' '));
}
// T4 vertical redcoder
{
  const c = await load('t4_vertical_redcoder'); let ok = true, worst = 0;
  const sel = Array.from({ length: 13 }, (_, i) => `sel${i + 1}`);
  for (const s of [0, 15, 7, 8, 1, 13, 14, ...Array.from({ length: 16 }, (_, i) => i), 0]) {
    worst = Math.max(worst, c.run(() => { c.setFill('inL', s); c.setFill('inLp', s); }, sel));
    const on = sel.map((k, i) => (c.level(k) > 0 ? i + 1 : 0)).filter(Boolean);
    const exp = s >= 1 && s <= 13 ? [s] : [];
    if (JSON.stringify(on) !== JSON.stringify(exp)) { ok = false; console.log('vred s', s, on); }
  }
  console.log(`T4 vertical redcoder: ${ok ? 'exactly one select for 1..13, none for 0/14/15' : 'FAIL'}; worst ${worst} gt; size ${c.meta.size}`);
}
// T3 v2 slice
{
  const c = await load('t3_v2_slice_decoder'); let ok = true, worst = 0;
  const sel = Array.from({ length: 16 }, (_, i) => `sel${i}`);
  for (const s of [0, 15, 7, 8, 1, 13, ...Array.from({ length: 16 }, (_, i) => i), 0]) {
    worst = Math.max(worst, c.run(() => c.setFill('in', s), sel));
    const on = sel.map((k, i) => (c.level(k) > 0 ? i : -1)).filter((v) => v >= 0);
    if (JSON.stringify(on) !== JSON.stringify([s])) { ok = false; console.log('v2 s', s, on); }
  }
  console.log(`T3 v2 slice decoder: ${ok ? 'one select per value' : 'FAIL'}; worst ${worst} gt incl. test comparator; size ${c.meta.size}`);
}

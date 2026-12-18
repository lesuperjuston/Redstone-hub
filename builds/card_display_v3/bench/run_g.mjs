import { load } from './bench.mjs';
{ const c = await load('g3_reverse'); c.run(() => c.sim.press(c.P('lever')), ['bot', 'top']);
  console.log(`G3 reverse: top driven -> top ${c.level('top')}, bottom ${c.level('bot')} (expect 0)`); }
for (const g of ["0", "1", "0_flip"]) {
  const c = await load(`g4_towers_gap${g}`); const res = [];
  for (const [a, b] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
    const cur = [c.sim.props(c.P('a_lever')).powered === 'true', c.sim.props(c.P('b_lever')).powered === 'true'];
    c.run(() => { if (cur[0] !== !!a) c.sim.press(c.P('a_lever')); if (cur[1] !== !!b) c.sim.press(c.P('b_lever')); }, ['a_top', 'b_top']);
    const at = c.level('a_top') > 0, bt = c.level('b_top') > 0;
    res.push(`${a}${b}->${+at}${+bt}${at === !!a && bt === !!b ? '' : ' X'}`);
  }
  console.log(`G4 towers with ${g}-block gap:`, res.join(' '));
}
{ const c = await load('g6_glass_vs_solid');
  c.run(() => { c.sim.press(c.P('glass_lever')); c.sim.press(c.P('solid_lever')); }, ['glass_lamp', 'solid_lamp']);
  console.log(`G6: lamp beside dust-on-glass ${c.level('glass_lamp') ? 'ON' : 'off'}, beside dust-on-concrete ${c.level('solid_lamp') ? 'ON' : 'off'}; comparator through glass reads ${c.level('glass_sample')}, through concrete ${c.level('solid_sample')}`); }
{ const c = await load('g8_crossing'); const res = [];
  for (const [t, b] of [[1, 0], [0, 1], [1, 1], [0, 0]]) {
    const cur = [c.sim.props(c.P('t_lever')).powered === 'true', c.sim.props(c.P('bus_lever')).powered === 'true'];
    c.run(() => { if (cur[0] !== !!t) c.sim.press(c.P('t_lever')); if (cur[1] !== !!b) c.sim.press(c.P('bus_lever')); }, ['t_top', 'bus_end']);
    res.push(`${t}${b}->${+(c.level('t_top') > 0)}${+(c.level('bus_end') > 0)}`);
  }
  console.log('G8 bus behind tower:', res.join(' '));
}

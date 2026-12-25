// node run_tracker.mjs : every tracker file, full rounds, skips, and press spacing
import { load } from '../hex_counter/harness.mjs';
import { existsSync } from 'node:fs';
const only = process.argv.slice(2);
const files = only.length ? only : ['turn_tracker_2p', 'turn_tracker_3p', 'turn_tracker_4p', 'turn_tracker_5p', 'turn_tracker_6p', 'card_tracker'];
for (const f of files) {
  const h = await load(new URL(f + '.schem', import.meta.url).pathname);
  const lamps = (g) => Object.keys(h.meta.probes).filter((k) => new RegExp(`^${g}_\\d$`).test(k)).map((k) => +h.on(k)).join('');
  const hot = (k, n) => [...Array(n)].map((_, i) => +(i === k)).join('');
  let bad = 0, checks = 0, worst = 0;
  const ok = (msg, g, k, n) => { checks++; if (lamps(g) !== hot(k, n) && bad++ < 8) console.log(f, 'BAD', msg, g, 'want', hot(k, n), 'got', lamps(g)); };
  const groups = f === 'card_tracker' ? ['CD'] : ['PH', 'PL'];
  const press = (b) => { h.sim.press(h.P(b)); let prev = groups.map(lamps).join(), last = 0, i = 0;
    for (; !h.sim.stable && i < 2000; i++) { h.sim.tick(); const c = groups.map(lamps).join(); if (c !== prev) { prev = c; last = i + 1; } }
    if (i === 2000) throw new Error('unstable'); worst = Math.max(worst, last); };
  if (f === 'card_tracker') {
    ok('start', 'CD', 0, 6);
    for (let i = 1; i < 9; i++) { press('CD_BTN'); ok('press ' + i, 'CD', Math.min(i, 5), 6); }
  } else {
    const n = +f.at(-2); let ph = 0, pl = 0, seed = 5;
    const both = (m) => { ok(m, 'PH', ph, 3); ok(m, 'PL', pl, n); };
    const next = () => { if (++ph === 3) { ph = 0; pl = (pl + 1) % n; } };
    both('start');
    for (let i = 0; i < 3 * n + 4; i++) { press('PH_BTN'); next(); both('next ' + i); }
    for (let i = 0; i < 40; i++) { seed = (seed * 1103515245 + 12345) % 2147483648;
      if (seed % 65536 % 3) { press('PH_BTN'); next(); } else { press('PL_BTN'); pl = (pl + 1) % n; } both('mix ' + i); }
    const r = [];
    for (let gap = 20; gap <= 80; gap += 4) { for (let i = 0; i < 3 * n + 1; i++) { h.sim.press(h.P('PH_BTN')); h.sim.tick(gap); next(); }
      h.settle(); const good = lamps('PH') === hot(ph, 3) && lamps('PL') === hot(pl, n); r.push(gap / 2 + (good ? '.' : 'x'));
      ph = lamps('PH').indexOf('1'); pl = lamps('PL').indexOf('1'); }
    console.log(f, 'press spacing (rt)', r.join(' '));
  }
  console.log(f, bad ? `FAIL ${bad}` : 'OK', `checks ${checks}, lamps settle <= ${worst / 2} rt`);
}

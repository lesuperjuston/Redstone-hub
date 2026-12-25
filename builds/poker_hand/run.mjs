// node run.mjs file [part parts] : simulator test on the wool version.
// Every one of the 7,462 distinct hand classes (random card order and suits), 1,500 random deals and 500 hands with
// cards missing, in shuffled order, so each hand starts from an unrelated one. Reports the slowest settle.
import { load } from '../hex_counter/harness.mjs';
import { unpackPos } from '../../src/sim.js';
import { handRank, cases } from './hands.mjs';
const [file, part = 0, parts = 1] = process.argv.slice(2).map((a, i) => (i ? Number(a) : a));
const h = await load(file);
let bad = 0, worst = 0, sum = 0, n = 0;
const watch = ['NUM', ...Array.from({ length: 10 }, (_, k) => `H${k + 1}`)];
for (const [i, [R, S]] of cases().entries()) {
  if (i % parts !== part) continue;
  R.forEach((v, k) => { h.sim.props(h.P(`R${k + 1}`)).fill = String(v); h.sim.props(h.P(`S${k + 1}`)).fill = String(S[k]); });
  h.sim.settle();
  let t; try { t = h.timed(watch, 600); } catch {
    const a = h.sim.visibleState(), hot = new Set(); let p = a;
    for (let q = 0; q < 12; q++) { h.sim.tick(); const c = h.sim.visibleState(); for (const k of h.sim.changedKeys(p, c)) hot.add(k); p = c; }
    console.log('NEVER SETTLES', R.join(), S.join(), [...hot].slice(0, 12).map((k) => h.sim.kind(k) + '@' + unpackPos(k).map((v, i) => v + h.meta.origin[i]).join()).join(' ')); process.exit(1);
  }
  worst = Math.max(worst, t); sum += t; n++;
  const w = handRank(R, S), got = h.level('NUM'), lit = watch.slice(1).filter(h.on).join();
  if ((got !== w || lit !== (w ? `H${w}` : '')) && bad++ < 5) console.log('BAD', R.join(), S.join(), 'want', w, 'got', got, lit);
}
console.log(bad ? `FAIL ${bad}/${n}` : `OK ${n} hands`, `worst ${worst / 2} rt, mean ${(sum / n / 2).toFixed(1)} rt`);

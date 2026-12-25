// node dbg.mjs file "R,R,R,R,R" "S,S,S,S,S" [y ...]: settle one hand and print layers with signal levels
import { load } from '../hex_counter/harness.mjs';
import { packPos } from '../../src/sim.js';
import { handRank } from './hands.mjs';
const [f, r, s, ...ys] = process.argv.slice(2); const h = await load(f);
const R = r.split(',').map(Number), S = s.split(',').map(Number);
R.forEach((v, i) => { h.sim.props(h.P(`R${i + 1}`)).fill = String(v); h.sim.props(h.P(`S${i + 1}`)).fill = String(S[i]); });
h.sim.settle(); console.log('gt', h.settle(), 'NUM', h.level('NUM'), 'want', handRank(R, S), 'lamps', [1,2,3,4,5,6,7,8,9,10].filter((k) => h.on(`H${k}`)).join());
const [sx, , sz] = h.meta.size;
for (const y of ys.map(Number)) {
  console.log('y', y, 'origin', h.meta.origin); console.log('    ' + Array.from({ length: sx }, (_, x) => String(x + h.meta.origin[0]).padStart(3)).join(''));
  for (let z = 0; z < sz; z++) {
    let l = String(z + h.meta.origin[2]).padStart(3) + ' ';
    for (let x = 0; x < sx; x++) {
      const p = packPos(x, y, z), k = h.sim.kind(p), v = h.sim.signalAt(p), pr = h.sim.props(p);
      const c = k === 'air' ? '' : k === 'redstone_wire' ? '-' : k === 'comparator' ? { north: 'v', south: '^', west: '>', east: '<' }[pr.facing] : k === 'repeater' ? { north: 'V', south: 'A', west: '}', east: '{' }[pr.facing] : k === 'torch' ? 't' : k === 'barrel' ? 'B' : k === 'redstone_lamp' ? 'L' : k.includes('sign') ? 's' : '#';
      l += (c ? c + (c === '#' && !v ? '' : c === 'B' ? h.sim.containerSignal(p) : v.toString()) : '.').padStart(3);
    }
    console.log(l);
  }
}

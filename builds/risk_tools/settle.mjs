// node settle.mjs file.schem [BUTTON:LAMP ...]: run to rest, press BUTTON until LAMP is lit, print every changed state.
import { load } from '../hex_counter/harness.mjs';
import { unpackPos } from '../../src/sim.js';
const h = await load(process.argv[2]);
for (const a of process.argv.slice(3)) {
  const [b, l] = a.split(':');
  for (let i = 0; !h.on(l); i++) { if (i > 8) throw new Error('cannot reach ' + l); h.sim.press(h.P(b)); h.settle(); }
}
for (const k of h.sim.dynamic) {
  const { name, props: q } = h.sim.b.get(k), o = {};
  for (const n of ['lit', 'powered', 'locked']) if (q[n] !== undefined && !(n === 'locked' && !name.includes('repeater'))) o[n] = q[n];
  if (name === 'comparator') o.powered = String(Number(q._out ?? 0) > 0);
  console.log(unpackPos(k).join(' '), name, JSON.stringify(o), Number(q._out ?? -1));
}
for (const w of h.sim.wires) console.log(unpackPos(w).join(' '), 'redstone_wire', JSON.stringify({ power: String(h.sim.dust.get(w) ?? 0) }), -1);

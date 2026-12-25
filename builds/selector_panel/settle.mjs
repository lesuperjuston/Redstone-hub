// Prints the settled block states with option 1 selected, for gen_tile.py to bake into the schematic.
import { readFileSync } from 'node:fs';
import { Sim, packPos, unpackPos } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';
const f = process.argv[2];
const { probes } = JSON.parse(readFileSync(f.replace('.schem', '.json')));
const sim = new Sim(await loadSchematic(readFileSync(f)));
sim.runUntilStable(400); sim.press(packPos(...probes.note0));
if (sim.runUntilStable(400) >= 400) throw new Error('does not settle');
const out = {};
for (const [k, b] of sim.b) {
  const id = unpackPos(k).join(',');
  if (b.kind === 'redstone_wire') {
    const dirs = {}; const names = ['north', 'south', 'east', 'west'], up = [0, 0, 1, -1], uz = [-1, 1, 0, 0], [x, y, z] = unpackPos(k);
    names.forEach((n, d) => { dirs[n] = !sim.dustDirs(k).includes(d) ? 'none' : (!sim.solid(packPos(x, y + 1, z)) && sim.kind(packPos(x + up[d], y + 1, z + uz[d])) === 'redstone_wire' ? 'up' : 'side'); });
    out[id] = { ...dirs, power: String(sim.dust.get(k)) };
  } else if (['repeater', 'torch', 'redstone_lamp'].includes(b.kind)) out[id] = { ...b.props };
  else if (b.kind === 'comparator') out[id] = { facing: b.props.facing, mode: b.props.mode, powered: String(Number(b.props._out ?? 0) > 0), _out: String(b.props._out ?? 0) };
}
console.log(JSON.stringify(out));

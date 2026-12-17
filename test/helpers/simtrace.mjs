// Mirrors tools/record_sim_traces.py: canonical simulator state string and its digest.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { Sim, packPos, unpackPos } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';

const DYN = new Set(['torch', 'repeater', 'comparator', 'lever', 'button', 'bulb', 'redstone_lamp']);
const KEYS = ['lit', 'powered', 'locked', '_out'];
const cmp = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
const sortedEntries = (m) => [...m].map(([k, v]) => [unpackPos(k), v]).sort((a, b) => cmp(a[0], b[0]));

export function stateString(sim) {
  const parts = [`t=${sim.t}`];
  parts.push('D:' + sortedEntries(sim.dust).filter(([, v]) => v).map(([p, v]) => `${p.join(',')}=${v}`).join(';'));
  const comp = [];
  for (const [p, b] of sortedEntries(sim.b)) {
    if (!DYN.has(b.kind)) continue;
    comp.push(`${p.join(',')}:` + KEYS.filter((k) => k in b.props).map((k) => `${k}=${b.props[k]}`).join(','));
  }
  parts.push('C:' + comp.join(';'));
  parts.push('P:' + sortedEntries(sim.pending).map(([p, [d, v]]) => `${p.join(',')}@${d}=${v}`).join(';'));
  parts.push('B:' + sortedEntries(sim.buttonRelease).map(([p, d]) => `${p.join(',')}@${d}`).join(';'));
  return parts.join('|');
}

export const digest = (sim) => createHash('sha256').update(stateString(sim)).digest('hex').slice(0, 16);

export async function loadMap(dir, file) {
  return loadSchematic(readFileSync(join(dir, file)));
}

/** Replay an action script; calls onStep(sim, index) after the initial state (index 0) and each action. */
export function replay(map, actions, mode, onStep) {
  let sim = new Sim(map, { mode });
  onStep(sim, 0);
  actions.forEach((a, i) => {
    if (a[0] === 'new') sim = new Sim(map, { mode });
    else if (a[0] === 'press') sim.press(packPos(...a[1]));
    else if (a[0] === 'tick') sim.tick(a[1]);
    else if (a[0] === 'stable') sim.runUntilStable(a[1]);
    else throw new Error(`unknown action ${a[0]}`);
    onStep(sim, i + 1);
  });
  return sim;
}

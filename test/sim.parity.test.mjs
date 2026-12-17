// M2 parity: src/sim.js in 'python-v1' mode must reproduce baseline sim.py state digests
// after every action of every recorded script (tools/record_sim_traces.py).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { digest, stateString, loadMap, replay } from './helpers/simtrace.mjs';

const PAR = join(dirname(fileURLToPath(import.meta.url)), 'parity');
const SIM = join(PAR, 'sim');
for (const f of readdirSync(SIM).filter((n) => n.endsWith('.json') && !n.endsWith('.ports.json'))) {
  const tr = JSON.parse(readFileSync(join(SIM, f), 'utf8'));
  test(`sim.py parity: ${f.replace('.json', '')} (${tr.actions.length} actions)`, async () => {
    const map = await loadMap(PAR, tr.schem);
    const sim = replay(map, tr.actions, 'python-v1', (s, i) => {
      const d = digest(s);
      if (d !== tr.digests[i]) {
        assert.fail(`diverged after action ${i} ${JSON.stringify(tr.actions[i - 1])}\nJS: ${stateString(s).slice(0, 600)}`);
      }
    });
    assert.equal(stateString(sim), tr.finalState);
  });
}

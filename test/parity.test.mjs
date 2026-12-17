// M1 parity: the JS readers must reproduce the block maps that the original Python
// schem.py (baseline rs_v1) reads from the project's own baseline circuits.
// Expected JSON was produced by baseline/rs_v1/schem.py; see docs/BASELINE_AUDIT.md.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadSchematic } from '../src/formats.js';

const DIR = join(dirname(fileURLToPath(import.meta.url)), 'parity');
for (const f of readdirSync(DIR).filter((n) => n.endsWith('.schem'))) {
  test(`parity with schem.py: ${f}`, async () => {
    const exp = JSON.parse(readFileSync(join(DIR, f.replace(/\.schem$/, '.py.json')), 'utf8'));
    const m = await loadSchematic(readFileSync(join(DIR, f)));
    assert.deepEqual(m.size, exp.size);
    const got = [...m.blocks()].map(([x, y, z, s]) => [x, y, z, s.key]);
    const key = (r) => r.join('|');
    assert.deepEqual(got.map(key).sort(), exp.blocks.map(key).sort());
    assert.deepEqual([...m.blockEntities.values()].map((b) => b.pos.join('|')).sort(),
      exp.blockEntities.map((r) => r.join('|')).sort());
    for (const [pos, sig] of Object.entries(exp.outputSignal)) {
      const [x, y, z] = pos.split(',').map(Number);
      assert.equal(m.blockEntityAt(x, y, z).nbt.OutputSignal, sig, `OutputSignal at ${pos}`);
    }
    assert.deepEqual(m.warnings, []);
  });
}

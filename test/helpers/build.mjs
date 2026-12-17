// Build a BlockMap from a sparse list for small hand-made test circuits.
import { BlockMap, parseBlockState } from '../../src/blockmap.js';
export function build(blocks, blockEntities = []) {
  const xs = blocks.map((b) => b[0]), ys = blocks.map((b) => b[1]), zs = blocks.map((b) => b[2]);
  const min = [Math.min(...xs), Math.min(...ys), Math.min(...zs)];
  const m = new BlockMap(Math.max(...xs) - min[0] + 1, Math.max(...ys) - min[1] + 1, Math.max(...zs) - min[2] + 1);
  const at = (x, y, z) => [x - min[0], y - min[1], z - min[2]];
  for (const [x, y, z, s] of blocks) m.data[m.index(...at(x, y, z))] = m.intern(parseBlockState(s));
  for (const [x, y, z, nbt] of blockEntities) {
    const pos = at(x, y, z);
    m.blockEntities.set(m.index(...pos), { id: nbt.id ?? null, pos, nbt });
  }
  return { map: m, at };
}

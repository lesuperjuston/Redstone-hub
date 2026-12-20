// Re-export the frozen V1 harness from the scratch copy given in V1_ROOT (never the frozen tree itself).
const root = process.env.V1_ROOT;
const m = await import(`${root}/builds/hex_counter/harness.mjs`);
export const load = m.load;

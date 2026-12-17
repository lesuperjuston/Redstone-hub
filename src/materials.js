// materials.js — material list, circuit dimensions and canvas preset for a BlockMap.
// Dimensions follow the Professor's handoff §3: W×L×H with the shorter horizontal side first,
// plus the coordinate-axis X×Y×Z, footprint, bounding volume, actual block count and shape ratio.

export const CANVAS_PRESETS = [16, 32, 64, 128, 256];

/** Block → the item you place to get it (what a builder needs to collect). */
const ITEM_ALIASES = {
  redstone_wire: 'redstone', redstone_wall_torch: 'redstone_torch', wall_torch: 'torch', soul_wall_torch: 'soul_torch',
  tripwire: 'string', piston_head: null, moving_piston: null, water: null, lava: null, bubble_column: null, fire: null,
  cave_air: null, void_air: null, air: null, structure_void: null,
};
const COMPONENTS = new Set(['redstone', 'repeater', 'comparator', 'redstone_torch', 'lever', 'redstone_lamp', 'redstone_block', 'target',
  'observer', 'piston', 'sticky_piston', 'hopper', 'dropper', 'dispenser', 'crafter', 'note_block', 'daylight_detector', 'tripwire_hook',
  'lectern', 'trapped_chest', 'sculk_sensor', 'calibrated_sculk_sensor', 'slime_block', 'honey_block']);
/** Components called out as unusual or costly to build in survival-style worlds (informational only). */
const NOTABLE = new Set(['observer', 'piston', 'sticky_piston', 'slime_block', 'honey_block', 'sculk_sensor', 'calibrated_sculk_sensor', 'crafter', 'daylight_detector', 'target']);

export function itemFor(state) {
  const id = state.name.split(':')[1] ?? state.name;
  if (id in ITEM_ALIASES) return ITEM_ALIASES[id];
  if (id.endsWith('_wall_sign')) return id.replace('_wall_sign', '_sign');
  if (id.endsWith('_wall_hanging_sign')) return id.replace('_wall_hanging_sign', '_hanging_sign');
  if (id.endsWith('_wall_banner')) return id.replace('_wall_banner', '_banner');
  if (id.endsWith('_wall_head') || id.endsWith('_wall_skull')) return id.replace('_wall_', '_');
  if (id.endsWith('_button')) return id;
  return id;
}

function quantity(state) {
  const p = state.properties;
  const id = state.name.split(':')[1];
  if (id.endsWith('_slab') && p.type === 'double') return 2;
  if (p.candles) return Number(p.candles) || 1;
  if (p.pickles) return Number(p.pickles) || 1;
  if (p.layers && id === 'snow') return Number(p.layers) || 1;
  if (id.endsWith('_door') || id.endsWith('_bed') || id === 'tall_grass' || id === 'large_fern') return p.half === 'upper' || p.part === 'head' ? 0 : 1;
  return 1;
}

/** Material list sorted by count. Each row: {item, count, component, notable}. */
export function materialList(map) {
  const counts = new Map();
  const perId = new Map();
  for (let i = 0; i < map.volume; i++) perId.set(map.data[i], (perId.get(map.data[i]) ?? 0) + 1);
  for (const [id, n] of perId) {
    const st = map.palette[id];
    if (st.isAir) continue;
    const item = itemFor(st);
    if (!item) continue;
    counts.set(item, (counts.get(item) ?? 0) + n * quantity(st));
  }
  return [...counts]
    .filter(([, n]) => n > 0)
    .map(([item, count]) => ({ item, count, component: COMPONENTS.has(item), notable: NOTABLE.has(item) }))
    .sort((a, b) => b.count - a.count || a.item.localeCompare(b.item));
}

/** Stacks of 64 and remainder, e.g. 130 → "2 st + 2". */
export function stacks(count, perStack = 64) {
  const s = Math.floor(count / perStack), r = count % perStack;
  return s ? `${s} st${r ? ` + ${r}` : ''}` : String(r);
}

export function dimensions(map) {
  const { nonAir, bounds } = map.stats();
  if (!bounds) return { empty: true, nonAir: 0, envelope: [...map.size] };
  const ext = [0, 1, 2].map((a) => bounds.max[a] - bounds.min[a] + 1);
  const [X, Y, Z] = ext;
  const W = Math.min(X, Z), L = Math.max(X, Z), H = Y;
  const volume = X * Y * Z;
  return {
    empty: false,
    axis: { X, Y, Z },
    WLH: [W, L, H],
    label: `${W}×${L}×${H}`,
    axisLabel: `${X}×${Y}×${Z}`,
    footprint: W * L,
    volume,
    nonAir,
    fill: nonAir / volume,
    shape: Math.max(X, Y, Z) / Math.min(X, Y, Z),
    bounds,
    envelope: [...map.size],
  };
}

/** Smallest canvas preset that fits the longest side; {preset:null, warning} if over 256. */
export function canvasPreset(map) {
  const longest = Math.max(...map.size);
  const preset = CANVAS_PRESETS.find((p) => longest <= p) ?? null;
  return preset
    ? { preset, longest }
    : { preset: null, longest, warning: `The schematic is ${longest} blocks long on its longest side, above the 256 supported. It is shown in full, but performance on phones may suffer.` };
}

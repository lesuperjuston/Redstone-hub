// fallbackpack.js — our own block models and blockstates for redstone components, in the
// standard resource-pack JSON format so the same resolver handles them, a jar, and Vanilla
// Tweaks overlays. Geometry here is written for this project (simplified where it does not
// matter for reading a circuit); it contains no Mojang model files.
//
// Ordinary blocks need no entry: resources.js builds a textured cube from the texture names.
// FLAT_COLOURS gives the last-resort colour when no texture exists at all.

const T = (n) => `minecraft:block/${n}`;
const DIRS4 = ['north', 'east', 'south', 'west'];
const Y = { north: 0, east: 90, south: 180, west: 270 };

const face = (texture, extra = {}) => ({ texture, ...extra });
const box = (from, to, faces, extra = {}) => ({ from, to, faces, ...extra });
const allFaces = (tex, opts = {}) => Object.fromEntries(['north', 'south', 'east', 'west', 'up', 'down'].map((f) => [f, face(tex, opts)]));

export const MODELS = {
  // ---- generic shapes ------------------------------------------------------------------
  'rv:cube': {
    elements: [box([0, 0, 0], [16, 16, 16], {
      down: face('#down', { cullface: 'down' }), up: face('#up', { cullface: 'up' }),
      north: face('#north', { cullface: 'north' }), south: face('#south', { cullface: 'south' }),
      west: face('#west', { cullface: 'west' }), east: face('#east', { cullface: 'east' }),
    })],
  },
  'rv:cube_all': { parent: 'rv:cube', textures: { down: '#all', up: '#all', north: '#all', south: '#all', west: '#all', east: '#all' } },
  'rv:cube_column': { parent: 'rv:cube', textures: { down: '#end', up: '#end', north: '#side', south: '#side', west: '#side', east: '#side' } },
  'rv:cube_bottom_top': { parent: 'rv:cube', textures: { down: '#bottom', up: '#top', north: '#side', south: '#side', west: '#side', east: '#side' } },
  'rv:orientable': { parent: 'rv:cube', textures: { down: '#bottom', up: '#top', north: '#front', south: '#side', west: '#side', east: '#side' } },
  'rv:slab_bottom': { elements: [box([0, 0, 0], [16, 8, 16], { down: face('#bottom', { cullface: 'down' }), up: face('#top'), north: face('#side', { cullface: 'north' }), south: face('#side', { cullface: 'south' }), west: face('#side', { cullface: 'west' }), east: face('#side', { cullface: 'east' }) })] },
  'rv:slab_top': { elements: [box([0, 8, 0], [16, 16, 16], { down: face('#bottom'), up: face('#top', { cullface: 'up' }), north: face('#side', { cullface: 'north' }), south: face('#side', { cullface: 'south' }), west: face('#side', { cullface: 'west' }), east: face('#side', { cullface: 'east' }) })] },
  'rv:carpet': { elements: [box([0, 0, 0], [16, 1, 16], { ...allFaces('#wool'), down: face('#wool', { cullface: 'down' }) })] },
  'rv:stairs': {
    elements: [
      box([0, 0, 0], [16, 8, 16], { down: face('#bottom', { cullface: 'down' }), up: face('#top'), north: face('#side', { cullface: 'north' }), south: face('#side', { cullface: 'south' }), west: face('#side', { cullface: 'west' }), east: face('#side', { cullface: 'east' }) }),
      box([8, 8, 0], [16, 16, 16], { up: face('#top', { cullface: 'up' }), north: face('#side', { cullface: 'north' }), south: face('#side', { cullface: 'south' }), west: face('#side'), east: face('#side', { cullface: 'east' }) }),
    ],
  },

  // ---- redstone dust: a dot plus one arm per connected side (tinted by signal strength) ----
  'rv:dust_dot': { elements: [box([0, 0.25, 0], [16, 0.25, 16], { up: face(T('redstone_dust_dot'), { tintindex: 0 }), down: face(T('redstone_dust_dot'), { tintindex: 0 }) }, { shade: false })] },
  // Line textures run north–south (vertically in the image), so an arm along z needs no UV rotation.
  'rv:dust_side': { elements: [box([0, 0.25, 0], [16, 0.25, 8], { up: face(T('redstone_dust_line0'), { uv: [0, 0, 16, 8], tintindex: 0 }), down: face(T('redstone_dust_line0'), { uv: [0, 0, 16, 8], tintindex: 0 }) }, { shade: false })] },
  'rv:dust_up': { elements: [box([0, 0, 0.25], [16, 16, 0.25], { south: face(T('redstone_dust_line0'), { tintindex: 0 }), north: face(T('redstone_dust_line0'), { tintindex: 0 }) }, { shade: false })] },

  // ---- repeater / comparator -------------------------------------------------------------
  'rv:diode_base': {
    textures: { slab: T('smooth_stone') },
    elements: [box([0, 0, 0], [16, 2, 16], {
      down: face('#slab', { cullface: 'down' }), up: face('#top', { rotation: 180 }),
      north: face('#slab', { uv: [0, 14, 16, 16], cullface: 'north' }), south: face('#slab', { uv: [0, 14, 16, 16], cullface: 'south' }),
      west: face('#slab', { uv: [0, 14, 16, 16], cullface: 'west' }), east: face('#slab', { uv: [0, 14, 16, 16], cullface: 'east' }),
    })],
  },
  'rv:lock_bar': { elements: [box([2, 2, 7], [14, 4, 9], allFaces(T('bedrock')))] },
};

const pin = (x, z, tex, h = 7) => box([x - 1, 2, z - 1], [x + 1, h, z + 1], {
  up: face(tex, { uv: [7, 6, 9, 8] }), north: face(tex, { uv: [7, 6, 9, 11] }), south: face(tex, { uv: [7, 6, 9, 11] }),
  west: face(tex, { uv: [7, 6, 9, 11] }), east: face(tex, { uv: [7, 6, 9, 11] }),
});
const TORCH_ON = T('redstone_torch'), TORCH_OFF = T('redstone_torch_off');

// Repeater and comparator models are built with the OUTPUT end at north (z = 0) and the input at
// south. Java's `facing` names the input side, so the blockstates rotate by facing + 180°.
// Repeater: fixed torch at the output end; the delay torch moves back towards the input.
for (const powered of [false, true]) {
  const top = powered ? T('repeater_on') : T('repeater');
  const torch = powered ? TORCH_ON : TORCH_OFF;
  for (let delay = 1; delay <= 4; delay++) {
    MODELS[`rv:repeater_${delay}${powered ? '_on' : ''}`] = {
      parent: 'rv:diode_base', textures: { top },
      elements: [...MODELS['rv:diode_base'].elements, pin(8, 3, torch), pin(8, 3 + 2 * (delay + 1), torch)],
    };
    MODELS[`rv:repeater_${delay}${powered ? '_on' : ''}_locked`] = {
      parent: 'rv:diode_base', textures: { top },
      elements: [...MODELS['rv:diode_base'].elements, pin(8, 3, torch), ...MODELS['rv:lock_bar'].elements.map((e) => ({ ...e, from: [2, 2, 1 + 2 * (delay + 1)], to: [14, 4, 3 + 2 * (delay + 1)] }))],
    };
  }
  for (const sub of [false, true]) {
    MODELS[`rv:comparator${powered ? '_on' : ''}${sub ? '_subtract' : ''}`] = {
      parent: 'rv:diode_base', textures: { top: powered ? T('comparator_on') : T('comparator') },
      elements: [...MODELS['rv:diode_base'].elements, pin(4, 13, torch), pin(12, 13, torch), pin(8, 3, sub ? TORCH_ON : TORCH_OFF, 5)],
    };
  }
}

// Torches
for (const lit of [false, true]) {
  const tex = lit ? TORCH_ON : TORCH_OFF;
  const stick = (dx = 0, tilt = null) => box([7, 0, 7].map((v, i) => (i === 0 ? v + dx : v)), [9, 10, 9].map((v, i) => (i === 0 ? v + dx : v)), {
    up: face(tex, { uv: [7, 6, 9, 8] }), down: face(tex, { uv: [7, 14, 9, 16] }),
    north: face(tex, { uv: [7, 6, 9, 16] }), south: face(tex, { uv: [7, 6, 9, 16] }),
    west: face(tex, { uv: [7, 6, 9, 16] }), east: face(tex, { uv: [7, 6, 9, 16] }),
  }, tilt ? { rotation: tilt } : {});
  MODELS[`rv:torch${lit ? '' : '_off'}`] = { elements: [stick()] };
  // Wall torch, model facing east (leaning away from a block on its west side).
  const w = stick(0, { origin: [0, 3.5, 8], axis: 'z', angle: -22.5 });
  w.from = [-1, 3.5, 7]; w.to = [1, 13.5, 9];
  MODELS[`rv:wall_torch${lit ? '' : '_off'}`] = { elements: [w] };
}

// Lever (model: on the floor, handle pointing north when off)
for (const powered of [false, true]) {
  MODELS[`rv:lever${powered ? '_on' : ''}`] = {
    elements: [
      box([5, 0, 4], [11, 3, 12], allFaces(T('cobblestone'))),
      box([7, 1, 7], [9, 11, 9], allFaces(T('lever'), { uv: [7, 6, 9, 16] }),
        { rotation: { origin: [8, 1, 8], axis: 'x', angle: powered ? 45 : -45 } }),
    ],
  };
}
// Button (model: on the floor)
for (const powered of [false, true]) {
  MODELS[`rv:button${powered ? '_pressed' : ''}`] = { elements: [box([5, 0, 6], [11, powered ? 1 : 2, 10], allFaces('#texture'))] };
}

// Hopper (simplified: rim, bowl, spout)
MODELS['rv:hopper'] = {
  elements: [
    box([0, 10, 0], [16, 16, 16], { up: face(T('hopper_inside')), down: face(T('hopper_outside')), north: face(T('hopper_outside')), south: face(T('hopper_outside')), east: face(T('hopper_outside')), west: face(T('hopper_outside')) }),
    box([4, 4, 4], [12, 10, 12], allFaces(T('hopper_outside'))),
    box([6, 0, 6], [10, 4, 10], allFaces(T('hopper_outside'))),
  ],
};
MODELS['rv:daylight_detector'] = { elements: [box([0, 0, 0], [16, 6, 16], { up: face('#top'), down: face(T('daylight_detector_side'), { cullface: 'down' }), north: face(T('daylight_detector_side'), { uv: [0, 10, 16, 16] }), south: face(T('daylight_detector_side'), { uv: [0, 10, 16, 16] }), east: face(T('daylight_detector_side'), { uv: [0, 10, 16, 16] }), west: face(T('daylight_detector_side'), { uv: [0, 10, 16, 16] }) })] };
MODELS['rv:pane'] = { elements: [box([7, 0, 0], [9, 16, 16], allFaces('#pane'))] };

// ---- blockstates ---------------------------------------------------------------------------
const variants = (entries) => ({ variants: Object.fromEntries(entries) });

export const BLOCKSTATES = {
  redstone_wire: {
    multipart: [
      { apply: { model: 'rv:dust_dot' } },
      ...DIRS4.map((d) => ({ when: { [d]: 'side|up' }, apply: { model: 'rv:dust_side', y: Y[d] } })),
      ...DIRS4.map((d) => ({ when: { [d]: 'up' }, apply: { model: 'rv:dust_up', y: Y[d] } })),
    ],
  },
  repeater: variants(DIRS4.flatMap((f) => [1, 2, 3, 4].flatMap((d) => ['false', 'true'].flatMap((l) => ['false', 'true'].map((p) => [
    `delay=${d},facing=${f},locked=${l},powered=${p}`,
    { model: `rv:repeater_${d}${p === 'true' ? '_on' : ''}${l === 'true' ? '_locked' : ''}`, y: (Y[f] + 180) % 360 },
  ]))))),
  comparator: variants(DIRS4.flatMap((f) => ['compare', 'subtract'].flatMap((m) => ['false', 'true'].map((p) => [
    `facing=${f},mode=${m},powered=${p}`,
    { model: `rv:comparator${p === 'true' ? '_on' : ''}${m === 'subtract' ? '_subtract' : ''}`, y: (Y[f] + 180) % 360 },
  ])))),
  redstone_torch: variants([['lit=true', { model: 'rv:torch' }], ['lit=false', { model: 'rv:torch_off' }]]),
  redstone_wall_torch: variants(DIRS4.flatMap((f) => ['true', 'false'].map((l) => [
    `facing=${f},lit=${l}`, { model: `rv:wall_torch${l === 'true' ? '' : '_off'}`, y: (Y[f] + 270) % 360 },
  ]))),
  lever: variants(['floor', 'wall', 'ceiling'].flatMap((fc) => DIRS4.flatMap((f) => ['false', 'true'].map((p) => [
    `face=${fc},facing=${f},powered=${p}`,
    { model: `rv:lever${p === 'true' ? '_on' : ''}`, x: fc === 'floor' ? 0 : fc === 'wall' ? 90 : 180, y: (Y[f] + (fc === 'ceiling' ? 180 : 0)) % 360 },
  ])))),
  hopper: { variants: { '': { model: 'rv:hopper' } } },
  daylight_detector: variants([['inverted=false', { model: 'rv:daylight_detector_normal' }], ['inverted=true', { model: 'rv:daylight_detector_inverted' }]]),
};
MODELS['rv:daylight_detector_normal'] = { parent: 'rv:daylight_detector', textures: { top: T('daylight_detector_top') } };
MODELS['rv:daylight_detector_inverted'] = { parent: 'rv:daylight_detector', textures: { top: T('daylight_detector_inverted_top') } };

/** Button blockstates for any *_button, textured with the matching planks/stone. */
export function buttonBlockstate(name) {
  const base = name.replace(/_button$/, '');
  const texture = base === 'stone' ? T('stone') : base === 'polished_blackstone' ? T('polished_blackstone')
    : ['crimson', 'warped', 'oak', 'spruce', 'birch', 'jungle', 'acacia', 'dark_oak', 'mangrove', 'cherry', 'bamboo', 'pale_oak'].includes(base) ? T(`${base}_planks`) : T(base);
  const id = `rv:button_${base}`;
  MODELS[id] = { parent: 'rv:button', textures: { texture } };
  MODELS[`${id}_pressed`] = { parent: 'rv:button_pressed', textures: { texture } };
  return variants(['floor', 'wall', 'ceiling'].flatMap((fc) => DIRS4.flatMap((f) => ['false', 'true'].map((p) => [
    `face=${fc},facing=${f},powered=${p}`,
    { model: p === 'true' ? `${id}_pressed` : id, x: fc === 'floor' ? 0 : fc === 'wall' ? 90 : 180, y: (Y[f] + (fc === 'ceiling' ? 180 : 0)) % 360 },
  ]))));
}

/** Last-resort colours (sRGB hex) when neither a model nor a texture exists. */
export const FLAT_COLOURS = {
  copper_bulb: '#c0714f', exposed_copper_bulb: '#a1806b', weathered_copper_bulb: '#6e9d75', oxidized_copper_bulb: '#52a387',
  waxed_copper_bulb: '#c0714f', crafter: '#7a6a5c', calibrated_sculk_sensor: '#245c66', sculk_sensor: '#0d3a42',
  redstone_block: '#a81d0d', redstone_lamp: '#8a5a33', target: '#e6d3c3', observer: '#5e5e5e', default: '#8a8f99',
};

// ---- stand-ins for common vanilla parent models ----------------------------------------------
// Overlay packs such as Vanilla Tweaks ship models whose parents (block/cube_all, the dust parts,
// ...) live in the game jar. Without a jar, these project-written equivalents let such models
// resolve. A jar layer, when present, always takes priority over them.
const cubeFaces = (map) => Object.fromEntries(['down', 'up', 'north', 'south', 'west', 'east'].map((f) => [f, face(map[f], { cullface: f })]));
const slabEl = (y0, y1) => box([0, y0, 0], [16, y1, 16], { down: face('#bottom', y0 === 0 ? { cullface: 'down' } : {}), up: face('#top', y1 === 16 ? { cullface: 'up' } : {}), north: face('#side', { cullface: 'north' }), south: face('#side', { cullface: 'south' }), west: face('#side', { cullface: 'west' }), east: face('#side', { cullface: 'east' }) });
const stairsEls = MODELS['rv:stairs'].elements;
const dustArm = (z0, z1, tex) => ({ elements: [box([0, 0.25, z0], [16, 0.25, z1], { up: face(T(tex), { uv: [0, z0, 16, z1], tintindex: 0 }), down: face(T(tex), { uv: [0, z0, 16, z1], tintindex: 0 }) }, { shade: false })] });
export const VANILLA_SHIMS = {
  'minecraft:block/block': {},
  'minecraft:block/cube': { elements: [box([0, 0, 0], [16, 16, 16], cubeFaces({ down: '#down', up: '#up', north: '#north', south: '#south', west: '#west', east: '#east' }))] },
  'minecraft:block/cube_all': { parent: 'minecraft:block/cube', textures: { down: '#all', up: '#all', north: '#all', south: '#all', west: '#all', east: '#all', particle: '#all' } },
  'minecraft:block/cube_mirrored_all': { parent: 'minecraft:block/cube_all' },
  'minecraft:block/cube_flipped_all': { parent: 'minecraft:block/cube_all' },
  'minecraft:block/cube_column': { parent: 'minecraft:block/cube', textures: { down: '#end', up: '#end', north: '#side', south: '#side', west: '#side', east: '#side' } },
  'minecraft:block/cube_column_horizontal': { parent: 'minecraft:block/cube_column' },
  'minecraft:block/cube_bottom_top': { parent: 'minecraft:block/cube', textures: { down: '#bottom', up: '#top', north: '#side', south: '#side', west: '#side', east: '#side' } },
  'minecraft:block/orientable': { parent: 'minecraft:block/cube', textures: { down: '#top', up: '#top', north: '#front', south: '#side', west: '#side', east: '#side' } },
  'minecraft:block/orientable_with_bottom': { parent: 'minecraft:block/cube', textures: { down: '#bottom', up: '#top', north: '#front', south: '#side', west: '#side', east: '#side' } },
  'minecraft:block/orientable_vertical': { parent: 'minecraft:block/cube', textures: { down: '#side', up: '#front', north: '#side', south: '#side', west: '#side', east: '#side' } },
  'minecraft:block/slab': { elements: [slabEl(0, 8)] },
  'minecraft:block/slab_top': { elements: [slabEl(8, 16)] },
  'minecraft:block/stairs': { elements: stairsEls },
  'minecraft:block/inner_stairs': { elements: stairsEls },
  'minecraft:block/outer_stairs': { elements: stairsEls },
  'minecraft:block/redstone_dust_dot': MODELS['rv:dust_dot'],
  'minecraft:block/redstone_dust_side0': dustArm(0, 8, 'redstone_dust_line0'),
  'minecraft:block/redstone_dust_side1': dustArm(0, 8, 'redstone_dust_line1'),
  'minecraft:block/redstone_dust_side_alt0': dustArm(8, 16, 'redstone_dust_line0'),
  'minecraft:block/redstone_dust_side_alt1': dustArm(8, 16, 'redstone_dust_line1'),
  'minecraft:block/redstone_dust_up': MODELS['rv:dust_up'],
};

/** Property defaults, so a state saved without some properties (common in generated schematics) still matches a variant. */
export const BLOCK_DEFAULTS = {
  repeater: { delay: '1', facing: 'north', locked: 'false', powered: 'false' },
  comparator: { facing: 'north', mode: 'compare', powered: 'false' },
  redstone_torch: { lit: 'true' },
  redstone_wall_torch: { facing: 'north', lit: 'true' },
  lever: { face: 'wall', facing: 'north', powered: 'false' },
  button: { face: 'wall', facing: 'north', powered: 'false' },
  redstone_wire: { north: 'none', south: 'none', east: 'none', west: 'none', power: '0' },
  redstone_lamp: { lit: 'false' },
  daylight_detector: { inverted: 'false', power: '0' },
};
export function withDefaults(id, props) {
  const d = BLOCK_DEFAULTS[id] ?? (id.endsWith('_button') ? BLOCK_DEFAULTS.button : null);
  return d ? { ...d, ...props } : props;
}

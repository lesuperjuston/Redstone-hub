// resources.js — layered resource packs and block-model baking.
//
// Layers, lowest priority first:
//   1. built-in models/blockstates (fallbackpack.js, our own geometry)
//   2. the bundled base texture pack (Pixel Perfection CE, CC BY-SA 4.0)
//   3. optionally the owner's own client jar (vanilla models + textures, processed locally)
//   4. optionally overlay packs such as Vanilla Tweaks (imported locally, never bundled)
// A higher layer's file replaces a lower one's, exactly like Minecraft's resource-pack stack.
//
// Output is renderer-agnostic: bake(state) returns quads in block space (0..1) with a texture id,
// UVs (0..1 within that texture), tint and cull info. render.js turns those into meshes.

import { ZipReader } from './zip.js';
import { MODELS, BLOCKSTATES, FLAT_COLOURS, VANILLA_SHIMS, buttonBlockstate, withDefaults } from './fallbackpack.js';

export class ResourceError extends Error {
  constructor(message) { super(message); this.name = 'ResourceError'; }
}

// ------------------------------------------------------------------ layers
/** A layer reads files by their path inside a pack, e.g. "assets/minecraft/textures/block/stone.png". */
export class Layer {
  constructor(name, kind, { has, read, list }) {
    this.name = name; this.kind = kind;
    this.has = has; this.read = read; this.list = list ?? (() => []);
  }
  static fromZip(name, kind, bytes) {
    const z = new ZipReader(bytes);
    // Some packs are zipped inside an extra top folder ("Pack/assets/..."). Detect and strip it.
    let prefix = '';
    if (!z.names().some((n) => n.startsWith('assets/'))) {
      const inner = z.names().find((n) => /^[^/]+\/assets\//.test(n));
      if (inner) prefix = inner.slice(0, inner.indexOf('/') + 1);
    }
    const layer = new Layer(name, kind, {
      has: (p) => z.has(prefix + p),
      read: (p) => z.read(prefix + p),
      list: (dir) => z.names().filter((n) => n.startsWith(prefix + dir)).map((n) => n.slice(prefix.length)),
    });
    layer.zip = z;
    layer.prefix = prefix;
    return layer;
  }
  /** Files from a Map(path -> Uint8Array|string) (tests, compact packs). */
  static fromMap(name, kind, map) {
    const enc = new TextEncoder();
    return new Layer(name, kind, {
      has: (p) => map.has(p),
      read: async (p) => { const v = map.get(p); return v === undefined ? null : typeof v === 'string' ? enc.encode(v) : v; },
      list: (dir) => [...map.keys()].filter((k) => k.startsWith(dir)),
    });
  }
  /** Files served next to the page (the bundled base pack). manifest: list of relative paths. */
  static fromUrl(name, kind, baseUrl, manifest, fetchFn = fetch) {
    const set = new Set(manifest);
    return new Layer(name, kind, {
      has: (p) => set.has(p),
      read: async (p) => {
        if (!set.has(p)) return null;
        const r = await fetchFn(new URL(p, baseUrl));
        if (!r.ok) throw new ResourceError(`Could not load ${p} (${r.status})`);
        return new Uint8Array(await r.arrayBuffer());
      },
      list: (dir) => manifest.filter((k) => k.startsWith(dir)),
    });
  }
}

/** Inspect a dropped zip and say what it is: 'jar' (has client classes + version.json), 'pack', or throw. */
export async function identifyArchive(bytes) {
  const z = new ZipReader(bytes);
  const names = z.names();
  const hasAssets = names.some((n) => /^([^/]+\/)?assets\/minecraft\//.test(n));
  if (z.has('version.json') && names.some((n) => n.endsWith('.class'))) {
    const v = await z.readJson('version.json');
    return { kind: 'jar', version: v?.name ?? v?.id ?? 'unknown', packFormat: v?.pack_version?.resource ?? v?.pack_version ?? null };
  }
  if (hasAssets) {
    const mcmeta = names.find((n) => /^([^/]+\/)?pack\.mcmeta$/.test(n));
    let meta = null;
    if (mcmeta) { try { meta = await z.readJson(mcmeta); } catch { /* tolerate odd packs */ } }
    return { kind: 'pack', description: textOf(meta?.pack?.description), packFormat: meta?.pack?.pack_format ?? null };
  }
  throw new ResourceError('This zip contains no Minecraft assets (expected a resource pack or a client .jar).');
}
function textOf(d) {
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map(textOf).join('');
  if (d && typeof d === 'object') return (d.text ?? '') + (d.extra ? textOf(d.extra) : '');
  return '';
}

// ------------------------------------------------------------------ resolver
const FACES = ['north', 'south', 'east', 'west', 'up', 'down'];

export class Resources {
  /** @param {Layer[]} layers lowest priority first (the built-in models layer is added automatically). */
  constructor(layers = []) {
    this.layers = layers;
    this._json = new Map();
    this._baked = new Map();
    this.missing = new Set(); // texture ids / blockstates that fell back
    this.shimmed = new Set(); // vanilla parent models replaced by our stand-ins
  }

  /** Highest-priority layer that has the path. */
  _find(path) {
    for (let i = this.layers.length - 1; i >= 0; i--) if (this.layers[i].has(path)) return this.layers[i];
    return null;
  }
  async readFile(path) {
    const l = this._find(path);
    return l ? l.read(path) : null;
  }
  async _readJson(path, layer) {
    const key = `${layer ? layer.name : ''}|${path}`;
    if (this._json.has(key)) return this._json.get(key);
    const l = layer ?? this._find(path);
    let v = null;
    if (l) {
      const bytes = await l.read(path);
      try { v = JSON.parse(new TextDecoder().decode(bytes).replace(/^\uFEFF/, '')); } catch (e) { throw new ResourceError(`${path} in ${l.name}: invalid JSON (${e.message})`); }
    }
    this._json.set(key, v);
    return v;
  }

  hasTexture(id) { return this._find(texturePath(id)) !== null; }
  async readTexture(id) {
    const p = texturePath(id);
    const l = this._find(p);
    if (!l) return null;
    const png = await l.read(p);
    let animation = null;
    if (l.has(p + '.mcmeta')) {
      try { animation = JSON.parse(new TextDecoder().decode(await l.read(p + '.mcmeta'))).animation ?? null; } catch { /* ignore bad meta */ }
    }
    return { png, animation, layer: l.name };
  }

  /** Candidate blockstate definitions, highest priority first; the built-in one last. */
  async _blockstates(name) {
    const [ns, id] = splitId(name);
    const path = `assets/${ns}/blockstates/${id}.json`;
    const out = [];
    for (let i = this.layers.length - 1; i >= 0; i--) {
      if (this.layers[i].has(path)) out.push({ src: this.layers[i].name, def: await this._readJson(path, this.layers[i]) });
    }
    if (ns === 'minecraft') {
      if (BLOCKSTATES[id]) out.push({ src: 'built-in', def: BLOCKSTATES[id] });
      else if (id.endsWith('_button')) out.push({ src: 'built-in', def: buttonBlockstate(id) });
    }
    return out;
  }

  async _model(id, depth = 0) {
    if (depth > 32) throw new ResourceError(`Model parent chain too deep at ${id}`);
    let m;
    if (id.startsWith('rv:')) m = MODELS[id];
    else {
      const [ns, path] = splitId(id);
      m = await this._readJson(`assets/${ns}/models/${path}.json`);
      if (!m && VANILLA_SHIMS[id]) { m = VANILLA_SHIMS[id]; this.shimmed.add(id); }
    }
    if (!m) throw new ResourceError(`Missing model ${id}`);
    if (!m.parent) return { textures: { ...(m.textures ?? {}) }, elements: m.elements ?? null, ao: m.ambientocclusion ?? true };
    const parentId = m.parent.startsWith('rv:') ? m.parent : normId(m.parent);
    if (parentId === 'minecraft:builtin/generated' || parentId === 'minecraft:builtin/entity') {
      return { textures: { ...(m.textures ?? {}) }, elements: m.elements ?? null, ao: true, builtin: parentId };
    }
    const p = await this._model(parentId, depth + 1);
    return { textures: { ...p.textures, ...(m.textures ?? {}) }, elements: m.elements ?? p.elements, ao: m.ambientocclusion ?? p.ao, builtin: p.builtin };
  }

  /**
   * Bake a block state into quads. Never throws for missing assets: falls back to the built-in
   * model, then to an automatic textured cube, then to a flat-colour cube, recording each fallback.
   * @param {import('./blockmap.js').BlockState} state
   */
  async bake(state) {
    if (this._baked.has(state.key)) return this._baked.get(state.key);
    const result = await this._bake(state);
    this._baked.set(state.key, result);
    return result;
  }

  async _bake(state) {
    const errors = [];
    for (const { src, def } of await this._blockstates(state.name)) {
      try {
        const parts = selectParts(def, withDefaults(splitId(state.name)[1], state.properties));
        if (!parts.length) { errors.push(`${src}: no variant matches`); continue; }
        // Multipart: a part whose model can't be resolved is skipped (and noted), the rest still render.
        const quads = [];
        const partErrors = [];
        for (const v of parts) {
          try { quads.push(...(await this._bakeModel(v))); } catch (e) { if (parts.length === 1) throw e; partErrors.push(e.message); }
        }
        if (quads.length) return { quads, source: src, flat: null, notes: partErrors };
      } catch (e) {
        errors.push(`${src}: ${e.message}`);
      }
    }
    // Automatic cube from texture names (most ordinary blocks).
    const auto = this._autoCube(state);
    if (auto) {
      try {
        const quads = await this._bakeModel({ model: auto.model, textures: auto.textures, x: auto.x, y: auto.y });
        return { quads, source: 'auto', flat: null, notes: errors };
      } catch (e) { errors.push(`auto: ${e.message}`); }
    }
    if (!state.isAir) this.missing.add(state.name);
    const short = state.name.split(':')[1];
    const colour = FLAT_COLOURS[short] ?? colourFromName(short);
    const quads = await this._bakeModel({ model: 'rv:cube_all', textures: { all: '#flat' } });
    for (const q of quads) { q.texture = null; }
    return { quads, source: 'flat', flat: colour, notes: errors };
  }

  _autoCube(state) {
    const [ns, id] = splitId(state.name);
    if (ns !== 'minecraft') return null;
    const t = (n) => `minecraft:block/${n}`;
    const has = (n) => this.hasTexture(t(n));
    const p = state.properties;
    let base = id.replace(/^waxed_/, '');
    // Copper bulbs: one texture per lit/powered combination.
    if (base.endsWith('copper_bulb')) {
      const tex = t(`${base}${p.lit === 'true' ? '_lit' : ''}${p.powered === 'true' ? '_powered' : ''}`);
      if (this.hasTexture(tex)) return { model: 'rv:cube_all', textures: { all: tex }, x: 0, y: 0 };
    }
    // Slabs, stairs and carpets use their full block's textures.
    const shape = id.endsWith('_slab') ? 'slab' : id.endsWith('_stairs') ? 'stairs' : id.endsWith('_carpet') ? 'carpet' : id.endsWith('_pane') ? 'pane' : 'cube';
    if (shape !== 'cube') base = base.replace(/_(slab|stairs|carpet|pane)$/, '');
    const fix = { smooth_stone: 'smooth_stone', brick: 'bricks', stone_brick: 'stone_bricks', quartz: 'quartz_block', nether_brick: 'nether_bricks' };
    for (const wood of ['oak', 'spruce', 'birch', 'jungle', 'acacia', 'dark_oak', 'mangrove', 'cherry', 'crimson', 'warped', 'bamboo']) fix[wood] = `${wood}_planks`;
    if (fix[base] && !has(base)) base = fix[base];
    if (shape === 'carpet') base = base.replace(/_?$/, '') + (has(`${base}_wool`) ? '_wool' : '');
    let textures;
    const special = SPECIAL_CUBES[base];
    if (special) {
      const tx = Object.fromEntries(Object.entries(special.faces).map(([k, v]) => [k, t(typeof v === 'function' ? v(p) : v)]));
      if (Object.values(tx).every((x) => this.hasTexture(x))) {
        const rot = special.axis === 'up' ? upRotation(p.facing ?? 'up') : facingRotation(p.facing ?? 'north');
        return { model: 'rv:cube', textures: tx, x: rot.x, y: rot.y };
      }
    }
    if (has(`${base}_side`) && (has(`${base}_top`) || has(`${base}_end`))) {
      const top = has(`${base}_top`) ? `${base}_top` : `${base}_end`;
      const bottom = has(`${base}_bottom`) ? `${base}_bottom` : top;
      textures = { down: t(bottom), up: t(top), north: t(`${base}_side`), south: t(`${base}_side`), east: t(`${base}_side`), west: t(`${base}_side`) };
      if (has(`${base}_front`)) textures.north = t(`${base}_front`);
    } else if (has(base)) {
      const tx = t(base);
      if (has(`${base}_top`)) textures = { down: tx, up: t(`${base}_top`), north: tx, south: tx, east: tx, west: tx };
      else textures = { down: tx, up: tx, north: tx, south: tx, east: tx, west: tx };
    } else if (id === 'redstone_lamp' || id === 'target' || id === 'observer') {
      return null;
    } else return null;
    // Lit/on texture variants (redstone lamp, observer back etc.).
    if (p.lit === 'true' && has(`${base}_on`)) for (const k of Object.keys(textures)) if (textures[k] === t(base)) textures[k] = t(`${base}_on`);
    let x = 0, y = 0;
    if (p.facing) ({ x, y } = facingRotation(p.facing));
    if (p.axis === 'x') { x = 90; y = 90; } else if (p.axis === 'z') x = 90;
    if (shape === 'slab') {
      const model = p.type === 'top' ? 'rv:slab_top' : p.type === 'double' ? 'rv:cube' : 'rv:slab_bottom';
      return { model, textures: { ...textures, top: textures.up, bottom: textures.down, side: textures.north }, x: 0, y: 0 };
    }
    if (shape === 'stairs') {
      const half = p.half === 'top' ? 180 : 0;
      return { model: 'rv:stairs', textures: { top: textures.up, bottom: textures.down, side: textures.north }, x: half, y: (facingRotation(p.facing ?? 'east').y + 270) % 360 };
    }
    if (shape === 'carpet') return { model: 'rv:carpet', textures: { wool: textures.up }, x: 0, y: 0 };
    if (shape === 'pane') return { model: 'rv:pane', textures: { pane: textures.north }, x: 0, y: 0 };
    return { model: 'rv:cube', textures, x, y };
  }

  async _bakeModel(variant) {
    const model = await this._model(variant.model.startsWith('rv:') ? variant.model : normId(variant.model));
    const textures = { ...model.textures, ...(variant.textures ?? {}) };
    if (!model.elements) return [];
    const quads = [];
    for (const el of model.elements) {
      for (const f of FACES) {
        const fd = el.faces?.[f];
        if (!fd) continue;
        const tex = resolveTexture(textures, fd.texture);
        const q = faceQuad(el, f, fd);
        q.texture = tex;
        q.tint = fd.tintindex !== undefined && fd.tintindex >= 0 ? fd.tintindex : null;
        q.shade = el.shade !== false;
        q.cull = fd.cullface ?? null;
        rotateQuad(q, variant.x ?? 0, variant.y ?? 0);
        if (tex && !this.hasTexture(tex)) this.missing.add(tex);
        quads.push(q);
      }
    }
    return quads;
  }
}

function texturePath(id) {
  const [ns, path] = splitId(id);
  return `assets/${ns}/textures/${path}.png`;
}
function splitId(id) {
  const s = String(id);
  const i = s.indexOf(':');
  return i < 0 ? ['minecraft', s] : [s.slice(0, i), s.slice(i + 1)];
}
function normId(id) { return id.includes(':') ? id : `minecraft:${id}`; }

function resolveTexture(textures, ref, depth = 0) {
  if (ref === undefined || ref === null) return null;
  if (!ref.startsWith('#')) return normId(ref);
  if (depth > 16) return null;
  const v = textures[ref.slice(1)];
  if (v === undefined || ref === '#flat') return null;
  return resolveTexture(textures, v, depth + 1);
}

/** Choose the model(s) for a state from a blockstate definition (variants or multipart). */
export function selectParts(def, props) {
  if (!def) return [];
  const pick = (v) => (Array.isArray(v) ? v[0] : v); // weighted random variants: take the first, deterministically
  if (def.variants) {
    for (const [key, v] of Object.entries(def.variants)) {
      if (key === '' || key === 'normal') return [pick(v)];
      const ok = key.split(',').every((kv) => { const [k, val] = kv.split('='); return props[k] === val; });
      if (ok) return [pick(v)];
    }
    return [];
  }
  if (def.multipart) {
    const match = (when) => {
      if (!when) return true;
      if (when.OR) return when.OR.some(match);
      if (when.AND) return when.AND.every(match);
      return Object.entries(when).every(([k, v]) => String(v).split('|').includes(props[k] ?? defaultProp(k)));
    };
    return def.multipart.filter((p) => match(p.when)).map((p) => pick(p.apply));
  }
  return [];
}
function defaultProp(k) { return ['north', 'south', 'east', 'west'].includes(k) ? 'none' : undefined; }

// ------------------------------------------------------------------ geometry
// Corners per face as seen from outside: top-left, top-right, bottom-right, bottom-left.
function corners(f, a, b) {
  const [x0, y0, z0] = a, [x1, y1, z1] = b;
  switch (f) {
    case 'north': return [[x1, y1, z0], [x0, y1, z0], [x0, y0, z0], [x1, y0, z0]];
    case 'south': return [[x0, y1, z1], [x1, y1, z1], [x1, y0, z1], [x0, y0, z1]];
    case 'east': return [[x1, y1, z1], [x1, y1, z0], [x1, y0, z0], [x1, y0, z1]];
    case 'west': return [[x0, y1, z0], [x0, y1, z1], [x0, y0, z1], [x0, y0, z0]];
    case 'up': return [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]];
    default: return [[x0, y0, z1], [x1, y0, z1], [x1, y0, z0], [x0, y0, z0]];
  }
}
function defaultUv(f, a, b) {
  const [x0, y0, z0] = a, [x1, y1, z1] = b;
  switch (f) {
    case 'north': return [16 - x1, 16 - y1, 16 - x0, 16 - y0];
    case 'south': return [x0, 16 - y1, x1, 16 - y0];
    case 'east': return [16 - z1, 16 - y1, 16 - z0, 16 - y0];
    case 'west': return [z0, 16 - y1, z1, 16 - y0];
    case 'up': return [x0, z0, x1, z1];
    default: return [x0, 16 - z1, x1, 16 - z0];
  }
}

function faceQuad(el, f, fd) {
  let pts = corners(f, el.from, el.to);
  if (el.rotation) pts = pts.map((p) => rotateElementPoint(p, el.rotation));
  const [u0, v0, u1, v1] = fd.uv ?? defaultUv(f, el.from, el.to);
  let uv = [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
  const r = ((fd.rotation ?? 0) / 90) & 3;
  for (let i = 0; i < r; i++) uv = [uv[3], uv[0], uv[1], uv[2]];
  return {
    face: f,
    positions: pts.flatMap((p) => p.map((c) => c / 16)),
    uvs: uv.flatMap(([u, v]) => [u / 16, v / 16]),
  };
}

function rotateElementPoint(p, rot) {
  const a = (rot.angle * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a);
  const [ox, oy, oz] = rot.origin ?? [8, 8, 8];
  let [x, y, z] = [p[0] - ox, p[1] - oy, p[2] - oz];
  if (rot.axis === 'x') [y, z] = [y * c - z * s, y * s + z * c];
  else if (rot.axis === 'y') [x, z] = [x * c + z * s, -x * s + z * c];
  else [x, y] = [x * c - y * s, x * s + y * c];
  if (rot.rescale) {
    const k = 1 / Math.cos(Math.min(Math.abs(a), Math.PI / 4));
    if (rot.axis !== 'x') x *= k;
    if (rot.axis !== 'y') y *= k;
    if (rot.axis !== 'z') z *= k;
  }
  return [x + ox, y + oy, z + oz];
}

const ROT_FACE_Y = { north: 'east', east: 'south', south: 'west', west: 'north', up: 'up', down: 'down' };
const ROT_FACE_X = { north: 'down', down: 'south', south: 'up', up: 'north', east: 'east', west: 'west' };

/** Whole-model rotation in 90° steps (blockstate x then y), around the block centre. */
function rotateQuad(q, xDeg, yDeg) {
  const xs = ((xDeg / 90) % 4 + 4) % 4, ys = ((yDeg / 90) % 4 + 4) % 4;
  const P = q.positions;
  for (let i = 0; i < P.length; i += 3) {
    let x = P[i], y = P[i + 1], z = P[i + 2];
    for (let k = 0; k < xs; k++) [y, z] = [z, 1 - y];      // north → down
    for (let k = 0; k < ys; k++) [x, z] = [1 - z, x];      // north → east
    P[i] = x; P[i + 1] = y; P[i + 2] = z;
  }
  const rf = (f) => { if (!f) return f; for (let k = 0; k < xs; k++) f = ROT_FACE_X[f]; for (let k = 0; k < ys; k++) f = ROT_FACE_Y[f]; return f; };
  q.face = rf(q.face);
  q.cull = rf(q.cull);
}

/** Blocks whose texture layout the generic rule gets wrong. Faces are given for facing=north (or up). */
const SPECIAL_CUBES = {
  piston: { axis: 'up', faces: { up: 'piston_top', down: 'piston_bottom', north: 'piston_side', south: 'piston_side', east: 'piston_side', west: 'piston_side' } },
  sticky_piston: { axis: 'up', faces: { up: 'piston_top_sticky', down: 'piston_bottom', north: 'piston_side', south: 'piston_side', east: 'piston_side', west: 'piston_side' } },
  barrel: { axis: 'up', faces: { up: (p) => (p.open === 'true' ? 'barrel_top_open' : 'barrel_top'), down: 'barrel_bottom', north: 'barrel_side', south: 'barrel_side', east: 'barrel_side', west: 'barrel_side' } },
  observer: { axis: 'north', faces: { north: 'observer_front', south: (p) => (p.powered === 'true' ? 'observer_back_on' : 'observer_back'), up: 'observer_top', down: 'observer_top', east: 'observer_side', west: 'observer_side' } },
  dispenser: { axis: 'north', faces: { north: (p) => (p.facing === 'up' || p.facing === 'down' ? 'dispenser_front_vertical' : 'dispenser_front'), south: 'furnace_side', up: 'furnace_top', down: 'furnace_top', east: 'furnace_side', west: 'furnace_side' } },
  dropper: { axis: 'north', faces: { north: (p) => (p.facing === 'up' || p.facing === 'down' ? 'dropper_front_vertical' : 'dropper_front'), south: 'furnace_side', up: 'furnace_top', down: 'furnace_top', east: 'furnace_side', west: 'furnace_side' } },
  note_block: { axis: 'north', faces: { north: 'note_block', south: 'note_block', up: 'note_block', down: 'note_block', east: 'note_block', west: 'note_block' } },
  target: { axis: 'north', faces: { north: 'target_side', south: 'target_side', up: 'target_top', down: 'target_top', east: 'target_side', west: 'target_side' } },
};

/** Rotation for models whose "front" is up (pistons, barrels). */
export function upRotation(facing) {
  switch (facing) {
    case 'down': return { x: 180, y: 0 };
    case 'north': return { x: 90, y: 0 };
    case 'south': return { x: 90, y: 180 };
    case 'east': return { x: 90, y: 90 };
    case 'west': return { x: 90, y: 270 };
    default: return { x: 0, y: 0 };
  }
}

export function facingRotation(facing) {
  switch (facing) {
    case 'east': return { x: 0, y: 90 };
    case 'south': return { x: 0, y: 180 };
    case 'west': return { x: 0, y: 270 };
    case 'up': return { x: 270, y: 0 };
    case 'down': return { x: 90, y: 0 };
    default: return { x: 0, y: 0 };
  }
}

function colourFromName(name) {
  let h = 0;
  for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  const hue = h % 360;
  return `hsl(${hue} 18% 52%)`;
}

/** Redstone dust colour for a signal strength 0–15 (our own ramp, dark red to bright red). */
export function dustColour(power) {
  const f = Math.max(0, Math.min(15, power)) / 15;
  const r = f === 0 ? 0.3 : f * 0.6 + 0.4;
  const g = Math.max(0, f * f * 0.7 - 0.5);
  const b = Math.max(0, f * f * 0.6 - 0.7);
  return [r, g, b];
}

// ------------------------------------------------------------------ compact pack
/**
 * Make a small zip of exactly what the viewer needs from the current layers (blockstates, models and
 * textures for the given blocks), e.g. to move a jar's assets from desktop to phone. Stays local.
 * @param {string[]} blockNames e.g. ['minecraft:repeater', ...]
 */
export async function compactPackFiles(res, blockNames, { version = null } = {}) {
  const files = new Map();
  const wantModels = new Set();
  const addModel = async (id, depth = 0) => {
    if (id.startsWith('rv:') || wantModels.has(id) || depth > 32) return;
    wantModels.add(id);
    const [ns, path] = splitId(id);
    const p = `assets/${ns}/models/${path}.json`;
    const l = res._find(p);
    if (!l) return;
    const bytes = await l.read(p);
    files.set(p, bytes);
    const m = JSON.parse(new TextDecoder().decode(bytes));
    for (const t of Object.values(m.textures ?? {})) if (!String(t).startsWith('#')) await addTexture(normId(t));
    for (const el of m.elements ?? []) for (const fd of Object.values(el.faces ?? {})) if (fd.texture && !fd.texture.startsWith('#')) await addTexture(normId(fd.texture));
    if (m.parent) await addModel(normId(m.parent), depth + 1);
  };
  const addTexture = async (id) => {
    const p = texturePath(id);
    if (files.has(p)) return;
    const l = res._find(p);
    if (!l) return;
    files.set(p, await l.read(p));
    if (l.has(p + '.mcmeta')) files.set(p + '.mcmeta', await l.read(p + '.mcmeta'));
  };
  for (const name of blockNames) {
    const [ns, id] = splitId(name);
    const p = `assets/${ns}/blockstates/${id}.json`;
    const l = res._find(p);
    if (l) {
      const bytes = await l.read(p);
      files.set(p, bytes);
      const def = JSON.parse(new TextDecoder().decode(bytes));
      const all = [...Object.values(def.variants ?? {}), ...(def.multipart ?? []).map((m) => m.apply)].flat();
      for (const v of all) if (v?.model) await addModel(normId(v.model));
    }
    for (const suffix of ['', '_top', '_side', '_bottom', '_end', '_front', '_on', '_planks', '_wool']) await addTexture(`minecraft:block/${id.replace(/_(slab|stairs|carpet|pane)$/, '')}${suffix}`);
  }
  // Built-in models reference these regardless of block list.
  for (const m of Object.values(MODELS)) for (const el of m.elements ?? []) for (const fd of Object.values(el.faces ?? {})) if (fd.texture && !fd.texture.startsWith('#')) await addTexture(fd.texture);
  const meta = { pack: { pack_format: 15, description: `Redstone Viewer compact pack${version ? ` (${version})` : ''}` }, redstone_viewer: { compact: true, version, created: new Date().toISOString() } };
  files.set('pack.mcmeta', JSON.stringify(meta, null, 1));
  return [...files];
}

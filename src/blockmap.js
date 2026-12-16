// blockmap.js — the single normalized block map every format reader produces and every
// other system (simulator, renderer, materials, inspector) consumes.
//
// Local coordinates run 0..size-1 on each axis. Storage order matches Sponge:
//   index = x + sizeX * (z + sizeZ * y)
// Palette id 0 is always minecraft:air.

export const AIR = 'minecraft:air';

export class FormatError extends Error {
  /** code: UNKNOWN_FORMAT | UNSUPPORTED | MALFORMED | TOO_LARGE */
  constructor(code, message) {
    super(message);
    this.name = 'FormatError';
    this.code = code;
  }
}

/** Immutable parsed block state. key is canonical: name[k=v,...] with keys sorted. */
export class BlockState {
  constructor(name, properties) {
    this.name = name;
    const keys = Object.keys(properties).sort();
    const props = Object.create(null);
    for (const k of keys) props[k] = String(properties[k]);
    this.properties = Object.freeze(props);
    this.key = keys.length ? `${name}[${keys.map((k) => `${k}=${props[k]}`).join(',')}]` : name;
    Object.freeze(this);
  }
  get isAir() {
    return this.name === AIR || this.name === 'minecraft:cave_air' || this.name === 'minecraft:void_air';
  }
  toString() { return this.key; }
}

export function normalizeName(name) {
  const n = String(name).trim().toLowerCase();
  if (!n) throw new FormatError('MALFORMED', 'Empty block name');
  return n.includes(':') ? n : `minecraft:${n}`;
}

/** Parse "minecraft:repeater[delay=2,facing=north]" (namespace optional). */
export function parseBlockState(text) {
  const s = String(text).trim();
  const open = s.indexOf('[');
  if (open < 0) return new BlockState(normalizeName(s), {});
  if (!s.endsWith(']')) throw new FormatError('MALFORMED', `Bad block state "${s}"`);
  const name = normalizeName(s.slice(0, open));
  const props = {};
  const body = s.slice(open + 1, -1).trim();
  if (body) {
    for (const part of body.split(',')) {
      const eq = part.indexOf('=');
      if (eq <= 0) throw new FormatError('MALFORMED', `Bad block state property "${part}" in "${s}"`);
      props[part.slice(0, eq).trim()] = part.slice(eq + 1).trim();
    }
  }
  return new BlockState(name, props);
}

export const DEFAULT_MAX_VOLUME = 32 * 1024 * 1024; // 2× a full 256³ canvas

const KNOWN_DATA_VERSIONS = { 3953: '1.21', 3955: '1.21.1', 4189: '1.21.4' };
export function describeDataVersion(dv) {
  if (dv === undefined || dv === null) return 'unknown';
  return KNOWN_DATA_VERSIONS[dv] ? `${KNOWN_DATA_VERSIONS[dv]} (DataVersion ${dv})` : `DataVersion ${dv}`;
}

export class BlockMap {
  constructor(sizeX, sizeY, sizeZ, { maxVolume = DEFAULT_MAX_VOLUME } = {}) {
    for (const [axis, v] of [['X', sizeX], ['Y', sizeY], ['Z', sizeZ]]) {
      if (!Number.isInteger(v) || v <= 0) throw new FormatError('MALFORMED', `Invalid size ${axis}=${v}`);
    }
    const volume = sizeX * sizeY * sizeZ;
    if (volume > maxVolume) {
      throw new FormatError('TOO_LARGE',
        `Schematic is ${sizeX}×${sizeY}×${sizeZ} (${volume.toLocaleString('en')} cells), above the supported ` +
        `${maxVolume.toLocaleString('en')}. It was not truncated; nothing was loaded.`);
    }
    this.size = [sizeX, sizeY, sizeZ];
    this.volume = volume;
    this.origin = [0, 0, 0];
    this.palette = [new BlockState(AIR, {})];
    this._ids = new Map([[AIR, 0]]);
    this.data = new Uint16Array(volume);
    this.blockEntities = new Map(); // index -> { id, pos:[x,y,z], nbt }
    this.entities = [];             // { id, pos:[x,y,z] local doubles, nbt }
    this.meta = { format: null, version: null, dataVersion: null, name: null, author: null, regions: [], extra: {} };
    this.warnings = [];
  }

  index(x, y, z) {
    return x + this.size[0] * (z + this.size[2] * y);
  }
  coords(i) {
    const [sx, , sz] = this.size;
    const x = i % sx;
    const t = (i - x) / sx;
    return [x, Math.floor(t / sz), t % sz];
  }
  inBounds(x, y, z) {
    return x >= 0 && y >= 0 && z >= 0 && x < this.size[0] && y < this.size[1] && z < this.size[2];
  }

  /** Return palette id for a BlockState (interning it). */
  intern(state) {
    const s = state instanceof BlockState ? state : parseBlockState(state);
    let id = this._ids.get(s.key);
    if (id === undefined) {
      id = this.palette.length;
      if (id === 0x10000 && this.data instanceof Uint16Array) this.data = Uint32Array.from(this.data);
      this.palette.push(s);
      this._ids.set(s.key, id);
    }
    return id;
  }

  stateIdAt(x, y, z) { return this.data[this.index(x, y, z)]; }
  get(x, y, z) { return this.inBounds(x, y, z) ? this.palette[this.data[this.index(x, y, z)]] : this.palette[0]; }
  blockEntityAt(x, y, z) { return this.blockEntities.get(this.index(x, y, z)) ?? null; }

  /** Iterate non-air cells: yields [x, y, z, BlockState]. */
  *blocks() {
    const air = this.palette.map((s) => s.isAir);
    for (let i = 0; i < this.volume; i++) {
      const id = this.data[i];
      if (!air[id]) {
        const [x, y, z] = this.coords(i);
        yield [x, y, z, this.palette[id]];
      }
    }
  }

  /** Non-air block count and tight bounds of non-air blocks (null when empty). */
  stats() {
    const air = this.palette.map((s) => s.isAir);
    let count = 0;
    const min = [Infinity, Infinity, Infinity];
    const max = [-Infinity, -Infinity, -Infinity];
    const [sx, sy, sz] = this.size;
    let i = 0;
    for (let y = 0; y < sy; y++) for (let z = 0; z < sz; z++) for (let x = 0; x < sx; x++, i++) {
      if (air[this.data[i]]) continue;
      count++;
      if (x < min[0]) min[0] = x; if (y < min[1]) min[1] = y; if (z < min[2]) min[2] = z;
      if (x > max[0]) max[0] = x; if (y > max[1]) max[1] = y; if (z > max[2]) max[2] = z;
    }
    return { nonAir: count, bounds: count ? { min, max } : null };
  }

  warn(message) { this.warnings.push(message); }
}

// formats.js — Sponge .schem (v1/v2/v3), Litematica .litematic and vanilla structure .nbt
// readers. Each produces one normalized BlockMap (see blockmap.js).
//
// Error policy: structural corruption (missing required tags, wrong types, palette ids out
// of range, truncated data) throws FormatError. Recoverable per-element problems (an
// out-of-bounds block entity, overlapping litematic regions, mismatched metadata) are kept
// in map.warnings so the UI can show them. Nothing is silently dropped or truncated.

import { readNbt, TAG, LongArray, NbtError } from './nbt.js';
import { BlockMap, BlockState, FormatError, parseBlockState, normalizeName, DEFAULT_MAX_VOLUME } from './blockmap.js';

export { FormatError } from './blockmap.js';

/** Read any supported schematic from raw bytes. */
export async function loadSchematic(bytes, { filename = '', maxVolume = DEFAULT_MAX_VOLUME } = {}) {
  let nbt;
  try {
    nbt = await readNbt(bytes);
  } catch (e) {
    if (e instanceof NbtError) throw new FormatError('MALFORMED', `Not a readable NBT file: ${e.message}`);
    throw e;
  }
  const map = decodeSchematic(nbt.value, { filename, maxVolume });
  map.meta.compression = nbt.compression;
  if (nbt.trailing) map.warn(`${nbt.trailing} unexpected bytes after the end of the NBT data were ignored.`);
  return map;
}

/** Identify the format of a parsed NBT root compound. */
export function detectFormat(root, filename = '') {
  const ext = filename.toLowerCase().split('.').pop();
  if (isCompound(root.Schematic)) return 'sponge';
  if (isCompound(root.Regions)) return 'litematic';
  if (Array.isArray(root.size) && Array.isArray(root.blocks) && (Array.isArray(root.palette) || Array.isArray(root.palettes))) return 'structure';
  if ('Width' in root && 'Height' in root && 'Length' in root) {
    if ('Palette' in root || 'BlockData' in root || 'Blocks' in root && isCompound(root.Blocks)) return 'sponge';
    if ('Materials' in root || root.Blocks instanceof Int8Array) return 'mcedit';
  }
  if (ext === 'schematic') return 'mcedit';
  return null;
}

export function decodeSchematic(root, { filename = '', maxVolume = DEFAULT_MAX_VOLUME } = {}) {
  if (!isCompound(root)) throw new FormatError('MALFORMED', 'Root tag is not a compound');
  const fmt = detectFormat(root, filename);
  switch (fmt) {
    case 'sponge': return readSponge(isCompound(root.Schematic) ? root.Schematic : root, maxVolume);
    case 'litematic': return readLitematic(root, maxVolume);
    case 'structure': return readStructure(root, maxVolume);
    case 'mcedit':
      throw new FormatError('UNSUPPORTED', 'Legacy MCEdit .schematic files (numeric block ids, pre-1.13) are not supported. Re-save as Sponge .schem with WorldEdit.');
    default:
      throw new FormatError('UNKNOWN_FORMAT', 'Not a recognised schematic (.schem, .litematic or structure .nbt).');
  }
}

// ---------------------------------------------------------------------------- helpers

function isCompound(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v) && !ArrayBuffer.isView(v) && !(v instanceof LongArray);
}

function req(obj, key, check, what) {
  const v = obj[key];
  if (v === undefined) throw new FormatError('MALFORMED', `Missing ${what ?? key}`);
  if (check && !check(v)) throw new FormatError('MALFORMED', `Wrong type for ${what ?? key}`);
  return v;
}
const isInt = (v) => typeof v === 'number' && Number.isInteger(v);
const isStr = (v) => typeof v === 'string';

/** Copy a compound without the listed keys (for v1/v2 block entities that inline their data). */
function without(obj, keys) {
  const out = Object.create(null);
  for (const k of Object.keys(obj)) if (!keys.includes(k)) out[k] = obj[k];
  return out;
}

function intTriple(v, what) {
  if (v instanceof Int32Array && v.length === 3) return [v[0], v[1], v[2]];
  if (Array.isArray(v) && v.length === 3 && v.every(isInt)) return [v[0], v[1], v[2]];
  throw new FormatError('MALFORMED', `${what} must be three integers`);
}

function xyz(v, what) {
  if (!isCompound(v) || !isInt(v.x) || !isInt(v.y) || !isInt(v.z)) {
    throw new FormatError('MALFORMED', `${what} must be a compound with integer x, y, z`);
  }
  return [v.x, v.y, v.z];
}

function stateFromNameProps(entry, where) {
  if (!isCompound(entry) || !isStr(entry.Name)) throw new FormatError('MALFORMED', `Palette entry without Name in ${where}`);
  const props = {};
  if (entry.Properties !== undefined) {
    if (!isCompound(entry.Properties)) throw new FormatError('MALFORMED', `Bad Properties in ${where}`);
    for (const k of Object.keys(entry.Properties)) props[k] = String(entry.Properties[k]);
  }
  return new BlockState(normalizeName(entry.Name), props);
}

// ---------------------------------------------------------------------------- Sponge

function readSponge(s, maxVolume) {
  const version = req(s, 'Version', isInt, 'Version');
  if (version < 1 || version > 3) throw new FormatError('UNSUPPORTED', `Sponge schematic version ${version} is not supported (1–3 are).`);
  // Width/Height/Length are TAG_Short but unsigned by spec.
  const W = req(s, 'Width', isInt) & 0xffff;
  const H = req(s, 'Height', isInt) & 0xffff;
  const L = req(s, 'Length', isInt) & 0xffff;
  const map = new BlockMap(W, H, L, { maxVolume });
  map.meta.format = 'sponge';
  map.meta.version = version;
  map.meta.dataVersion = isInt(s.DataVersion) ? s.DataVersion : null;
  if (version >= 2 && map.meta.dataVersion === null) map.warn('Missing DataVersion.');
  if (s.Offset !== undefined) map.origin = intTriple(s.Offset, 'Offset');
  if (isCompound(s.Metadata)) {
    const md = s.Metadata;
    if (isStr(md.Name)) map.meta.name = md.Name;
    if (isStr(md.Author)) map.meta.author = md.Author;
    for (const k of ['WEOffsetX', 'WEOffsetY', 'WEOffsetZ', 'Date', 'RequiredMods']) if (md[k] !== undefined) map.meta.extra[k] = md[k];
  }

  let palette, data, blockEntities, entityList;
  if (version >= 3) {
    const blocks = s.Blocks;
    if (blocks === undefined) {
      map.warn('Schematic has no Blocks container (biomes/entities only).');
    } else {
      if (!isCompound(blocks)) throw new FormatError('MALFORMED', 'Blocks must be a compound');
      palette = req(blocks, 'Palette', isCompound, 'Blocks.Palette');
      data = req(blocks, 'Data', (v) => v instanceof Int8Array, 'Blocks.Data');
      blockEntities = blocks.BlockEntities;
    }
    entityList = s.Entities;
  } else {
    palette = req(s, 'Palette', isCompound, 'Palette');
    data = req(s, 'BlockData', (v) => v instanceof Int8Array, 'BlockData');
    blockEntities = version === 1 ? s.TileEntities : s.BlockEntities;
    entityList = s.Entities;
  }

  if (palette) {
    // file palette id -> map palette id
    const ids = Object.values(palette);
    const maxId = ids.reduce((m, v) => (isInt(v) && v > m ? v : m), -1);
    if (maxId > 0xffffff) throw new FormatError('MALFORMED', `Palette id ${maxId} is implausibly large`);
    const remap = new Int32Array(maxId + 1).fill(-1);
    for (const [key, id] of Object.entries(palette)) {
      if (!isInt(id) || id < 0) throw new FormatError('MALFORMED', `Palette id for "${key}" is not a non-negative integer`);
      if (remap[id] !== -1) throw new FormatError('MALFORMED', `Palette id ${id} is used twice`);
      remap[id] = map.intern(parseBlockState(key));
    }
    if (isInt(s.PaletteMax) && s.PaletteMax !== ids.length) {
      map.warn(`PaletteMax is ${s.PaletteMax} but the palette has ${ids.length} entries.`);
    }
    decodeVarints(data, map, remap);
  }

  if (blockEntities !== undefined) {
    if (!Array.isArray(blockEntities)) throw new FormatError('MALFORMED', 'BlockEntities must be a list');
    for (const be of blockEntities) {
      if (!isCompound(be)) throw new FormatError('MALFORMED', 'Block entity is not a compound');
      const pos = intTriple(be.Pos, 'Block entity Pos');
      const id = isStr(be.Id) ? be.Id : isStr(be.id) ? be.id : null;
      const nbt = version >= 3 ? (isCompound(be.Data) ? be.Data : Object.create(null)) : without(be, ['Pos', 'Id', 'id']);
      addBlockEntity(map, pos, id, nbt);
    }
  }
  readEntities(map, entityList, (e) => {
    const pos = e.Pos;
    if (!Array.isArray(pos) || pos.length !== 3) throw new FormatError('MALFORMED', 'Entity Pos must be a list of three numbers');
    const id = isStr(e.Id) ? e.Id : isStr(e.id) ? e.id : null;
    return { id, pos: [pos[0], pos[1], pos[2]], nbt: version >= 3 ? (e.Data ?? Object.create(null)) : without(e, ['Pos', 'Id']) };
  });
  return map;
}

function decodeVarints(bytes, map, remap) {
  const n = map.volume;
  const out = map.data;
  let p = 0;
  const len = bytes.length;
  for (let i = 0; i < n; i++) {
    let value = 0;
    let shift = 0;
    for (;;) {
      if (p >= len) {
        throw new FormatError('MALFORMED', `Block data ends after ${i} of ${n} blocks`);
      }
      const b = bytes[p++] & 0xff;
      value |= (b & 0x7f) << shift;
      if ((b & 0x80) === 0) break;
      shift += 7;
      if (shift > 28) throw new FormatError('MALFORMED', `Varint too long at block ${i}`);
    }
    if (value >= remap.length || remap[value] === -1) {
      throw new FormatError('MALFORMED', `Block ${i} uses palette id ${value}, which is not in the palette`);
    }
    // map.intern may have upgraded data to Uint32Array before decoding; re-read the reference.
    out[i] = remap[value];
  }
  if (p !== len) map.warn(`${len - p} extra bytes after block data were ignored.`);
}

function addBlockEntity(map, pos, id, nbt) {
  const [x, y, z] = pos;
  if (!map.inBounds(x, y, z)) {
    map.warn(`Block entity ${id ?? '(no id)'} at ${x},${y},${z} lies outside the schematic and was not attached.`);
    return;
  }
  const i = map.index(x, y, z);
  if (map.blockEntities.has(i)) map.warn(`Two block entities at ${x},${y},${z}; the later one is used.`);
  map.blockEntities.set(i, { id: id ? normalizeName(id) : null, pos: [x, y, z], nbt });
}

function readEntities(map, list, convert) {
  if (list === undefined) return;
  if (!Array.isArray(list)) throw new FormatError('MALFORMED', 'Entities must be a list');
  for (const e of list) {
    if (!isCompound(e)) throw new FormatError('MALFORMED', 'Entity is not a compound');
    map.entities.push(convert(e));
  }
}

// ---------------------------------------------------------------------------- Litematica

/** Bits per palette entry used by Litematica's LitematicaBitArray. */
export function litematicBits(paletteSize) {
  return Math.max(2, 32 - Math.clz32(Math.max(1, paletteSize) - 1));
}

/**
 * Unpack `count` entries of `bits` width from a LongArray whose entries may span two
 * longs (Litematica packing, LSB-first). Runs on 32-bit halves for speed.
 */
export function unpackLongBits(longs, bits, count) {
  if (bits < 1 || bits > 32) throw new FormatError('MALFORMED', `Unsupported bit width ${bits}`);
  const needed = Math.ceil((count * bits) / 64);
  if (longs.length < needed) {
    throw new FormatError('MALFORMED', `BlockStates holds ${longs.length} longs; ${needed} are needed for ${count} blocks at ${bits} bits`);
  }
  const words = new Uint32Array(longs.length * 2 + 1);
  for (let i = 0; i < longs.length; i++) {
    words[2 * i] = longs.lo[i];
    words[2 * i + 1] = longs.hi[i];
  }
  const mask = bits === 32 ? 0xffffffff : (1 << bits) - 1;
  const out = new Uint32Array(count);
  for (let i = 0, bit = 0; i < count; i++, bit += bits) {
    const w = bit >>> 5;
    const o = bit & 31;
    let v = words[w] >>> o;
    if (o + bits > 32) v |= words[w + 1] << (32 - o);
    out[i] = (v & mask) >>> 0;
  }
  return out;
}

/** Reference implementation with BigInt (slow; used by tests to cross-check). */
export function unpackLongBitsBigInt(longs, bits, count) {
  const vals = longs instanceof LongArray ? longs.toBigInt64Array() : longs;
  const mask = (1n << BigInt(bits)) - 1n;
  const out = new Uint32Array(count);
  for (let i = 0; i < count; i++) {
    const start = BigInt(i) * BigInt(bits);
    const a = Number(start >> 6n);
    const off = start & 63n;
    let v = BigInt.asUintN(64, vals[a]) >> off;
    if (off + BigInt(bits) > 64n) v |= BigInt.asUintN(64, vals[a + 1]) << (64n - off);
    out[i] = Number(v & mask);
  }
  return out;
}

function readLitematic(root, maxVolume) {
  const version = req(root, 'Version', isInt, 'Version');
  const regions = root.Regions;
  const names = Object.keys(regions);
  if (names.length === 0) throw new FormatError('MALFORMED', 'Litematic has no regions');

  // Geometry first, so the enclosing map can be allocated once.
  const geo = names.map((name) => {
    const r = regions[name];
    if (!isCompound(r)) throw new FormatError('MALFORMED', `Region "${name}" is not a compound`);
    const pos = xyz(req(r, 'Position', isCompound, `Position of region "${name}"`), `Position of region "${name}"`);
    const size = xyz(req(r, 'Size', isCompound, `Size of region "${name}"`), `Size of region "${name}"`);
    if (size.some((v) => v === 0)) throw new FormatError('MALFORMED', `Region "${name}" has a zero dimension`);
    // A negative size means the region extends from Position towards negative coordinates.
    const min = pos.map((p, a) => (size[a] < 0 ? p + size[a] + 1 : p));
    const abs = size.map(Math.abs);
    return { name, r, pos, size, min, abs };
  });
  const min = [0, 1, 2].map((a) => Math.min(...geo.map((g) => g.min[a])));
  const max = [0, 1, 2].map((a) => Math.max(...geo.map((g) => g.min[a] + g.abs[a] - 1)));
  const map = new BlockMap(max[0] - min[0] + 1, max[1] - min[1] + 1, max[2] - min[2] + 1, { maxVolume });
  map.origin = min;
  map.meta.format = 'litematic';
  map.meta.version = version;
  if (version < 4 || version > 7) map.warn(`Litematic version ${version} is outside the tested range 4–7; reading it anyway.`);
  map.meta.dataVersion = isInt(root.MinecraftDataVersion) ? root.MinecraftDataVersion : null;
  if (isInt(root.SubVersion)) map.meta.extra.SubVersion = root.SubVersion;
  const md = isCompound(root.Metadata) ? root.Metadata : null;
  if (md) {
    if (isStr(md.Name)) map.meta.name = md.Name;
    if (isStr(md.Author)) map.meta.author = md.Author;
    if (isStr(md.Description) && md.Description) map.meta.extra.Description = md.Description;
    if (isCompound(md.EnclosingSize)) {
      const es = [md.EnclosingSize.x, md.EnclosingSize.y, md.EnclosingSize.z];
      if (es.some((v, a) => v !== map.size[a])) {
        map.warn(`Metadata says the enclosing size is ${es.join('×')}, but the regions span ${map.size.join('×')}.`);
      }
    }
    if (isInt(md.RegionCount) && md.RegionCount !== names.length) {
      map.warn(`Metadata says ${md.RegionCount} regions, file contains ${names.length}.`);
    }
  }

  // Track ownership only when regions can overlap.
  const owner = names.length > 1 ? new Int16Array(map.volume).fill(-1) : null;
  const conflicts = new Map();

  geo.forEach((g, regionIndex) => {
    const { name, r, abs } = g;
    const where = `region "${name}"`;
    const pal = req(r, 'BlockStatePalette', Array.isArray, `BlockStatePalette of ${where}`);
    if (pal.length === 0) throw new FormatError('MALFORMED', `Empty palette in ${where}`);
    const remap = pal.map((e) => map.intern(stateFromNameProps(e, where)));
    const longs = req(r, 'BlockStates', (v) => v instanceof LongArray, `BlockStates of ${where}`);
    const [ax, ay, az] = abs;
    const count = ax * ay * az;
    const bits = litematicBits(pal.length);
    const raw = unpackLongBits(longs, bits, count);
    const off = [g.min[0] - min[0], g.min[1] - min[1], g.min[2] - min[2]];
    const isAirId = map.palette.map((s) => s.isAir);
    let i = 0;
    for (let y = 0; y < ay; y++) for (let z = 0; z < az; z++) for (let x = 0; x < ax; x++, i++) {
      const v = raw[i];
      if (v >= remap.length) throw new FormatError('MALFORMED', `Block ${i} of ${where} uses palette index ${v}; palette has ${remap.length}`);
      const id = remap[v];
      const isAir = id < isAirId.length ? isAirId[id] : map.palette[id].isAir;
      const idx = map.index(x + off[0], y + off[1], z + off[2]);
      if (owner) {
        // Policy: a later region's non-air block replaces an earlier one; air never erases.
        if (isAir) continue;
        const prev = owner[idx];
        if (prev !== -1 && map.data[idx] !== id) {
          const key = `${names[prev]}|${name}`;
          conflicts.set(key, (conflicts.get(key) ?? 0) + 1);
        }
        owner[idx] = regionIndex;
      }
      map.data[idx] = id;
    }

    if (r.TileEntities !== undefined) {
      if (!Array.isArray(r.TileEntities)) throw new FormatError('MALFORMED', `TileEntities of ${where} must be a list`);
      for (const te of r.TileEntities) {
        if (!isCompound(te) || !isInt(te.x) || !isInt(te.y) || !isInt(te.z)) {
          throw new FormatError('MALFORMED', `Tile entity in ${where} lacks integer x, y, z`);
        }
        if (te.x < 0 || te.y < 0 || te.z < 0 || te.x >= ax || te.y >= ay || te.z >= az) {
          map.warn(`Tile entity at ${te.x},${te.y},${te.z} lies outside ${where} and was not attached.`);
          continue;
        }
        addBlockEntity(map, [te.x + off[0], te.y + off[1], te.z + off[2]], isStr(te.id) ? te.id : null, without(te, ['x', 'y', 'z']));
      }
    }
    readEntities(map, r.Entities, (e) => {
      const p = e.Pos;
      if (!Array.isArray(p) || p.length !== 3) throw new FormatError('MALFORMED', `Entity Pos in ${where} must be three numbers`);
      return { id: isStr(e.id) ? e.id : null, pos: [p[0] + off[0], p[1] + off[1], p[2] + off[2]], nbt: e };
    });
    const pending = (Array.isArray(r.PendingBlockTicks) ? r.PendingBlockTicks.length : 0);
    map.meta.regions.push({ name, position: g.pos, size: g.size, min: g.min, offset: off, pendingBlockTicks: pending });
    if (pending) map.warn(`${where} has ${pending} pending block ticks; the simulator starts from a settled state and ignores them.`);
  });

  for (const [key, n] of conflicts) {
    const [a, b] = key.split('|');
    map.warn(`Regions "${a}" and "${b}" overlap with ${n} conflicting block(s); "${b}" (later) wins.`);
  }
  return map;
}

// ---------------------------------------------------------------------------- vanilla structure .nbt

function readStructure(root, maxVolume) {
  const size = intTriple(root.size, 'size');
  const map = new BlockMap(size[0], size[1], size[2], { maxVolume });
  map.meta.format = 'structure';
  map.meta.dataVersion = isInt(root.DataVersion) ? root.DataVersion : null;
  if (isStr(root.author)) map.meta.author = root.author;

  let pal = root.palette;
  if (!Array.isArray(pal)) {
    const pals = root.palettes;
    if (!Array.isArray(pals) || pals.length === 0 || !Array.isArray(pals[0])) throw new FormatError('MALFORMED', 'Structure has no usable palette');
    pal = pals[0];
    if (pals.length > 1) map.warn(`Structure has ${pals.length} palette variants; showing the first.`);
  }
  const remap = pal.map((e) => map.intern(stateFromNameProps(e, 'structure palette')));
  const seen = new Uint8Array(map.volume);
  let outside = 0;
  let dupes = 0;
  for (const b of root.blocks) {
    if (!isCompound(b)) throw new FormatError('MALFORMED', 'Structure block entry is not a compound');
    const [x, y, z] = intTriple(b.pos, 'Block pos');
    if (!isInt(b.state) || b.state < 0 || b.state >= remap.length) {
      throw new FormatError('MALFORMED', `Block at ${x},${y},${z} uses palette index ${b.state}; palette has ${remap.length}`);
    }
    if (!map.inBounds(x, y, z)) { outside++; continue; }
    const i = map.index(x, y, z);
    if (seen[i]) dupes++;
    seen[i] = 1;
    map.data[i] = remap[b.state];
    if (isCompound(b.nbt)) addBlockEntity(map, [x, y, z], isStr(b.nbt.id) ? b.nbt.id : null, b.nbt);
  }
  if (outside) map.warn(`${outside} block(s) lie outside the declared size and were not placed.`);
  if (dupes) map.warn(`${dupes} position(s) are listed twice; the later entry is used.`);
  let voids = 0;
  for (let i = 0; i < map.volume; i++) if (!seen[i]) voids++;
  map.meta.extra.structureVoidCells = voids;
  readEntities(map, root.entities, (e) => {
    const p = e.pos;
    if (!Array.isArray(p) || p.length !== 3) throw new FormatError('MALFORMED', 'Structure entity pos must be three numbers');
    const nbt = isCompound(e.nbt) ? e.nbt : Object.create(null);
    return { id: isStr(nbt.id) ? nbt.id : null, pos: [p[0], p[1], p[2]], nbt };
  });
  return map;
}

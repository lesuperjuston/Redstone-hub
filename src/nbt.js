// nbt.js — dependency-free reader for Minecraft Java NBT (big-endian).
//
// Value mapping (read-only; the viewer never writes NBT):
//   TAG_Byte/Short/Int        -> number
//   TAG_Long                  -> bigint
//   TAG_Float/Double          -> number
//   TAG_Byte_Array            -> Int8Array
//   TAG_String                -> string (Java "modified UTF-8" decoded)
//   TAG_List                  -> Array (with non-enumerable .elementType)
//   TAG_Compound              -> null-prototype object (safe against "__proto__" keys)
//   TAG_Int_Array             -> Int32Array
//   TAG_Long_Array            -> LongArray (raw 32-bit halves; see below)
//
// Long arrays are kept as LongArray { length, lo: Uint32Array, hi: Uint32Array } rather
// than BigInt64Array so that hot bit-unpacking loops (litematic BlockStates) can run on
// 32-bit integers. LongArray.get(i) returns the exact signed BigInt when needed.
//
// Every length is bounds-checked against the remaining input before allocation, nesting
// depth is capped, and all failures throw NbtError with a byte offset.

export const TAG = Object.freeze({
  End: 0, Byte: 1, Short: 2, Int: 3, Long: 4, Float: 5, Double: 6,
  ByteArray: 7, String: 8, List: 9, Compound: 10, IntArray: 11, LongArray: 12,
});

const TAG_NAMES = Object.freeze(Object.fromEntries(Object.entries(TAG).map(([k, v]) => [v, k])));

export const MAX_DEPTH = 512;

export class NbtError extends Error {
  constructor(message, offset) {
    super(offset === undefined ? message : `${message} (at byte ${offset})`);
    this.name = 'NbtError';
    this.offset = offset;
  }
}

export class LongArray {
  constructor(length) {
    this.length = length;
    this.lo = new Uint32Array(length);
    this.hi = new Uint32Array(length);
  }
  /** Exact signed 64-bit value. */
  get(i) {
    return BigInt.asIntN(64, (BigInt(this.hi[i]) << 32n) | BigInt(this.lo[i]));
  }
  toBigInt64Array() {
    const out = new BigInt64Array(this.length);
    for (let i = 0; i < this.length; i++) out[i] = this.get(i);
    return out;
  }
  static fromBigInts(values) {
    const a = new LongArray(values.length);
    for (let i = 0; i < values.length; i++) {
      const u = BigInt.asUintN(64, BigInt(values[i]));
      a.lo[i] = Number(u & 0xffffffffn);
      a.hi[i] = Number(u >> 32n);
    }
    return a;
  }
}

function newCompound() {
  return Object.create(null);
}

/** True when the buffer starts with the gzip magic number. */
export function isGzip(bytes) {
  return bytes.length >= 2 && bytes[0] === 0x1f && bytes[1] === 0x8b;
}

/** True when the buffer starts with a zlib header (rare for NBT, but seen in some tools). */
export function isZlib(bytes) {
  if (bytes.length < 2 || (bytes[0] & 0x0f) !== 8) return false;
  return ((bytes[0] << 8) | bytes[1]) % 31 === 0;
}

async function inflate(bytes, format) {
  if (typeof DecompressionStream === 'undefined') {
    throw new NbtError('This browser cannot decompress gzip data (DecompressionStream unavailable)');
  }
  try {
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream(format));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  } catch (e) {
    throw new NbtError(`Corrupt ${format} data: ${e.message}`);
  }
}

/** Decompress if needed, then parse. Accepts ArrayBuffer, Uint8Array or Node Buffer. */
export async function readNbt(input, options = {}) {
  let bytes = toUint8(input);
  let compression = 'none';
  if (isGzip(bytes)) {
    bytes = await inflate(bytes, 'gzip');
    compression = 'gzip';
  } else if (bytes[0] !== TAG.Compound && isZlib(bytes)) {
    bytes = await inflate(bytes, 'deflate');
    compression = 'zlib';
  }
  const result = parseNbt(bytes, options);
  result.compression = compression;
  return result;
}

function toUint8(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  throw new NbtError('Expected binary data (ArrayBuffer or Uint8Array)');
}

/**
 * Parse uncompressed NBT. Returns { name, type, value }.
 * options.allowTrailing: ignore bytes after the root tag (default true; reported as .trailing).
 */
export function parseNbt(input, options = {}) {
  const bytes = toUint8(input);
  const r = new Reader(bytes);
  if (bytes.length === 0) throw new NbtError('Empty file');
  const type = r.u8();
  if (type !== TAG.Compound) {
    throw new NbtError(`Root tag must be a compound, found ${TAG_NAMES[type] ?? `unknown type ${type}`}`, 0);
  }
  const name = r.string();
  const value = r.payload(type, 0);
  const trailing = bytes.length - r.pos;
  if (trailing > 0 && options.allowTrailing === false) {
    throw new NbtError(`${trailing} unexpected bytes after root tag`, r.pos);
  }
  return { name, type, value, trailing };
}

class Reader {
  constructor(bytes) {
    this.b = bytes;
    this.v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    this.pos = 0;
  }
  need(n) {
    if (n < 0 || this.pos + n > this.b.length) {
      throw new NbtError(`Unexpected end of data (needed ${n} bytes, ${this.b.length - this.pos} left)`, this.pos);
    }
  }
  u8() { this.need(1); return this.b[this.pos++]; }
  i8() { this.need(1); return this.v.getInt8(this.pos++); }
  i16() { this.need(2); const x = this.v.getInt16(this.pos); this.pos += 2; return x; }
  u16() { this.need(2); const x = this.v.getUint16(this.pos); this.pos += 2; return x; }
  i32() { this.need(4); const x = this.v.getInt32(this.pos); this.pos += 4; return x; }
  i64() { this.need(8); const x = this.v.getBigInt64(this.pos); this.pos += 8; return x; }
  f32() { this.need(4); const x = this.v.getFloat32(this.pos); this.pos += 4; return x; }
  f64() { this.need(8); const x = this.v.getFloat64(this.pos); this.pos += 8; return x; }

  count(elemSize) {
    const at = this.pos;
    const n = this.i32();
    if (n < 0) throw new NbtError(`Negative array length ${n}`, at);
    // Cheap guard against allocation bombs: every element needs at least elemSize bytes.
    if (n * elemSize > this.b.length - this.pos) {
      throw new NbtError(`Array length ${n} exceeds remaining data`, at);
    }
    return n;
  }

  string() {
    const len = this.u16();
    this.need(len);
    const s = decodeMutf8(this.b, this.pos, len);
    this.pos += len;
    return s;
  }

  payload(type, depth) {
    switch (type) {
      case TAG.Byte: return this.i8();
      case TAG.Short: return this.i16();
      case TAG.Int: return this.i32();
      case TAG.Long: return this.i64();
      case TAG.Float: return this.f32();
      case TAG.Double: return this.f64();
      case TAG.ByteArray: {
        const n = this.count(1);
        const out = new Int8Array(n);
        out.set(new Int8Array(this.b.buffer, this.b.byteOffset + this.pos, n));
        this.pos += n;
        return out;
      }
      case TAG.String: return this.string();
      case TAG.List: {
        if (depth >= MAX_DEPTH) throw new NbtError(`Nesting deeper than ${MAX_DEPTH}`, this.pos);
        const at = this.pos;
        const elementType = this.u8();
        if (elementType > TAG.LongArray) throw new NbtError(`Unknown list element type ${elementType}`, at);
        const n = this.count(elementType === TAG.End ? 0 : minPayloadSize(elementType));
        if (elementType === TAG.End && n > 0) throw new NbtError('Non-empty list of TAG_End', at);
        const out = new Array(n);
        for (let i = 0; i < n; i++) out[i] = this.payload(elementType, depth + 1);
        Object.defineProperty(out, 'elementType', { value: elementType, enumerable: false });
        return out;
      }
      case TAG.Compound: {
        if (depth >= MAX_DEPTH) throw new NbtError(`Nesting deeper than ${MAX_DEPTH}`, this.pos);
        const out = newCompound();
        for (;;) {
          const at = this.pos;
          const t = this.u8();
          if (t === TAG.End) return out;
          if (t > TAG.LongArray) throw new NbtError(`Unknown tag type ${t}`, at);
          const key = this.string();
          out[key] = this.payload(t, depth + 1);
        }
      }
      case TAG.IntArray: {
        const n = this.count(4);
        const out = new Int32Array(n);
        for (let i = 0; i < n; i++) out[i] = this.v.getInt32(this.pos + i * 4);
        this.pos += n * 4;
        return out;
      }
      case TAG.LongArray: {
        const n = this.count(8);
        const out = new LongArray(n);
        for (let i = 0; i < n; i++) {
          const p = this.pos + i * 8;
          out.hi[i] = this.v.getUint32(p);
          out.lo[i] = this.v.getUint32(p + 4);
        }
        this.pos += n * 8;
        return out;
      }
      default:
        throw new NbtError(`Unknown tag type ${type}`, this.pos);
    }
  }
}

function minPayloadSize(type) {
  switch (type) {
    case TAG.Byte: return 1;
    case TAG.Short: return 2;
    case TAG.Int: case TAG.Float: return 4;
    case TAG.Long: case TAG.Double: return 8;
    case TAG.String: return 2;
    case TAG.Compound: return 1;
    default: return 4; // arrays and lists carry at least a 4-byte length (lists: 5)
  }
}

/** Decode Java modified UTF-8 (CESU-8 style surrogates, 0xC0 0x80 for U+0000). */
export function decodeMutf8(b, start, len) {
  const end = start + len;
  // Fast path: pure ASCII (the overwhelming majority of block names and keys).
  let ascii = true;
  for (let i = start; i < end; i++) if (b[i] & 0x80) { ascii = false; break; }
  if (ascii) {
    let s = '';
    for (let i = start; i < end; i += 4096) {
      s += String.fromCharCode.apply(null, b.subarray(i, Math.min(end, i + 4096)));
    }
    return s;
  }
  const units = [];
  let i = start;
  while (i < end) {
    const c = b[i];
    if (c < 0x80) { units.push(c); i += 1; }
    else if ((c & 0xe0) === 0xc0 && i + 1 < end) {
      units.push(((c & 0x1f) << 6) | (b[i + 1] & 0x3f)); i += 2;
    } else if ((c & 0xf0) === 0xe0 && i + 2 < end) {
      units.push(((c & 0x0f) << 12) | ((b[i + 1] & 0x3f) << 6) | (b[i + 2] & 0x3f)); i += 3;
    } else if ((c & 0xf8) === 0xf0 && i + 3 < end) {
      // Not valid MUTF-8, but some third-party writers emit standard UTF-8; accept it.
      const cp = ((c & 0x07) << 18) | ((b[i + 1] & 0x3f) << 12) | ((b[i + 2] & 0x3f) << 6) | (b[i + 3] & 0x3f);
      const v = cp - 0x10000;
      units.push(0xd800 + (v >> 10), 0xdc00 + (v & 0x3ff)); i += 4;
    } else {
      units.push(0xfffd); i += 1;
    }
  }
  let s = '';
  for (let k = 0; k < units.length; k += 4096) s += String.fromCharCode.apply(null, units.slice(k, k + 4096));
  return s;
}

/** Convert parsed NBT into JSON-safe data (bigint -> string, typed arrays -> arrays). For inspectors/debugging. */
export function toPlain(value) {
  if (typeof value === 'bigint') return value.toString();
  if (value instanceof LongArray) return Array.from(value.toBigInt64Array(), (x) => x.toString());
  if (ArrayBuffer.isView(value)) return Array.from(value);
  if (Array.isArray(value)) return value.map(toPlain);
  if (value && typeof value === 'object') {
    const out = {};
    for (const k of Object.keys(value)) {
      Object.defineProperty(out, k, { value: toPlain(value[k]), enumerable: true, writable: true, configurable: true });
    }
    return out;
  }
  return value;
}

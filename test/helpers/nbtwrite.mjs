// Minimal test-only NBT writer for building malformed and edge-case inputs by hand.
// Values: tagged as [type, value]. Compounds: [10, {key: [type, value]}]; lists: [9, [elemType, [values]]].
import { gzipSync } from 'node:zlib';
import { TAG } from '../../src/nbt.js';

export const t = {
  byte: (v) => [TAG.Byte, v], short: (v) => [TAG.Short, v], int: (v) => [TAG.Int, v],
  long: (v) => [TAG.Long, BigInt(v)], double: (v) => [TAG.Double, v], str: (v) => [TAG.String, v],
  bytes: (v) => [TAG.ByteArray, v], ints: (v) => [TAG.IntArray, v], longs: (v) => [TAG.LongArray, v.map(BigInt)],
  list: (type, v) => [TAG.List, [type, v]], comp: (v) => [TAG.Compound, v],
};

class W {
  constructor() { this.parts = []; }
  u8(x) { this.parts.push(Uint8Array.of(x & 0xff)); }
  raw(b) { this.parts.push(Uint8Array.from(b)); }
  num(fn, size, x) { const b = new DataView(new ArrayBuffer(size)); b[fn](0, x); this.parts.push(new Uint8Array(b.buffer)); }
  str(s) { const b = Buffer.from(s, 'utf8'); this.num('setUint16', 2, b.length); this.parts.push(b); }
  payload(type, v) {
    switch (type) {
      case TAG.Byte: return this.num('setInt8', 1, v);
      case TAG.Short: return this.num('setInt16', 2, v);
      case TAG.Int: return this.num('setInt32', 4, v);
      case TAG.Long: return this.num('setBigInt64', 8, v);
      case TAG.Double: return this.num('setFloat64', 8, v);
      case TAG.String: return this.str(v);
      case TAG.ByteArray: this.num('setInt32', 4, v.length); return this.raw(v.map((x) => x & 0xff));
      case TAG.IntArray: this.num('setInt32', 4, v.length); return v.forEach((x) => this.num('setInt32', 4, x));
      case TAG.LongArray: this.num('setInt32', 4, v.length); return v.forEach((x) => this.num('setBigInt64', 8, x));
      case TAG.List: { const [et, items] = v; this.u8(et); this.num('setInt32', 4, items.length); return items.forEach((x) => this.payload(et, x)); }
      case TAG.Compound:
        for (const [k, [tt, vv]] of Object.entries(v)) { this.u8(tt); this.str(k); this.payload(tt, vv); }
        return this.u8(0);
      default: throw new Error('bad type ' + type);
    }
  }
  bytes() { return Buffer.concat(this.parts); }
}

/** Encode a root compound. */
export function encode(rootCompound, { name = '', gzip = false } = {}) {
  const w = new W();
  w.u8(TAG.Compound); w.str(name); w.payload(TAG.Compound, rootCompound);
  const b = w.bytes();
  return gzip ? gzipSync(b) : b;
}

export function varints(values) {
  const out = [];
  for (let v of values) { do { let b = v & 0x7f; v >>>= 7; if (v) b |= 0x80; out.push(b); } while (v); }
  return out.map((b) => (b > 127 ? b - 256 : b));
}

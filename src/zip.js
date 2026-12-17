// zip.js — minimal, dependency-free ZIP reader and (store-only) writer.
// Reads .jar / resource-pack .zip files in the browser or Node. Decompression uses the platform
// DecompressionStream('deflate-raw'). Supports stored and deflated entries, ZIP64 sizes and offsets,
// and UTF-8 names. Encrypted and multi-disk archives are refused.

export class ZipError extends Error {
  constructor(message) { super(message); this.name = 'ZipError'; }
}

const SIG_EOCD = 0x06054b50, SIG_EOCD64 = 0x06064b50, SIG_LOC64 = 0x07064b50, SIG_CEN = 0x02014b50, SIG_LOC = 0x04034b50;

export class ZipReader {
  /** @param {Uint8Array|ArrayBuffer} bytes */
  constructor(bytes) {
    this.b = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    this.v = new DataView(this.b.buffer, this.b.byteOffset, this.b.byteLength);
    this.entries = new Map(); // name -> {name, method, csize, size, offset, crc}
    this._readDirectory();
  }

  _readDirectory() {
    const { b, v } = this;
    const min = Math.max(0, b.length - 22 - 0xffff);
    let eocd = -1;
    for (let i = b.length - 22; i >= min; i--) if (v.getUint32(i, true) === SIG_EOCD) { eocd = i; break; }
    if (eocd < 0) throw new ZipError('Not a zip file (no end-of-directory record)');
    let count = v.getUint16(eocd + 10, true);
    let cdSize = v.getUint32(eocd + 12, true);
    let cdOff = v.getUint32(eocd + 16, true);
    if (v.getUint16(eocd + 4, true) !== 0 || v.getUint16(eocd + 6, true) !== 0) throw new ZipError('Multi-disk zip files are not supported');
    if (eocd >= 20 && v.getUint32(eocd - 20, true) === SIG_LOC64) {
      const e64 = Number(v.getBigUint64(eocd - 12, true));
      if (e64 + 56 > b.length || v.getUint32(e64, true) !== SIG_EOCD64) throw new ZipError('Bad ZIP64 directory record');
      count = Number(v.getBigUint64(e64 + 32, true));
      cdSize = Number(v.getBigUint64(e64 + 40, true));
      cdOff = Number(v.getBigUint64(e64 + 48, true));
    }
    if (cdOff + cdSize > b.length) throw new ZipError('Zip directory lies outside the file (truncated download?)');
    const dec = new TextDecoder('utf-8');
    let p = cdOff;
    for (let i = 0; i < count; i++) {
      if (p + 46 > b.length || v.getUint32(p, true) !== SIG_CEN) throw new ZipError(`Corrupt zip directory at entry ${i}`);
      const flags = v.getUint16(p + 8, true);
      const method = v.getUint16(p + 10, true);
      const crc = v.getUint32(p + 16, true);
      let csize = v.getUint32(p + 20, true);
      let size = v.getUint32(p + 24, true);
      const nlen = v.getUint16(p + 28, true), xlen = v.getUint16(p + 30, true), clen = v.getUint16(p + 32, true);
      let offset = v.getUint32(p + 42, true);
      const name = dec.decode(b.subarray(p + 46, p + 46 + nlen));
      // ZIP64 extra field
      let x = p + 46 + nlen;
      const xend = x + xlen;
      while (x + 4 <= xend) {
        const id = v.getUint16(x, true), len = v.getUint16(x + 2, true);
        if (id === 1) {
          let q = x + 4;
          if (size === 0xffffffff) { size = Number(v.getBigUint64(q, true)); q += 8; }
          if (csize === 0xffffffff) { csize = Number(v.getBigUint64(q, true)); q += 8; }
          if (offset === 0xffffffff) { offset = Number(v.getBigUint64(q, true)); }
        }
        x += 4 + len;
      }
      p = xend + clen;
      if (name.endsWith('/')) continue;
      this.entries.set(name, { name, method, csize, size, offset, crc, encrypted: (flags & 1) === 1 });
    }
  }

  has(name) { return this.entries.has(name); }
  names() { return [...this.entries.keys()]; }

  /** Raw (uncompressed) bytes of an entry, or null if absent. */
  async read(name) {
    const e = this.entries.get(name);
    if (!e) return null;
    if (e.encrypted) throw new ZipError(`${name} is encrypted`);
    const { v, b } = this;
    if (e.offset + 30 > b.length || v.getUint32(e.offset, true) !== SIG_LOC) throw new ZipError(`Corrupt local header for ${name}`);
    const start = e.offset + 30 + v.getUint16(e.offset + 26, true) + v.getUint16(e.offset + 28, true);
    if (start + e.csize > b.length) throw new ZipError(`${name} is truncated`);
    const data = b.subarray(start, start + e.csize);
    let out;
    if (e.method === 0) out = data.slice();
    else if (e.method === 8) out = await inflateRaw(data);
    else throw new ZipError(`${name} uses unsupported compression method ${e.method}`);
    if (out.length !== e.size) throw new ZipError(`${name}: size mismatch after decompression`);
    if (crc32(out) !== e.crc) throw new ZipError(`${name}: checksum mismatch`);
    return out;
  }

  async readText(name) {
    const d = await this.read(name);
    return d === null ? null : new TextDecoder('utf-8').decode(d);
  }

  async readJson(name) {
    const t = await this.readText(name);
    if (t === null) return null;
    try { return JSON.parse(t.replace(/^\uFEFF/, '')); } catch (e) { throw new ZipError(`${name}: invalid JSON (${e.message})`); }
  }
}

async function inflateRaw(data) {
  if (typeof DecompressionStream === 'undefined') throw new ZipError('This browser cannot decompress zip files');
  try {
    const s = new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
    return new Uint8Array(await new Response(s).arrayBuffer());
  } catch (e) {
    throw new ZipError(`Corrupt compressed data: ${e.message}`);
  }
}

const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();
export function crc32(bytes) {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** Build a store-only zip (PNG/JSON are small or already compressed). files: [[name, Uint8Array|string]]. */
export function writeZip(files) {
  const enc = new TextEncoder();
  const locals = [], cents = [];
  let offset = 0;
  for (const [name, content] of files) {
    const data = typeof content === 'string' ? enc.encode(content) : content;
    const nb = enc.encode(name);
    const crc = crc32(data);
    const loc = new Uint8Array(30 + nb.length);
    const lv = new DataView(loc.buffer);
    lv.setUint32(0, SIG_LOC, true); lv.setUint16(4, 20, true); lv.setUint16(6, 0x0800, true);
    lv.setUint32(14, crc, true); lv.setUint32(18, data.length, true); lv.setUint32(22, data.length, true);
    lv.setUint16(26, nb.length, true); loc.set(nb, 30);
    const cen = new Uint8Array(46 + nb.length);
    const cv = new DataView(cen.buffer);
    cv.setUint32(0, SIG_CEN, true); cv.setUint16(4, 20, true); cv.setUint16(6, 20, true); cv.setUint16(8, 0x0800, true);
    cv.setUint32(16, crc, true); cv.setUint32(20, data.length, true); cv.setUint32(24, data.length, true);
    cv.setUint16(28, nb.length, true); cv.setUint32(42, offset, true); cen.set(nb, 46);
    locals.push(loc, data); cents.push(cen);
    offset += loc.length + data.length;
  }
  const cdSize = cents.reduce((s, c) => s + c.length, 0);
  const end = new Uint8Array(22);
  const ev = new DataView(end.buffer);
  ev.setUint32(0, SIG_EOCD, true); ev.setUint16(8, files.length, true); ev.setUint16(10, files.length, true);
  ev.setUint32(12, cdSize, true); ev.setUint32(16, offset, true);
  const out = new Uint8Array(offset + cdSize + 22);
  let p = 0;
  for (const part of [...locals, ...cents, end]) { out.set(part, p); p += part.length; }
  return out;
}

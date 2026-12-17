// cache.js — local persistence for imported resource layers (jar-derived compact packs, Vanilla
// Tweaks zips) and small settings. Uses IndexedDB in the browser; everything stays on the device.
// A MemoryStore with the same interface is used in tests and as a fallback when IndexedDB is
// unavailable (e.g. some private-browsing modes), in which case nothing persists across reloads.

const DB_NAME = 'redstone-viewer';
const DB_VERSION = 1;
const STORES = ['packs', 'settings'];

export class MemoryStore {
  constructor() { this.data = new Map(STORES.map((s) => [s, new Map()])); this.persistent = false; }
  async get(store, key) { return this.data.get(store).get(key) ?? null; }
  async put(store, key, value) { this.data.get(store).set(key, value); }
  async delete(store, key) { this.data.get(store).delete(key); }
  async keys(store) { return [...this.data.get(store).keys()]; }
}

export class IdbStore {
  static async open(idb = globalThis.indexedDB) {
    if (!idb) return new MemoryStore();
    const db = await new Promise((resolve, reject) => {
      const req = idb.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = () => { for (const s of STORES) if (!req.result.objectStoreNames.contains(s)) req.result.createObjectStore(s); };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
      req.onblocked = () => reject(new Error('IndexedDB is blocked by another open tab'));
    }).catch(() => null);
    if (!db) return new MemoryStore();
    const s = new IdbStore(); s.db = db; s.persistent = true; return s;
  }
  _tx(store, mode, fn) {
    return new Promise((resolve, reject) => {
      const tx = this.db.transaction(store, mode);
      const req = fn(tx.objectStore(store));
      tx.oncomplete = () => resolve(req?.result ?? null);
      tx.onerror = () => reject(tx.error);
      tx.onabort = () => reject(tx.error ?? new Error('IndexedDB transaction aborted (storage full?)'));
    });
  }
  get(store, key) { return this._tx(store, 'readonly', (s) => s.get(key)).then((v) => v ?? null); }
  put(store, key, value) { return this._tx(store, 'readwrite', (s) => s.put(value, key)); }
  delete(store, key) { return this._tx(store, 'readwrite', (s) => s.delete(key)); }
  keys(store) { return this._tx(store, 'readonly', (s) => s.getAllKeys()); }
}

/** SHA-256 hex of bytes (WebCrypto; available in browsers on https/localhost and in Node 20+). */
export async function sha256(bytes) {
  const h = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/**
 * Pack library: remembers imported layers and their order.
 * Record: {id, name, kind: 'jar-compact'|'overlay', bytes: Uint8Array, size, sha256, added, enabled, version?}
 */
export class PackLibrary {
  constructor(store) { this.store = store; }
  async list() {
    const order = (await this.store.get('settings', 'packOrder')) ?? [];
    const out = [];
    for (const id of order) {
      const r = await this.store.get('packs', id);
      if (r) out.push({ ...r, bytes: undefined });
    }
    return out;
  }
  async add({ name, kind, bytes, version = null }) {
    const hash = await sha256(bytes);
    const id = `${kind}:${hash.slice(0, 16)}`;
    const existing = await this.store.get('packs', id);
    if (!existing) await this.store.put('packs', id, { id, name, kind, bytes, size: bytes.length, sha256: hash, added: new Date().toISOString(), enabled: true, version });
    const order = (await this.store.get('settings', 'packOrder')) ?? [];
    if (!order.includes(id)) { order.push(id); await this.store.put('settings', 'packOrder', order); }
    return { id, cached: !!existing };
  }
  async bytes(id) { return (await this.store.get('packs', id))?.bytes ?? null; }
  async setEnabled(id, enabled) {
    const r = await this.store.get('packs', id);
    if (r) await this.store.put('packs', id, { ...r, enabled });
  }
  async move(id, delta) {
    const order = (await this.store.get('settings', 'packOrder')) ?? [];
    const i = order.indexOf(id), j = i + delta;
    if (i < 0 || j < 0 || j >= order.length) return order;
    [order[i], order[j]] = [order[j], order[i]];
    await this.store.put('settings', 'packOrder', order);
    return order;
  }
  async remove(id) {
    await this.store.delete('packs', id);
    const order = ((await this.store.get('settings', 'packOrder')) ?? []).filter((x) => x !== id);
    await this.store.put('settings', 'packOrder', order);
  }
}

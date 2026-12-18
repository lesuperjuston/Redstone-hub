// render.js — the only module that touches three.js. Turns baked quads (resources.js) into chunked
// meshes with a texture atlas, Minecraft-style face shading, dust tint, layer slicing (chunks are
// rebuilt so faces exposed by the cut are drawn), picking and a selection outline. Everything else talks to it through createRenderer().

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const CHUNK = 16;
const SHADE = { up: 1.0, down: 0.5, north: 0.8, south: 0.8, east: 0.6, west: 0.6 };
const DIR = { north: [0, 0, -1], south: [0, 0, 1], east: [1, 0, 0], west: [-1, 0, 0], up: [0, 1, 0], down: [0, -1, 0] };
const TRANSLUCENT = /stained_glass|^minecraft:ice$|slime_block|honey_block/;

/**
 * @param {HTMLCanvasElement} canvas
 * @param {{background?: string}} opts
 */
export function createRenderer(canvas, { background = '#15171b' } = {}) {
  let gl;
  try {
    gl = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  } catch (e) {
    throw new Error(`WebGL is not available in this browser (${e.message}).`);
  }
  gl.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(background);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.05, 2000);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.12;
  controls.screenSpacePanning = true;
  controls.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN };

  const clip = { x: [-Infinity, Infinity], y: [-Infinity, Infinity], z: [-Infinity, Infinity] };

  const opaqueMat = new THREE.MeshBasicMaterial({ vertexColors: true, alphaTest: 0.5, side: THREE.DoubleSide });
  const transMat = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide });
  const root = new THREE.Group();
  scene.add(root);
  const chunks = new Map(); // "cx,cy,cz" -> {opaque, trans}
  let atlas = null; // {texture, rects: Map(id -> [u0,v0,u1,v1]), white}
  let world = null; // {size, getQuads(x,y,z) -> {quads, flat, translucent, full}|null, tint(x,y,z, tintindex) -> [r,g,b]}

  // selection outline + floor grid
  const selBox = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(1.02, 1.02, 1.02)), new THREE.LineBasicMaterial({ color: 0x4cc2ff }));
  selBox.visible = false;
  scene.add(selBox);
  let grid = null;

  // ------------------------------------------------------------------ atlas
  /** textures: Map(id -> {png: Uint8Array, animation}) */
  async function buildAtlas(textures) {
    const bitmaps = [];
    let tile = 16;
    for (const [id, t] of textures) {
      try {
        const bmp = await createImageBitmap(new Blob([t.png], { type: 'image/png' }));
        bitmaps.push([id, bmp]);
        tile = Math.max(tile, Math.min(64, bmp.width));
      } catch { /* undecodable texture: treated as missing */ }
    }
    const n = bitmaps.length + 1;
    const per = Math.ceil(Math.sqrt(n));
    const size = THREE.MathUtils.ceilPowerOfTwo(per * tile);
    const cv = document.createElement('canvas');
    cv.width = cv.height = size;
    const ctx = cv.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    const rects = new Map();
    const place = (i) => [(i % per) * tile, Math.floor(i / per) * tile];
    // tile 0: opaque white (flat colours and missing textures)
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, tile, tile);
    const white = [0, 0, tile / size, tile / size].map((v, k) => (k % 2 ? 1 - v : v));
    bitmaps.forEach(([id, bmp], k) => {
      const [x, y] = place(k + 1);
      // Animated strips: first frame (square at the top).
      ctx.drawImage(bmp, 0, 0, bmp.width, Math.min(bmp.width, bmp.height), x, y, tile, tile);
      rects.set(id, [x / size, 1 - y / size, (x + tile) / size, 1 - (y + tile) / size]);
      bmp.close?.();
    });
    const tex = new THREE.CanvasTexture(cv);
    tex.magFilter = THREE.NearestFilter;
    tex.minFilter = THREE.NearestFilter;
    tex.generateMipmaps = false;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.flipY = true;
    atlas?.texture.dispose();
    atlas = { texture: tex, rects, white: [0, 1, tile / size, 1 - tile / size] };
    opaqueMat.map = tex; transMat.map = tex;
    opaqueMat.needsUpdate = transMat.needsUpdate = true;
    void white;
  }

  // ------------------------------------------------------------------ chunks
  function chunkKey(cx, cy, cz) { return `${cx},${cy},${cz}`; }
  function inSlice(x, y, z) {
    return x >= clip.x[0] && x <= clip.x[1] && y >= clip.y[0] && y <= clip.y[1] && z >= clip.z[0] && z <= clip.z[1];
  }
  let sliceTimer = 0;
  function rebuildSoon() {
    clearTimeout(sliceTimer);
    sliceTimer = setTimeout(() => { if (world) api.rebuildAll(); }, 16);
  }

  function buildChunk(cx, cy, cz) {
    const key = chunkKey(cx, cy, cz);
    const old = chunks.get(key);
    if (old) { for (const m of [old.opaque, old.trans]) if (m) { root.remove(m); m.geometry.dispose(); } }
    const bufs = { opaque: newBuf(), trans: newBuf() };
    const [sx, sy, sz] = world.size;
    for (let y = cy * CHUNK; y < Math.min(sy, (cy + 1) * CHUNK); y++) {
      for (let z = cz * CHUNK; z < Math.min(sz, (cz + 1) * CHUNK); z++) {
        for (let x = cx * CHUNK; x < Math.min(sx, (cx + 1) * CHUNK); x++) {
          if (!inSlice(x, y, z)) continue;
          const b = world.getQuads(x, y, z);
          if (!b) continue;
          const buf = b.translucent ? bufs.trans : bufs.opaque;
          for (const q of b.quads) {
            if (q.cull) {
              const d = DIR[q.cull];
              const nx = x + d[0], ny = y + d[1], nz = z + d[2];
              const nb = inSlice(nx, ny, nz) ? world.getQuads(nx, ny, nz) : null;
              if (nb && nb.full && (!nb.translucent || (b.translucent && nb.name === b.name))) continue;
            }
            pushQuad(buf, q, x, y, z, b, world);
          }
        }
      }
    }
    const entry = { opaque: finish(bufs.opaque, opaqueMat), trans: finish(bufs.trans, transMat) };
    for (const m of [entry.opaque, entry.trans]) if (m) root.add(m);
    chunks.set(key, entry);
  }

  function newBuf() { return { pos: [], uv: [], col: [], idx: [] }; }
  function pushQuad(buf, q, x, y, z, b, w) {
    const r = (q.texture && atlas.rects.get(q.texture)) || atlas.white;
    const base = buf.pos.length / 3;
    const P = q.positions;
    for (let i = 0; i < 4; i++) buf.pos.push(P[i * 3] + x, P[i * 3 + 1] + y, P[i * 3 + 2] + z);
    for (let i = 0; i < 4; i++) {
      const u = q.uvs[i * 2], v = q.uvs[i * 2 + 1];
      buf.uv.push(r[0] + (r[2] - r[0]) * u, r[1] + (r[3] - r[1]) * v);
    }
    let c = [1, 1, 1];
    if (!q.texture || !atlas.rects.has(q.texture)) c = hexToRgb(b.flat ?? '#8a8f99');
    if (q.tint !== null && q.tint !== undefined) {
      const t = w.tint(x, y, z, q.tint);
      c = [c[0] * t[0], c[1] * t[1], c[2] * t[2]];
    }
    const s = q.shade === false ? 1 : SHADE[q.face] ?? 1;
    for (let i = 0; i < 4; i++) buf.col.push(c[0] * s, c[1] * s, c[2] * s);
    buf.idx.push(base, base + 2, base + 1, base, base + 3, base + 2);
  }
  function finish(buf, mat) {
    if (!buf.idx.length) return null;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(buf.pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(buf.uv, 2));
    const col = new THREE.Float32BufferAttribute(buf.col, 3);
    g.setAttribute('color', col);
    g.setIndex(buf.idx.length > 65535 ? new THREE.Uint32BufferAttribute(buf.idx, 1) : new THREE.Uint16BufferAttribute(buf.idx, 1));
    g.computeBoundingSphere();
    const m = new THREE.Mesh(g, mat);
    m.matrixAutoUpdate = false;
    return m;
  }

  function clearChunks() {
    for (const e of chunks.values()) for (const m of [e.opaque, e.trans]) if (m) { root.remove(m); m.geometry.dispose(); }
    chunks.clear();
  }

  // ------------------------------------------------------------------ public API
  let raf = 0, needsRender = true;
  const loop = () => {
    raf = requestAnimationFrame(loop);
    if (controls.update() || needsRender) { gl.render(scene, camera); needsRender = false; }
  };
  controls.addEventListener('change', () => { needsRender = true; });

  const api = {
    THREE_REVISION: THREE.REVISION,
    async setWorld(w, textures) {
      world = w;
      await buildAtlas(textures);
      clearChunks();
      const [sx, sy, sz] = w.size;
      clip.x = [0, sx - 1]; clip.y = [0, sy - 1]; clip.z = [0, sz - 1];
      for (let cy = 0; cy < Math.ceil(sy / CHUNK); cy++) for (let cz = 0; cz < Math.ceil(sz / CHUNK); cz++) for (let cx = 0; cx < Math.ceil(sx / CHUNK); cx++) buildChunk(cx, cy, cz);
      if (grid) { scene.remove(grid); grid.geometry.dispose(); }
      const g = Math.max(sx, sz);
      grid = new THREE.GridHelper(g, g, 0x2a2e36, 0x22252c);
      grid.position.set(sx / 2, -0.001, sz / 2);
      if (sx !== sz) grid.scale.set(sx / g, 1, sz / g);
      scene.add(grid);
      needsRender = true;
    },
    /** Rebuild chunks containing the given block coordinates. */
    updateBlocks(coords) {
      const touched = new Set();
      for (const [x, y, z] of coords) {
        for (const [dx, dy, dz] of [[0, 0, 0], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) {
          const X = x + dx, Y = y + dy, Z = z + dz;
          if (X < 0 || Y < 0 || Z < 0 || X >= world.size[0] || Y >= world.size[1] || Z >= world.size[2]) continue;
          touched.add(chunkKey(Math.floor(X / CHUNK), Math.floor(Y / CHUNK), Math.floor(Z / CHUNK)));
        }
      }
      for (const k of touched) { const [a, b, c] = k.split(',').map(Number); buildChunk(a, b, c); }
      needsRender = true;
      return touched.size;
    },
    rebuildAll() { const [sx, sy, sz] = world.size; for (let cy = 0; cy < Math.ceil(sy / CHUNK); cy++) for (let cz = 0; cz < Math.ceil(sz / CHUNK); cz++) for (let cx = 0; cx < Math.ceil(sx / CHUNK); cx++) buildChunk(cx, cy, cz); needsRender = true; },
    /** Show only blocks with min ≤ coord ≤ max on an axis. */
    setSlice(axis, min, max) {
      const prev = clip[axis];
      clip[axis] = [min, max];
      if (prev[0] !== min || prev[1] !== max) rebuildSoon();
    },
    getSlice(axis) { return clip[axis]; },
    /** Frame the whole schematic (or a box) in view. */
    fit(box = null, view = 'iso') {
      const [sx, sy, sz] = world.size;
      const min = box ? box.min : [0, 0, 0], max = box ? box.max.map((v) => v + 1) : [sx, sy, sz];
      const c = new THREE.Vector3((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2);
      const r = Math.hypot(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2;
      const dist = r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * (camera.aspect < 1 ? 1.25 / camera.aspect : 1.05);
      const dir = { iso: [1, 0.8, 1.2], top: [0, 1, 0.0001], front: [0, 0.15, 1], side: [1, 0.15, 0], back: [0, 0.15, -1], isoback: [-1, 0.8, -1.2] }[view] ?? [1, 0.8, 1.2];
      const d = new THREE.Vector3(...dir).normalize().multiplyScalar(dist);
      camera.position.copy(c).add(d);
      camera.near = Math.max(0.05, dist / 500); camera.far = dist * 20 + 100;
      camera.updateProjectionMatrix();
      controls.target.copy(c);
      controls.update();
      needsRender = true;
    },
    resize(w, h) {
      gl.setSize(w, h, false);
      camera.aspect = w / Math.max(1, h);
      camera.updateProjectionMatrix();
      needsRender = true;
    },
    /** Block under a canvas-relative point, respecting slicing; null if none. */
    pick(px, py) {
      const rect = canvas.getBoundingClientRect();
      const ndc = new THREE.Vector2((px / rect.width) * 2 - 1, -(py / rect.height) * 2 + 1);
      const ray = new THREE.Raycaster();
      ray.setFromCamera(ndc, camera);
      const hits = ray.intersectObjects(root.children, false);
      for (const h of hits) {
        const p = h.point.clone().addScaledVector(h.face.normal, -0.01);
        const b = [Math.floor(p.x), Math.floor(p.y), Math.floor(p.z)];
        if (['x', 'y', 'z'].some((a, i) => b[i] < clip[a][0] || b[i] > clip[a][1])) continue;
        if (b.some((v, i) => v < 0 || v >= world.size[i])) continue;
        return b;
      }
      return null;
    },
    select(b) {
      selBox.visible = !!b;
      if (b) selBox.position.set(b[0] + 0.5, b[1] + 0.5, b[2] + 0.5);
      needsRender = true;
    },
    start() { if (!raf) loop(); },
    stop() { cancelAnimationFrame(raf); raf = 0; },
    renderNow() { controls.update(); gl.render(scene, camera); },
    stats() { let tris = 0; for (const e of chunks.values()) for (const m of [e.opaque, e.trans]) if (m) tris += m.geometry.index.count / 3; return { chunks: chunks.size, triangles: tris, atlas: atlas?.texture.image.width ?? 0 }; },
    dispose() { api.stop(); clearChunks(); controls.dispose(); gl.dispose(); },
    camera, controls,
  };
  return api;
}

export function isTranslucent(name) { return TRANSLUCENT.test(name); }

function hexToRgb(h) {
  if (h.startsWith('hsl')) {
    const [hh, s, l] = h.match(/[\d.]+/g).map(Number);
    const c = new THREE.Color().setHSL(hh / 360, s / 100, l / 100);
    return [c.r, c.g, c.b];
  }
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255];
}

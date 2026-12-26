// ui.js — wires file formats, simulator, timeline, resources and renderer into the page.
// The viewer is read-only with respect to construction: the only interactions that change the
// world are operating existing levers/buttons and the simulation controls.

import { loadSchematic, FormatError } from './formats.js';
import { BlockState, describeDataVersion } from './blockmap.js';
import { Sim, packPos, unpackPos, BASE_WARNING } from './sim.js';
import { Timeline } from './timeline.js';
import { Layer, Resources, identifyArchive, compactPackFiles, dustColour } from './resources.js';
import { BLOCKSTATES } from './fallbackpack.js';
import { materialList, dimensions, canvasPreset, stacks } from './materials.js';
import { IdbStore, MemoryStore, PackLibrary } from './cache.js';
import { writeZip } from './zip.js';

const SHEET_QUERY = '(max-width: 760px), (orientation: portrait) and (max-width: 900px)'; // keep in sync with styles.css
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const HEX = '0123456789ABCDEF';
const EXAMPLES = [
  ['hex_counter_255_v1.schem', 'Hex counter 0–255'],
  ['copper_bulb_counter_4bit.schem', 'Copper bulb counter (4-bit)'],
  ['hex_memory_cell.schem', 'Hex memory cell'],
  ['times_three_4bit.schem', '×3 multiplier (rejected, large)'],
];
const DYNAMIC_PROPS = ['lit', 'powered', 'locked'];

const app = {
  map: null, sim: null, tl: null, res: null, renderer: null, layers: [], store: null, lib: null,
  selected: null, mode: 'operate', fileName: '', axis: 'y', baked: null, stateCache: new Map(),
  catalog: [], archiveFiles: new Map(), base: null,
};
window.__rv = app; // for debugging and browser tests
app.inspectForTest = (b) => onPick(b);

// ------------------------------------------------------------------ boot
async function boot() {
  wireStatic();
  try {
    const { createRenderer } = await import('./render.js');
    app.renderer = createRenderer($('#canvas'));
  } catch (e) {
    showMessage(`<div class="err"><b>The 3D view could not start.</b><br>${esc(e.message)}<br><br>Check that the vendor/three files are present and that this browser supports WebGL and ES modules.</div>`);
    return;
  }
  resize();
  new ResizeObserver(resize).observe($('#viewport'));
  app.renderer.start();
  try { app.store = await IdbStore.open(); } catch { app.store = null; }
  if (!app.store || app.store instanceof MemoryStore) {
    app.store = app.store ?? new MemoryStore();
    app.storeVolatile = true; // packs last only until the page is closed
  }
  app.lib = new PackLibrary(app.store);
  await loadBasePack();
  await loadBundledPacks();
  await rebuildResources();
  loadCatalog();
  const last = await app.store.get('settings', 'lastExample');
  await openExample(last && EXAMPLES.some(([f]) => f === last) ? last : EXAMPLES[0][0]);
}

// Binary assets: served as files, or (where a host serves no .zip/.schem, e.g. a Claude artifact) from
// bundle.json, which tools/build.mjs writes into dist/ as { path: base64 }.
let bundle;
async function fetchBytes(path) {
  if (bundle === undefined) {
    try { const r = await fetch('bundle.json'); bundle = r.ok ? await r.json() : null; } catch { bundle = null; }
  }
  if (bundle?.[path]) return Uint8Array.from(atob(bundle[path]), (c) => c.charCodeAt(0));
  const r = await fetch(path);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return new Uint8Array(await r.arrayBuffer());
}

async function loadBasePack() {
  try {
    app.base = Layer.fromZip('Pixel Perfection CE (bundled)', 'base', await fetchBytes('assets/base-pack.zip'));
    return;
  } catch { /* fall through */ }
  try {
    const manifest = await (await fetch('assets/base-pack/manifest.json')).json();
    app.base = Layer.fromUrl('Pixel Perfection CE (bundled)', 'base', new URL('assets/base-pack/', location.href), manifest);
  } catch {
    app.base = null;
    toast('Bundled textures not found; showing flat colours.');
  }
}

// Default packs built into this copy (bundle.json `_packs`, bottom to top). They sit above the base textures and below
// anything imported. Each can be switched off; the choice is remembered per browser.
async function loadBundledPacks() {
  await fetchBytes('assets/base-pack.zip').catch(() => {}); // makes sure bundle.json has been read
  const off = new Set((await app.store.get('settings', 'bundledOff')) ?? []);
  app.bundled = [];
  for (const p of bundle?._packs ?? []) {
    try {
      app.bundled.push({ ...p, enabled: !off.has(p.name), layer: Layer.fromZip(p.name, 'overlay', await fetchBytes(p.path)) });
    } catch (e) { toast(`Built-in pack "${p.name}" could not be read: ${e.message}`); }
  }
}

async function rebuildResources() {
  const layers = app.base ? [app.base] : [];
  for (const p of app.bundled ?? []) if (p.enabled) layers.push(p.layer);
  for (const p of await app.lib.list()) {
    if (!p.enabled) continue;
    try { layers.push(Layer.fromZip(p.name, p.kind, await app.lib.bytes(p.id))); } catch (e) { toast(`Pack "${p.name}" could not be read: ${e.message}`); }
  }
  app.layers = layers;
  app.res = new Resources(layers);
  app.stateCache.clear();
  renderPacks();
}

// ------------------------------------------------------------------ schematic loading
async function openBytes(bytes, name) {
  showMessage('Loading…');
  let map;
  try {
    map = await loadSchematic(bytes, { filename: name });
  } catch (e) {
    showMessage(`<div class="err"><b>Could not open ${esc(name)}</b><br>${esc(e instanceof FormatError ? e.message : `Unexpected error: ${e.message}`)}</div>`);
    return false;
  }
  app.tl?.pause();
  app.map = map;
  app.fileName = name;
  app.sim = new Sim(map);
  app.tl = new Timeline(app.sim);
  app.tl.onChange(onTimelineChange);
  app.selected = null;
  $('#fileName').textContent = name; $('#fileName').title = name;
  await refreshWorld(true);
  hideMessage();
  renderAll();
  return true;
}

async function openExample(file) {
  try {
    const ok = await openBytes(await fetchBytes(`examples/${file}`), file);
    if (ok) app.store?.put('settings', 'lastExample', file);
  } catch (e) { showMessage(`<div class="err">Example ${esc(file)} could not be loaded (${esc(e.message)}).</div>`); }
}

/** The block state to draw at a cell: the file's state with live simulator values applied. */
function visualState(x, y, z) {
  const base = app.map.get(x, y, z);
  if (base.isAir) return base;
  const k = packPos(x, y, z);
  const b = app.sim.b.get(k);
  if (!b) return base;
  let props = null;
  if (b.kind === 'redstone_wire') props = { ...base.properties, power: String(app.sim.dust.get(k) ?? 0) };
  else if (app.sim.dynamic.includes(k)) {
    props = { ...base.properties };
    for (const p of DYNAMIC_PROPS) if (b.props[p] !== undefined && (p in base.properties || p === 'powered' || p === 'lit')) props[p] = b.props[p];
    if (!('powered' in base.properties) && b.kind !== 'comparator' && b.kind !== 'repeater' && b.kind !== 'lever' && b.kind !== 'button') delete props.powered;
  }
  if (!props) return base;
  return internState(base.name, props);
}
function internState(name, props) {
  const s = new BlockState(name, props);
  const c = app.stateCache.get(s.key);
  if (c) return c;
  app.stateCache.set(s.key, s);
  return s;
}

/** Every state a cell could take during simulation (for pre-baking and the texture atlas). */
function stateVariants(st) {
  const id = st.name.split(':')[1];
  const out = [st];
  const toggles = DYNAMIC_PROPS.filter((p) => p in st.properties || (p === 'powered' && ['repeater', 'comparator', 'lever'].includes(id)) || (p === 'lit' && (id.includes('torch') || id === 'redstone_lamp')));
  const combos = 1 << toggles.length;
  for (let m = 0; m < combos; m++) {
    const props = { ...st.properties };
    toggles.forEach((p, i) => { props[p] = m & (1 << i) ? 'true' : 'false'; });
    if (id === 'redstone_wire') for (let pw = 0; pw < 16; pw++) out.push(internState(st.name, { ...props, power: String(pw) }));
    else out.push(internState(st.name, props));
  }
  return out;
}

async function refreshWorld(refit) {
  const { map, res } = app;
  // Pre-bake all reachable states and gather textures for the atlas.
  const all = new Map();
  for (const st of map.palette) if (!st.isAir) for (const v of stateVariants(st)) all.set(v.key, v);
  const textures = new Map();
  for (const st of all.values()) {
    const b = await res.bake(st);
    decorate(b, st);
    for (const q of b.quads) if (q.texture && !textures.has(q.texture)) {
      const t = await res.readTexture(q.texture);
      if (t) textures.set(q.texture, t);
    }
  }
  app.baked = new Array(map.volume);
  for (let i = 0; i < map.volume; i++) {
    const st = map.palette[map.data[i]];
    if (st.isAir) continue;
    const [x, y, z] = map.coords(i);
    app.baked[i] = bakedNow(visualState(x, y, z));
  }
  const world = {
    size: map.size,
    getQuads: (x, y, z) => (map.inBounds(x, y, z) ? app.baked[map.index(x, y, z)] ?? null : null),
    tint: (x, y, z) => dustColour(app.sim.dust.get(packPos(x, y, z)) ?? 0),
  };
  await app.renderer.setWorld(world, textures);
  setupSlicer();
  if (refit) app.renderer.fit(null, 'iso');
}

function decorate(b, st) {
  if (b._decorated) return;
  b._decorated = true;
  b.name = st.name;
  b.translucent = /stained_glass|tinted_glass|^minecraft:ice$|slime_block|honey_block/.test(st.name);
  b.full = b.quads.length === 6 && b.quads.every((q) => q.cull && isFullFace(q)) && !/glass|leaves|ice|slab|stairs|carpet/.test(st.name);
}
function isFullFace(q) {
  const P = q.positions;
  const ax = { north: 2, south: 2, east: 0, west: 0, up: 1, down: 1 }[q.face];
  let span = 0;
  for (let a = 0; a < 3; a++) {
    if (a === ax) continue;
    const vs = [P[a], P[3 + a], P[6 + a], P[9 + a]];
    if (Math.min(...vs) > 0.001 || Math.max(...vs) < 0.999) return false;
    span++;
  }
  return span === 2;
}
function bakedNow(st) {
  const b = app.res._baked.get(st.key);
  if (b) { decorate(b, st); return b; }
  // Not pre-baked (unexpected state): bake asynchronously and redraw that block.
  app.res.bake(st).then((nb) => { decorate(nb, st); refreshCellsForState(st); });
  return null;
}
function refreshCellsForState(st) {
  const cells = [];
  for (let i = 0; i < app.map.volume; i++) {
    const [x, y, z] = app.map.coords(i);
    if (app.map.palette[app.map.data[i]].isAir) continue;
    if (visualState(x, y, z).key === st.key) { app.baked[i] = bakedNow(st); cells.push([x, y, z]); }
  }
  if (cells.length) app.renderer.updateBlocks(cells);
}

// ------------------------------------------------------------------ timeline → view
function onTimelineChange(e) {
  const { map } = app;
  let cells;
  if (e.changed === null) {
    cells = [];
    for (let i = 0; i < map.volume; i++) {
      if (map.palette[map.data[i]].isAir) continue;
      const [x, y, z] = map.coords(i);
      const nb = bakedNow(visualState(x, y, z));
      if (nb !== app.baked[i]) { app.baked[i] = nb; cells.push([x, y, z]); }
    }
  } else {
    cells = e.changed.map(unpackPos);
    for (const [x, y, z] of cells) app.baked[map.index(x, y, z)] = bakedNow(visualState(x, y, z));
  }
  if (cells.length) app.renderer.updateBlocks(cells);
  renderTimeline();
  if (app.selected) renderInspect();
}

// ------------------------------------------------------------------ static wiring
function wireStatic() {
  for (const [f, label] of EXAMPLES) $('#selExample').insertAdjacentHTML('beforeend', `<option value="${esc(f)}">${esc(label)}</option>`);
  $('#selExample').onchange = (e) => { if (e.target.value) openExample(e.target.value); e.target.value = ''; };
  $('#btnOpen').onclick = () => $('#fileInput').click();
  $('#fileInput').onchange = async (e) => { const f = e.target.files[0]; if (f) await openBytes(new Uint8Array(await f.arrayBuffer()), f.name); e.target.value = ''; };
  $$('[data-view]').forEach((b) => { b.onclick = () => app.renderer.fit(null, b.dataset.view); });
  $('#modeOperate').onclick = () => setMode('operate');
  $('#modeInspect').onclick = () => setMode('inspect');
  $('#btnPanel').onclick = () => { $('#app').classList.toggle('nopanel'); resize(); };
  if (matchMedia(SHEET_QUERY).matches) $('#app').classList.add('nopanel');
  $('#btnWarn').onclick = () => showTab('info');
  $$('.tab').forEach((t) => { t.onclick = () => showTab(t.dataset.tab); });
  // drag & drop: schematics or packs
  const vp = $('#viewport');
  vp.addEventListener('dragover', (e) => { e.preventDefault(); });
  vp.addEventListener('drop', async (e) => {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (!f) return;
    const bytes = new Uint8Array(await f.arrayBuffer());
    if (/\.(zip|jar)$/i.test(f.name)) await importPack(bytes, f.name); else await openBytes(bytes, f.name);
  });
  // picking: distinguish taps from drags
  const cv = $('#canvas');
  let down = null;
  cv.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
  cv.addEventListener('pointerup', (e) => {
    if (!down || !app.map) return;
    const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
    const quick = performance.now() - down.t < 450;
    down = null;
    if (moved > 6 || !quick) return;
    const r = cv.getBoundingClientRect();
    const b = app.renderer.pick(e.clientX - r.left, e.clientY - r.top);
    onPick(b, e);
  });
  // slicer
  $$('[data-axis]').forEach((b) => { b.onclick = () => { app.axis = b.dataset.axis; $$('[data-axis]').forEach((x) => x.classList.toggle('seg-on', x === b)); setupSlicer(); }; });
  $('#sliceMin').oninput = () => applySlice('min');
  $('#sliceMax').oninput = () => applySlice('max');
  $('#sliceOne').onclick = () => { const v = +$('#sliceMax').value; $('#sliceMin').value = v; applySlice('min'); };
  $('#sliceAll').onclick = () => { $('#sliceMin').value = 0; $('#sliceMax').value = $('#sliceMax').max; applySlice(); };
  // timeline
  $('#tPlay').onclick = () => togglePlay();
  $('#tStep').onclick = () => { app.tl.pause(); app.tl.step(); };
  $('#tBack').onclick = () => { app.tl.pause(); app.tl.stepBack(); };
  $('#tStable').onclick = () => { app.tl.pause(); const r = app.tl.runUntilStable(); if (!r.stable) toast(r.reason === 'tick-cap' ? 'Still changing after 4,000 ticks (a clock?).' : 'Stopped after 2 s; still changing.'); };
  $('#tSpeed').onchange = (e) => app.tl?.setSpeed(+e.target.value);
  $('#tScrub').oninput = (e) => { app.tl.pause(); app.tl.seek(+e.target.value); };
  // library
  $('#libSearch').oninput = renderLibrary;
  $('#libCat').onchange = renderLibrary;
  $('#libLink').onclick = () => $('#libDir').click();
  $('#libDir').onchange = (e) => {
    app.archiveFiles = new Map([...e.target.files].filter((f) => /\.(schem|litematic|nbt)$/i.test(f.name)).map((f) => [f.name, f]));
    toast(`Linked ${app.archiveFiles.size} schematic files for this session.`);
    renderLibrary();
  };
  // keyboard
  window.addEventListener('keydown', (e) => {
    if (e.target.matches('input[type=search], input[type=text]')) return;
    if (!app.tl) return;
    if (e.key === ' ') { e.preventDefault(); togglePlay(); }
    else if (e.key === '.') { app.tl.pause(); app.tl.step(); }
    else if (e.key === ',') { app.tl.pause(); app.tl.stepBack(); }
    else if (e.key === 'f' || e.key === 'F') app.renderer.fit(null, 'iso');
    else if (e.key === 'p' || e.key === 'P') $('#btnPanel').click();
    else if (e.key === 'o' || e.key === 'O') $('#btnOpen').click();
    else if (e.key === 'Escape') { app.selected = null; app.renderer.select(null); renderInspect(); }
    else if (e.key === ']' || e.key === '[') {
      const d = e.key === ']' ? 1 : -1;
      const mn = $('#sliceMin'), mx = $('#sliceMax');
      const one = +mn.value === +mx.value;
      mx.value = Math.max(0, Math.min(+mx.max, +mx.value + d));
      if (one) mn.value = mx.value;
      applySlice('max');
    }
  });
}

function setMode(m) {
  app.mode = m;
  $('#modeOperate').classList.toggle('seg-on', m === 'operate');
  $('#modeInspect').classList.toggle('seg-on', m === 'inspect');
}
function togglePlay() {
  if (!app.tl) return;
  if (app.tl.playing) app.tl.pause(); else app.tl.play();
  renderTimeline();
}
function showTab(name) {
  $$('.tab').forEach((t) => t.classList.toggle('on', t.dataset.tab === name));
  $$('.tabbody').forEach((b) => { b.hidden = b.id !== `tab-${name}`; });
  if ($('#app').classList.contains('nopanel')) { $('#app').classList.remove('nopanel'); resize(); }
}
function resize() {
  const vp = $('#viewport');
  app.renderer?.resize(vp.clientWidth, vp.clientHeight);
}

function onPick(b) {
  app.selected = b;
  app.renderer.select(b);
  if (b && app.mode === 'operate') {
    const k = packPos(...b);
    const kind = app.sim.b.get(k)?.kind;
    if (kind === 'lever' || kind === 'button' || kind === 'note_block') app.tl.press(k);
  }
  renderInspect();
  if (b && !matchMedia(SHEET_QUERY).matches) showTab('inspect');
}

// ------------------------------------------------------------------ slicer
function setupSlicer() {
  if (!app.map) return;
  const i = { x: 0, y: 1, z: 2 }[app.axis];
  const n = app.map.size[i] - 1;
  const [lo, hi] = app.renderer.getSlice(app.axis);
  for (const id of ['#sliceMin', '#sliceMax']) $(id).max = n;
  $('#sliceMin').value = Math.max(0, Math.min(n, lo));
  $('#sliceMax').value = Math.max(0, Math.min(n, hi));
  applySlice();
}
function applySlice(which) {
  const mn = $('#sliceMin'), mx = $('#sliceMax');
  if (+mn.value > +mx.value) { if (which === 'min') mx.value = mn.value; else mn.value = mx.value; }
  app.renderer.setSlice(app.axis, +mn.value, +mx.value);
  const n = +mx.max;
  $('#sliceLabel').textContent = `${app.axis.toUpperCase()} ${mn.value}–${mx.value} / ${n}`;
}

// ------------------------------------------------------------------ rendering panels
function renderAll() { renderTimeline(); renderInspect(); renderMaterials(); renderInfo(); renderHud(); }

function renderHud() {
  const d = dimensions(app.map);
  const c = canvasPreset(app.map);
  $('#hudInfo').innerHTML = d.empty ? 'empty' : `${d.label} W×L×H · ${d.nonAir} blocks · canvas ${c.preset ?? '>256'}`;
  const warns = app.sim.warnings.length - 1 + app.map.warnings.length;
  const btn = $('#btnWarn');
  btn.hidden = false;
  btn.textContent = warns ? `Logic check only · ${warns} warning${warns > 1 ? 's' : ''}` : 'Logic check only';
}

function renderTimeline() {
  const tl = app.tl;
  if (!tl) return;
  $('#tPlay').textContent = tl.playing ? '❚❚' : '▶';
  const s = $('#tScrub');
  s.min = tl.start; s.max = Math.max(tl.head, tl.start + 1); s.value = tl.t;
  const behind = tl.head - tl.t;
  $('#tTick').textContent = behind ? `${tl.t} gt (−${behind})` : `${tl.t} gt`;
  $('#tTick').title = `Game ticks since load. History: ${tl.start}–${tl.head}. 1 redstone tick = 2 gt.`;
}

function renderInspect() {
  const el = $('#tab-inspect');
  if (!app.map) { el.innerHTML = ''; return; }
  if (!app.selected) {
    el.innerHTML = `<div class="empty">Tap a block to inspect it.<br>${app.mode === 'operate' ? 'Levers, buttons and note blocks operate when tapped.' : 'Inspect mode: tapping only selects.'}</div>
    <div class="sec"><h3>Shortcuts</h3><div class="bd small muted">
      <span class="kbd">Space</span> play/pause · <span class="kbd">.</span> / <span class="kbd">,</span> step ± 1 gt · <span class="kbd">[</span> <span class="kbd">]</span> layer · <span class="kbd">F</span> fit · <span class="kbd">P</span> panel · <span class="kbd">Esc</span> deselect</div></div>`;
    return;
  }
  const [x, y, z] = app.selected;
  const st = visualState(x, y, z);
  const k = packPos(x, y, z);
  const b = app.sim.b.get(k);
  const sig = app.sim.signalAt(k);
  const be = app.map.blockEntityAt(x, y, z);
  const o = app.map.origin;
  const props = Object.entries(st.properties);
  const kind = b?.kind;
  const operable = kind === 'lever' || kind === 'button' || kind === 'note_block';
  let extra = '';
  if (kind === 'comparator') extra += row('output', `${b.props._out ?? 0} (${HEX[b.props._out ?? 0]})`) + row('mode', st.properties.mode ?? 'compare');
  if (kind === 'repeater') extra += row('delay', `${st.properties.delay ?? 1} rt = ${2 * (st.properties.delay ?? 1)} gt`);
  const pend = app.sim.pending.get(k);
  if (pend) extra += row('scheduled', `${pend[1]} at ${pend[0]} gt (in ${pend[0] - app.sim.t})`);
  if (be) {
    if (be.nbt.OutputSignal !== undefined) extra += row('file OutputSignal', be.nbt.OutputSignal);
    if (Array.isArray(be.nbt.Items)) extra += row('items', `${be.nbt.Items.length} stack${be.nbt.Items.length === 1 ? '' : 's'}`);
    const cs = app.sim.containerSignal(k);
    if (cs !== null && cs !== undefined) extra += row('comparator reads', `${cs} (${HEX[cs]})`);
  }
  el.innerHTML = `
    <div class="sec"><h3><span>${esc(st.name.replace('minecraft:', ''))}</span>${operable ? `<button class="btn small primary" id="btnPress">${kind === 'lever' ? 'Toggle' : 'Press'}</button>` : ''}</h3>
      <div class="bd">
        <div class="signal"><span class="sig-num">${sig}</span><span class="sig-hex">0x${HEX[sig]}</span>
        <div class="bars">${Array.from({ length: 15 }, (_, i) => `<i class="${i < sig ? 'on' : ''}"></i>`).join('')}</div></div>
        <div class="muted small" style="margin-top:4px">${kind === 'redstone_wire' ? 'dust level' : b?.solid ? 'power in block' : kind ? 'output' : 'not simulated'}</div>
      </div></div>
    <div class="sec"><h3>Position</h3><div class="bd"><table class="kv">
      ${row('local x y z', `${x} ${y} ${z}`)}${row('world (offset)', `${x + o[0]} ${y + o[1]} ${z + o[2]}`)}</table></div></div>
    <div class="sec"><h3>State</h3><div class="bd"><table class="kv">
      ${props.length ? props.map(([a, v]) => row(a, v)).join('') : row('properties', 'none')}${extra}</table></div></div>
    ${b ? '' : '<div class="muted small">This block is not part of the simulation (air-like or unsupported).</div>'}`;
  $('#btnPress')?.addEventListener('click', () => app.tl.press(k));
}
const row = (a, v) => `<tr><td>${esc(a)}</td><td>${esc(v)}</td></tr>`;

function renderMaterials() {
  const mats = materialList(app.map);
  const d = dimensions(app.map);
  const total = mats.reduce((s, r) => s + r.count, 0);
  $('#tab-materials').innerHTML = `
    <div class="sec"><h3>Dimensions</h3><div class="bd"><table class="kv">
      ${d.empty ? row('size', 'empty') : [
        row('W × L × H', `${d.label}`), row('axis X × Y × Z', d.axisLabel), row('footprint', `${d.footprint} block²`),
        row('bounding volume', `${d.volume} block³`), row('blocks (non-air)', `${d.nonAir} (${(d.fill * 100).toFixed(0)}% fill)`),
        row('shape (long/short)', d.shape.toFixed(2)), row('file envelope (X×Y×Z)', d.envelope.join('×')),
      ].join('')}</table>
      <div class="muted small" style="margin-top:4px">W×L×H is measured over non-air blocks, shorter horizontal side first. External I/O and test rigs are included if they are in the file.</div></div></div>
    <div class="sec"><h3><span>Materials</span><span class="mono">${total}</span></h3><div class="bd">
      <div class="mat">${mats.map((m) => `<span class="${m.component ? 'comp' : 'c'}">${esc(m.item.replace(/_/g, ' '))}${m.notable ? ' ◆' : ''}</span><span class="n">${m.count}</span><span class="s">${stacks(m.count)}</span>`).join('')}</div>
      <div class="muted small" style="margin-top:6px">Red = redstone component · ◆ = unusual or costly · st = stacks of 64</div>
      <div class="row" style="margin-top:6px"><button class="btn small" id="btnCopyMats">Copy as text</button></div></div></div>`;
  $('#btnCopyMats').onclick = () => {
    const txt = `${app.fileName} — ${d.label} (W×L×H)\n` + mats.map((m) => `${m.count}\t${m.item}`).join('\n');
    navigator.clipboard?.writeText(txt).then(() => toast('Copied.'), () => toast('Copy failed.'));
  };
}

function renderInfo() {
  const m = app.map.meta;
  const c = canvasPreset(app.map);
  const simWarn = app.sim.warnings;
  $('#tab-info').innerHTML = `
    <div class="sec"><h3>Simulation</h3><div class="bd">
      <ul class="warnlist">${simWarn.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>
      <div class="muted small" style="margin-top:6px">Results here are evidence level S1 (project simulation). A circuit is production-ready only once it has been verified in Minecraft Java (V3).</div></div></div>
    ${app.map.warnings.length ? `<div class="sec"><h3>File warnings</h3><div class="bd"><ul class="warnlist">${app.map.warnings.map((w) => `<li>${esc(w)}</li>`).join('')}</ul></div></div>` : ''}
    <div class="sec"><h3>File</h3><div class="bd"><table class="kv">
      ${row('name', app.fileName)}${row('format', `${m.format}${m.version ? ` v${m.version}` : ''}`)}${row('game version', describeDataVersion(m.dataVersion))}
      ${m.name ? row('title', m.name) : ''}${m.author ? row('author', m.author) : ''}${row('regions', m.regions.length || 1)}
      ${row('origin offset', app.map.origin.join(' '))}${row('block entities', app.map.blockEntities.size)}${row('canvas preset', c.preset ? `${c.preset}³ (longest side ${c.longest})` : c.warning)}</table></div></div>
    <div class="sec"><h3>Renderer</h3><div class="bd"><table class="kv">
      ${(() => { const s = app.renderer.stats(); return row('chunks', s.chunks) + row('triangles', s.triangles) + row('atlas', `${s.atlas}px`) + row('three.js', `r${app.renderer.THREE_REVISION}`); })()}
      ${row('missing textures', app.res.missing.size ? [...app.res.missing].slice(0, 8).join(', ') : 'none')}</table></div></div>`;
}

// ------------------------------------------------------------------ packs
async function renderPacks() {
  const el = $('#tab-packs');
  const packs = app.lib ? await app.lib.list() : [];
  el.innerHTML = `
    <div class="sec"><h3>Texture stack (top wins)</h3><div class="bd" style="padding:0">
      ${packs.slice().reverse().map((p) => `<div class="pack" data-id="${esc(p.id)}">
        <input type="checkbox" ${p.enabled ? 'checked' : ''} title="Enabled">
        <div style="min-width:0"><div class="name" title="${esc(p.name)}">${esc(p.name)}</div><div class="meta">${p.kind === 'jar-compact' ? `from client jar ${esc(p.version ?? '')}` : 'overlay pack'} · ${(p.size / 1024).toFixed(0)} KB</div></div>
        <div class="row"><button class="btn small" data-act="up" title="Higher priority">▲</button><button class="btn small" data-act="down" title="Lower priority">▼</button><button class="btn small" data-act="rm" title="Remove from this device">✕</button></div></div>`).join('')}
      ${(app.bundled ?? []).slice().reverse().map((p) => `<div class="pack" data-bundled="${esc(p.name)}">
        <input type="checkbox" ${p.enabled ? 'checked' : ''} title="Enabled">
        <div style="min-width:0"><div class="name" title="${esc(p.name)}">${esc(p.name)}</div><div class="meta">built into this copy · ${(p.size / 1024).toFixed(0)} KB</div></div><span></span></div>`).join('')}
      <div class="pack"><span></span><div><div>${esc(app.base?.name ?? 'No base textures')}</div><div class="meta">CC BY-SA 4.0 · always at the bottom</div></div><span></span></div>
      <div class="pack"><span></span><div><div>Built-in redstone models</div><div class="meta">project-written geometry</div></div><span></span></div>
    </div></div>
    <div class="row"><button class="btn primary" id="btnImportPack">Import pack or jar…</button><input type="file" id="packInput" accept=".zip,.jar" hidden>
      <button class="btn" id="btnExportPack" title="Small zip of the textures and models in use, for your phone">Export compact pack</button></div>
    <div class="muted small">Resource packs (e.g. Vanilla Tweaks, Classic) and client jars are processed and stored only in this browser. Importing a jar keeps a compact copy of just the models and textures, never the game code. Use "Export compact pack" on desktop, then import that file on your phone.</div>
    ${app.storeVolatile ? '<div class="muted small warn-text">This browser blocks local storage here, so imported packs last only until the page is closed.</div>' : ''}`;
  $('#btnImportPack').onclick = () => $('#packInput').click();
  $('#packInput').onchange = async (e) => { const f = e.target.files[0]; if (f) await importPack(new Uint8Array(await f.arrayBuffer()), f.name); e.target.value = ''; };
  $('#btnExportPack').onclick = exportCompact;
  el.querySelectorAll('.pack[data-bundled]').forEach((row) => {
    row.querySelector('input').onchange = async (e) => {
      const p = app.bundled.find((b) => b.name === row.dataset.bundled);
      p.enabled = e.target.checked;
      await app.store.put('settings', 'bundledOff', app.bundled.filter((b) => !b.enabled).map((b) => b.name));
      await reloadPacks();
    };
  });
  el.querySelectorAll('.pack[data-id]').forEach((row) => {
    const id = row.dataset.id;
    row.querySelector('input').onchange = async (e) => { await app.lib.setEnabled(id, e.target.checked); await reloadPacks(); };
    row.querySelectorAll('[data-act]').forEach((b) => {
      b.onclick = async () => {
        if (b.dataset.act === 'rm') await app.lib.remove(id);
        else await app.lib.move(id, b.dataset.act === 'up' ? 1 : -1);
        await reloadPacks();
      };
    });
  });
}

async function importPack(bytes, name) {
  let info;
  try { info = await identifyArchive(bytes); } catch (e) { toast(e.message); return; }
  showMessage(`Importing ${esc(name)}…`);
  try {
    if (info.kind === 'jar') {
      const jarRes = new Resources([Layer.fromZip(name, 'jar', bytes)]);
      const blocks = new Set(Object.keys(BLOCKSTATES).map((b) => `minecraft:${b}`));
      for (const s of app.map?.palette ?? []) blocks.add(s.name);
      const files = await compactPackFiles(jarRes, [...blocks], { version: info.version });
      await app.lib.add({ name: `Minecraft ${info.version}`, kind: 'jar-compact', bytes: writeZip(files), version: info.version });
    } else {
      const r = await app.lib.add({ name: name.replace(/\.zip$/i, ''), kind: 'overlay', bytes });
      if (r.cached) toast('That pack was already imported.');
    }
  } catch (e) { toast(`Import failed: ${e.message}`); }
  await reloadPacks();
  hideMessage();
}

async function reloadPacks() {
  await rebuildResources();
  if (app.map) { await refreshWorld(false); renderInfo(); }
}

async function exportCompact() {
  const blocks = new Set(Object.keys(BLOCKSTATES).map((b) => `minecraft:${b}`));
  for (const s of app.map?.palette ?? []) blocks.add(s.name);
  const files = await compactPackFiles(app.res, [...blocks]);
  const blob = new Blob([writeZip(files)], { type: 'application/zip' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'redstone-viewer-compact-pack.zip';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

// ------------------------------------------------------------------ library
async function loadCatalog() {
  try {
    app.catalog = await (await fetch('baseline/rs_v1/archive_catalog.json')).json();
  } catch { app.catalog = []; }
  const cats = [...new Set(app.catalog.map((e) => e.category))].sort();
  $('#libCat').insertAdjacentHTML('beforeend', cats.map((c) => `<option>${esc(c)}</option>`).join(''));
  renderLibrary();
}

function renderLibrary() {
  const q = $('#libSearch').value.trim().toLowerCase();
  const cat = $('#libCat').value;
  const terms = q.split(/\s+/).filter(Boolean);
  const hits = app.catalog.filter((e) => {
    if (cat && e.category !== cat) return false;
    if (!terms.length) return true;
    const hay = [e.code, e.name, e.category, e.speed, e.input, e.output, ...(e.tags ?? []), ...(e.files ?? [])].join(' ').toLowerCase();
    return terms.every((t) => hay.includes(t));
  });
  $('#libCount').textContent = `${hits.length} of ${app.catalog.length} entries · Logical Redstone Archive (private catalogue)${app.archiveFiles.size ? ` · ${app.archiveFiles.size} files linked` : ''}`;
  $('#libList').innerHTML = hits.map((e) => `<div class="li" data-code="${esc(e.code)}"><span class="code">${esc(e.code)}</span><span class="nm" title="${esc(e.name)}">${esc(e.name)}</span><span class="sp" title="${esc(e.speed || '')}">${esc(e.speed || '')}</span></div>`).join('') || '<div class="empty">No matches.</div>';
  $('#libList').querySelectorAll('.li').forEach((r) => { r.onclick = () => showEntry(r.dataset.code); });
}

function showEntry(code) {
  const e = app.catalog.find((x) => x.code === code);
  if (!e) return;
  $$('#libList .li').forEach((r) => r.classList.toggle('on', r.dataset.code === code));
  const avail = (e.files ?? []).filter((f) => app.archiveFiles.has(f));
  const d = $('#libDetail');
  d.hidden = false;
  d.innerHTML = `<div><b>${esc(e.code)}</b> ${esc(e.name)}</div>
    <div style="margin:4px 0">${(e.tags ?? []).map((t) => `<span class="tag ${/tested|recommended/i.test(t) ? 'good' : /broken/i.test(t) ? 'bad' : ''}">${esc(t)}</span>`).join('')}</div>
    <table class="kv">${row('category', e.category)}${row('input', e.input || '–')}${row('output', e.output || '–')}${row('speed (as listed)', e.speed || '–')}${row('files', (e.files ?? []).join(', ') || '–')}</table>
    <div class="row" style="margin-top:6px">${avail.length ? avail.map((f) => `<button class="btn small primary" data-file="${esc(f)}">Open ${esc(f)}</button>`).join('') : '<span class="muted small">Schematic not linked. Use "Link folder" with your local archive copy, or Open the file directly.</span>'}</div>
    <div class="muted small" style="margin-top:4px">Archive speeds are quoted as listed; their units (gt or rt) are not always stated.</div>`;
  d.querySelectorAll('[data-file]').forEach((b) => {
    b.onclick = async () => { const f = app.archiveFiles.get(b.dataset.file); await openBytes(new Uint8Array(await f.arrayBuffer()), f.name); };
  });
}

// ------------------------------------------------------------------ messages
function showMessage(html) { const m = $('#hudMsg'); m.innerHTML = `<div>${html}</div>`; m.hidden = false; }
function hideMessage() { $('#hudMsg').hidden = true; }
let toastTimer = 0;
function toast(msg) {
  let t = $('#toast');
  if (!t) { t = document.createElement('div'); t.id = 'toast'; t.style.cssText = 'position:fixed;left:50%;top:48px;transform:translateX(-50%);background:#1c1f25;border:1px solid #353a44;border-radius:4px;padding:6px 10px;z-index:20;max-width:90vw;font-size:12px'; document.body.append(t); }
  t.textContent = msg; t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 3500);
}

void BASE_WARNING;
boot();

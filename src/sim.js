// sim.js — simplified 3D game-tick redstone simulator (port of baseline rs_v1 sim.py).
//
// LOGIC CHECK ONLY. Exact update order / tick priorities, quasi-connectivity,
// pistons, item transfer and lecterns are NOT modelled. Observers and note blocks are ('fixed'
// mode only), but observers do not react to pistons, containers or block placement. Results are evidence
// level S1 at best; nothing here is proof of in-game behaviour.
//
// Two modes:
//   mode: 'fixed'  (default) — the port with confirmed sim.py bugs corrected (see FIXES).
//   mode: 'python-v1'        — reproduces sim.py exactly, including its bugs. Used only by the
//                              parity suite to prove the port is faithful before fixes apply.
//
// Units: game ticks (gt). 1 redstone tick = 2 gt.

// ---------------------------------------------------------------- geometry
// Positions are packed into one integer so Map lookups stay fast. Coordinates must be within ±2047.
const S = 4096;
const OFF = 2048;
export function packPos(x, y, z) { return (x + OFF) * S * S + (y + OFF) * S + (z + OFF); }
export function unpackPos(k) {
  const z = (k % S) - OFF;
  const t = Math.floor(k / S);
  return [Math.floor(t / S) - OFF, (t % S) - OFF, z];
}

// Direction indices follow sim.py's DIRS order.
export const DIR_NAMES = ['north', 'south', 'east', 'west', 'up', 'down'];
const N = 0, SO = 1, E = 2, W = 3, UP = 4, DOWN = 5, ANY = -1;
const OPP = [SO, N, W, E, DOWN, UP];
const DELTA = [-1, +1, +S * S, -S * S, +S, -S];
const HORIZ = [N, SO, E, W];
const DIR_INDEX = Object.fromEntries(DIR_NAMES.map((n, i) => [n, i]));
const add = (p, d) => p + DELTA[d];

// ---------------------------------------------------------------- block tables (from sim.py)
const TRANSPARENT_WORDS = ['glass', '_slab', '_stairs', 'leaves', 'ice', '_carpet', '_sign', 'banner', 'cauldron', 'hopper', 'lectern', 'cake', 'composter', 'chest'];
const CONTAINER_SLOTS = { barrel: 27, chest: 27, trapped_chest: 27, hopper: 5, dropper: 9, dispenser: 9, crafter: 9 };
const NONSOLID = new Set(['air', 'redstone_wire', 'redstone_torch', 'redstone_wall_torch', 'repeater', 'comparator',
  'lever', 'stone_button', 'oak_button', 'redstone_lamp_off_dummy', 'glass']);
const EMITTERS = new Set(['torch', 'lever', 'button', 'redstone_block', 'repeater', 'comparator', 'observer']);

// sim.py max_stack (substring matching; bug 5) ...
const PY_ONE_STACK = ['shovel', 'sword', 'pickaxe', '_axe', 'hoe', 'helmet', 'chestplate', 'leggings', 'boots', 'shears', 'bow', 'totem', 'potion', 'minecart', 'boat', 'saddle', 'elytra', 'trident', 'music_disc', 'shulker_box', '_bed', 'writable_book', 'written_book', 'enchanted_book', 'flint_and_steel', 'fishing_rod', 'spyglass', 'mace', 'brush', 'bundle'];
const PY_SIXTEEN_STACK = ['ender_pearl', 'snowball', 'egg', '_sign', 'banner', 'bucket', 'honey_bottle', 'armor_stand'];
function maxStackPython(item) {
  const i = String(item).split(':').pop();
  if (i === 'bucket') return 16;
  if (PY_ONE_STACK.some((w) => i.includes(w)) || i.endsWith('_bucket')) return 1;
  if (PY_SIXTEEN_STACK.some((w) => i.includes(w))) return 16;
  return 64;
}
// ... and the corrected version: whole-word suffix/exact matches only.
const ONE_EXACT = new Set(['shears', 'bow', 'crossbow', 'totem_of_undying', 'potion', 'splash_potion', 'lingering_potion',
  'saddle', 'elytra', 'trident', 'writable_book', 'written_book', 'enchanted_book', 'flint_and_steel', 'fishing_rod',
  'carrot_on_a_stick', 'warped_fungus_on_a_stick', 'spyglass', 'mace', 'brush', 'shulker_box', 'minecart', 'bundle',
  'turtle_helmet', 'cake', 'debug_stick', 'knowledge_book', 'goat_horn', 'suspicious_stew', 'mushroom_stew',
  'rabbit_stew', 'beetroot_soup', 'wolf_armor', 'ominous_bottle']);
const ONE_SUFFIX = ['_shovel', '_sword', '_pickaxe', '_axe', '_hoe', '_helmet', '_chestplate', '_leggings', '_boots',
  '_minecart', '_boat', '_raft', '_shulker_box', '_bed', '_bundle', '_horse_armor', '_bucket'];
const SIXTEEN_EXACT = new Set(['ender_pearl', 'snowball', 'egg', 'blue_egg', 'brown_egg', 'bucket', 'honey_bottle', 'armor_stand', 'written_book_placeholder']);
const SIXTEEN_SUFFIX = ['_sign', '_hanging_sign', '_banner'];
export function maxStack(item) {
  const i = String(item).split(':').pop();
  if (SIXTEEN_EXACT.has(i) || SIXTEEN_SUFFIX.some((s) => i.endsWith(s))) return 16;
  if (i.startsWith('music_disc_')) return 1;
  if (ONE_EXACT.has(i) || ONE_SUFFIX.some((s) => i.endsWith(s))) return 1;
  return 64;
}

// Button press length in gt. sim.py: stone 20, oak 30, everything else 20 (bug 3).
// Game: stone and polished blackstone 20; every wooden button 30.
function buttonTicks(name, legacy) {
  if (legacy) return name === 'oak_button' ? 30 : 20;
  return name === 'stone_button' || name === 'polished_blackstone_button' ? 20 : 30;
}

/** Everything sim.py's docstring and the handoff say is not modelled, plus partially modelled blocks. */
const UNSUPPORTED = [
  [/^(sticky_)?piston$|^piston_head$|^moving_piston$/, 'pistons (inert)'],
  [/^lectern$/, 'lecterns (no page signal)'],
  [/^(hopper|dropper|dispenser|crafter)$/, 'item transfer (containers hold static contents)'],
  [/^daylight_detector$|^sculk_sensor$|^calibrated_sculk_sensor$|^tripwire|_pressure_plate$|^trapped_chest$/, 'sensor/plate inputs (no output)'],
  [/^(furnace|blast_furnace|smoker|brewing_stand|shulker_box|.*_shulker_box|jukebox|chiseled_bookshelf|decorated_pot|respawn_anchor|end_portal_frame|command_block)$/, 'comparator-readable block not modelled (reads 0)'],
];

export const BASE_WARNING = 'Logic check only — exact update order, quasi-connectivity and pistons not modelled.';

// ---------------------------------------------------------------- simulator
export class Sim {
  /**
   * @param {import('./blockmap.js').BlockMap} map
   * @param {{mode?: 'fixed'|'python-v1'}} options
   */
  constructor(map, { mode = 'fixed' } = {}) {
    if (mode !== 'fixed' && mode !== 'python-v1') throw new Error(`Unknown sim mode ${mode}`);
    this.mode = mode;
    this.legacy = mode === 'python-v1';
    const [sx, sy, sz] = map.size;
    if (Math.max(sx, sy, sz) >= OFF - 1) throw new Error('Schematic too large for the simulator coordinate range');
    this.size = map.size;
    this.b = new Map();        // key -> { name, kind, props, solid, transparent }
    this.entities = new Map(); // key -> block entity nbt
    for (const be of map.blockEntities.values()) this.entities.set(packPos(...be.pos), be.nbt);
    for (let i = 0; i < map.volume; i++) {
      const st = map.palette[map.data[i]];
      if (st.name === 'minecraft:air') continue;
      if (!this.legacy && st.isAir) continue;            // fix 4: cave_air / void_air are air
      const [x, y, z] = map.coords(i);
      const k = packPos(x, y, z);
      const name = st.name.split(':')[1];
      const props = { ...st.properties };
      const ent = this.entities.get(k);
      if (ent && ent.OutputSignal !== undefined) props._out = Number(ent.OutputSignal);
      this.b.set(k, this._makeBlock(name, props));
    }
    this.t = 0;
    this.pending = new Map();        // key -> [due, value]
    this.buttonRelease = new Map();  // key -> tick
    this.dust = new Map();
    this._dd = new Map();
    this._dn = new Map();
    // Component lists in insertion order (sim.py iterates self.b and filters by kind each time;
    // kinds never change, so pre-filtering preserves the order exactly).
    const ofKind = (...ks) => [...this.b].filter(([, v]) => ks.includes(v.kind)).map(([k]) => k);
    this.wires = ofKind('redstone_wire');
    this.lampsAndBulbs = ofKind('bulb', 'redstone_lamp');
    this.scheduled = ofKind('torch', 'repeater', 'comparator');
    this.bulbPrev = new Map();
    for (const k of ofKind('bulb')) this.bulbPrev.set(k, this.b.get(k).props.powered === 'true');
    // Blocks whose state can change; everything a snapshot must capture besides the queues.
    this.dynamic = ofKind('torch', 'repeater', 'comparator', 'lever', 'button', 'bulb', 'redstone_lamp', 'note_block', 'observer');
    this.noteBlocks = this.legacy ? [] : ofKind('note_block');
    this.observers = this.legacy ? [] : ofKind('observer');
    this.seen = new Map();           // observer key -> last state of the block it watches
    this.warnings = this._collectWarnings();
    this.settle();
    for (const p of this.observers) this.seen.set(p, this._watched(p)); // loading a schematic fires nothing
    for (const p of this.observers) this.pending.delete(p);
  }

  _makeBlock(name, props) {
    let kind = name;
    if (name.endsWith('copper_bulb')) kind = 'bulb';
    else if (name === 'redstone_torch' || name === 'redstone_wall_torch') kind = 'torch';
    else if (name.endsWith('_button')) kind = 'button';
    const tw = TRANSPARENT_WORDS.some((w) => name.includes(w));
    const solid = !tw && !NONSOLID.has(name) && !name.endsWith('_button') && !name.endsWith('copper_bulb') && name !== 'redstone_block'
      && (this.legacy || name !== 'observer');     // Java: observers are never conductive
    const transparent = tw || (!this.legacy && name === 'observer') || name === 'glowstone' || name === 'sea_lantern_dummy';
    return { name, kind, props, solid, transparent };
  }

  _collectWarnings() {
    const found = new Map();
    for (const { name } of this.b.values()) {
      for (const [re, what] of UNSUPPORTED) if (re.test(name)) found.set(what, (found.get(what) ?? new Set()).add(name));
    }
    return [BASE_WARNING, ...[...found].map(([what, names]) => `Contains ${[...names].join(', ')}: ${what}.`)];
  }

  // ------------------------------------------------ classification
  kind(p) { const b = this.b.get(p); return b ? b.kind : 'air'; }
  name(p) { const b = this.b.get(p); return b ? b.name : 'air'; }
  props(p) { const b = this.b.get(p); return b ? b.props : {}; }
  solid(p) { const b = this.b.get(p); return b ? b.solid : false; }
  transparent(p) { const b = this.b.get(p); return b ? b.transparent : false; }

  facing(p) { return DIR_INDEX[this.props(p).facing]; }
  torchAttached(p) {
    if (this.name(p) === 'redstone_torch') return add(p, DOWN);
    return add(p, OPP[this.facing(p)]);
  }
  leverAttached(p) {
    const f = this.props(p).face ?? 'wall';
    if (f === 'floor') return add(p, DOWN);
    if (f === 'ceiling') return add(p, UP);
    return add(p, OPP[this.facing(p)]);
  }
  /** State string of the block in front of an observer's face; a change makes it pulse. */
  _watched(p) {
    const q = add(p, this.facing(p)), b = this.b.get(q);
    if (!b) return 'air';
    if (b.kind === 'redstone_wire') return `dust ${this.dust.get(q) ?? 0}`;
    const { _out, fill, ...state } = b.props;   // a comparator's strength is block-entity data, not state
    return `${b.name} ${JSON.stringify(state)}`;
  }
  diodeOutDir(p) { return OPP[this.facing(p)]; }
  diodeInDir(p) { return this.facing(p); }

  // ------------------------------------------------ emission toward neighbour direction d
  emit(p, d, strong = false) {
    const b = this.b.get(p);
    if (!b) return 0;
    const k = b.kind, pr = b.props;
    if (k === 'torch') {
      if (pr.lit !== 'true') return 0;
      if (d !== ANY && add(p, d) === this.torchAttached(p)) return 0;
      if (strong) return d === UP ? 15 : 0;
      return 15;
    }
    if (k === 'lever' || k === 'button') {
      if (pr.powered !== 'true') return 0;
      if (strong) return add(p, d) === this.leverAttached(p) ? 15 : 0;
      return 15;
    }
    if (k === 'repeater' || k === 'comparator') {
      if (d !== this.diodeOutDir(p)) return 0;
      if (k === 'repeater') return pr.powered === 'true' ? 15 : 0;
      return Number(pr._out ?? 0);
    }
    if (k === 'redstone_block') return strong ? 0 : 15;
    if (k === 'observer' && !this.legacy) return pr.powered === 'true' && d === OPP[this.facing(p)] ? 15 : 0;
    return 0;
  }

  // ------------------------------------------------ solid block power
  blockStrong(p) {
    let m = 0;
    for (let d = 0; d < 6; d++) m = Math.max(m, this.emit(add(p, OPP[d]), d, true));
    return m;
  }
  blockWeak(p) {
    if (!this.legacy && !this.solid(p)) return 0; // fix 1: only conductive blocks can be powered
    let m = this.blockStrong(p);
    for (let d = 0; d < 6; d++) {
      const q = add(p, d);
      if (this.kind(q) === 'redstone_wire' && this.dustPoints(q, OPP[d])) m = Math.max(m, this.dust.get(q) ?? 0);
    }
    return m;
  }

  // ------------------------------------------------ dust
  connects(w, d) {
    const q = add(w, d), k = this.kind(q);
    if (k === 'redstone_wire') return true;
    if (k === 'torch' || k === 'lever' || k === 'button' || k === 'redstone_block' || k === 'comparator' || k === 'target') return true;
    if (k === 'observer') return this.legacy || d === this.facing(q); // Java: only at its output side
    if (k === 'repeater') return d === this.diodeInDir(q) || d === this.diodeOutDir(q);
    if (k === 'air' || !this.solid(q)) {
      if (this.kind(add(q, DOWN)) === 'redstone_wire') return true;
    }
    if (!this.solid(add(w, UP)) && this.kind(add(q, UP)) === 'redstone_wire') return true;
    return false;
  }
  dustDirs(w) {
    let c = this._dd.get(w);
    if (c) return c;
    c = HORIZ.filter((d) => this.connects(w, d));
    if (c.length === 1) c.push(OPP[c[0]]);
    if (c.length === 0) c = HORIZ.slice();
    this._dd.set(w, c);
    return c;
  }
  dustPoints(w, d) { return d === DOWN || this.dustDirs(w).includes(d); }
  dustNeighbours(w) {
    let out = this._dn.get(w);
    if (out) return out;
    out = [];
    for (const d of HORIZ) {
      const q = add(w, d);
      if (this.kind(q) === 'redstone_wire') out.push(q);
      if (!this.solid(q) && this.kind(add(q, DOWN)) === 'redstone_wire') out.push(add(q, DOWN));
      if (!this.solid(add(w, UP)) && this.kind(add(q, UP)) === 'redstone_wire') out.push(add(q, UP));
    }
    this._dn.set(w, out);
    return out;
  }
  dustSource(w) {
    let m = 0;
    for (let d = 0; d < 6; d++) {
      const q = add(w, d), k = this.kind(q);
      if (EMITTERS.has(k)) m = Math.max(m, this.emit(q, OPP[d]));
      else if (this.solid(q)) m = Math.max(m, this.blockStrong(q));
    }
    return m;
  }
  solveDust() {
    const lvl = new Map();
    for (const w of this.wires) lvl.set(w, this.dustSource(w));
    let changed = true;
    while (changed) {
      changed = false;
      for (const w of this.wires) {
        let best = lvl.get(w);
        for (const n of this.dustNeighbours(w)) {
          // Java (MC-3311): dust on a transparent block can't pass power DOWN to lower dust
          if (!lvl.has(n)) continue;
          const nk = unpackY(n), wk = unpackY(w);
          if (nk > wk && this.transparent(add(n, DOWN))) continue;
          const v = lvl.get(n) - 1;
          if (v > best) best = v;
        }
        if (best > lvl.get(w)) { lvl.set(w, best); changed = true; }
      }
    }
    this.dust = lvl;
  }

  // ------------------------------------------------ inputs
  powerFrom(q, toward) {
    const k = this.kind(q);
    // sim.py: `dust_points(...) or True` — dust always delivers its level regardless of direction.
    if (k === 'redstone_wire') return this.dust.get(q) ?? 0;
    if (EMITTERS.has(k)) return this.emit(q, toward);
    if (this.solid(q)) return this.blockWeak(q);
    return 0;
  }
  diodeRear(p) {
    const d = this.diodeInDir(p), q = add(p, d);
    if (this.kind(p) === 'comparator') {
      if (this.kind(q) === 'bulb') return this.props(q).lit === 'true' ? 15 : 0;
      const qp = this.props(q);
      if (qp.fill !== undefined) return parseInt(qp.fill, 10);
      let cs = this.containerSignal(q);
      if (cs !== null) return cs;
      const r = this.powerFrom(q, OPP[d]);
      // Java: through a solid block, a container behind it replaces the block's power when that power < 15
      if (r < 15 && this.solid(q)) {
        cs = this.containerSignal(add(q, d));
        if (cs !== null) return cs;
      }
      return r;
    }
    return this.powerFrom(q, OPP[d]);
  }
  containerSignal(q) {
    const n = this.name(q), pr = this.props(q);
    if (Object.hasOwn(CONTAINER_SLOTS, n)) {
      const items = this.entities.get(q)?.Items ?? [];
      if (!items.length) return 0;
      const ms = this.legacy ? maxStackPython : maxStack;
      let sum = 0;
      for (const it of items) sum += Number(it.count ?? it.Count ?? 1) / ms(it.id ?? '');
      const full = sum / CONTAINER_SLOTS[n];
      return Math.min(15, Math.trunc(1 + full * 14));
    }
    if (n === 'water_cauldron' || n === 'powder_snow_cauldron') return parseInt(pr.level ?? 0, 10);
    if (n === 'cauldron') return 0;
    if (n === 'composter') return parseInt(pr.level ?? 0, 10);
    if (n === 'cake') return 14 - 2 * parseInt(pr.bites ?? 0, 10);
    return null;
  }
  diodeSide(p, diodesOnly = false) {
    let m = 0;
    const ind = this.diodeInDir(p);
    for (const d of HORIZ) {
      if (d === ind || d === OPP[ind]) continue;
      const q = add(p, d), k = this.kind(q);
      if (k === 'repeater' || k === 'comparator' || (!diodesOnly && (k === 'redstone_wire' || k === 'redstone_block'))) {
        m = Math.max(m, this.powerFrom(q, OPP[d]));
      }
    }
    return m;
  }
  poweredAny(p) {
    for (let d = 0; d < 6; d++) {
      const q = add(p, d), k = this.kind(q);
      if (k === 'redstone_wire') {
        if (this.dustPoints(q, OPP[d]) && (this.dust.get(q) ?? 0) > 0) return true;
      } else if (this.powerFrom(q, OPP[d]) > 0) return true;
    }
    return false;
  }

  // ------------------------------------------------ main loop
  settle() {
    for (let i = 0; i < 20; i++) {
      this.solveDust();
      let changed = false;
      for (const p of this.lampsAndBulbs) {
        const { kind, props: pr } = this.b.get(p);
        if (kind === 'bulb') {
          const pw = this.poweredAny(p);
          if (pw && !(this.bulbPrev.get(p) ?? false)) { pr.lit = pr.lit === 'true' ? 'false' : 'true'; changed = true; }
          this.bulbPrev.set(p, pw); pr.powered = String(pw);
        } else {
          const lit = String(this.poweredAny(p));
          if (pr.lit !== lit) { pr.lit = lit; changed = true; }
        }
      }
      if (!changed) break;
    }
    for (const p of this.noteBlocks) this.props(p).powered = String(this.poweredAny(p));
    this._observe();
    this.schedule();
  }

  /** Observers: a change in the watched block starts a 2 gt pulse 2 gt later, unless one is already under way. */
  _observe() {
    for (const p of this.observers) {
      const now = this._watched(p);
      if (now === this.seen.get(p)) continue;
      this.seen.set(p, now);
      if (!this.pending.has(p)) this.pending.set(p, [this.t + 2, 'true']);
    }
  }

  schedule() {
    for (const p of this.scheduled) {
      const { kind, props: pr } = this.b.get(p);
      if (kind === 'torch') {
        const a = this.torchAttached(p);
        const want = this.powerFrom(a, ANY) > 0 || this.blockWeak(a) > 0 ? 'false' : 'true';
        this._sched(p, 2, want, pr.lit);
      } else if (kind === 'repeater') {
        pr.locked = String(this.diodeSide(p, true) > 0);
        if (pr.locked === 'true') continue;
        const want = this.diodeRear(p) > 0 ? 'true' : 'false';
        // Java: once a repeater has scheduled turning on, it turns on even if the input drops first
        if (want === 'false' && pr.powered === 'false' && this.pending.get(p)?.[1] === 'true') continue;
        this._sched(p, 2 * parseInt(pr.delay ?? 1, 10), want, pr.powered);
      } else {
        const r = this.diodeRear(p), s = this.diodeSide(p);
        const out = pr.mode === 'subtract' ? Math.max(r - s, 0) : (r >= s ? r : 0);
        this._sched(p, 2, out, Number(pr._out ?? 0));
      }
    }
  }

  _sched(p, delay, want, cur) {
    if (want === cur) { this.pending.delete(p); return; }
    const pe = this.pending.get(p);
    if (pe && pe[1] === want) return;
    this.pending.set(p, [this.t + delay, want]);
  }

  /** Operate a button or lever, or right-click a note block (the only interactions the viewer allows). Returns false for other blocks. */
  press(p) {
    const b = this.b.get(p);
    if (!b) return false;
    if (b.kind === 'button') {
      b.props.powered = 'true';
      this.buttonRelease.set(p, this.t + buttonTicks(b.name, this.legacy));
    } else if (b.kind === 'lever') {
      b.props.powered = b.props.powered === 'true' ? 'false' : 'true';
    } else if (b.kind === 'note_block' && !this.legacy) {
      b.props.note = String((Number(b.props.note ?? 0) + 1) % 25);
    } else return false;
    this.settle();
    return true;
  }

  tick(n = 1) {
    for (let i = 0; i < n; i++) {
      this.t += 1;
      for (const [p, rt] of [...this.buttonRelease]) {
        if (rt <= this.t) { this.props(p).powered = 'false'; this.buttonRelease.delete(p); }
      }
      for (const [p, [due, val]] of [...this.pending]) {
        if (due > this.t) continue;
        const { kind, props: pr } = this.b.get(p);
        if (kind === 'torch') pr.lit = val;
        else if (kind === 'observer') {
          pr.powered = val;
          if (val === 'true') { this.pending.set(p, [this.t + 2, 'false']); continue; }
        }
        else if (kind === 'repeater') {
          if (!this.legacy && pr.locked === 'true') {   // fix 2: a locked repeater ignores its scheduled tick
            this.pending.delete(p);
            continue;
          }
          pr.powered = val;
          if (val === 'true' && this.diodeRear(p) === 0 && pr.locked !== 'true') {
            this.pending.set(p, [this.t + 2 * parseInt(pr.delay ?? 1, 10), 'false']); // short pulse -> stretched
            continue;
          }
        } else if (kind === 'comparator') { pr._out = val; pr.powered = String(val > 0); }
        if (this.pending.get(p)?.[0] === due) this.pending.delete(p);
      }
      this.settle();
    }
  }

  get stable() { return this.pending.size === 0 && this.buttonRelease.size === 0; }

  /** Tick until nothing is scheduled or maxTicks pass. Returns ticks run (maxTicks reached means not stable). */
  runUntilStable(maxTicks = 400) {
    for (let i = 0; i < maxTicks; i++) {
      if (this.stable) return i;
      this.tick();
    }
    return maxTicks;
  }

  // ------------------------------------------------ snapshots (used by timeline.js)
  /** Complete mutable state: block states, scheduled ticks (in order), button timers, dust, bulb edges. */
  snapshot() {
    const dust = new Uint8Array(this.wires.length);
    this.wires.forEach((w, i) => { dust[i] = this.dust.get(w) ?? 0; });
    return {
      t: this.t,
      props: this.dynamic.map((k) => ({ ...this.b.get(k).props })),
      pending: [...this.pending].map(([k, [d, v]]) => [k, d, v]),
      buttons: [...this.buttonRelease],
      dust,
      bulbPrev: [...this.bulbPrev],
      seen: [...this.seen],
    };
  }
  restore(s) {
    this.t = s.t;
    this.dynamic.forEach((k, i) => { this.b.get(k).props = { ...s.props[i] }; });
    this.pending = new Map(s.pending.map(([k, d, v]) => [k, [d, v]]));
    this.buttonRelease = new Map(s.buttons);
    this.dust = new Map(this.wires.map((w, i) => [w, s.dust[i]]));
    this.bulbPrev = new Map(s.bulbPrev);
    this.seen = new Map(s.seen);
  }
  /** Cheap per-tick fingerprint of visible state, for change detection. */
  visibleState() {
    const out = new Int16Array(this.dynamic.length + this.wires.length);
    this.dynamic.forEach((k, i) => {
      const pr = this.b.get(k).props;
      out[i] = (pr.lit === 'true') | ((pr.powered === 'true') << 1) | ((pr.locked === 'true') << 2) | (Number(pr._out ?? pr.note ?? 0) << 3);
    });
    const n = this.dynamic.length;
    this.wires.forEach((w, i) => { out[n + i] = this.dust.get(w) ?? 0; });
    return out;
  }
  /** Keys whose visible state differs between two visibleState() arrays. */
  changedKeys(a, b) {
    const keys = [];
    const n = this.dynamic.length;
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) keys.push(i < n ? this.dynamic[i] : this.wires[i - n]);
    return keys;
  }

  // ------------------------------------------------ inspection helpers
  at(x, y, z) { return packPos(x, y, z); }
  /** Signal strength shown by the inspector for a block (dust level, diode output, or power into a solid block). */
  signalAt(p) {
    const b = this.b.get(p);
    if (!b) return 0;
    if (b.kind === 'redstone_wire') return this.dust.get(p) ?? 0;
    if (b.kind === 'comparator') return Number(b.props._out ?? 0);
    if (b.kind === 'repeater') return b.props.powered === 'true' ? 15 : 0;
    if (b.kind === 'torch') return b.props.lit === 'true' ? 15 : 0;
    if (b.kind === 'observer' && !this.legacy) return b.props.powered === 'true' ? 15 : 0;
    if (b.kind === 'lever' || b.kind === 'button') return b.props.powered === 'true' ? 15 : 0;
    if (b.kind === 'redstone_block') return 15;
    if (b.solid) return this.blockWeak(p);
    return 0;
  }
}

function unpackY(k) { return Math.floor(k / S) % S; }

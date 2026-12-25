// timeline.js — playback, stepping, speed control and deterministic rewind for a Sim.
//
// History model: the simulation is deterministic given its state and the inputs (button/lever
// presses), so the timeline stores
//   • a keyframe (full Sim snapshot, including scheduled ticks and button timers) every
//     `keyframeInterval` ticks, and
//   • every input with the tick at which it happened, in order.
// Seeking restores the nearest keyframe at or before the target and replays inputs and ticks.
// Only the last `bufferTicks` ticks are retained (memory stays bounded); older history is dropped
// and the earliest reachable tick moves forward.
//
// An input made while rewound discards the "future" after that point, like an editor's undo.
//
// No DOM dependency: the play loop takes an injectable clock so it runs in Node tests and browsers.

export const MIN_TPS = 0.25;
export const MAX_TPS = 20;

export class Timeline {
  /**
   * @param {import('./sim.js').Sim} sim
   * @param {{bufferTicks?: number, keyframeInterval?: number, clock?: {now(): number, schedule(fn: Function): any, cancel(h: any): void}}} opts
   */
  constructor(sim, { bufferTicks = 4000, keyframeInterval = 20, clock = defaultClock() } = {}) {
    if (!(bufferTicks >= keyframeInterval && keyframeInterval >= 1)) throw new Error('bufferTicks must be >= keyframeInterval >= 1');
    this.sim = sim;
    this.bufferTicks = bufferTicks;
    this.keyframeInterval = keyframeInterval;
    this.clock = clock;
    this.keyframes = [sim.snapshot()];   // ascending by t
    this.inputs = [];                    // [{t, pos}] ascending by t, then by order made
    this.head = sim.t;                   // furthest tick ever reached on the current branch
    this.tps = MAX_TPS;
    this.playing = false;
    this._handle = null;
    this._acc = 0;
    this._last = 0;
    this._listeners = new Set();
    this._visible = sim.visibleState();
  }

  get t() { return this.sim.t; }
  /** Earliest tick that can still be reached by rewinding. */
  get start() { return this.keyframes[0].t; }

  /** Listen for changes: fn({t, changed: posKeys[], reason}). Returns an unsubscribe function. */
  onChange(fn) { this._listeners.add(fn); return () => this._listeners.delete(fn); }

  _emit(reason, forceAll = false) {
    const vis = this.sim.visibleState();
    const changed = forceAll ? null : this.sim.changedKeys(this._visible, vis);
    this._visible = vis;
    for (const fn of this._listeners) fn({ t: this.sim.t, changed, reason });
  }

  // ---------------------------------------------------------------- inputs
  /** Operate a button or lever at the current tick. Returns false if the block isn't operable. */
  press(pos) {
    const b = this.sim.b.get(pos);
    if (!b || !['button', 'lever', 'note_block'].includes(b.kind)) return false;
    this._truncateFuture();
    this.sim.press(pos);
    this.inputs.push({ t: this.sim.t, pos });
    this._emit('input');
    return true;
  }

  /** Discard history after the current tick (called before a new input on a rewound timeline). */
  _truncateFuture() {
    const t = this.sim.t;
    if (this.head === t) return;
    // State "at tick t" means after tick t and after every input recorded at t, so those inputs stay.
    this.keyframes = this.keyframes.filter((k) => k.t <= t);
    this.inputs = this.inputs.filter((e) => e.t <= t);
    this.head = t;
  }

  // ---------------------------------------------------------------- stepping
  _trim() {
    const floor = this.head - this.bufferTicks;
    while (this.keyframes.length > 1 && this.keyframes[1].t <= floor) this.keyframes.shift();
    const first = this.keyframes[0].t;
    while (this.inputs.length && this.inputs[0].t < first) this.inputs.shift();
  }

  /** Advance n game ticks (default 1). */
  step(n = 1) {
    for (let i = 0; i < n; i++) this._stepOne();
    this._emit('step');
  }

  _stepOne() {
    // When rewound, stepping forward replays the recorded branch exactly.
    if (this.sim.t < this.head) {
      this.sim.tick();
      this._applyRecorded(this.sim.t);
    } else {
      this.sim.tick();
      const t = this.sim.t;
      this.head = t;
      if (t % this.keyframeInterval === 0) this.keyframes.push(this.sim.snapshot());
      this._trim();
    }
  }

  _applyRecorded(t) {
    for (const e of this.inputs) if (e.t === t) this.sim.press(e.pos);
  }

  /** Go back n ticks (default 1). */
  stepBack(n = 1) { this.seek(this.sim.t - n); }

  /**
   * Jump to tick t within [start, head]. Restores the nearest keyframe and replays inputs.
   * Returns the tick actually reached (clamped).
   */
  seek(t) {
    const target = Math.max(this.start, Math.min(this.head, Math.round(t)));
    let kf = this.keyframes[0];
    for (const k of this.keyframes) { if (k.t <= target) kf = k; else break; }
    // Fast path: already at the target or moving forward from a closer point.
    if (!(this.sim.t <= target && this.sim.t >= kf.t)) {
      this.sim.restore(kf);
      this._applyRecorded(kf.t); // keyframes are taken right after a tick, before that tick's inputs
    }
    while (this.sim.t < target) {
      this.sim.tick();
      this._applyRecorded(this.sim.t);
    }
    this._emit('seek', true);
    return target;
  }

  /**
   * Run until the simulation has nothing scheduled, up to maxTicks and maxMs.
   * Returns {ticks, stable, reason}.
   */
  runUntilStable({ maxTicks = 4000, maxMs = 2000 } = {}) {
    const t0 = this.clock.now();
    let ticks = 0;
    while (!this.sim.stable && ticks < maxTicks) {
      this._stepOne();
      ticks++;
      if ((ticks & 15) === 0 && this.clock.now() - t0 > maxMs) break;
    }
    this._emit('run');
    const stable = this.sim.stable;
    return { ticks, stable, reason: stable ? 'stable' : ticks >= maxTicks ? 'tick-cap' : 'time-cap' };
  }

  // ---------------------------------------------------------------- real-time playback
  setSpeed(tps) {
    if (!Number.isFinite(tps)) throw new Error('TPS must be a number');
    this.tps = Math.min(MAX_TPS, Math.max(MIN_TPS, tps));
    return this.tps;
  }

  play() {
    if (this.playing) return;
    this.playing = true;
    this._acc = 0;
    this._last = this.clock.now();
    const frame = () => {
      if (!this.playing) return;
      const now = this.clock.now();
      this._acc += ((now - this._last) / 1000) * this.tps;
      this._last = now;
      // Never try to catch up more than one second of ticks after a stall (e.g. a background tab).
      const n = Math.min(Math.floor(this._acc), Math.ceil(this.tps));
      this._acc = Math.min(this._acc - n, 1);
      if (n > 0) this.step(n);
      this._handle = this.clock.schedule(frame);
    };
    this._handle = this.clock.schedule(frame);
    this._emit('play');
  }

  pause() {
    if (!this.playing) return;
    this.playing = false;
    if (this._handle !== null) this.clock.cancel(this._handle);
    this._handle = null;
    this._emit('pause');
  }

  /** Approximate retained history size, for the UI's memory readout. */
  stats() {
    return { start: this.start, head: this.head, t: this.sim.t, keyframes: this.keyframes.length, inputs: this.inputs.length };
  }
}

function defaultClock() {
  const raf = typeof requestAnimationFrame === 'function';
  return {
    now: () => (typeof performance !== 'undefined' ? performance.now() : Date.now()),
    schedule: (fn) => (raf ? requestAnimationFrame(fn) : setTimeout(fn, 16)),
    cancel: (h) => (raf ? cancelAnimationFrame(h) : clearTimeout(h)),
  };
}

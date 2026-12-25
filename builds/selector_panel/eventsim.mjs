// A second, stricter event model for the same circuit, closer to how Java runs scheduled ticks:
//  - events due in the same game tick run one at a time, each seeing the previous one's result
//  - a component that already has a tick scheduled is not rescheduled, and reads its input when the tick runs
//  - order: 'java' = tick priorities (repeater/comparator before torch, switching off first), 'random' = shuffled
import { Sim } from '../../src/sim.js';
let seed = 7;
const rnd = (m) => { seed = (seed * 1103515245 + 12345) % 2147483648; return Math.floor(seed / 65536) % m; };
const OFFS = [-1, 1, 4096 * 4096, -4096 * 4096], OPP = [1, 0, 3, 2];
export class EventSim extends Sim {
  constructor(map, order) { super(map); this.order = order; }
  _sched(p, delay, want, cur) { if (!this.pending.has(p) && want !== cur) this.pending.set(p, [this.t + delay, want]); }
  _prio(p) {
    const b = this.b.get(p);
    if (b.kind !== 'repeater' && b.kind !== 'comparator') return 0;
    const f = this.b.get(p + OFFS[this.diodeOutDir(p)]);
    if (f && (f.kind === 'repeater' || f.kind === 'comparator') && f.props.facing !== ['north', 'south', 'east', 'west'][OPP[['north', 'south', 'east', 'west'].indexOf(b.props.facing)]]) return b.kind === 'repeater' ? -3 : -1;
    return b.kind === 'repeater' ? (b.props.powered === 'true' ? -2 : -1) : 0;
  }
  tick(n = 1) {
    for (let i = 0; i < n; i++) {
      this.t++;
      const due = [...this.pending].filter(([, [d]]) => d <= this.t).map(([p]) => p);
      if (this.order === 'random') for (let k = due.length - 1; k > 0; k--) { const j = rnd(k + 1); [due[k], due[j]] = [due[j], due[k]]; }
      else { const pr = new Map(due.map((p) => [p, this._prio(p)])); due.sort((a, b) => pr.get(a) - pr.get(b)); }
      for (const p of due) {
        this.pending.delete(p);
        const { kind, props: pr } = this.b.get(p);
        if (kind === 'torch') { const a = this.torchAttached(p); pr.lit = String(!(this.powerFrom(a, -1) > 0 || this.blockWeak(a) > 0)); }
        else if (kind === 'observer') { pr.powered = String(pr.powered !== 'true'); if (pr.powered === 'true') this.pending.set(p, [this.t + 2, 'false']); }
        else if (kind === 'repeater') {
          if (this.diodeSide(p, true) > 0) continue;
          const on = this.diodeRear(p) > 0;
          if (pr.powered === 'true') { if (!on) pr.powered = 'false'; }
          else { pr.powered = 'true'; if (!on) this.pending.set(p, [this.t + 2 * pr.delay, 'false']); }
        } else if (kind === 'comparator') {
          const r = this.diodeRear(p), s = this.diodeSide(p);
          pr._out = pr.mode === 'subtract' ? Math.max(r - s, 0) : (r >= s ? r : 0); pr.powered = String(pr._out > 0);
        }
        this.settle();
      }
    }
  }
}

// M3 acceptance: play/pause/step 1 gt, 0.25–20 TPS, run-until-stable with caps, 4,000-tick buffer,
// rewind to tick 37 and replay identical states, including scheduled events and input history.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Sim, packPos } from '../src/sim.js';
import { Timeline, MIN_TPS, MAX_TPS } from '../src/timeline.js';
import { stateString, loadMap } from './helpers/simtrace.mjs';
import { build } from './helpers/build.mjs';

const PAR = join(dirname(fileURLToPath(import.meta.url)), 'parity');
const pt = JSON.parse(readFileSync(join(PAR, 'sim', 'hex_counter_255.ports.json'), 'utf8'));
const P = (a) => packPos(...a);
const counter = async (opts) => {
  const sim = new Sim(await loadMap(PAR, 'hex_counter_255_v1.schem'));
  sim.runUntilStable(300);
  return new Timeline(sim, opts);
};
const value = (tl) => (tl.sim.dust.get(P(pt.lo)) ?? 0) + 16 * (tl.sim.dust.get(P(pt.hi)) ?? 0);

/** A press script spread over ticks, including presses mid-propagation and two inputs in one tick. */
const SCRIPT = { 0: ['plus'], 5: ['plus'], 12: ['minus', 'plus'], 30: ['plus'], 37: ['reset'], 41: ['plus'], 70: ['minus'] };

async function runScript(tl, ticks, record) {
  const t0 = tl.t;
  for (let t = tl.t; t < ticks; t++) {
    for (const b of SCRIPT[t - t0] ?? []) assert.ok(tl.press(P(pt.buttons[b])));
    record?.set(tl.t, stateString(tl.sim));
    tl.step();
  }
  record?.set(tl.t, stateString(tl.sim));
}

test('rewind to tick 37 and replay reproduces identical full states (incl. scheduled ticks)', async () => {
  const tl = await counter();
  const t0 = tl.t;
  const live = new Map();
  await runScript(tl, t0 + 120, live);
  assert.equal(tl.t, t0 + 120);
  const target = t0 + 37;
  assert.equal(tl.seek(target), target);
  assert.equal(stateString(tl.sim), live.get(target), 'state at tick 37 after rewind');
  for (let t = target; t < t0 + 120; t++) {
    tl.step();
    assert.equal(stateString(tl.sim), live.get(tl.t), `replayed tick ${tl.t}`);
  }
  // Random-access seeks in both directions land on the same states.
  for (const t of [100, 3, 64, 64, 119, 0, 45]) {
    tl.seek(t0 + t);
    assert.equal(stateString(tl.sim), live.get(t0 + t), `seek ${t}`);
  }
});

test('the states before rewinding include pending scheduled events (not just visible blocks)', async () => {
  const tl = await counter();
  tl.press(P(pt.buttons.plus));
  tl.step(3);
  assert.ok(tl.sim.pending.size > 0, 'something is scheduled mid-propagation');
  const s = stateString(tl.sim);
  tl.step(50); tl.seek(tl.t - 50);
  assert.equal(stateString(tl.sim), s);
});

test('step and stepBack move exactly one game tick', async () => {
  const tl = await counter();
  const t0 = tl.t;
  tl.press(P(pt.buttons.plus));
  tl.step(); assert.equal(tl.t, t0 + 1);
  tl.step(); tl.step(); assert.equal(tl.t, t0 + 3);
  tl.stepBack(); assert.equal(tl.t, t0 + 2);
  tl.stepBack(5); assert.equal(tl.t, t0, 'clamped at the start of history');
});

test('an input after rewinding discards the old future and starts a new branch', async () => {
  const tl = await counter();
  tl.press(P(pt.buttons.plus)); tl.runUntilStable(); tl.step(10);
  const idle = tl.t - 5;               // after the first count settled, before the second press
  tl.press(P(pt.buttons.plus)); tl.runUntilStable();
  assert.equal(value(tl), 2);
  tl.seek(idle);
  assert.equal(value(tl), 1);
  tl.press(P(pt.buttons.minus));       // new branch
  assert.equal(tl.head, tl.t, 'future discarded');
  tl.runUntilStable();
  assert.equal(value(tl), 0);
  tl.seek(0);
  tl.seek(tl.head);
  assert.equal(value(tl), 0, 'replay follows the new branch');
});

test('history is bounded to the last 4,000 ticks; earlier ticks are unreachable', async () => {
  const tl = await counter({ bufferTicks: 4000, keyframeInterval: 20 });
  const t0 = tl.t;
  for (let i = 0; i < 30; i++) { tl.press(P(pt.buttons.plus)); tl.step(200); }
  assert.equal(tl.head, t0 + 6000);
  assert.ok(tl.head - tl.start >= 4000 && tl.head - tl.start < 4000 + 20, `retains ~4000 ticks (${tl.head - tl.start})`);
  assert.ok(tl.keyframes.length <= 4000 / 20 + 2, `keyframes bounded (${tl.keyframes.length})`);
  assert.ok(tl.inputs.every((e) => e.t >= tl.start));
  const before = value(tl);
  assert.equal(tl.seek(t0), tl.start, 'seek before the buffer clamps to its start');
  tl.seek(tl.head);
  assert.equal(value(tl), before);
});

test('runUntilStable stops when stable, at the tick cap, or at the time cap', async () => {
  const tl = await counter();
  tl.press(P(pt.buttons.plus));
  const r = tl.runUntilStable();
  assert.equal(r.reason, 'stable'); assert.ok(r.stable); assert.equal(value(tl), 1);
  // A clock: torch on a block powered by its own output never settles.
  // A clock: a wall torch whose own output loops back through dust into its block never settles.
  const dust = [[2, 0, 0], [2, 0, 1], [2, 0, 2], [1, 0, 2], [0, 0, 2], [0, 0, 1]];
  const { map } = build([[0, 0, 0, 'stone'], [1, 0, 0, 'redstone_wall_torch[facing=east,lit=true]'],
    ...dust.map(([x, y, z]) => [x, y, z, 'redstone_wire']), ...dust.map(([x, , z]) => [x, -1, z, 'stone'])]);
  const osc = new Timeline(new Sim(map));
  const capped = osc.runUntilStable({ maxTicks: 50 });
  assert.equal(capped.reason, 'tick-cap'); assert.equal(capped.ticks, 50);
  let now = 0;
  const slow = new Timeline(new Sim(map), { clock: { now: () => (now += 10), schedule() {}, cancel() {} } });
  assert.equal(slow.runUntilStable({ maxTicks: 1e6, maxMs: 500 }).reason, 'time-cap');
});

test('play/pause runs at the chosen speed within 0.25–20 TPS', async () => {
  let now = 0; const queue = [];
  const clock = { now: () => now, schedule: (fn) => { queue.push(fn); return queue.length; }, cancel: () => { queue.length = 0; } };
  const tl = await counter({ clock });
  const frames = (ms, n) => { for (let i = 0; i < n; i++) { now += ms; const f = queue.shift(); f?.(); } };
  assert.equal(tl.setSpeed(100), MAX_TPS);
  assert.equal(tl.setSpeed(0), MIN_TPS);
  tl.setSpeed(20);
  const t0 = tl.t;
  tl.play(); frames(50, 40);           // 2 s of 50 ms frames
  assert.equal(tl.t - t0, 40, '20 TPS for 2 s = 40 gt');
  tl.setSpeed(0.25);
  const t1 = tl.t; frames(100, 80);    // 8 s
  assert.equal(tl.t - t1, 2, '0.25 TPS for 8 s = 2 gt');
  tl.pause();
  const t2 = tl.t; frames(50, 20);
  assert.equal(tl.t, t2, 'paused');
  tl.setSpeed(20); tl.play();
  frames(60000, 1); frames(50, 1);     // a one-minute stall catches up at most ~1 s of ticks
  assert.ok(tl.t - t2 <= 22, `bounded catch-up (${tl.t - t2})`);
});

test('change events list only the blocks whose visible state changed', async () => {
  const tl = await counter();
  const events = [];
  tl.onChange((e) => events.push(e));
  tl.step();                                   // idle tick: nothing changes
  assert.deepEqual(events.at(-1).changed, []);
  tl.press(P(pt.buttons.plus));
  assert.ok(events.at(-1).changed.includes(P(pt.buttons.plus)));
  tl.seek(0);
  assert.equal(events.at(-1).changed, null, 'a seek asks for a full refresh');
});

test('press refuses anything but buttons and levers', async () => {
  const tl = await counter();
  const stone = [...tl.sim.b].find(([, b]) => b.solid)[0];
  assert.equal(tl.press(stone), false);
  assert.equal(tl.inputs.length, 0);
});

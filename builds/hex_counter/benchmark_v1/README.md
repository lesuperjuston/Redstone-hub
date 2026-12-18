# Hex counter V1: frozen engineering benchmark

Frozen 2026-12-18 at J's request. V1 is the reference for measuring the standalone autorouter and
transmission library (placement, routing success, compactness, transmission speed, automatic timing
sync). **Do not edit anything listed here.** New work goes in new folders; V2 must beat these numbers
with the same behaviour tests.

- Git tag: `hex-counter-v1-benchmark` (branch `claude/project-thread-uvenyz`)
- Delivered machine: commit f1f9769; archive commit = the tagged commit
- Copy outside git: `/mnt/project-files/hex-counter/v1/` (schematic, router copy, log, shots, tarball of the tag)

## What is frozen

| Item | Path (repo) |
|---|---|
| Final schematic (Sponge v3, DataVersion 4189, 178 x 9 x 115) | `asm/v1.schem` (+ `v1.json` probe map, `v1.pkl` full router state) |
| Datapath fixture (open loop, routed) | `asm/dpA.schem`, `dpA.json`, `dpA.pkl` (input to `final.py`) |
| Router source | `asm/route.py`, `asm/cells.py`, `asm/dp.py`, `asm/final.py`; description `asm/ROUTER.md` |
| Tested logic cells + their benches | `bench/*.py` (+ `run_*.mjs`); cell outputs `bench/*.schem` |
| Placement helpers | `parts.py`, `grid.py` |
| Test harness | `harness.mjs` |
| Simulator | `src/sim.js`, `src/formats.js` at the tagged commit (sim.js last changed in 219dcd9) |
| Behaviour tests | `asm/run_dp.mjs` (20,480 cases), `asm/run_counter.mjs` (full machine) |
| Measurement probes | `benchmark_v1/probes/` (see below) |
| Problem layouts | `benchmark_v1/problem_layouts/` + the hub/carry cases in `asm/ROUTER.md` |
| Wiring difficulties log (16 entries) | `asm/wiring_difficulties_log.md` |
| Report (timings in rt/gt, patterns, limits) | https://claude.ai/artifact/R8LZfqhfXeTsHaJCb4phHK |

## Environment
Node v22.23.5, Python 3.13.18 (only the standard library + repo modules), Linux container.
Rebuilding cells that embed the archive halver (`parts.py`, HEX004) needs a sparse checkout of
mattbatwings/Logical-Redstone-Archive at /tmp/lra (commit 8938b32 checked by the router thread).
`final.py` from `dpA.pkl` rebuilds `v1.schem` block-identical.
1 rt = 2 gt = 0.1 s. The simulator is not vanilla- or MCHPRS-verified; V1 has only been tested in it.

## Reproduce
From `builds/hex_counter/asm/`:

```
# 1. rebuild the final machine from the frozen datapath fixture (seed 1 succeeds)
SRC=dpA CX=24 CZ=-40 SETTLE_E=13 SETTLE_N=62 S0=0 S1=12 OUT=v1 python3 final.py
# 2. datapath, all 20,480 cases (open loop)            -> prints OK
node run_dp.mjs dpA.schem
# 3. full machine (about 15 min at RN=60)               -> "counter OK"
RN=60 node run_counter.mjs v1.schem
```

Probes (from `benchmark_v1/probes/`, all read `../../asm/v1.schem`):

| Script | What it measures | V1 result |
|---|---|---|
| `osc.mjs` | anything still ticking after settle (start-up oscillation) | prints nothing |
| `t6.mjs` | every control endpoint at idle (`endpoints.txt`, schematic coords) | all 10 powered (1-12) |
| `OPS=add,sub,dbl,half t5.mjs` | per-hub timestamps (rt after press): D valid, write window, Q change | see table |
| `t7.mjs` | RESET+each op, presses during the settle hold | all reset / ignored |
| `quiet.mjs` | press -> last datapath change; N-change settle | 212 rt; 233 rt |
| `slice.mjs file x0 x1 z0 z1 y0 y1` | text dump of a region (debugging) | |

Per-endpoint timestamps (rt after press, from `t5.mjs`):

| Hub | add D | sub D | dbl D | half D | write | Q visible | gates close |
|---|---|---|---|---|---|---|---|
| low | 18 | 19 | 29 | 23 | 35-37 | 38 | 43+ |
| high | 20 | 32 | 19 | (no change) | 34-36 | 37 | 44+ |

Fixture input states: all five levers off; N = white wool at schematic (0,2,90) driven by the harness
`fill('n', v)`; settle-hold torches stored TA lit=false, TB lit=true.

## Baseline metrics to beat

| Metric | V1 |
|---|---|
| Press -> value visible | 38-39 rt |
| Press -> next press accepted | 262 rt (needed ~255) |
| Datapath quiet after press (closed loop, worst seen) | 212 rt (174 rt after Q changes) |
| N setup before press | up to 233 rt |
| Max control-wire skew into one latch | 14 rt (needed 13 rt manual padding) |
| Volume / blocks | 178 x 9 x 115 / 7,320 |
| Comparators / repeaters | 1,274 / 307 (+ final-step additions) |
| Longest control wire | 220 blocks (sub -> high hub) |
| Manual interventions after routing | 4 (write retime, RESET-priority wiring, second BLK feed, settle latch states) |
| Router bugs found during assembly | 5 (log entries 2, 8, 9, 12, 16) |

## Problem layouts
- `problem_layouts/dr1.*`, `ds1.*`: compact-layout attempts (hubs 46 apart, carry/flags close). They
  failed: routes took other routes' endpoint cells and layer-3 digital chains had no real source
  (about 5,100 of 20,480 cases wrong). Reproduce with `dp.py` LAYOUT=2. Its run_dp settle figure was
  112 gt against 235 gt for dpA (that figure only watches the gated hub outputs, so use it to compare
  layouts, not as a settle bound).
- Hub control inputs, carry escapes, alternating hex pins, crossing drop staircases, Q fan-out:
  described in `asm/ROUTER.md` and the log; all present in `v1.schem`.

Note: `route.py` was fixed during assembly after `dpA` was routed. Re-running
`LAYOUT=1 S0=4 S1=5 python3 dp.py` today leaves 3 digital nets unrouted (cA, NcD, cD), so the committed
`dpA.pkl` is the fixture of record. That gap is itself a benchmark case: the new router should route it.

## Settling measurements: previous vs corrected (recorded 2026-12-18)

Canonical V1 benchmark = commit **b2e9015**. Later commits only add documentation.

| Quantity | Previously reported | Corrected | How it was measured |
|---|---|---|---|
| "Worst settle over all 20,480 cases" | 235 rt | **235 gt (117.5 rt), and not a settle bound** | `run_dp.mjs` (open loop, exhaustive). Its `timed()` counts game ticks and watches only `hL.db`, `hH.db`, `hL.Q`, `hH.Q`. The gates are closed while Q/N change, so `db` stays 0 and Q is a wool source. The 20,480 run proves the answers are right; it does **not** measure how long the precomputed candidates take to settle. |
| Datapath quiet after a press | (not reported) | **212 rt** (424 gt) worst seen | `probes/quiet.mjs`, full machine (closed loop): last tick any block at z >= 42 changed. Worst over a 23-op set of hard transitions; the 84-op `run_counter` sequence agrees. Observed, not exhaustive. |
| Candidates stable after the stored value changes | 235 rt (from the row above) | **174 rt** worst seen | 212 rt minus the value change at 38 rt. Observed, not exhaustive. |
| N setup (N change -> ready to press) | 233 rt | 233 rt (466 gt), unchanged | `run_counter.mjs` worst `settle()` after `fill('n')` (gt / 2). Observed over the test sequence. |

**No exhaustive worst-case settling figure exists for V1.** Getting one would mean a closed-loop timing run over every (value, n, op) transition, watching the candidate inputs at both hubs. V2 should measure it that way.

### How the BUSY margins were calculated
- BUSY (settle hold) ends at **262 rt** after the press. The next press's gates open at the hubs **18 rt** after that press (earliest gate: add, low hub). Its write samples D **34-37 rt** after it.
- So candidates must be stable by 262 + 18 = **280 rt** after the first press.
- **Measured case:** candidates stable at 212 rt. BUSY needed = 212 - 18 = 194 rt. Margin = 262 - 194 = **68 rt**.
- **Conservative case (the "9 rt"):** assume a value change can take as long as the slowest N change (233 rt) and starts when the value appears (38 rt). Stable at 38 + 233 = 271 rt. BUSY needed = 271 - 18 = 253 rt. Margin = 262 - 253 = **9 rt** before the next gate opens, plus 16 rt more before the next write samples D (34 - 18).
- The earlier 7 rt figure used the wrong 235 "rt": 38 + 235 - 18 = 255 rt needed, 262 - 255 = 7 rt.

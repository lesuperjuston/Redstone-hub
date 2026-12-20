# rsroute: standalone redstone autorouter + transmission library

General-purpose router for computational redstone (hex counter V2, Yacht Dice, later builds). Its first
integration test will be the V2 hex counter. V1 is frozen as the benchmark (`bench/v1/`, canonical
commit b2e9015).

## Layout

| Path | What |
|---|---|
| `rsroute/blocks.py` | block-state parsing, the same solid/transparent classification as `src/sim.js` |
| `rsroute/world.py` | unified 3D resource model: owners, sinks/sources, reservations, refcounted shared supports, snapshot/restore, **one electrical rule check** used for routed, fixed and hand-placed pieces, plus an independent lint |
| `rsroute/macros.py` | transmission macros (the only moves the router makes) |
| `rsroute/router.py` | timing-aware A* over macros, multi-sink trees, transactional negotiated rip-up |
| `rsroute/fixture.py` | test cells (drivable sources, probed sinks) + Sponge schematic export |
| `qualify/route_check.mjs` | simulator check of any routed schematic: exact values, 256 transitions, isolation, rise/fall latency, 2 rt pulses |
| `qualify/benches.py`, `qualify/qualify.py` | macro qualification benches -> `qualify/results.json` |
| `fixtures/suite.py` | router regression fixtures (synthetic V1 problem cases) |
| `bench/v1/freeze.py` | V1 freeze manifest, scratch rebuild, datapath reproduction |
| `bench/v1/regress_dpA.py` | R01: the 3 V1 nets the frozen router no longer routes, routed by rsroute inside the V1 layout |

## Electrical model (world.py)

Every block has an owner (net, `cell:<id>`, or inert glass). `edges_from(p)` lists what a block can
power or feed, following sim.js: dust (exact shape: it only points where sim.js says, other sides are
"potential" edges that still count as interference), diodes (front), torches, levers, redstone blocks,
strongly powered blocks (feed dust), any powered block (feeds diode rears, attached torches, lamps).

* Between owners, a power edge is legal only from a net into its declared sink, from a declared source
  into its net, or weak power into a fixed cell block nothing reads.
* Inside a net, only edges a macro declared are legal (no feedback that could latch an old value),
  except a compare-mode comparator's side fed by its own net.
* A placement may not remove an existing intended edge (cut dust step, changed dust shape).
* Supports are refcounted: removing one net never removes a support another net stands on.

## Macros

| ID | Kind | Geometry | Delay | Status |
|---|---|---|---|---|
| H01 | hex | comparator + pad | 1 rt / 2 blocks | qualified (sim) |
| H01c | hex | comparator + comparator + pad (odd step, parity change) | 2 rt / 3 blocks | qualified (sim) |
| H02a | hex | S pad -> dust -> pad (straight or 90 deg) | 0 rt | qualified (sim) |
| H02b / H02c | hex | dust on top of pad -> pad one level up / dust beside pad onto a pad one level down | 0 rt | qualified (sim) |
| H02 = H02a + H01 | hex | pad, dust, pad, comparator: 4 blocks per rt (J's four-block pitch) | 1 rt / 4 blocks | qualified (sim) |
| H01t / H02t | hex | terminal comparator / dust into an existing sink pin | 1 / 0 rt | used in every fixture |
| D01 | digital | dust step, same level / up / down (pad variants so staircases can descend) | 0 | qualified (sim) |
| D01r | digital | delay-1 repeater + dust (straight only) | 1 rt | qualified (sim), 2 rt pulses pass |
| D03 | digital | repeater -> strong block -> dust under it (V1 dig3 drop) | 1 rt | used in V1 regression |

Qualification = every rotation, turns, level changes, branch load (3 branches), parallel lanes, all 16
values and all 256 directed transitions; measured latency equals the router's prediction. Parallel
hex lanes need a 2-block pitch (1 is rejected by the checker). All of this is **simulator only**
(src/sim.js); vanilla and MCHPRS are not verified yet.

Not yet in the library: H03 analog repeater wire (long straight runs), H04/H05 V1 bridge and layer-3
drop as named macros, R03 range-compensated dust, binary crossings.

## Run

```
python3 -I autorouter/fixtures/suite.py [names]          # route fixtures -> fixtures/out/*.schem + .route.json
node autorouter/qualify/route_check.mjs autorouter/fixtures/out/<name>.schem [--all-pairs]
python3 -I autorouter/qualify/qualify.py                 # macro qualification -> qualify/results.json
python3 -I autorouter/bench/v1/freeze.py check|rebuild   # V1 untouched / rebuilds block-identical
python3 -I autorouter/bench/v1/regress_dpA.py            # R01, then run_dp.mjs on the scratch dpR.schem
```

## Known limits (next work)

* Speed: the congestion fixture takes ~13 min and the V1 regression ~2-10 min (Python, exact electrical
  check per move). Next: cache edge sets, cheaper prechecks, smarter displacement.
* No automatic timing alignment yet: arrival times per sink are exact and reported, but write/gate
  padding (V1 log 14) is not inserted automatically.
* Placement is still manual; the router only wires.

## Since V0.1 (checkpoint: releases/v0.1)

* **MCHPRS qualification** (`mchprs/`): every bench and fixture also runs on MCHPRS's base engine, redpiler
  and redpiler optimized. See mchprs/README.md.
* **H03 analog repeater wire** (`rsroute/h03.py`, benches `q_h03_*`): 15 repeaters per segment, 1 rt per
  14 blocks, full 0..15. Router move `H03` (comparator, n segments, comparator, pad) is opt-in via
  `HEX_PROFILE_H03`; its blocks are costed at 0.3x so speed wins on long straight runs (fixtures t03, t04).
* **Timing alignment** (`Router.align(groups)`): sinks in a group are made to arrive at the same rt (the
  latest, or a target). Early nets are rerouted with a minimum arrival per sink; the search must spend the
  delay itself (slower hex pieces, digital repeaters up to the pulse rule's limit). Transactional: a net that
  can't be aligned keeps its old route. Fixture a01_align_bus: skew 7 -> 0 rt.

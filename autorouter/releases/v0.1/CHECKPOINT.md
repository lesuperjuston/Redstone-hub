# Autorouter V0.1 checkpoint

Checkpointed 2026-12-20 at J's request. Code state = commit f11179d on branch
`claude/project-thread-hee1fd` (this folder is added on top of it; nothing else changed).
`MANIFEST.json` holds sha256 of every V0.1 file (router, macros, benches, fixtures, outputs, results).

    python3 -I autorouter/releases/v0.1/checkpoint.py check    # what changed since V0.1
    git checkout f11179d -- autorouter                          # get V0.1 back exactly

All results are from the project simulator (src/sim.js). None are MCHPRS- or vanilla-verified yet.

## Two separate metrics

* **Routing time** = wall-clock compute time of the router (this container, one core).
* **Redstone latency** = game time from source change to sink, in redstone ticks (rt, 1 rt = 0.1 s).

## Benchmark: V1 regression (3 nets V1 could not route: g.cA, g.NcD, g.cD)

| Run | Routed | Manual interventions | Routing time | Redstone latency |
|---|---|---|---|---|
| Default order, automatic restarts | 3/3, lint 0 | 0 | 1573 s (3 restarts) | cA 4 rt, NcD 4 rt, cD 3 rt |
| Order hint g.cA,g.cD,g.NcD | 3/3, lint 0 | 1 (order) | 142 s | same (identical blocks) |

Routed datapath vs frozen V1 test: `run_dp.mjs dpR.schem` -> **datapath OK 20480 cases**, worst settle after
Q/N change 2 gt, op-select -> D 6 gt (results/run_dp_20480.log; 42 min test time).

## Fixtures (fixtures/suite.py)

| Fixture | Routed | Routing time | Redstone latency |
|---|---|---|---|
| t01_straight | 1/1 | 0.03 s | 7 rt |
| t02_turns | 1/1 | 0.26 s | 8 rt |
| x01_crossing | 2/2 | 0.18 s | 7 / 8 rt |
| f01_interleaved | 2/2 | 0.29 s | 9 / 9 rt |
| f05_fanout (13 sinks) | 1/1 | 1.9 s | 16 rt |
| f08_latch_neighbour | 2/2 | 0.22 s | 1 / 5 rt |
| f07_f11_digital_maze (full-height walls) | 1/1 | 46.6 s | 9 rt |
| c01_channel (8 nets) | 8/8 | 31.3 s | 4-17 rt |

All lint 0; route_check.mjs sim: 0 errors, 2 rt low/high pulses pass on digital nets.

## Transmission qualification (qualify/, results/qualify_results.json)

10 benches PASS, 256 transitions per hex net, measured latency = predicted on every bench
(H01, H01c, H02 straight/turns/up-down, branch, digital, parallel lanes gap 2 and 3).
Parallel lanes with gap 1 are rejected by the electrical checker (cross-talk), as intended.

## Known limits at V0.1

Sim only; order search is brute force (fine for a few contended nets); ~5 min per pass on V1-sized worlds;
no H03 analog repeater wire, no timing alignment, no placement.

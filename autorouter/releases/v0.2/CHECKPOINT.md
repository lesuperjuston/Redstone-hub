# Autorouter V0.2 checkpoint

Checkpointed 2026-12-20 at J's request: transmission and timing improvements since V0.1, plus the first
basic placer. `MANIFEST.json` = sha256 of every V0.2 file; `python3 -I autorouter/releases/v0.2/checkpoint.py check`.
Results are from the project simulator and MCHPRS (commit in mchprs/PIN: base engine, redpiler, redpiler
optimized). Nothing here is verified in vanilla Minecraft yet.

Two separate metrics throughout: **routing time** (router compute, this container) and **redstone latency** (rt).

## New since V0.1

* MCHPRS qualification pipeline (mchprs/): lever-DAC or barrel test sources, 3 engines, latency vs prediction.
* H03 analog repeater wire: A (drift, 1 rt / 14 blocks) and C (alternating + comparator junction, no drift,
  2 rt / 16 blocks). B (alternating + vertical offset) not achievable in 3 wide / <= 3 high (see doc).
  Router macros H03 / H03C (profile HEX_PROFILE_H03).
* Automatic timing alignment: Router.align(groups), transactional, min-arrival search.
* Basic automatic placement: rsroute/place.py (anneal move/rotate/swap, legalize, place-route feedback).

## Frozen V1 regression (3 nets V1 could not route)

Default order, no hints: 3/3 routed, lint 0, 3 restarts, routing time 1693 s; result block-identical to the
V0.1 result that passed `run_dp.mjs` 20,480/20,480 (so that test result carries over).

## Qualification

* 13 transmission benches (H01, H01c, H02 x4, branch, digital, lane gaps, H03-A x4, H03-C x3): sim pass, all 256
  transitions, latency = prediction; all pass on the 3 MCHPRS engines.
* Clearance probes: trunks with 0 free lanes fail on every engine (expected); 1 free lane passes.
* All 14 routing fixtures + 3 placement fixtures: routed, lint 0, sim 0 errors, MCHPRS pass on all engines.

## Fixture metrics

| Fixture | Redstone latency | Routing time |
|---|---|---|
| t03 90-block link (H03) | 11 rt (H02 only 24) | 186 s |
| t04 parallel pair (H03) | 7 rt each (17) | 86 s |
| t05 corridor 5 wide | 10 rt | 23 s |
| t06 corridor 3 wide (A + C) | 11 rt | 14 s |
| a01 alignment bus | skew 7 -> 0 rt | < 1 s |
| p01 placement, 4 cells | total 18 rt, worst 6 (naive 27 / 7) | 0.6 s route + 0.7 s place |
| p02 placement, scrambled | total 18, worst 4 (naive 34 / 11) | 0.5 s + 0.6 s |
| p03 placement, 7 cells | total 35, worst 5 (naive 55 / 12) | 1.1 s + 1.1 s |

Known limits: H03 search is slow on open fields (minutes); placer uses estimated delay, not routed delay;
test cells are synthetic (real counter cells come with V2, pending J's sign-off).

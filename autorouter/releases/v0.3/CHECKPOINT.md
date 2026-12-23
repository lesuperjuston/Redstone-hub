# Autorouter V0.3 checkpoint

Checkpointed 2026-12-23 at J's choice ("Checkpoint as Autorouter V0.3"): the router, transmission library,
placer and V2 integration tooling as they stood when the first V2 counter draft routed completely and passed
V1's full-machine test. V2 work pauses here. `MANIFEST.json` = sha256 of every git-tracked autorouter file plus
`results/`; `python3 -I autorouter/releases/v0.3/checkpoint.py check`.

Git commit of record: 33b2653 (tag autorouter-v0.3, local only).

All results are from the project simulator only. Nothing in V0.3 has been run in MCHPRS or vanilla Minecraft
(V0.2's MCHPRS qualification of the transmission pieces still stands). Two separate metrics throughout:
**routing time** (router compute, this container) and **redstone latency** (rt).

## New since V0.2

* Bus-aware placement (J 12-21): the L/H feedback trunks route first and lock (`propose.py BUS`, `BUS_CACHE`).
* Bundle routing for parallel digital wires (J 12-21): `rsroute/bundle.py`, fixtures `fixtures/bundle_suite.py`.
* Router: per-net level band (`net.band`, `band_slack`), layer assignment (`layers`).
* Redesigned hub input face (J 12-22): 8 control pins on one edge at pitch 2 (`v2_counter/hubface.py`),
  V1 hub bench passes on it (`hubbench.py`).
* Hand-laid hub crossbar and full controller/flags template (`crossbar.py`, `template2.py`, 119 x 66), both
  hubs pass the V1 hub test (`xbbench.py`); output stubs feed fixed 12-23.
* V2 integration fixes: buses keep 2 blocks clear around other nets' pins (`PIN_KEEP`), `PIN_OWN`,
  `NET_BANDS`, `N_W` / `NET_W` placement weights, probes relative to the schematic corner, power-up RESET in
  `verify.py` (V2 hub latches start uninitialised).

## V2 counter draft (results/v2C7p.*)

Placement seed 1, halo 4, 118 x 134; buses routed first, then every other net (`NET_BANDS=n:0:12`).

| Metric | V2 draft | Target | V1 |
|---|---|---|---|
| V1 full-machine test (`run_counter.mjs`, 84 ops + held, busy, coincident, back-to-back) | counter OK | pass | pass |
| Press to value visible | 29 rt | 20 rt | 37-39 rt |
| Press to ready (all hub inputs settled) | 85 rt | 50 rt | ~212 rt |
| N change to quiet (at cell outputs) | 26 rt | measured | up to 233 rt |
| BUSY settle timer (V1's, not retuned) | 262 rt | | 262 rt |

Routing time: buses about 1 h, remaining nets 65 min from the cached buses. Manual interventions: one (the
n input wire's level band). Routing success: 1 of 3 placements routed fully (one left cD with no path past the
locked buses, one could not route n across the candidate wires at its normal level).

Why the targets are missed (12-23 retune, sim): the write-lane repeaters in V1's controller are its
double-press cancel race (removing any fails the coincident tests), and the data reaches the latch at about
22-23 rt through V1's controller and hub cells; the slowest feedback loop is value 29 rt, then 29 rt through
the L bus and halver cell, then 27 rt on the halver's wire. Wires run 2-3x their placement estimate because of
congestion detours.

## Regression rerun (12-23)

* Frozen V1 3-net regression (`bench/v1/regress_dpA.py`): default order, no hints, 3/3 routed, lint 0,
  3 restarts; same searches (43), expansions (1,269,564), rip-ups and arrivals as V0.2, so the same result that
  passed `run_dp.mjs` 20,480/20,480. Routing time 2287 s (V0.2 1693 s; this run shared the CPU with the
  fixture suite). `results/regress_dpA_v0.3.json`.
* Routing fixtures (`fixtures/suite.py`): all 13 routed, lint 0, latencies identical to V0.2 (t03 11 rt,
  t04 7/7, t05 10, t06 11, a01 skew 0); simulator check (`qualify/route_check.mjs`) 0 errors on each.
  `results/fixtures_v0.3.txt`.

## Known limits

Routing the full counter takes about 2 h and depends on the placement seed; hex wires cannot climb over each
other, so crossings must be avoided by placement; the hub latches need one RESET after pasting; nothing is
MCHPRS-verified at the assembly level.

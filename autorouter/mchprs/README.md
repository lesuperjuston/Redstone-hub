# MCHPRS qualification

Runs routed benches and fixtures on MCHPRS's own redstone engines, not our simulator:
the base redstone implementation, redpiler (direct backend) and redpiler with optimizations.

    python3 -I autorouter/mchprs/qualify_mchprs.py [names...]

* `PIN`: MCHPRS commit used (cloned to $MCHPRS, default /tmp/mchprs; needs cargo).
* `rsqual.rs`: the harness, copied into MCHPRS `tests/`. Builds a TestWorld from the spec, shapes dust the way
  a player placing it would, settles, then runs static values, all 256 hex transitions per net (latency and
  isolation) and 2 rt pulses on digital nets. MCHPRS ticks are redstone ticks.
* `../qualify/mc_variant.py`: makes the test variant. Hex sources become a 15-lever DAC (lever v on = value v),
  hex sink comparators get an isolated read dot (or are read directly when there is no clean spot: exact on the
  base engine, on/off only on redpiler). Variants in `out/` carry explicit dust shapes, so they can be pasted
  in game and driven by hand.
* `results.json`: per bench, per engine: errors, latency per sink (rise/fall), predicted latency, pulses.
  Pass = 0 errors on all engines and measured latency == router arrival + 2 rt (hex) / + 1 rt (digital).

Debug aids: `RSQ_TRACE=x,y,z` prints every transition's change history at one read point;
`RSQ_FULLTRACE="NET A B"` prints every wire/comparator change per tick (base engine).

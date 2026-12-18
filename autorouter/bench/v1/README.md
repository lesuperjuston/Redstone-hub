# V1 benchmark freeze (router side)

Canonical V1 benchmark: commit **b2e9015** (`builds/hex_counter/benchmark_v1/README.md` is the manifest of
record, written by the counter thread). This folder only adds tooling so the router project can prove it
never touched V1:

- `MANIFEST.json`: sha256 of every file under `builds/hex_counter/` plus the simulator/format files and
  the vendored HEX004 halver (103 files).
- `freeze.py check`: fails if any frozen file changed or a new file appeared in the frozen tree.
- `freeze.py rebuild`: copies V1 to a scratch dir and reruns `final.py` from `dpA.pkl`; result must be
  block-identical to `v1.pkl` (verified 2026-12-18: 7,498 blocks identical).
- `freeze.py datapath`: reruns `dp.py LAYOUT=1 seed 4` from committed source. Known gap: the router was
  fixed after dpA was routed, so 3 digital nets (cA, NcD, cD) fail. These are router regression fixture R01.
- `vendor/lra/HEX004/`: the archive halver `parts.py` loads from `/tmp/lra`
  (mattbatwings/Logical-Redstone-Archive @ 8938b32). `freeze.py` stages it automatically.

Approved V2 acceptance criteria (J, 2026-12-18), applied to the assembled V2 counter:
press-to-valid <= 20 rt, press-to-ready <= 50 rt, measured N-ready contract, all 20,480 arithmetic cases
and press tests kept, MCHPRS verified, the 3 failing dpA routes routed. Routing success (seeds that route,
manual interventions) is tracked separately from circuit speed.

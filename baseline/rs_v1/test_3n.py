import time, sys
from build_3n import make
from sim import Sim
L, order, lamps = make(); L.route_all(order, verbose=False)
sch = L.build(); print("route report:", L.report)
levers = sorted([p for p, s in sch.blocks.items() if "lever" in s], key=lambda p: p[2])   # a0..a3 by z
print("blocks", len(sch.blocks), "bounds", sch.bounds(), "levers", levers)
def run(N):
    sim = Sim(sch)
    for i, p in enumerate(levers): sim.props(p)["powered"] = "true" if N >> i & 1 else "false"
    sim.settle(0); sim.run_until_stable(600)
    return sum((sim.props(lamps[k])["lit"] == "true") << k for k in range(6)), sim
t = time.time(); bad = []
for N in range(16):
    v, sim = run(N)
    print(f"N={N:2d} -> {v:2d} (want {3*N:2d}) {'ok' if v == 3*N else 'FAIL'}", flush=True)
    if v != 3 * N: bad.append(N)
print("failures:", bad, f"{time.time()-t:.1f}s")

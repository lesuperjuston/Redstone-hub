"""Export the routed 3N circuit as .schem with in-game-correct block states (settled at N=0)."""
from build_3n import make
from sim import Sim, DIRS, HORIZ, add
from schem import Schematic, Tag, INT, format_state
L, order, lamps = make(); L.route_all(order, verbose=False); sch = L.build()
sim = Sim(sch); sim.run_until_stable(600)
out = Schematic(); out.name = "3N multiplier - 4-bit in, 6-bit out"; out.author = "Claude"
for p, (n, pr) in sim.b.items():
    pr = {k: v for k, v in pr.items() if not k.startswith("_")}
    if n == "redstone_wire":
        dd = sim.dust_dirs(p); pr = {"power": str(sim.dust.get(p, 0))}
        for d in HORIZ:
            q = add(p, DIRS[d])
            up = not sim.solid(add(p, DIRS["up"])) and sim.kind(add(q, DIRS["up"])) == "redstone_wire" and sim.solid(q)
            pr[d] = "up" if up else ("side" if d in dd else "none")
    out.set(*p, format_state(n, pr))
    if n == "comparator":
        out.entities[p] = {"id": "minecraft:comparator", "OutputSignal": Tag(INT, int(sim.props(p).get("_out", 0)))}
W, H, Lz = out.save("times_three_4bit.schem")
print("saved size", (W, H, Lz), "blocks", len(out.blocks), "comparator entities", len(out.entities))
# verify the FILE, not the in-memory build
r = Schematic.load("times_three_4bit.schem")
(x0, y0, z0), _ = out.bounds()
lamp_pos = {k: (lp[0] - x0, lp[1] - y0, lp[2] - z0) for k, lp in lamps.items()}
levers = sorted([p for p, s in r.blocks.items() if "lever" in s], key=lambda p: p[2])
bad = []
for N in range(16):
    sm = Sim(r)
    for i, p in enumerate(levers): sm.props(p)["powered"] = "true" if N >> i & 1 else "false"
    sm.settle(0); sm.run_until_stable(600)
    v = sum((sm.props(lamp_pos[k])["lit"] == "true") << k for k in range(6))
    if v != 3 * N: bad.append((N, v))
print("re-loaded file verified, failures:", bad, "| entities read back:", len(r.entities))
import collections
mat = collections.Counter(parse.split("[")[0].split(":")[1] for parse in r.blocks.values())
print(mat.most_common(14))

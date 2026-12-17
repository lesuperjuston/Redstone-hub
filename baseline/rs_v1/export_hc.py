import time
from build_hexcounter import build
from sim import Sim, DIRS, HORIZ, add
from schem import Schematic, Tag, INT, format_state
s, lo, hi, btn = build()
sim = Sim(s); sim.run_until_stable(300)
out = Schematic(s.data_version); out.name = "Hex counter 0-255 (2 hex digits, +1 -1 reset)"; out.author = "Claude"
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
for p, e in s.entities.items():
    if "barrel" in e.get("id", ""): out.entities[p] = e
W, H, L = out.save("hex_counter_255_v1.schem"); print("saved", (W, H, L), "blocks", len(out.blocks))
# ---- verify the saved FILE ----
r = Schematic.load("hex_counter_255_v1.schem")
(x0, y0, z0), _ = out.bounds()
sh = lambda p: (p[0] - x0, p[1] - y0, p[2] - z0)
sm = Sim(r); sm.run_until_stable(300)
val = lambda: sm.dust.get(sh(lo["x"]), 0) + 16 * sm.dust.get(sh(hi["x"]), 0)
def press(b): sm.press(sh(btn[b])); sm.run_until_stable(400)
t = time.time(); bad = 0; exp = 0
print("file start value:", val())
for i in range(258):
    press("plus"); exp = (exp + 1) % 256; bad += val() != exp
print("up 258 presses (wraps 255->0):", bad, "failures | now", val())
for i in range(260):
    press("minus"); exp = (exp - 1) % 256; bad += val() != exp
print("down 260 presses (wraps 0->255): total failures", bad, "| now", val())
press("reset"); print("reset ->", val(), f"({time.time()-t:.0f}s)")
import collections
print(collections.Counter(v.split('[')[0].split(':')[1] for v in r.blocks.values()).most_common())

import json
from schem import Schematic, parse_state
from sim import Sim
from build_hexcounter import build
def snap(sim, order):
    out = []
    for p in order:
        n, pr = sim.b[p]; k = sim.kind(p)
        if k in ("bulb", "torch", "redstone_lamp"): v = 1 if pr.get("lit") == "true" else 0
        elif k == "redstone_wire": v = sim.dust.get(p, 0)
        elif k == "comparator": v = int(pr.get("_out", 0))
        elif k in ("repeater", "button", "lever"): v = 1 if pr.get("powered") == "true" else 0
        else: v = 0
        out.append(v)
    return out
_, lo, hi, btn = build()
f = "hex_counter_255_v1.schem"; full = Schematic.load(f)
s0, _, _, _ = build(); (x0, y0, z0), _ = s0.bounds()
sh = lambda p: (p[0] - x0, p[1] - y0, p[2] - z0)
sim = Sim(full); sim.run_until_stable(300)
order = sorted(full.blocks)
val = lambda: sim.dust.get(sh(lo["x"]), 0) + 16 * sim.dust.get(sh(hi["x"]), 0)
frames = []
def rec(what): v = val(); frames.append([f"{what}: count {v} = 0x{v:02X} (high {v>>4}, low {v&15})", snap(sim, order)])
def press(b, n=1):
    for _ in range(n): sim.press(sh(btn[b])); sim.run_until_stable(400)
rec("Start")
for i in range(3): press("plus"); rec("+1")
press("plus", 12); rec("+1 ×12")
press("plus"); rec("+1 (low digit wraps, carry into high)")
press("minus"); rec("−1 (borrow from high)")
press("reset"); rec("Reset")
press("minus"); rec("−1 from 0 (wraps to 255)")
press("plus"); rec("+1 from 255 (wraps to 0)")
press("plus", 171); rec("+1 ×171")
blocks = [[*p, (lambda n, pr: n.split(":")[1])(*parse_state(full.blocks[p])), (lambda n, pr: {k: v for k, v in pr.items() if k != "power"})(*parse_state(full.blocks[p]))] for p in order]
entry = {"title": "Hex counter 0–255 (+1, −1, reset)", "file": f, "size": full.size, "blocks": blocks, "frames": frames}
data = json.load(open("viewer_data.json"))
data = [entry] + [d for d in data if d["title"] != entry["title"]]
json.dump(data, open("viewer_data.json", "w"), separators=(",", ":"))
print([fr[0] for fr in frames])

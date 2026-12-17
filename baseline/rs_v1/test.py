from schem import Schematic
from builds import counter, hex_memory
from sim import Sim

# --- write + read back ---
for nm, s in [("copper_bulb_counter_4bit", counter()), ("hex_memory_cell", hex_memory())]:
    W,H,L = s.save(f"{nm}.schem")
    r = Schematic.load(f"{nm}.schem")
    # compare after normalising positions to min corner
    (x0,y0,z0),_ = s.bounds()
    norm = {(x-x0,y-y0,z-z0):v for (x,y,z),v in s.blocks.items()}
    print(nm, "size", (W,H,L), "blocks", len(r.blocks), "roundtrip OK:", norm == r.blocks, "version", r.version)

# --- simulate counter ---
s = Schematic.load("copper_bulb_counter_4bit.schem")
sim = Sim(s)
bulbs = sorted([p for p in sim.b if sim.kind(p)=="bulb"])
btn = [p for p in sim.b if sim.kind(p)=="button"][0]
def val(): return sum((sim.props(p)["lit"]=="true")<<i for i,p in enumerate(bulbs))
seq=[val()]
for i in range(18):
    sim.press(btn); sim.run_until_stable(); seq.append(val())
print("counter values:", seq)

# --- simulate hex memory ---
s = Schematic.load("hex_memory_cell.schem")
sim = Sim(s)
btns = {p: sim.props(p)["face"] for p in sim.b if sim.kind(p)=="button"}
write = [p for p,f in btns.items() if f=="floor"][0]; reset=[p for p,f in btns.items() if f=="wall"][0]
outc = max([p for p in sim.b if sim.kind(p)=="comparator"], key=lambda p:p[2])
def stored(): return int(sim.props(outc).get("_out",0))
log=[("start",stored())]
sim.press(write); sim.run_until_stable(); log.append(("write",stored()))
sim.tick(200); log.append(("wait 10s",stored()))
sim.press(reset); sim.run_until_stable(); log.append(("reset",stored()))
sim.press(write); sim.run_until_stable(); log.append(("write",stored()))
print("hex memory:", log)

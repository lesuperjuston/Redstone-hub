from schem import Schematic
from sim import Sim
from hexcell import cell
s = Schematic()
io = cell(lambda p, st: s.set(*p, st), lambda p, d: s.entities.__setitem__(p, d))
for x in range(-5, 7):
    for z in range(-5, 6):
        if (x, 0, z) not in s.blocks: s.set(x, 0, z, "smooth_stone")
# test inputs: levers next to the input dusts
L = {"inc": (5, 1, 1), "dec": (-4, 1, 0), "reset": (0, 4, -3), "set": (1, 4, 4)}
for k, p in L.items(): s.set(*p, "lever[face=floor,facing=east,powered=false]")
s.set(*io["reset_top"], "redstone_wire"); s.set(*io["set_top"], "redstone_wire")
s.set(0, 3, -3, "smooth_stone"); s.set(1, 3, 4, "smooth_stone")   # lever supports
s.set(*io["carry"], "redstone_wire"); s.set(*io["borrow"], "redstone_wire")
sim = Sim(s)
sim.run_until_stable(200)
x = lambda: sim.dust.get(io["x"], 0)
seen = {"carry": 0, "borrow": 0}
def pulse(name, gt=4):
    sim.press(L[name])
    for _ in range(gt): sim.tick(); seen["carry"] |= sim.dust.get(io["carry"], 0) > 0; seen["borrow"] |= sim.dust.get(io["borrow"], 0) > 0
    sim.press(L[name])
    for _ in range(60):
        sim.tick(); seen["carry"] |= sim.dust.get(io["carry"], 0) > 0; seen["borrow"] |= sim.dust.get(io["borrow"], 0) > 0
        if not sim.pending and not sim.button_release: break
def step(name):
    seen["carry"] = seen["borrow"] = 0; pulse(name); return x(), int(seen["carry"]), int(seen["borrow"])
print("start x =", x(), " hex_out =", sim.dust.get(io["hex_out"]), " y =", sim.dust.get(io["y"]))
ups = [step("inc") for _ in range(17)]
print("+1 x17 (x, carry, borrow):", ups)
downs = [step("dec") for _ in range(17)]
print("-1 x17:", downs)
for _ in range(5): step("inc")
print("set ->", step("set"), "| reset ->", step("reset"), "| hex_out", sim.dust.get(io["hex_out"]))

import random, time
from build_hexcounter import build
from sim import Sim
s, lo, hi, btn = build()
print("blocks", len(s.blocks), "bounds", s.bounds())
sim = Sim(s); sim.run_until_stable(300)
val = lambda: sim.dust.get(lo["x"], 0) + 16 * sim.dust.get(hi["x"], 0)
def press(b): sim.press(btn[b]); sim.run_until_stable(400)
t = time.time(); log = []; exp = 0; bad = []
print("start", val())
for i in range(260):
    press("plus"); exp = (exp + 1) % 256
    if val() != exp: bad.append(("up", i, exp, val()))
print("up 260: failures", bad[:6], len(bad)); bad = []
for i in range(270):
    press("minus"); exp = (exp - 1) % 256
    if val() != exp: bad.append(("down", i, exp, val()))
print("down 270: failures", bad[:6], len(bad)); bad = []
random.seed(3)
for i in range(300):
    r = random.random()
    if r < 0.45: press("plus"); exp = (exp + 1) % 256
    elif r < 0.9: press("minus"); exp = (exp - 1) % 256
    else: press("reset"); exp = 0
    if val() != exp: bad.append((i, exp, val()))
print("random 300 (+1/-1/reset): failures", bad[:6], len(bad), f"{time.time()-t:.0f}s")

import random, time
from build_hexcounter import build
from sim import Sim
s, lo, hi, btn = build()
sim = Sim(s); sim.run_until_stable(300)
val = lambda: sim.dust.get(lo["x"], 0) + 16 * sim.dust.get(hi["x"], 0)
def press(b): sim.press(btn[b]); sim.run_until_stable(400)
print("start", val())
exp = 0; bad = []; random.seed(3); hist = []
for i in range(300):
    r = random.random(); prev = val()
    if r < 0.45: op = "plus"; exp = (exp + 1) % 256
    elif r < 0.9: op = "minus"; exp = (exp - 1) % 256
    else: op = "reset"; exp = 0
    press(op)
    if val() != exp: bad.append((i, op, prev, exp, val())); exp = val()   # resync to keep finding new errors
print("random 300: failures", len(bad)); [print(" ", b) for b in bad[:12]]

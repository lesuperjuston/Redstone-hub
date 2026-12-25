"""Put a floor around a floor-flush build, so a player in the picture has something to stand on. For pictures only.

usage: python3 tools/stage.py in.schem out.schem --y 7 --floor minecraft:smooth_stone --margin west,east,north,south
Fills every empty cell of layer y in the build's footprint plus the margins. Prints how far the build moved.
"""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "baseline", "rs_v1"))
from schem import Schematic  # noqa: E402

a = argparse.ArgumentParser()
a.add_argument("src"); a.add_argument("dst")
a.add_argument("--y", type=int, required=True)
a.add_argument("--floor", default="minecraft:smooth_stone")
a.add_argument("--margin", default="4,4,4,4")
a = a.parse_args()
s = Schematic.load(a.src)
(x0, y0, z0), (x1, y1, z1) = s.bounds()
w, e, n, so = map(int, a.margin.split(","))
for x in range(x0 - w, x1 + e + 1):
    for z in range(z0 - n, z1 + so + 1):
        if (x, y0 + a.y, z) not in s.blocks:
            s.set(x, y0 + a.y, z, a.floor)
s.save(a.dst)
print(f"build moved by +{w},0,+{n}")

"""Gate 1 floorplan: one coloured box per module (not working redstone).

x = width (west->east), y = height, z = length (north = input side -> south = output side).
"""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic

MODULES = [  # name, colour, x0,x1, y0,y1, z0,z1 (inclusive)
    ('Command inputs: edge detect + op latches + reject', 'yellow', 0, 11, 0, 2, 0, 4),
    ('Sequencer + BUSY/DONE', 'orange', 12, 17, 0, 2, 0, 4),
    ('N capture latch (hex)', 'purple', 18, 23, 0, 2, 0, 4),
    ('Op-select trunks', 'white', 0, 23, 0, 1, 5, 5),
    ('Low b-mux: ADD n / SUB 15-n / DBL L', 'light_blue', 0, 11, 0, 1, 6, 8),
    ('Low hex adder digit', 'blue', 0, 11, 0, 1, 9, 17),
    ('High b-mux: SUB 15 / DBL H', 'pink', 12, 23, 0, 1, 6, 8),
    ('High hex adder digit', 'magenta', 12, 23, 0, 1, 9, 17),
    ('Halver L/2 + 8*odd(H)', 'cyan', 4, 7, 3, 5, 5, 22),
    ('Halver H/2 + odd(H)', 'light_gray', 16, 19, 3, 5, 5, 22),
    ('Merge + clamp FF/00', 'lime', 0, 23, 0, 1, 18, 19),
    ('Master/slave hex latches H, L + SAT flags', 'brown', 0, 23, 0, 1, 20, 22),
    ('Q return to adders/halvers', 'gray', 0, 23, 2, 2, 9, 22),
    ('OUT_LOW', 'red', 5, 5, 0, 1, 23, 23),
    ('OUT_HIGH', 'red', 17, 17, 0, 1, 23, 23),
]

s = Schematic()
for name, col, x0, x1, y0, y1, z0, z1 in MODULES:
    blk = f'minecraft:{col}_concrete' if col != 'gray' else 'minecraft:gray_stained_glass'
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            for z in range(z0, z1 + 1):
                s.set(x, y, z, blk)
out = os.path.join(os.path.dirname(__file__), 'floorplan.schem')
s.save(out)
print(s.bounds())
json.dump([m[:2] for m in MODULES], open(out.replace('.schem', '.json'), 'w'), indent=1)

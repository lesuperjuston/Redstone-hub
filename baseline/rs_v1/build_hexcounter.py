"""Two stacked hex digits = 0..255 up/down counter with reset.
Low digit at y 0-4, high digit directly above at y 5-9 (same footprint).
Low carry  -> low reset (wrap 15->0) + high +1.   Low borrow -> low set (0->15) + high -1.
High carry -> high reset (255+1 -> 0).            High borrow -> high set (0-1 -> 255).
"""
from schem import Schematic
from hexcell import cell

def build(name="Hex counter 0-255 (two digits)"):
    s = Schematic(); s.name = name
    put = lambda p, st: s.set(*p, st)
    ent = lambda p, d: s.entities.__setitem__(p, d)
    lo = cell(put, ent, 0, 0, 0, "light_blue", "light_blue_stained_glass")
    hi = cell(put, ent, 0, 5, 0, "orange", "orange_stained_glass")

    def floor_for(io, oy):
        for (x, z) in [(4, -2), (4, -1), (4, 0), (4, 1), (3, 1), (3, -2), (-3, 0), (-3, 1), (-3, 2), (-3, 3), (-2, 0), (-2, 3)]:
            put((x, oy, z), "smooth_stone")
    floor_for(lo, 0); floor_for(hi, 5)

    def local_wrap(oy, colour):
        W = f"{colour}_wool"
        # carry block (strongly powered by the carry repeater) -> dust on top -> path to the reset input
        put((4, 3 + oy, 0), W)
        path = [(4, 0), (4, -1), (4, -2), (4, -3), (4, -4), (3, -4), (2, -4), (1, -4), (0, -4), (0, -3)]
        for (x, z) in path:
            if (x, 3 + oy, z) not in s.blocks: put((x, 3 + oy, z), W)
            put((x, 4 + oy, z), "redstone_wire")
        put((0, 4 + oy, -2), "redstone_wire")          # reset_top
        put((1, 4 + oy, -3), W)                         # cap: stops the hex-out dust linking up diagonally
        # mirror (180 deg about (0.5, 0.5)) for borrow -> set
        put((-3, 3 + oy, 1), W)
        for (x, z) in path:
            mx, mz = 1 - x, 1 - z
            if (mx, 3 + oy, mz) not in s.blocks: put((mx, 3 + oy, mz), W)
            put((mx, 4 + oy, mz), "redstone_wire")
        put((1, 4 + oy, 3), "redstone_wire")           # set_top
    local_wrap(0, "light_blue"); local_wrap(5, "orange")

    # low carry -> high +1 (staircase up the east side), low borrow -> high -1 (mirror, west side)
    stair = [((5, 3, 0), (5, 2, 0)), ((6, 3, 0), (6, 2, 0)), ((6, 4, -1), (6, 3, -1)), ((6, 5, -2), (6, 4, -2)), ((5, 6, -2), (5, 5, -2))]
    for (d, b) in stair:
        put(d, "redstone_wire"); put(b, "light_blue_wool")
        md, mb = (1 - d[0], d[1], 1 - d[2]), (1 - b[0], b[1], 1 - b[2])
        put(md, "redstone_wire"); put(mb, "light_blue_wool")

    # +1 / -1 buttons with 2-redstone-tick pulse limiters feeding the low digit
    def limiter(mirror=False):
        M = (lambda x, y, z: (1 - x, y, 1 - z)) if mirror else (lambda x, y, z: (x, y, z))
        fac = (lambda f: {"east": "west", "west": "east", "north": "south", "south": "north"}[f]) if mirror else (lambda f: f)
        put(M(5, 1, 1), f"comparator[facing={fac('east')},mode=subtract]")
        put(M(5, 1, 2), f"repeater[delay=2,facing={fac('south')}]")
        for c in [(6, 1, 1), (6, 1, 2), (6, 1, 3), (5, 1, 3)]: put(M(*c), "redstone_wire")
        put(M(7, 1, 1), "lime_wool" if not mirror else "red_wool")
        put(M(7, 2, 1), f"stone_button[face=floor,facing={fac('east')},powered=false]")
        for c in [(5, 0, 1), (5, 0, 2), (6, 0, 1), (6, 0, 2), (6, 0, 3), (5, 0, 3)]: put(M(*c), "smooth_stone")
        return M(7, 2, 1)
    plus = limiter(False); minus = limiter(True)

    # global reset: button -> spiral up the north side -> diode repeaters into both reset paths
    put((2, 3, -5), "light_blue_wool"); put((2, 4, -5), "repeater[delay=1,facing=north]")   # into low reset path (2,4,-4)
    put((2, 3, -6), "smooth_stone"); put((2, 4, -6), "redstone_wire")
    put((1, 4, -6), "white_wool"); put((1, 5, -6), "stone_button[face=floor,facing=north,powered=false]")  # button powers (1,4,-6)
    spiral = [((3, 5, -6), (3, 4, -6)), ((3, 6, -7), (3, 5, -7)), ((2, 7, -7), (2, 6, -7)), ((2, 8, -6), (2, 7, -6))]
    for d, b in spiral: put(d, "redstone_wire"); put(b, "white_wool")
    put((3, 9, -6), "redstone_wire"); put((3, 8, -6), "white_wool")                       # last spiral step
    put((3, 8, -5), "orange_wool"); put((3, 9, -5), "repeater[delay=1,facing=north]")       # into high reset path (3,9,-4)
    return s, lo, hi, {"plus": plus, "minus": minus, "reset": (1, 5, -6)}

"""v3 back-to-back ROM: one 13-word decoder; A-7 planes in front, 8-K planes behind them, all at
the same heights, so every channel has ONE wire running through all 13 planes (no merge).
Layers (13 channels): L1 verticals, L2 middle/bottom bars + DD, L3 top bars + DU; wire heights
rise L1 < L2 < L3 so each wire only climbs to its face entry."""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rom import B, slice_dec, D, tower, bank  # noqa: E402
import rom  # noqa: E402

Y0, HA = 2, 15
LAYERS = [(Y0 + 5, {0: 'UR', 2: 'LR', 4: 'CV', 6: 'LL', 8: 'UL'}),
          (Y0 + 10, {0: 'MR', 2: 'BR', 4: 'DD', 6: 'ML', 8: 'BL'}),
          (Y0 + 17, {4: 'DU', 6: 'TR', 8: 'TL'})]
PLANE = {r: HA - r for r in range(1, 14)}               # A -> HA-1 (back) ... K -> HA-13 (front)
PLANE[0] = HA - 14                                      # blank plane: torches on every wire


def blank_plane(b):
    """Selected (chain OFF -> every wire ON -> every segment OFF) when n = 0, n >= 14, or the
    screen is off. Its slice: S_A' powered by (L line one past word 13: n >= 14) OR the blank
    line from the hub ((n = 0) OR screen off); torch, X, torch as in a normal slice."""
    zb = PLANE[0]
    b.dust(8, Y0, zb, D['sup'])                                # L line extended: n - 13
    b.rep(9, Y0, zb, 'west', D['sup'])
    b.put(10, Y0, zb, D['line']); b.put(10, Y0 + 1, zb, 'redstone_torch[lit=true]')
    b.put(10, Y0 + 2, zb, D['x']); b.put(10, Y0 + 3, zb, 'redstone_torch[lit=true]')
    b.probe('sblank', 10, Y0 + 3, zb)
    tower(b, zb, Y0 + 3, LAYERS[-1][0])
    # hub side: Q0 (6, Y0, HA+2) carries n. Comparator -> block -> torch = (n == 0)
    hc = HA + 2
    b.cmp(5, Y0, hc, 'east', sup=D['sup'])
    b.put(4, Y0, hc, 'black_concrete')
    b.put(4, Y0 + 1, hc, 'redstone_torch[lit=true]')
    # screen enable input: block powered = screen on; torch on it = screen off
    b.put(2, Y0, hc - 1, 'black_concrete'); b.probe('screen', 2, Y0, hc - 1)
    b.put(2, Y0 + 1, hc - 1, 'redstone_torch[lit=true]')
    b.dust(3, Y0 + 1, hc - 1, 'black_stained_glass')
    # blank line (black glass) forward along x=4 at Y0+1, then east at z = zb-2, down into a
    # repeater that powers S_A' from the front
    zl = zb - 2
    for z in range(hc - 1, zl - 1, -1):
        if z == 8:
            b.rep(4, Y0 + 1, z, 'south', 'black_stained_glass')
        else:
            b.dust(4, Y0 + 1, z, 'black_stained_glass')
    for x in range(5, 10):
        b.dust(x, Y0 + 1, zl, 'black_concrete' if x == 9 else 'black_stained_glass')
    b.dust(10, Y0, zl, 'black_concrete')
    b.rep(10, Y0, zb - 1, 'north', 'black_concrete')


def build(name='v3_rom_b2b'):
    b = B(name)
    rom.ZF = HA - 14 - 1
    sel = slice_dec(b, (8, 9, 10), Y0, HA, 13)
    for k, (x, y, z) in sel.items():
        tower(b, z, y, LAYERS[-1][0])
        b.probe(f's{k}', x, y, z)
    blank_plane(b)
    bank(b, PLANE, LAYERS, 'w')
    x, y, z = 8, Y0, HA + 2
    b.put(1, Y0, HA + 1, 'lever[face=wall,facing=west,powered=true]')   # test screen switch on the screen block
    b.probe('screen_lever', 1, Y0, HA + 1)
    b.cmp(x, y, z + 1, 'south', sup=D['sup'])
    b.put(x, y, z + 2, 'white_wool'); b.probe('in', x, y, z + 2)
    return b


if __name__ == '__main__':
    b = build()
    print(b.save(os.path.join(HERE, 'v3_rom_b2b.schem')), len(b.s.blocks))

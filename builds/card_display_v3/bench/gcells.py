"""Glass-standard bench cells G3/G4/G6/G8 (G1/G2 = t5_glass_tower, G7 = t5_vertical_acw)."""
import os
from lib import B, HERE


def tower(b, x, z0, h, glass, name, lever_side=-1):
    """Zig-zag tower at column x, z in {z0, z0+1}, heights 1..h. Lever at the bottom."""
    for y in range(1, h + 1):
        z = z0 + (y % 2)
        b.put(x, y - 1, z, glass); b.put(x, y, z, 'redstone_wire')
    zb = z0 + 1
    lz = z0 + 2
    b.put(x, 0, lz, 'gray_concrete')
    b.put(x, 1, lz, 'lever[face=floor,facing=north,powered=false]')
    b.probe(name + '_lever', x, 1, lz)
    b.probe(name + '_top', x, h, z0 + (h % 2))
    b.probe(name + '_bot', x, 1, zb)


def g4(gap, flip=False):
    """Two towers side by side. flip: second tower has opposite zig-zag parity."""
    b = B(f'g4_towers_gap{gap}' + ('_flip' if flip else ''))
    tower(b, 0, 0, 10, 'lime_stained_glass', 'a')
    if not flip:
        tower(b, 1 + gap, 0, 10, 'magenta_stained_glass', 'b')
    else:
        x = 1 + gap
        for y in range(2, 11):
            z = 1 - (y % 2)
            b.put(x, y - 1, z, 'magenta_stained_glass'); b.put(x, y, z, 'redstone_wire')
        b.put(x, 0, 0, 'magenta_stained_glass', over=True) if False else None
        b.put(x, 1, -1, 'gray_concrete'); b.put(x, 2, -1, 'lever[face=floor,facing=north,powered=false]')
        b.probe('b_lever', x, 2, -1); b.probe('b_top', x, 10, 1 - (10 % 2))
    return b


def g3():
    """Drive the TOP of a tower: nothing below may light."""
    b = B('g3_reverse')
    for y in range(1, 11):
        z = y % 2
        b.put(0, y - 1, z, 'lime_stained_glass'); b.put(0, y, z, 'redstone_wire')
    b.put(0, 10, 1, 'lever[face=floor,facing=north,powered=false]', over=False) if False else None
    b.put(0, 10, -1, 'lever[face=floor,facing=north,powered=false]'); b.put(0, 9, -1, 'gray_concrete')
    b.probe('lever', 0, 10, -1); b.probe('bot', 0, 1, 1); b.probe('top', 0, 10, 0)
    return b


def g6():
    """Glass vs concrete under dust next to a lamp, and as a comparator sampling block."""
    b = B('g6_glass_vs_solid')
    for x, mat, nm in ((0, 'lime_stained_glass', 'glass'), (3, 'lime_concrete', 'solid')):
        b.put(x, 0, 0, mat); b.put(x, 1, 0, 'redstone_wire')
        b.put(x, 0, 1, 'redstone_lamp'); b.probe(nm + '_lamp', x, 0, 1)      # lamp beside the block
        b.put(x, 1, -1, 'lever[face=floor,facing=north,powered=false]'); b.put(x, 0, -1, 'gray_concrete')
        b.probe(nm + '_lever', x, 1, -1)
        # sampling: comparator -> block -> comparator
        b.put(x, 4, 0, 'redstone_block')
        b.cmp(x, 4, 1, 'north'); b.put(x, 4, 2, mat, over=False)
        b.cmp(x, 4, 3, 'north'); b.probe(nm + '_sample', x, 4, 3)
    return b


def g8():
    """A horizontal bus passing one block behind a tower: independent?"""
    b = B('g8_crossing')
    tower(b, 2, 0, 8, 'lime_stained_glass', 't')
    for x in range(0, 6):                                     # bus along x at y=5, z=3 (z=2 empty)
        b.dust(x, 5, 3, 'magenta_stained_glass')
    b.put(-1, 5, 3, 'lever[face=floor,facing=north,powered=false]'); b.put(-1, 4, 3, 'gray_concrete')
    b.probe('bus_lever', -1, 5, 3); b.probe('bus_end', 5, 5, 3)
    b.probe('t_mid', 2, 5, 1)
    return b


if __name__ == '__main__':
    for c in (g3(), g4(0), g4(1), g4(0, True), g6(), g8()):
        print(c.s.name, c.save(os.path.join(HERE, c.s.name + '.schem')))

"""v3 stacked ROM: lower decoder -> lower bank (A-7, 10 channels, 2 layers) at the bottom;
n climbs behind the hub (glass ladder, 7 losses, invert, 7 losses: v = 8 - max(n-7, 0)) to the
upper decoder between the banks; upper bank (8-K, 13 channels, 3 layers) on top.
Plane cell (v2 stack): chain R at odd x (input from east) and S at even x at height R, bit torch
on S at R+1 (only where the segment is OFF), K at R+2, channel wire dust at R+3. Chains are fed by
torch towers at x=10 above each decoder select torch, so an unselected plane's chain is ON."""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'bench'))
from lib import B  # noqa: E402
from glyphs import CH, MASK, COLOR  # noqa: E402
from decoder import slice_dec, D  # noqa: E402

Y0, HA = 2, 9                       # lower decoder line height, hub row A
Y1 = Y0 + 15                        # upper decoder line height
HB, HC = HA + 1, HA + 2
ZF = HA - 7 - 2                     # front end of the wire stubs (probe point)
FRONT_REP = False                   # True: the stub's front cell is a repeater (drives the routing)
LOWER = [(Y0 + 5, {0: 'UR', 2: 'LR', 4: 'TR', 6: 'LL', 8: 'UL'}),
         (Y0 + 10, {0: 'MR', 2: 'BR', 4: 'TL', 6: 'ML', 8: 'BL'})]
UPPER = [(Y1 + 5, {0: 'UR', 2: 'LR', 4: 'CV', 6: 'LL', 8: 'UL'}),
         (Y1 + 10, {0: 'MR', 2: 'BR', 4: 'DD', 6: 'ML', 8: 'BL'}),
         (Y1 + 17, {4: 'DU', 6: 'TR', 8: 'TL'})]
LOWER_PLANE = {r: HA - r for r in range(1, 8)}          # rank -> z
UPPER_PLANE = {r: HA - 15 + r for r in range(8, 14)}    # rank 8 -> HA-7 ... K -> HA-2


def lit(r, ch):
    return bool(MASK[r] >> CH.index(ch) & 1)


def tower(b, z, ys, top):
    """Torch tower at x=10 above the select torch at (10, ys, z): block, torch, block, ..."""
    for h in range(ys + 1, top + 1):
        b.put(10, h, z, 'white_concrete' if (h - ys) % 2 else 'redstone_torch[lit=true]')


def bank(b, planes, layers, tag):
    wires = {}
    zs = sorted(planes.values())
    for R, chans in layers:
        xmin = min(chans)
        for r, z in planes.items():
            for x in range(9, xmin, -2):                       # chain R9 S8 R7 ... S(xmin)
                i = (9 - x) // 2
                if i and i % 2 == (0 if z % 2 else 1):
                    # every other link is a dust dot: a strong S beside it feeds it, it powers the
                    # next S weakly (enough for that S's torch and for the next repeater). Planes
                    # alternate which links are dust, so no dust touches dust in a neighbour plane.
                    b.dust(x, R, z, 'light_gray_concrete')
                else:
                    b.rep(x, R, z, 'east', 'light_gray_concrete')
            for x, ch in chans.items():
                b.put(x, R, z, 'orange_wool')                  # S
                if not lit(r, ch):
                    b.put(x, R + 1, z, 'redstone_torch[lit=true]')
                b.put(x, R + 2, z, 'blue_concrete')            # K
                b.put(x, R + 3, z, 'redstone_wire')
        for x, ch in chans.items():                            # wire stub forward to the probe
            for z in range(ZF, zs[0]):
                if FRONT_REP and z == ZF:
                    b.rep(x, R + 3, z, 'south', f'{COLOR[ch]}_concrete')
                else:
                    b.dust(x, R + 3, z, f'{COLOR[ch]}_concrete')
            for z in range(zs[0], zs[-1] + 1):
                if (x, R + 3, z) not in b.s.blocks:            # bridge over planes without a cell
                    b.dust(x, R + 3, z, f'{COLOR[ch]}_concrete')
            wires[ch] = (x, R + 3, ZF)
            b.probe(f'{tag}_{ch}', x, R + 3, ZF)
    return wires


def climb(b):
    """n from the lower hub (dust on K at (8, Y0+2, HA)) up to the upper INP dust (8, Y1, HC)."""
    b.cmp(8, Y0 + 2, HB, 'north', sup=D['sup'])                # Cc reads n, outputs into c1_0
    c1 = [(8, Y0 + 2 + i, HC + (i % 2)) for i in range(8)]     # 8 cells: n .. n-7
    I = (9, Y0 + 9, HC + 1)                                    # inverter: rear 15, side c1_7
    c2 = [(9, Y0 + 9, HC + 2), (9, Y0 + 10, HC + 3), (9, Y0 + 11, HC + 2), (9, Y0 + 12, HC + 1),
          (9, Y0 + 13, HC), (9, Y0 + 14, HC + 1), (9, Y0 + 15, HC), (8, Y0 + 15, HC)]
    for (x, y, z) in c1 + c2[:-1]:
        b.dust(x, y, z, 'red_stained_glass')
    b.cmp(*I, 'north', mode='subtract', sup=D['sup'])
    b.put(9, Y0 + 9, HC, 'redstone_block')
    return c2[-1]


def build(name='v3_rom'):
    b = B(name)
    lo = slice_dec(b, (8, 9, 10), Y0, HA, 7)
    inp_up = climb(b)
    b.dust(*inp_up, D['sup'])
    up = slice_dec(b, (8, 9, 10), Y1, HA, 6, inp_is_dust=True, offset=1)
    for k, (x, y, z) in lo.items():
        tower(b, z, y, LOWER[-1][0])
        b.probe(f'slo{k}', x, y, z)
    for k, (x, y, z) in up.items():
        tower(b, z, y, UPPER[-1][0])
        b.probe(f'sup{k}', x, y, z)
    bank(b, LOWER_PLANE, LOWER, 'lo')
    bank(b, UPPER_PLANE, UPPER, 'up')
    x, y, z = 8, Y0, HC                                        # test source behind lower INP
    b.cmp(x, y, z + 1, 'south', sup=D['sup'])
    b.put(x, y, z + 2, 'white_wool'); b.probe('in', x, y, z + 2)
    return b


if __name__ == '__main__':
    b = build()
    print(b.save(os.path.join(HERE, 'v3_rom.schem')), len(b.s.blocks))

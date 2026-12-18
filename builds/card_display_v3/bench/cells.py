"""v3 bench cells. Each writes <name>.schem + <name>.json (probe positions)."""
import os
import sys
from lib import B, HERE

OUT = HERE


def fork():
    """T2: one comparator into a plain solid block, two comparators facing away from it."""
    b = B('t2_fork')
    b.put(0, 1, 0, 'white_wool'); b.probe('in', 0, 1, 0)          # test source: fill = n
    b.cmp(1, 1, 0, 'west')                                         # C0 reads n
    b.put(2, 1, 0, 'red_concrete')                                  # solid sample block
    b.cmp(2, 1, -1, 'south'); b.probe('outA', 2, 1, -1)           # C2 -> branch A (north)
    b.cmp(2, 1, 1, 'north'); b.probe('outB', 2, 1, 1)             # C3 -> branch B (south)
    for i in range(2, 6):                                          # loads: dust runs
        b.dust(2, 1, -i); b.dust(2, 1, i)
    b.probe('loadA', 2, 1, -2); b.probe('loadB', 2, 1, 2)
    return b


def vacw(levels=16):
    """T5a: vertical analog comparator wire, 3x3 spiral, 1 comparator per block of rise.
    Comparator blocks = red concrete (hex colour), supports = red stained glass."""
    b = B('t5_vertical_acw')
    E = [(1, 0), (2, 1), (1, 2), (0, 1)]                            # comparator cells (edge mids)
    K = [(0, 0), (2, 0), (2, 2), (0, 2)]                            # corner blocks
    F = {(-1, 0): 'west', (0, -1): 'north', (1, 0): 'east', (0, 1): 'south'}
    b.put(0, 0, 0, 'white_wool'); b.probe('in', 0, 0, 0)
    for i in range(levels):
        (ex, ez), (kx, kz) = E[i % 4], K[i % 4]
        nx, nz = K[(i + 1) % 4]
        b.cmp(ex, i, ez, F[(kx - ex, kz - ez)], sup='red_stained_glass')
        b.put(nx, i, nz, 'red_concrete')
        b.put(nx, i + 1, nz, 'redstone_wire')
        b.probe(f'L{i}', ex, i, ez)
    b.probe('out', nx, levels, nz)
    return b


def ladder(height=44, glass='lime_stained_glass'):
    """T5b: digital glass tower (zig-zag dust on stained glass), repeater hop every 14 rise.
    Hop shifts the tower between x=0 and x=2; footprint 3 x 2."""
    b = B('t5_glass_tower')
    b.put(0, 1, 2, 'lever[face=floor,facing=north,powered=false]'); b.probe('lever', 0, 1, 2)
    b.put(0, 0, 2, 'gray_concrete')
    x, h, seg = 0, 1, 0
    b.put(x, 0, 1, glass); b.put(x, 1, 1, 'redstone_wire')
    while h < height:
        if seg == 14:                                               # regenerate: hop sideways
            z = h % 2
            nx = 2 - x
            b.put(1, h, z, f'repeater[facing={"west" if nx > x else "east"},delay=1]')
            b.put(1, h - 1, z, glass)
            b.put(nx, h - 1, z, glass); b.put(nx, h, z, 'redstone_wire')
            x, seg = nx, 0
            continue
        h += 1
        z = h % 2
        b.put(x, h - 1, z, glass); b.put(x, h, z, 'redstone_wire')
        seg += 1
    b.probe('top', x, h, h % 2)
    return b


def asw(d=7):
    """T6: analog subtraction wire pair: d losses, invert (15 - x), d losses, invert."""
    b = B('t6_asw_pair')
    b.put(0, 1, 0, 'white_wool'); b.probe('in', 0, 1, 0)
    b.cmp(1, 1, 0, 'west')                                          # injects x into dust at x=2
    for i in range(d + 1):                                          # run 1: d losses
        b.dust(2 + i, 1, 0)
    xe = 2 + d                                                      # last dust (x - d)
    b.cmp(xe + 1, 1, 0, 'south', mode='subtract')                   # I1: rear 15, side = run 1
    b.put(xe + 1, 1, 1, 'redstone_block')
    for i in range(d + 1):                                          # run 2 along -z
        b.dust(xe + 1, 1, -1 - i)
    ze = -2 - d
    b.cmp(xe + 1, 1, ze, 'east', mode='subtract')                   # I2: rear 15, side = run 2
    b.put(xe + 2, 1, ze, 'redstone_block')
    b.probe('out', xe + 1, 1, ze)
    return b


def fold(d=7):
    """T7: fold encoder (m = max(n, 15-n) in 8..15, bank bit b = n>=8), m through an ASW pair."""
    b = B('t7_fold')
    b.put(-1, 1, 0, 'white_wool'); b.probe('in', -1, 1, 0)
    b.cmp(0, 1, 0, 'west')
    b.put(1, 1, 0, 'red_concrete')                                  # N: strong n
    b.dust(1, 1, -1)                                                # n -> side of S
    b.cmp(1, 1, -2, 'west', mode='subtract'); b.put(0, 1, -2, 'redstone_block')   # S = 15 - n
    b.dust(2, 1, 0)                                                 # n -> rear of Ca
    b.cmp(2, 1, -1, 'south')                                        # Ca = n
    b.put(2, 1, -2, 'red_concrete')                                 # M = max(n, 15 - n)
    b.cmp(3, 1, -2, 'west'); b.probe('m', 3, 1, -2)                 # m
    # bank bit: n >= 8  (comparator rear n, side constant 8)
    b.cmp(1, 1, 1, 'north')
    b.put(1, 1, 2, 'red_concrete')
    b.cmp(1, 1, 3, 'north'); b.probe('bk', 1, 1, 3)
    for i in range(8):                                              # constant 8 at (0,1,3)
        b.dust(-i, 1, 3)
    b.put(-8, 1, 3, 'redstone_block')
    b.rep(1, 1, 4, 'north'); b.probe('b', 1, 1, 4)
    # m through an ASW pair (d losses each)
    for i in range(d + 1):
        b.dust(4 + i, 1, -2)
    xe = 4 + d
    b.cmp(xe + 1, 1, -2, 'south', mode='subtract'); b.put(xe + 1, 1, -1, 'redstone_block')
    for i in range(d + 1):
        b.dust(xe + 1, 1, -3 - i)
    ze = -4 - d
    b.cmp(xe + 1, 1, ze, 'east', mode='subtract'); b.put(xe + 2, 1, ze, 'redstone_block')
    b.probe('m_far', xe + 1, 1, ze)
    return b


def vredcoder(ranks=13, h0=2):
    """T4: vertical two-rail redcoder on stained-glass ladders. Rail L (x=1) and L' = L-1 (x=3)
    climb 1 per block, so rank k sits at height h0+k-1: A = L>=1 (s>=k), B = L'>=1 (s>=k+1),
    sel = A and not B in one subtract comparator. Gates alternate sides with ladder parity."""
    b = B('t4_vertical_redcoder')
    gl = {1: 'orange_stained_glass', 3: 'yellow_stained_glass'}
    top = h0 + ranks - 1
    for x in (1, 3):
        for h in range(h0, top + 1):
            z = h % 2
            b.put(x, h - 1, z, gl[x]); b.put(x, h, z, 'redstone_wire')
    assert h0 % 2 == 0
    b.put(-1, h0, 0, 'white_wool'); b.probe('inL', -1, h0, 0)      # test sources (fill = s)
    b.cmp(0, h0, 0, 'west')
    b.put(6, h0, 0, 'white_wool'); b.probe('inLp', 6, h0, 0)
    b.cmp(5, h0, 0, 'east')
    b.dust(4, h0, 0)                                                # one extra loss for L'
    for k in range(1, ranks + 1):
        h = h0 + k - 1
        zb, sg = (0, -1) if h % 2 == 0 else (1, 1)
        f = 'south' if sg < 0 else 'north'                          # input toward the rail
        b.rep(1, h, zb + sg, f)                                     # RA: A
        b.cmp(1, h, zb + 2 * sg, f, mode='subtract')                # CS: A and not B
        b.probe(f'sel{k}', 1, h, zb + 2 * sg)
        b.rep(3, h, zb + sg, f)                                     # B tap
        b.put(3, h, zb + 2 * sg, 'yellow_concrete')
        b.rep(2, h, zb + 2 * sg, 'east')                            # B -> side of CS
    return b


def v2slice():
    """T3 baseline: the v2 per-word slice decoder (two dust lines along z) for 16 words."""
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'card_display_v2'))
    import gen
    b = B('t3_v2_slice_decoder')
    g = gen.Build('x'); g.s = b.s
    pz = [0, None] + list(range(16, 1, -1))
    pz = [0] + list(range(16, 1, -1))
    hub = (17, 18, 19)
    gen.decoder(g, pz, hub, 0, True)
    for k in range(16):
        b.probe(f'sel{k}', 10, gen.YD + 3, pz[k] + gen.ZOFF)
    b.probe('in', 8, gen.YD, hub[2] + 2 + gen.ZOFF)
    return b


if __name__ == '__main__':
    for f in (fork, vacw, ladder, asw, fold, vredcoder, v2slice):
        c = f()
        print(c.s.name, c.save(os.path.join(OUT, c.s.name + '.schem')))


def offset7():
    """Upper-bank leg: s -> max(s - 7, 0) with a subtract comparator (side = constant 7)."""
    b = B('t2b_offset7')
    b.put(0, 1, 0, 'white_wool'); b.probe('in', 0, 1, 0)
    b.cmp(1, 1, 0, 'west', mode='subtract'); b.probe('out', 1, 1, 0)
    for i in range(9):                                  # dust from a redstone block: 7 at (1,1,1)
        b.dust(1, 1, 1 + i)
    b.put(1, 1, 10, 'redstone_block')
    b.dust(2, 1, 0)                                     # load
    return b


if __name__ == '__main__':
    c = offset7(); print(c.s.name, c.save(os.path.join(OUT, c.s.name + '.schem')))

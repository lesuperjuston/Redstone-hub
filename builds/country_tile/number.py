"""Number display of the country tile: signal strength 0-15 -> a giant two-digit number set into the floor.

  python3 number.py  -> number_test.schem (value on the wool block 'S')

Floor is y=0, x 0..20, z 0..20 (z grows toward the player). Layers, top down:
   0        lamps
  -1..-3    torches and fan-out: a segment is OFF while its line is powered
  -4..-7    segment ROM. Rows run along z at y=-4 (low = this digit is showing), columns along x at y=-6 (high = off)
  -8, -9    row jogs and the 'ten' line
  -10,-11   digit = S or S-10, then one-of-ten decoder on a falling dust line
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'hex_counter'))
from parts import P  # noqa: E402

SEG, COL, ROW, DEC, HEX, TEN = ('light_gray_concrete', 'cyan_concrete', 'blue_concrete', 'gray_concrete',
                                'orange_concrete', 'pink_concrete')
D = -10
# column z, sink x, rows that switch the segment off (7-segment font; 6 with top bar, 9 with bottom bar)
COLS = {'a': (6, 10, (1, 4)), 'f': (8, 6, (1, 2, 3, 7)), 'g': (10, 10, (1, 7)), 'b': (12, 19, (5,)),
        'e': (14, 6, (1, 3, 4, 5, 7)), 'c': (16, 19, (2,)), 'd': (18, 10, (1, 4, 7))}
# the same display read from the other side (tile_front.py): every lamp bar keeps its place and wiring but shows the
# segment opposite it, top for bottom. Keys are places, SHOWS says which segment is seen there.
SHOWS = {'a': 'd', 'f': 'e', 'g': 'g', 'b': 'c', 'e': 'f', 'c': 'b', 'd': 'a', 't': 't'}
FLIP = {'a': (6, 10, (1, 4, 7)), 'f': (8, 6, (1, 3, 4, 5, 7, 9)), 'g': (10, 10, (1, 7)), 'b': (12, 19, (2,)),
        'e': (14, 6, (1, 2, 3, 7)), 'c': (16, 19, (5,)), 'd': (18, 10, (1, 4))}
ROWX = {1: 0, 3: 2, 5: 4, 7: 8, 2: 13, 4: 15}
NEAR_FLIP = (0, 2, 4, 8, 13, 15)              # flipped: also clears the keypad shaft and the owner row (z 1..4)
NEAR = (8, 13)                               # these rows climb at z=5, not 4: the owner row's dust runs at z=3 there
OFF = {'a': {1, 4}, 'b': {5, 6}, 'c': {2}, 'd': {1, 4, 7}, 'e': {1, 3, 4, 5, 7, 9}, 'f': {1, 2, 3, 7}, 'g': {0, 1, 7}}
LAMPS = {'a': [(x, z) for x in range(11, 15) for z in (6, 7)], 'g': [(x, z) for x in range(11, 15) for z in (11, 12)],
         'd': [(x, z) for x in range(11, 15) for z in (16, 17)],
         'f': [(x, z) for x in (8, 9) for z in range(6, 11)], 'e': [(x, z) for x in (8, 9) for z in range(13, 18)],
         'b': [(x, z) for x in (16, 17) for z in range(6, 11)], 'c': [(x, z) for x in (16, 17) for z in range(13, 18)],
         't': [(x, z) for x in (3, 4) for z in range(6, 18)]}


def tower(p, x, z, y0, y1, base):
    """block at y0, then torch/block pairs up to a block at y1 (one inversion per 2 levels)"""
    p.blk(x, z, y=y0, block=base)
    for y in range(y0 + 1, y1, 2):
        p.torch(x, z, y=y); p.blk(x, z, y=y + 1, block=base)


def segments(p, flip=False):
    p.base = SEG
    for s, cells in LAMPS.items():
        for x, z in cells: p.lamp(x, z, y=0, name=f'{SHOWS[s] if flip else s}_{x}_{z}')
    def fan(line, rep, blk, out, n):               # n taps: line dust -> repeater -> block -> torch -> lamp + its neighbour
        for k in n:
            p.dust(*line(k), y=-2); p.rep(*rep(k), out, y=-2); p.blk(*blk(k), y=-2); p.torch(*blk(k), y=-1)
    H, U, L = range(11, 15), range(6, 11), range(13, 18)
    # top bar: fed from inside the digit, so z=5 stays clear of the owner row; a block, not dust, next to segment f
    fan(lambda x: (x, 8), lambda x: (x, 7), lambda x: (x, 6), 'n', H); p.rep(10, 7, 's', y=-2); p.blk(10, 8, y=-2)
    fan(lambda x: (x, 10), lambda x: (x, 11), lambda x: (x, 12), 's', H)
    fan(lambda x: (x, 18), lambda x: (x, 17), lambda x: (x, 16), 'n', H)
    for r in (U, L):
        fan(lambda z: (7, z), lambda z: (8, z), lambda z: (9, z), 'e', r)
        fan(lambda z: (18, z), lambda z: (17, z), lambda z: (16, z), 'w', r)
    fan(lambda z: (2, z), lambda z: (3, z), lambda z: (4, z), 'e', range(6, 18))
    p.dust(19, 11, y=-2); p.dust(18, 11, y=-2)
    p.dust(2, 18, y=-2); p.dust(2, 19, y=-2)


def rom(p, flip=False):
    cols, rowx = (FLIP, {**ROWX, 9: 11}) if flip else (COLS, ROWX)
    near = NEAR_FLIP if flip else NEAR
    cross = {'a': near}
    if flip: cross.update(e=(10,), c=(10,))          # row 9 climbs at (10, 15), between these two columns
    for d, x in rowx.items():
        last = max(z for z, _, rows in cols.values() if d in rows)
        if d == 9:                                   # runs back from z=15 to column f; passes the g tower at z=10
            tower(p, 10, 15, -8, -4, ROW); p.base = ROW
            for z in range(15, 7, -1): p.rep(x, z, 'n', y=-4) if z == 10 else p.dust(x, z, y=-4)
            continue
        z0 = 5 if x in near else 4
        tower(p, x, z0, -8, -4, ROW)
        p.base = ROW
        for z in range(z0 + 1, last + 1): p.dust(x, z, y=-4)
    for s, (z, sink, rows) in cols.items():
        p.base = COL
        xs = [rowx[d] + 1 for d in rows]
        for x in range(min(xs + [sink]), max(xs + [sink]) + 1):
            if x in cross.get(s, ()): p.rep(x, z, 'e' if x < sink else 'w', y=-6)    # passes a powered tower
            elif x != sink: p.dust(x, z, y=-6)
        for x in xs: p.torch(x, z, y=-5, wall='e')
        tower(p, sink, z, -6, -2, COL)
    # digits that touch a single column join it directly: 0 -> g, 6 -> b, 9 -> e (flipped: 6 -> place c)
    p.base = COL
    p.dust(11, 10, y=-6); tower(p, 12, 10, -8, -6, DEC)
    if flip: tower(p, 17, 15, -8, -6, DEC)
    else: tower(p, 18, 11, -8, -6, DEC); tower(p, 9, 15, -8, -6, DEC)


def decoder(p, flip=False):
    p.y = D; p.base = DEC
    for x in list(range(0, 9)) + list(range(12, 19)): p.dust(x, 18)
    def tap(x): p.rep(x, 17, 'n'); p.blk(x, 16)
    def near(x, kill=True):                          # digit on x: comparator row z=15
        tap(x); p.cmp(x, 15, 'n')
        if kill: tap(x + 1); p.dust(x + 1, 15)
        tower(p, x, 14, D, -8, DEC)
    def far(x):                                      # same, two rows further so the kill dusts don't touch
        for q in (x, x + 1): tap(q); p.rep(q, 15, 'n'); p.blk(q, 14)
        p.cmp(x, 13, 'n'); p.dust(x + 1, 13); tower(p, x, 12, D, -8, DEC)
    near(0); far(2); near(4); far(6); near(8, kill=False)                 # 1 3 5 7 9
    p.rblock(11, 16); p.cmp(11, 15, 'n'); tap(12); p.dust(12, 15); tower(p, 11, 14, D, -8, DEC)   # 0
    far(13); near(15); far(17)                                             # 2 4 6
    p.base = ROW; y = -8
    for x, z in ((0, 13), (2, 11), (4, 13), (13, 11), (15, 13)):
        for q in range(6 if x in (NEAR_FLIP if flip else NEAR) else 5, z + 1): p.dust(x, q, y=y)
    p.dust(6, 11, y=y); p.dust(7, 11, y=y)
    for q in range(6, 12): p.dust(8, q, y=y)
    p.dust(8, 15, y=y)                               # lone dust: powers all four sides
    for x, z in ((9, 15), (17, 13), (17, 14)) if flip else ((17, 11),): p.dust(x, z, y=y)
    p.dust(11, 13, y=y); p.rep(11, 12, 'n', y=y); p.blk(11, 11, y=y); p.dust(11, 10, y=y)


def split(p):
    """S on block (18,-10,8): ten = S > 9, digit = S - 10 if ten else S, then the digit goes to both decoder lines."""
    p.y = D; C = 'compare'
    p.base = TEN
    p.cmp(18, 7, 'n'); p.cmp(19, 7, 'w', C); p.barrel(20, 7, 9); p.rep(18, 6, 'n'); p.blk(18, 5)
    for x, z in ((17, 5), (16, 5), (15, 5), (15, 6)): p.dust(x, z)
    p.rep(15, 7, 's')
    p.base = HEX
    p.cmp(17, 8, 'w', C); p.blk(16, 8); p.cmp(15, 8, 'w'); p.dust(14, 8)
    p.cmp(16, 9, 's', C); p.blk(16, 10); p.cmp(15, 10, 'w'); p.cmp(15, 11, 'n', C); p.barrel(15, 12, 10)
    p.blk(14, 10); p.cmp(14, 9, 'n', C)
    p.cmp(13, 8, 'w', C); p.blk(12, 8); p.cmp(11, 8, 'w', C); p.blk(10, 8)
    for z in range(9, 20, 2): p.cmp(10, z, 's', C); p.blk(10, z + 1)
    p.cmp(9, 20, 'w', C); p.blk(8, 20); p.dust(7, 20); p.blk(6, 20); p.cmp(5, 20, 'w', C); p.blk(4, 20); p.dust(3, 20)
    p.blk(2, 20); p.cmp(1, 20, 'w', C); p.blk(0, 20); p.cmp(0, 19, 'n', C)
    p.cmp(11, 20, 'e', C); p.blk(12, 20); p.cmp(12, 19, 'n', C)
    # ten -> left digit
    p.base = TEN
    p.dust(19, 5); p.dust(20, 5, y=-9); y = -8
    for z in range(6, 18):
        p.rep(20, z, 's', y=y) if z == 12 else p.dust(20, z, y=y)
    for x in range(19, 3, -1):
        p.rep(x, 17, 'w', y=y) if x == 14 else p.dust(x, 17, y=y)
    for x, z in ((4, 18), (4, 19), (4, 20), (3, 20)): p.dust(x, z, y=y)
    tower(p, 2, 20, -8, -2, TEN)


def number(p, flip=False):
    segments(p, flip); rom(p, flip); decoder(p, flip); split(p)


if __name__ == '__main__':
    flip = 'flip' in sys.argv; name = 'number_test_flip' if flip else 'number_test'
    p = P(name); number(p, flip)
    p.wool(18, 8, y=D, name='S')
    print(p.save(os.path.join(HERE, name + '.schem')))

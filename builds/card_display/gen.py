"""Card-rank display: 10x10 wall display (pixels 1 wide x 2 lamps tall) with a 15-word image ROM.

One tile is exactly 11 blocks wide (x = 0..10) and tiles side by side.
Input: one hex signal (0-15) into the red wool at the back.
  0 blank, 1 A, 2-10, 11 J, 12 Q, 13 K, 14 A, 15 X.

Layout (logical z; the file is shifted so the lamp face is z = 0):
  z = -2 lamps, -1 wall torches + upper driver blocks, 0 driver blocks.
  Row r (0 = bottom) pixel line runs at height Y_r = 33 + 2r from z = 1 back to its
  tower row at z = T_r = 2 + 4r. Each tower is a torch NOR chain from y = 3 up to Y_r;
  word planes at z = 4m inject into every second stage, so each tower ORs its glyph bits.
  Buses for the 16 word slots run along x = 10 at heights 3 + 2*slot.
  Decoder at the back: two fading dust staircases (x = 8) tap ">= v" and ">= v+1" into one
  riser tower per word (x = 10, z = 44 + i), which leaves exactly "== v".

Usage: python3 gen.py [out.schem]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
sys.path.insert(0, HERE)
from schem import Schematic, Tag, BYTE  # noqa: E402
from glyphs import bits  # noqa: E402

H0 = 3            # ROM stage 0 height
YS = 1            # decoder staircase base
Y0 = H0 + 30      # bottom pixel row line height
ZB = 44           # first decoder riser
ROWS = 10
ZOFF = 2          # shift so the lamp face lands on z = 0 in the file


def T(r): return 2 + 4 * r          # tower row depth
def P(m): return 4 * m              # word plane depth
def HJ(j): return H0 + 4 * j        # injecting stage height


# word slots: slot g lives on bus height 3 + 2g; slot 14 is unused
RISER_SLOT = list(range(14)) + [15]                 # riser i -> slot
SLOT_RISER = {g: i for i, g in enumerate(RISER_SLOT)}
USED = set(RISER_SLOT)
SLOT_VALUE = {g: SLOT_RISER[g] + 1 for g in USED}    # riser i decodes value i + 1
VALUE_GLYPH = {1: 'A', 11: 'J', 12: 'Q', 13: 'K', 14: 'A', 15: 'X'}
for v in range(2, 11):
    VALUE_GLYPH[v] = str(v)

M = dict(
    tower='light_gray_concrete', plane0='light_blue_wool', plane1='orange_wool', cut='black_wool',
    sup='gray_concrete', busE='yellow_concrete', busO='lime_concrete', riser='white_concrete',
    lsup='magenta_wool', inp='red_wool', slab='stone', line='blue_concrete', drive='black_concrete',
    frame='black_concrete', lamp='redstone_lamp',
)


class Build:
    def __init__(self):
        self.s = Schematic()
        self.s.name, self.s.author = 'card_rank_display', 'Claude'

    def put(self, x, y, z, st, overwrite=False):
        k = (x, y, z + ZOFF)
        st = st if ':' in st else 'minecraft:' + st
        from schem import format_state, parse_state
        norm = format_state(*parse_state(st))
        if k in self.s.blocks and not overwrite and self.s.blocks[k] != norm:
            raise ValueError(f'collision at {(x, y, z)}: {self.s.blocks[k]} vs {norm}')
        self.s.set(x, y, z + ZOFF, st)

    def rep(self, x, y, z, facing, sup):
        self.put(x, y, z, f'repeater[facing={facing},delay=1]')
        self.put(x, y - 1, z, sup)

    def dust(self, x, y, z, sup=None):
        self.put(x, y, z, 'redstone_wire')
        if sup:
            self.put(x, y - 1, z, sup)

    def sign(self, x, y, z, lines, rotation=0):
        self.put(x, y, z, f'oak_sign[rotation={rotation}]')
        msgs = ['{"text":"%s"}' % t for t in (lines + ['', '', '', ''])[:4]]
        empty = ['{"text":""}'] * 4
        self.s.entities[(x, y, z + ZOFF)] = {
            'id': 'minecraft:sign', 'is_waxed': Tag(BYTE, 0),
            'front_text': {'messages': msgs, 'color': 'black', 'has_glowing_text': Tag(BYTE, 0)},
            'back_text': {'messages': empty, 'color': 'black', 'has_glowing_text': Tag(BYTE, 0)},
        }



def line_patterns(n, forbid=()):
    """Two interleaved column patterns of length n (index 0 = next to the tower).
    Elements: R repeater, D<k> dust run, Bs block hard-powered by a repeater, Bw block powered by dust.
    Returns (even_cols, odd_cols) minimising total repeaters."""
    def nxt(p, e):
        if e == 'R':
            return 'R'
        if e == 'D':
            if p in ('R', 'Bs'):
                return 'D1'
            if p[0] == 'D' and int(p[1:]) < 12:
                return 'D' + str(int(p[1:]) + 1)
            return None
        if e == 'B':
            if p == 'R':
                return 'Bs'
            if p[0] == 'D':
                return 'Bw'
        return None
    best = {('R', 'R'): (2, [('R', 'R')])}
    for i in range(1, n):
        nb = {}
        for (pe, po), (cost, path) in best.items():
            for ee in 'RDB':
                se = nxt(pe, ee)
                if not se:
                    continue
                for eo in 'RDB':
                    so = nxt(po, eo)
                    if not so:
                        continue
                    de, do = se[0] == 'D', so[0] == 'D'
                    if de and do:
                        continue
                    if i in forbid and (de or do):
                        continue
                    if (se == 'Bs' and do) or (so == 'Bs' and de):
                        continue
                    c = cost + (ee == 'R') + (eo == 'R')
                    k = (se, so)
                    if k not in nb or nb[k][0] > c:
                        nb[k] = (c, path + [k])
        best = nb
    ends = [(c, p) for (se, so), (c, p) in best.items() if se[0] in 'RD' and so[0] in 'RD']
    c, p = min(ends, key=lambda t: t[0])
    return [a for a, _ in p], [b for _, b in p]


def pixel_on(r, x, slot):
    """Row r counts from the bottom; x = 0 is the viewer's right (they look south, +z)."""
    g = bits(VALUE_GLYPH[SLOT_VALUE[slot]])
    return g[ROWS - 1 - r][9 - x]


def build(levers=False):
    b = Build()

    # ---------------- display face
    for r in range(ROWS):
        y = Y0 + 2 * r
        for x in range(10):
            b.put(x, y, -2, M['lamp'])
            b.put(x, y + 1, -2, M['lamp'])
            b.put(x, y, -1, 'redstone_wall_torch[facing=north,lit=true]')
            b.put(x, y + 1, -1, M['drive'])
            b.put(x, y, 0, M['drive'])
    for y in range(Y0 - 1, Y0 + 2 * ROWS + 1):
        b.put(10, y, -2, M['frame'])
    for x in range(10):
        b.put(x, Y0 - 1, -2, M['frame'])
        b.put(x, Y0 + 2 * ROWS, -2, M['frame'])

    # ---------------- pixel lines (tower top -> driver block)
    # Fast "weak" lines: repeater, dust, dust, block; even and odd columns are phased so their
    # dust never touches, and no strongly powered block sits next to the other column's dust.
    for r in range(ROWS):
        y, t = Y0 + 2 * r, T(r)
        start = t - 1 if r % 2 == 0 else t - 2
        forbid = set()
        if r % 2 == 0 and r > 0:      # row r-1's inversion torch hard-powers the slab under z = T(r-1)-1
            forbid.add(start - (T(r - 1) - 1))
        seq_e, seq_o = line_patterns(start, forbid)
        for x in range(10):
            for z in range(1, t):
                b.put(x, y - 1, z, M['slab'])
            if r % 2 == 1:            # tower top = pixel here: invert with a wall torch
                b.put(x, y, t - 1, 'redstone_wall_torch[facing=north,lit=true]', overwrite=True)
            seq = seq_e if x % 2 == 0 else seq_o
            for k, e in enumerate(seq):
                z = start - k
                if e == 'R':
                    b.put(x, y, z, 'repeater[facing=south,delay=1]')
                elif e[0] == 'D':
                    b.put(x, y, z, 'redstone_wire')
                else:
                    b.put(x, y, z, M['line'])

    # ---------------- ROM towers
    for r in range(ROWS):
        for x in range(10):
            for y in range(H0, Y0 + 2 * r + 1):
                b.put(x, y, T(r), M['tower'] if (y - H0) % 2 == 0 else 'redstone_torch[lit=true]')

    # ---------------- injection repeaters (the image bits)
    for r in range(ROWS):
        for j in range(8):
            for side, z, facing, m in ((-1, T(r) - 1, 'north', r), (1, T(r) + 1, 'south', r + 1)):
                g = 2 * j + m % 2
                if g not in USED:
                    continue
                for x in range(10):
                    if pixel_on(r, x, g):
                        b.rep(x, HJ(j), z, facing, M['sup'])

    # ---------------- word planes
    for m in range(ROWS + 1):
        z, p = P(m), m % 2
        for j in range(8):
            g = 2 * j + p
            if g not in USED:
                continue
            h = HJ(j)
            mat = M['plane0'] if p == 0 else M['plane1']
            if p == 0:
                for x in range(1, 10):
                    b.dust(x, h, z, mat)
                b.put(0, h, z, mat)
                b.dust(0, h + 1, z)
            else:
                for x in range(10):
                    b.put(x, h, z, mat)
                    b.dust(x, h + 1, z)
            b.put(0, h + 2, z, M['cut'])   # stops the next tile's bus from stepping in

    # ---------------- decoder risers: riser i decodes value i+1 and climbs to its bus
    starts = {}
    for i, g in enumerate(RISER_SLOT):
        z, y0, top = ZB + i, YS + i, H0 + 2 * g
        m = top - y0
        for k in range(m + 1):
            b.put(10, y0 + k, z, M['riser'] if k % 2 == 0 else 'redstone_torch[lit=true]')
        n = m // 2
        top_is_torch = m % 2 == 1
        value_is_e = (n % 2 == 1) if top_is_torch else (n % 2 == 0)
        if value_is_e:
            starts[g] = ['R']
        elif not top_is_torch:
            starts[g] = ['T', 'R']
        else:
            starts[g] = ['R', 'B', 'T', 'R']
        b.rep(9, y0, z, 'west', M['sup'])          # tap: input >= v
        # tap: input >= v+1; 2-tick repeater so it changes together with the torch above B0 (no glitch)
        b.put(9, y0 + 2, z, 'repeater[facing=west,delay=2]')
        b.put(9, y0 + 1, z, M['sup'])
        b.dust(8, y0, z, M['lsup'])                # lower staircase: strength s - i
        b.dust(8, y0 + 2, z)                       # upper staircase: strength s - i - 1, on glass
        b.put(8, y0 + 1, z, 'white_stained_glass')
    zi = ZB - 1
    b.put(8, YS, zi, M['inp'])                     # hard-powered copy of the input
    b.dust(8, YS + 1, zi)                          # starts the upper staircase one step behind
    if not levers:
        b.put(8, YS, zi - 1, 'comparator[facing=north,mode=compare]')
        b.put(8, YS - 1, zi - 1, M['sup'])
        b.put(8, YS, zi - 2, M['inp'])             # INPUT wool
        b.sign(8, YS + 1, zi - 2, ['HEX IN: power', 'this red wool', '0 off 1,14 A', '11J 12Q 13K 15X'], rotation=4)
    else:
        # Lever selector: a dust line runs back from the input wool; a lever d blocks along it
        # gives strength 15 - d, so the lever nearest the wool that is on wins.
        b.put(7, YS, zi, 'comparator[facing=west,mode=compare]')   # reads the lever line, hard-powers the copy block
        b.put(7, YS - 1, zi, M['sup'])
        names = {1: 'A', 11: 'J', 12: 'Q', 13: 'K', 14: 'A (high)', 15: 'X'}
        for d in range(15):                        # the comparator reads the dust at d = 0 directly
            z, v = zi + d, 15 - d
            b.dust(6, YS, z, M['sup'])
            b.put(4, YS, z, M['inp'])
            b.put(5, YS, z, 'lever[face=wall,facing=east,powered=false]')
            b.sign(4, YS + 1, z, [f'{v} = {names.get(v, str(v))}'], rotation=4)
        b.put(5, YS, zi + 15, M['inp'])
        b.sign(5, YS + 1, zi + 15, ['LEVERS: one on', 'at a time', 'all off = blank', 'nearest on wins'], rotation=8)

    # ---------------- buses on x = 10
    torch_z = {}
    for g in sorted(USED):
        i = SLOT_RISER[g]
        last = ZB + i - 1
        torch_z[g] = {last - k for k, e in enumerate(starts[g]) if e == 'T'}
    for g in sorted(USED):
        i = SLOT_RISER[g]
        hg = H0 + 2 * g
        p = g % 2
        sup = M['busE'] if p == 0 else M['busO']
        last = ZB + i - 1
        head = {last - k: e for k, e in enumerate(starts[g])}
        forced = torch_z.get(g - 1, set())          # above a torch of bus g-1 (hard-powered support)
        zf = 0 if p == 0 else 4
        for z in range(0, zf):                       # support only: shields the next tile's plane ends
            b.put(10, hg - 1, z, sup)
        for z in range(zf, last + 1):
            b.put(10, hg - 1, z, sup)
            if z in head:
                kind = head[z]
            elif z in forced:
                kind = 'R'
            elif z <= 40:
                kind = 'R' if z % 4 == 2 else 'D'   # repeaters beside every tower row
            else:
                kind = 'R' if (z == 41 or (z == 49 and last >= 52)) else 'D'
            st = {'R': 'repeater[facing=south,delay=1]', 'D': 'redstone_wire',
                  'T': 'redstone_wall_torch[facing=north,lit=true]', 'B': sup}[kind]
            b.put(10, hg, z, st)
    return b


def tiled(n, levers=False):
    one = build(levers).s
    t = Schematic()
    t.name, t.author = f'card_rank_display_x{n}', 'Claude'
    for k in range(n):
        for (x, y, z), st in one.blocks.items():
            t.blocks[(x + 11 * k, y, z)] = st
        for (x, y, z), d in one.entities.items():
            t.entities[(x + 11 * k, y, z)] = d
    return t


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'card_rank_display.schem')
    b = build()
    W, H, L = b.s.save(out)
    print(f'{out}: {W}x{H}x{L}, {len(b.s.blocks)} blocks')
    t3 = os.path.join(os.path.dirname(out), 'card_rank_display_x3.schem')
    print(t3, tiled(3).save(t3))
    lv = os.path.join(os.path.dirname(out), 'card_rank_display_levers.schem')
    print(lv, build(True).s.save(lv))
    lv3 = os.path.join(os.path.dirname(out), 'card_rank_display_levers_x3.schem')
    print(lv3, tiled(3, True).save(lv3))

"""Card-rank display v2: 10x16 wall face (7 rows of 1x2 pixels + border rows) with a stacked
torch-injection ROM. Tile is 11 wide (x = 0..10); tiles go 12 apart (1-block gap).

Stage A: every word is driven by a test lever under its tower (no decoder yet).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import BYTE, Schematic, Tag, format_state, parse_state  # noqa: E402

ZOFF = 2
PITCH = 12
ROWS = 7
Y0 = 20                                   # face row 0 (bottom pixel row) lower lamp
YB = Y0 - 4                             # tower base block (row 0 chain is 1 above)
WORDS = 16                                # word k shows input value k

M = dict(sup='gray_concrete', rsup='light_gray_concrete', s='orange_wool', k='blue_concrete',
         tower='white_concrete', drive='black_concrete', frame='black_concrete', lamp='redstone_lamp')


def load_font():
    f = json.load(open(os.path.join(HERE, 'font.json')))
    fat = ["10010", "10101", "10101", "10101", "10101", "10101", "10010"]
    f['10'] = [''] * 3 + [b for r in fat for b in (''.join(c * 2 for c in r),) * 2] + [''] * 3
    return f


FONT = load_font()
VALUE_GLYPH = {1: 'A', 11: 'J', 12: 'Q', 13: 'K', 14: 'A', 15: 'X'}
for v in range(2, 11):
    VALUE_GLYPH[v] = str(v)


def pix(v, r, k):
    """Is fat pixel k (x = 2k, 2k+1) of face row r (0 = bottom) lit for input v?"""
    if v not in VALUE_GLYPH:
        return False
    rows = FONT[VALUE_GLYPH[v]]
    i = 6 - r
    a, b = rows[3 + 2 * i], rows[4 + 2 * i]
    c = 9 - 2 * k                         # x = 2k is viewer column 9 - 2k
    assert a == b and a[c] == a[c - 1], (v, r, k)
    return a[c] == '1'


class Build:
    def __init__(self, name):
        self.s = Schematic()
        self.s.name, self.s.author = name, 'Claude'

    def put(self, x, y, z, st, overwrite=False):
        k = (x, y, z + ZOFF)
        st = st if ':' in st else 'minecraft:' + st
        norm = format_state(*parse_state(st))
        if k in self.s.blocks and not overwrite and self.s.blocks[k] != norm:
            raise ValueError(f'collision at {(x, y, z)}: {self.s.blocks[k]} vs {norm}')
        self.s.set(x, y, z + ZOFF, st)

    def rep(self, x, y, z, facing, sup=M['sup']):
        self.put(x, y, z, f'repeater[facing={facing},delay=1]')
        self.put(x, y - 1, z, sup)

    def dust(self, x, y, z, sup=M['sup']):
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


def transition(h, tgt):
    """States (one per z step) moving each row of h toward tgt by at most 1 per step.
    None = row absent. A row moving up needs gap >= 3 to the row above (before and after);
    a row moving down needs the same to the row below."""
    h = list(h)
    out = []
    while h != tgt:
        new = list(h)
        act = [r for r in range(ROWS) if h[r] is not None]
        for r in sorted(act, reverse=True):          # rising, top-down
            if h[r] < tgt[r]:
                up = [q for q in act if q > r]
                if up:
                    q = min(up)
                    if h[q] - h[r] < 3 or new[q] - (h[r] + 1) < 2:
                        continue
                new[r] = h[r] + 1
        for r in sorted(act):                        # falling, bottom-up
            if h[r] > tgt[r]:
                dn = [q for q in act if q < r]
                if dn:
                    q = max(dn)
                    if h[r] - h[q] < 3 or (h[r] - 1) - new[q] < 2:
                        continue
                new[r] = h[r] - 1
        assert new != h, ('transition stuck', h, tgt)
        h = new
        out.append(list(h))
        if len(out) % 11 == 9:            # flat pause so every wire can take a repeater
            out += [list(h), list(h)]
    return out


# ---- layout -------------------------------------------------------------------------------------
BAND_ROWS = [[0, 1, 2, 3], [4, 5, 6]]
WB = [Y0, Y0 + 5, Y0 + 12, Y0 + 17]       # ROM wire heights inside a band (tower parity: 5, 7, 5)
PASS = [None] * 4 + [WB[3] + 2, WB[3] + 4, WB[3] + 6]   # rows 4-6 above band A
TOPCHAIN = [WB[len(br) - 1] - 3 for br in BAND_ROWS]


HUB = 3                                   # hub cells behind each band (hA, hB, hC)


def layout():
    """Per row: dict z -> wire height (z >= 4), plane z lists, hub (hA, hB) per band, repeater z sets.
    Band order front->back: [w0][gap][w15 ... w1][hA][hB][hC]."""
    face = [Y0 + 2 * r for r in range(ROWS)]
    hz = {r: {} for r in range(ROWS)}
    z = 4

    def step(rows, vals=None):
        nonlocal z
        for i, r in enumerate(rows):
            hz[r][z] = vals[i] if vals else hz[r][z - 1]
        z += 1

    for _ in range(2):                    # short flat run behind the front split
        step(range(ROWS), face)
    tgtA = [WB[0], WB[1], WB[2], WB[3]] + PASS[4:]
    for st in transition(face, tgtA):
        step(range(ROWS), st)
    for _ in range(3):
        step(range(ROWS))
    planes, hubs = [], []
    for band, rows in enumerate(BAND_ROWS):
        live = list(range(rows[0], ROWS))
        pz = [None] * WORDS
        for k in [0, 'gap'] + list(range(WORDS - 1, 0, -1)):
            if k != 'gap':
                pz[k] = z
            step(live)
        through = [r for r in live if r not in rows]          # rows passing over this band's hub
        hubs.append(tuple(range(z, z + HUB)))
        if through:
            for _ in range(HUB):
                step(through)
        else:
            z += HUB
        planes.append(pz)
        if band == 0:
            cur = [None] * 4 + [hz[r][z - 1] for r in range(4, ROWS)]
            tgtB = [None] * 4 + WB[:3]
            for st in transition(cur, tgtB):
                step(range(4, ROWS), st[4:])
            for _ in range(3):
                step(range(4, ROWS))
    # repeaters: greedy from each row's far end. src = nearest cell known to carry 15.
    reps = {}
    for r in range(ROWS):
        band = 0 if r < 4 else 1
        pset = set(planes[band])
        flat = lambda q: all(hz[r].get(q + d) == hz[r][q] for d in (-1, 0, 1)) and q not in pset
        src, rs = max(hz[r]), set()
        while src - 3 > 15:
            # planes between src and the next repeater refresh to 15 but are nearer, so only src matters
            cand = [q for q in range(src - 15, src) if q in hz[r] and flat(q)]
            assert cand, ('no repeater spot', r, src)
            q = min(cand)
            rs.add(q)
            src = q - 1
        reps[r] = rs
    return hz, planes, hubs, reps


def build(levers=False, test_inputs=False):
    b = Build('card_rank_display_v2')
    # ---- face
    for r in range(ROWS):
        y = Y0 + 2 * r
        for x in range(10):
            b.put(x, y, -2, M['lamp'])
            b.put(x, y + 1, -2, M['lamp'])
            b.put(x, y, -1, 'redstone_wall_torch[facing=north,lit=true]')
            b.put(x, y + 1, -1, M['drive'])
            b.put(x, y, 0, M['drive'])
    for x in range(10):                   # decorative border rows (always dark lamps)
        b.put(x, Y0 - 1, -2, M['lamp'])
        b.put(x, Y0 + 2 * ROWS, -2, M['lamp'])
    for y in range(Y0 - 1, Y0 + 2 * ROWS + 1):
        b.put(10, y, -2, M['frame'])
    # ---- front split (z = 1..3)
    for r in range(ROWS):
        y = Y0 + 2 * r
        for k in range(5):
            x0, x1 = 2 * k, 2 * k + 1
            b.rep(x0, y, 1, 'south')
            b.rep(x1, y, 1, 'south')
            if k % 2 == 0:
                b.dust(x0, y, 2)
                b.dust(x1, y, 2)
                b.rep(x0, y, 3, 'south')
            else:
                b.rep(x0, y, 2, 'south')
                b.rep(x1, y, 2, 'south')
                b.dust(x0, y, 3)
                b.dust(x1, y, 3)
    hz, planes, hubs, reps = layout()
    for r in range(ROWS):
        band = 0 if r < 4 else 1
        for x in range(0, 10, 2):
            for z, h in hz[r].items():
                sup = M['k'] if z >= planes[band][0] else M['sup']
                if z in reps[r]:
                    b.rep(x, h, z, 'south', sup)
                else:
                    b.dust(x, h, z, sup)
    # ---- ROM planes + towers
    for band, rows in enumerate(BAND_ROWS):
        for kw, z in enumerate(planes[band]):
            for r in rows:
                w = hz[r][z]
                for x in range(0, 10, 2):
                    b.put(x, w - 3, z, M['s'])
                    if not pix(kw, r, x // 2):        # pixel off -> torch -> wire on -> lamp off
                        b.put(x, w - 2, z, 'redstone_torch[lit=true]')
                for x in range(1, 10, 2):
                    b.rep(x, w - 3, z, 'east', M['rsup'])
            for y in range(YB, TOPCHAIN[band] + 1):
                b.put(10, y, z, M['tower'] if (y - YB) % 2 == 0 else 'redstone_torch[lit=true]')
            if levers:
                b.put(10, YB - 1, z, 'lever[face=ceiling,facing=north,powered=false]')
        if not levers:
            decoder(b, planes[band], hubs[band], band, test_inputs)
    return b, planes, hubs


YD = YB - 4                               # lowest decoder line height (lower line dust at YD)
D = dict(line='red_wool', x='cyan_concrete', sup='gray_concrete', inp='red_wool', hub='pink_concrete')


def decoder(b, pz, hub, band, test):
    """Hex value s at INP selects word s. Two dust lines run along z past every word slice:
    lower (8, YD) and upper (8, YD+2) = lower - 1. Word k (1..15) sits where lower = s-(k-1),
    so A = lower>=1 is s>=k and B = upper>=1 is s>=k+1. Under each ROM tower:
    S_A (10, YD) <- repeater from lower; torch on S_A = not A; X (10, YD+2) <- torch below or
    repeater from upper = (not A) or B; torch on X = A and not B = word selected -> tower base YB."""
    y = YD
    hA, hB, hC = hub
    assert y + 4 == YB
    for k in range(WORDS):
        z = pz[k]
        b.put(10, y + 2, z, D['x'])
        b.put(10, y + 3, z, 'redstone_torch[lit=true]')
        b.rep(9, y + 2, z, 'west', D['sup'])
        if k == 0:
            continue
        b.dust(8, y, z, D['sup'])                          # lower line
        b.dust(8, y + 2, z, D['sup'])                      # upper line
        b.rep(9, y, z, 'west', D['sup'])
        b.put(10, y, z, D['line'])
        b.put(10, y + 1, z, 'redstone_torch[lit=true]')
    # word 0 (blank): X0 = (s >= 1), fed by a side line at x=4 that climbs into (8, y+2, w0)
    z0 = pz[0]
    zmid = hA - 8
    for z in range(z0, hA + 1):
        if z == zmid:
            b.rep(4, y, z, 'south', D['sup'])
        else:
            b.dust(4, y, z, D['sup'])
    b.dust(5, y, z0, D['sup'])
    b.dust(6, y + 1, z0, D['sup'])
    b.dust(7, y + 2, z0, D['sup'])
    b.dust(8, y + 2, z0, D['sup'])
    # hub: INP at (8, y, hC); J's wire comes straight in from behind (8, y, hC+1)
    cmp = lambda x, yy, z, f: (b.put(x, yy, z, f'comparator[facing={f},mode=compare]'), b.put(x, yy - 1, z, D['sup']))
    b.put(8, y, hC, D['inp'])
    cmp(8, y, hB, 'south')                                 # lower: INP -> Cb -> Cl -> lower(w1) = s
    cmp(8, y, hA, 'south')
    cmp(7, y, hC, 'east')                                  # upper: INP -> Ce -> Q0 -> Cz -> Q
    b.put(6, y, hC, D['hub'])
    cmp(6, y, hB, 'south')
    b.put(6, y, hA, D['hub'])
    b.dust(6, y + 1, hA, None)                             # dust on Q = s
    cmp(7, y + 1, hA, 'west')                              # -> K -> upper(hA) = s, upper(w1) = s-1
    b.put(8, y + 1, hA, D['hub'])
    b.dust(8, y + 2, hA, None)
    b.rep(5, y, hA, 'east', D['sup'])                      # word-0 line reads Q
    b.sign(8, y + 1, hC, ['HEX IN ' + 'AB'[band], 'wire straight in', 'to red wool', 'from behind'], rotation=0)
    if test:                              # comparator reading a fill= block emulates J's wire
        cmp(8, y, hC + 1, 'south')
        b.put(8, y, hC + 2, 'white_wool')


def tiled(n, **kw):
    one = build(**kw)[0].s
    t = Schematic()
    t.name, t.author = f'card_rank_display_v2_x{n}', 'Claude'
    for k in range(n):
        for (x, y, z), st in one.blocks.items():
            t.blocks[(x + PITCH * k, y, z)] = st
        for (x, y, z), d in one.entities.items():
            t.entities[(x + PITCH * k, y, z)] = d
    return t


if __name__ == '__main__':
    for name, kw in [('stageA', dict(levers=True)), ('test', dict(test_inputs=True))]:
        out = os.path.join(HERE, name + '.schem')
        b, pz, hubs = build(**kw)
        print(out, b.s.save(out), len(b.s.blocks), 'planes', pz, 'hubs', hubs)
        json.dump({'YMIN': b.s.bounds()[0][1], 'planes': pz, 'hubs': hubs, 'Y0': Y0, 'YB': YB, 'YD': YD,
                   'ZOFF': ZOFF,
                   'pix': {v: [[pix(v, r, k) for k in range(5)] for r in range(ROWS)] for v in range(16)}},
                  open(os.path.join(HERE, name + '.json'), 'w'))
    for name, kw in [('test_x3', dict(test_inputs=True)), ('card_display_v2_x3', {})]:
        out = os.path.join(HERE, name + '.schem')
        print(out, tiled(3, **kw).save(out))
    out = os.path.join(HERE, 'card_display_v2.schem')
    print(out, build()[0].s.save(out))

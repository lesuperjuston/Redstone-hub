"""Country tile, 21 x 21: python3 tile.py -> country_tile.schem. See number.py for the display and layer list.
  -13..-17  army memory (risk_tools/core.py) and key pulse stretchers"""
import os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools'))
sys.path.insert(0, HERE)
import number as N  # noqa: E402
from number import P  # noqa: E402
from core import register, CMPR, VAL, ADD, SUB, AMT, TRIG  # noqa: E402
from wire import Wire  # noqa: E402

M = -16                                      # y offset of the memory (its logic layer is y=1)
KEYS = {'M5': 5, 'M1': 8, 'P1': 12, 'P5': 15}
ONE = 'white_concrete'
TRIES, VERBOSE = 150, '-v' in sys.argv


class Shift(P):
    """P with a y offset, so core.py's absolute heights can be reused underground"""
    dy = 0
    def put(self, x, y, z, st, over=False): super().put(x, y + self.dy, z, st, over)
    def _sup(self, x, y, z, block=None):
        if (x, y - 1 + self.dy, z) not in self.s.blocks: self.put(x, y - 1, z, block or self.base)
    def barrel(self, x, z, k, y=None):
        super().barrel(x, z, k, y)
        X, Y, Z = self.at(x, z, y)
        if self.dy and (X, Y, Z) in self.s.entities: self.s.entities[X, Y + self.dy, Z] = self.s.entities.pop((X, Y, Z))


def memory(p):
    p.dy, p.ox, p.oz, p.y = M, 10, 11, 1
    register(p)
    # count -> number display: up the east edge, one comparator per level, exact strength
    p.base = VAL
    p.cmp(9, 7, 'e', CMPR); p.blk(10, 7)
    for k in range(5):
        z = 7 - 2 * k
        p.dust(10, z, y=2 + k); p.cmp(10, z - 1, 'n', CMPR, y=2 + k); p.blk(10, z - 2, y=2 + k)
    p.dy = 0; p.ox = p.oz = 0
    p.cmp(19, 8, 'w', CMPR, y=-10); p.blk(18, 8, y=-10)
    p.dy, p.ox, p.oz = M, 10, 11
    # S - n
    p.base = AMT
    p.dust(0, 0); p.cmp(-1, 0, 'e', CMPR); p.blk(-2, 0); p.cmp(-3, 0, 'e', CMPR); p.blk(-4, 0)
    p.base = SUB
    p.cmp(1, 0, 's'); p.blk(-1, -2); p.torch(0, -2, wall='e'); p.rep(0, -1, 's'); p.dust(-1, -3)
    # add gate
    p.base = ADD
    p.dust(6, -4, y=0); p.rep(6, -3, 's', y=0); p.dust(6, -2, y=0)
    for z in (-1, 0, 1): p.dust(6, z)
    p.dust(5, 1); p.rep(4, 1, 'w')
    # n = 1 while a "1" key is active, else 5; overhead line with two drops
    p.base = AMT; G = 'light_blue_stained_glass'
    p.dust(6, 0, y=3, sup=G); p.cmp(6, -1, 's', CMPR, y=3); p.barrel(6, -2, 1, y=3)
    p.cmp(7, 0, 'w', y=3); p.barrel(8, 0, 5, y=3)
    for i, x in enumerate(range(5, -5, -1)):
        if i % 4 == 0: p.put(p.ox + x, 2, p.oz, G); p.cmp(x, 0, 'w', CMPR, y=3)
        elif i % 4 == 2: p.dust(x, 0, y=3, sup=G)
        else: p.blk(x, 0, y=3)
    for x in (4, -4): p.dust(x, 0, y=2)
    p.blk(4, 0)
    p.dust(7, 1, y=3, sup=ONE)
    # trigger = add or remove
    p.base = TRIG
    p.dust(-7, -1); p.rep(-7, -2, 's', 4); p.rep(-7, -3, 's', 4); p.dust(-7, -4, sup=SUB)     # late: the amount must be settled first
    p.rep(-8, -1, 'e', 4); p.rep(-9, -1, 'e', 4); p.dust(-10, -1, sup=ADD)
    p.dy = 0; p.ox = p.oz = 0


def stretch(p, x, y, base):
    """1 rt click -> about 16 rt: four 4 rt repeaters in a row, each also feeding the output bus"""
    p.base = base
    p.dust(x, 0, y=y)
    for i in (1, 3, 5, 7):
        p.rep(x + i, 0, 'e', 4, y=y); p.dust(x + i + 1, 0, y=y); p.rep(x + i + 1, 1, 's', y=y)
    for q in range(x + 2, x + 9): p.dust(q, 2, y=y)
    return {(q, y, 2): 15 - max(q - x - 2, x + 8 - q) for q in range(x + 2, x + 9)}


def keys(p, real=True):
    for k, x in KEYS.items():
        p.blk(x, 20, y=-2, block=SUB if k[0] == 'M' else ADD)
        if real:
            p.put(x, -1, 20, 'observer[facing=up,powered=false]'); p.put(x, 0, 20, 'note_block'); p.probe(k, x, 0, 20)
        else: p.put(x, -1, 20, 'stone_button[face=floor,facing=north,powered=false]'); p.probe(k, x, -1, 20)
    p.base = SUB; p.rep(7, 20, 'w', y=-2); p.dust(6, 20, y=-2)
    for x in range(12, 16): p.dust(x, 20, y=-3, sup=ADD)
    for x in (9, 10, 11): p.dust(x, 20, y=-2, sup=ONE)
    # two torches down, between the other key lines
    p.torch(9, 19, y=-3, wall='n'); p.dust(9, 19, y=-4, sup=ONE); p.torch(9, 20, y=-5, wall='s'); p.dust(9, 20, y=-6, sup=ONE)


def floor(p):
    """walking surface: black field, light rim, red and green inlays beside the keys (two tiles = 5, one = 1)"""
    for x, c in ((4, 'red'), (6, 'red'), (9, 'red'), (11, 'lime'), (14, 'lime'), (16, 'lime')): p.put(x, 0, 20, c + '_concrete')
    for x in range(21):
        for z in range(21):
            if (x, 0, z) not in p.s.blocks:
                p.put(x, 0, z, ('light_gray' if x in (0, 20) or z in (0, 20) else 'black') + '_concrete')


def build(real=True):
    p = Shift('country_tile'); N.number(p); memory(p); keys(p, real)
    s = stretch(p, 1, -15, SUB); a = stretch(p, 11, -15, ADD); o = stretch(p, 12, -13, ONE)
    mem = lambda x, y, z: (x + 10, y + M, z + 11)
    near = lambda c: [(c[0] + i, c[1] + j, c[2] + k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]
    jobs = {'sub key': [({(6, -2, 20): 15}, (1, -15, 0), SUB, {(5, -2, 20), (7, -2, 20)})],
            'add key': [({(x, -3, 20): v for x, v in zip(range(12, 16), (12, 13, 13, 12))}, (11, -15, 0), ADD, {(12, -2, 20), (15, -2, 20)})],
            'one key': [({(9, -6, 20): 15}, (12, -13, 0), ONE, {(9, -5, 20)})],
            'sub': [(s, mem(-1, 1, -3), SUB, set()), (s, mem(-7, 1, -4), SUB, set())],
            'add': [(a, mem(6, 0, -4), ADD, set()), (a, mem(-10, 1, -1), ADD, set())],
            'one': [(o, mem(7, 3, 1), ONE, set())]}
    # the nets fight for a few shafts: retry with another order and slightly different cell costs until all fit
    start = dict(p.s.blocks); rnd = random.Random(1); order = list(jobs)
    for attempt in range(TRIES):
        p.s.blocks = dict(start); w = Wire(p, ((0, 20), (-18, -2), (0, 20))); log = []
        if attempt: w.noise = {(x, y, z): rnd.choice((0, 0, 1, 3)) for x in range(21) for y in range(-18, -1) for z in range(21)}
        try:
            for name in order:
                for st, goal, base, extra in jobs[name]:
                    del p.s.blocks[goal]                       # placed as a marker; the router puts it back
                    log.append((name, *w.route(name, st, goal, allow=set(near(goal)) | extra, base=base)))
            # the amount (1 or 5) must reach the memory at most 2 rt after the add/remove line
            r = {k: [q[2] for q in log if q[0] == k] for k in jobs}; late = r['one key'][0] + r['one'][0]
            slack = min(r['sub key'][0] + r['sub'][0], r['add key'][0] + r['add'][0]) + 2 - late
            if slack < 0 or min(q[3] for q in log) < 2: raise LookupError(f'slack {slack}')
            print('routed on attempt', attempt, log); break
        except LookupError as e:
            if VERBOSE: print(attempt, e)
            order.remove(name); order.insert(0, name)
            if rnd.random() < .3: rnd.shuffle(order)
    else: raise SystemExit('not routed')
    p.probe('S', 18, -10, 8)
    if real: floor(p)
    return p


if __name__ == '__main__':
    print(build().save(os.path.join(HERE, 'country_tile.schem')))
    # same circuit with stone buttons in place of note block + observer, which MCHPRS cannot run
    print(build(False).save(os.path.join(HERE, 'country_tile_buttons.schem')))

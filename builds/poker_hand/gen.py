"""Poker hand detector: five cards in, hand rank 1-10 out.

  python3 gen.py [pitch]     pitch = distance between neighbouring card inputs (5 or 6 blocks)

Each card is two signal strengths: rank 2-14 (11 J, 12 Q, 13 K, 14 A) and suit 1-4. See README.md for the logic.
x runs along the cards, z from the inputs (north) into the machine, y=2/3 is the rank level, y=6/7 the suit level.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools'))
from core import P, put_sign, CMPR  # noqa: E402

CARD = ['red', 'orange', 'yellow', 'lime', 'light_blue']          # one colour per card, both levels
EQ, PAIRS, HI, LO, WHEEL = 'light_gray_concrete', 'white_concrete', 'magenta_concrete', 'purple_concrete', 'cyan_concrete'
FLUSH, STR8, ROYAL, BLANK, NUM = ('blue_concrete', 'green_concrete', 'pink_concrete', 'black_concrete', 'brown_concrete')
R = 7                      # z length of one row of the pair grid
ZG = 16                    # z of the first grid row
ZT = ZG + 3 * R + 5        # z of the pair-total line
VEC = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}
FLIP = {'n': 's', 's': 'n', 'e': 'e', 'w': 'w'}


def hexline(p, cells, y, first='src', ban=()):
    """Exact-strength line through `cells` (x, z); the cell before cells[0] holds the value. Uses the fewest
    comparators, puts blocks on corners, and ends on a block. ban: {(x, z): kinds not allowed there}."""
    ban = dict(ban)
    n = len(cells)
    d = [tuple(b - a for a, b in zip(cells[i], cells[i + 1])) for i in range(n - 1)]
    best = {'S': (0, [])}                                # S strong block, W weak block, D dust, C comparator
    nxt = {'S': 'CD', 'W': 'C', 'D': 'CW', 'C': 'CSD'}
    for i, c in enumerate(cells):
        new = {}
        corner = 0 < i < n - 1 and d[i - 1] != d[i]
        for s, (cost, path) in best.items():
            for t in nxt[s]:
                if corner and t in 'CD' or i == n - 1 and t in ('D' if ban.get(c) == 'SWD' else 'CD'): continue
                if t in ban.get(c, ''): continue
                if i and i < n and t in 'DW' and i > 1 and d[i - 1] != d[i - 2] : continue   # after a corner: comparator
                v = (cost + (t == 'C'), path + [t])
                if t not in new or v[0] < new[t][0]: new[t] = v
        best = new
    path = min(best.values())[1]
    name = {v: k for k, v in VEC.items()}
    for i, (c, t) in enumerate(zip(cells, path)):
        if t == 'C': p.cmp(*c, name[d[i] if i < n - 1 else d[i - 1]], CMPR, y=y)
        elif t == 'D': p.dust(*c, y=y)
        else: p.blk(*c, y=y)


def digline(p, cells, reps):
    """Digital dust line; cells are (x, y, z), a repeater goes on every cell whose index is in reps."""
    name = {v: k for k, v in VEC.items()}
    stops = [-1] + sorted(reps) + [len(cells)]
    assert all(b - a <= 15 for a, b in zip(stops, stops[1:])), f'dust run too long: {stops}'
    for i, (x, y, z) in enumerate(cells):
        if i in reps:
            a = cells[i + 1] if i + 1 < len(cells) else None
            v = (a[0] - x, a[2] - z) if a else (x - cells[i - 1][0], z - cells[i - 1][2])
            p.rep(x, z, name[v], y=y)
        else: p.dust(x, z, y=y)


def lane(p, i, pitch, z, y):
    """One card's part of a highest-value line running east: value enters at dust x=2, exact strength."""
    x0 = pitch * i + 1
    p.dust(x0 + 2, z, y=y); p.cmp(x0 + 3, z, 'e', CMPR, y=y)
    if i == 4: p.blk(x0 + 4, z, y=y); return
    if pitch == 6: p.blk(x0 + 4, z, y=y); p.cmp(x0 + 5, z, 'e', CMPR, y=y)
    else: p.blk(x0 + 4, z, y=y)
    p.dust(x0 + pitch, z, y=y); p.cmp(x0 + pitch + 1, z, 'e', CMPR, y=y)


def column(p, i, pitch, y, wheel, levers=False):
    """Card i's input and the front part of its line, running south at x = its input."""
    x = pitch * i
    p.base = f'{CARD[i]}_concrete'
    if not levers: p.wool(x, -4, y=y, name=f'{"R" if wheel else "S"}{i + 1}', color=CARD[i])
    for z, k in enumerate('CBCSDBCDBCSDBCS' if wheel else 'CBCSDBCDBCS', -3):
        if k == 'C': p.cmp(x, z, 's', CMPR, y=y)
        elif k == 'D': p.dust(x, z, y=y)
        else: p.blk(x, z, y=y)


def span(p, i, pitch, y, wheel):
    """Reads one card at column y: feeds LOW = 15 - value (z -2), MID = card is 6..K (z 5) and HIGH = value (z 9)."""
    x = pitch * i + 1; Y = y + 1
    p.base = f'{CARD[i]}_concrete'
    p.dust(x - 1, 0, y=Y); p.cmp(x, 0, 'e', CMPR, y=Y)
    p.base = LO
    p.barrel(x + 1, -1, 15, y=Y); p.cmp(x + 1, 0, 's', y=Y); p.blk(x + 1, 1, y=Y)       # u = 15 - value
    p.dust(x + 2, 1, y=Y); p.cmp(x + 2, 0, 'n', CMPR, y=Y); p.blk(x + 2, -1, y=Y)
    lane(p, i, pitch, -2, Y)
    if wheel:
        p.base = WHEEL                                                                  # 6..K: u = 2..9; ace 1, 2-5 >= 10
        p.dust(x + 2, 2, y=Y); p.cmp(x + 1, 2, 's', CMPR, y=Y); p.cmp(x, 2, 'e', CMPR, y=Y); p.barrel(x - 1, 2, 10, y=Y)
        p.dust(x + 1, 3, y=Y); p.cmp(x + 2, 3, 's', y=Y); p.rep(x + 2, 4, 's', y=Y)
        lane(p, i, pitch, 5, Y)
    p.base = f'{CARD[i]}_concrete'
    p.dust(x - 1, 7, y=Y); p.cmp(x, 7, 'e', CMPR, y=Y); p.blk(x + 1, 7, y=Y); p.dust(x + 2, 7, y=Y); p.cmp(x + 2, 8, 's', CMPR, y=Y)
    p.base = HI; lane(p, i, pitch, 9, Y)


def grid(p, pitch):
    """Pair grid: card i's column meets card j's row (j < i); each meeting gives 1 when the ranks match."""
    for i in range(5):
        x = pitch * i + 1
        for j in range(4):                               # row j compares card j with every later card
            z = ZG + R * j
            if j < i:
                p.base = f'{CARD[i]}_concrete'           # this card's rank, straight down the column
                for dz, k in zip(range(-4, 3), 'DBCSDCS'):
                    if k == 'C': p.cmp(x - 1, z + dz, 's', CMPR, y=2)
                    elif k == 'D': p.dust(x - 1, z + dz, y=2)
                    else: p.blk(x - 1, z + dz, y=2)
                p.dust(x - 1, z - 1, y=3); p.dust(x - 1, z + 2, y=3); p.dust(x, z + 2, y=3)
                p.base = f'{CARD[j]}_concrete'           # the row's rank passes under the column
                p.cmp(x - 1, z - 5, 'e', CMPR, y=1); p.blk(x, z - 5, y=1); p.dust(x + 1, z - 5, y=1); p.blk(x + 2, z - 5, y=1)
                p.cmp(x + 2, z - 4, 's', CMPR, y=1); p.blk(x + 2, z - 3, y=1); p.dust(x + 2, z - 3, y=2)
                p.cmp(x + 1, z - 3, 'w', CMPR, y=2); p.blk(x, z - 3, y=2); p.dust(x, z - 3, y=3); p.blk(x, z - 2, y=3)
                p.cmp(x + 2, z - 2, 's', CMPR, y=2); p.blk(x + 2, z - 1, y=2); p.cmp(x + 2, z, 's', CMPR, y=2)
                p.blk(x + 2, z + 1, y=2); p.dust(x + 2, z + 1, y=3); p.dust(x + 1, z + 1, y=3)
                p.base = EQ                              # match = 1 - (a - b) - (b - a)
                p.cmp(x, z + 1, 'n', y=3); p.cmp(x, z - 1, 's', y=3); p.barrel(x + 1, z, 1, y=3); p.cmp(x, z, 'w', y=3)
                p.base = PAIRS
                p.blk(x - 1, z, y=3); p.dust(x - 1, z, y=4); p.blk(x - 1, z - 1, y=4)
            elif j == i:                                 # the row starts here, from under the column
                p.base = f'{CARD[i]}_concrete'
                p.dust(x - 1, z - 5, y=1); p.cmp(x, z - 5, 'e', CMPR, y=1); p.dust(x + 1, z - 5, y=1); p.blk(x + 2, z - 5, y=1)
            if j <= i and i < 4:
                p.base = f'{CARD[j]}_concrete'
                p.cmp(x + 3, z - 5, 'e', CMPR, y=1)
                if pitch == 6: p.dust(x + 4, z - 5, y=1)
            if i:                                        # count line: 15 minus one per match (and 2 per row on the way)
                p.base = PAIRS
                if j == 0: p.rblock(x - 2, z - 1, y=4)
                p.cmp(x - 2, z, 's', y=4)
                if j < 3:
                    p.blk(x - 2, z + 1, y=4); p.cmp(x - 2, z + 2, 's', CMPR, y=4)
                    for dz in (3, 4, 5): p.dust(x - 2, z + dz, y=4)
                    p.blk(x - 2, z + 6, y=4)
        if i:                                            # matches of this card = 9 - line, then total = 15 - all matches
            z = ZG + 3 * R
            p.base = PAIRS
            p.blk(x - 2, z + 1, y=4); p.cmp(x - 2, z + 2, 's', CMPR, y=4); p.dust(x - 2, z + 3, y=4)
            p.barrel(x - 3, z + 4, 9, y=4); p.cmp(x - 2, z + 4, 'e', y=4); p.dust(x - 1, z + 4, y=4)
            if i == 1: p.barrel(x - 2, ZT, 15, y=4)
            p.cmp(x - 1, ZT, 'e', y=4)
            if i == 4: hexline(p, [(k, ZT) for k in range(x, x + 4)], 4)
            else: hexline(p, [(x - 1 + k, ZT) for k in range(1, pitch)], 4, ban={(x - 2 + pitch, ZT): 'SWD'})


def straights(p, X):
    """East of the rank level: low = 15 - LOW; not a straight when the spread is over 4 and it is not A-2-3-4-5."""
    p.base = LO
    hexline(p, [(X + 1, -2), (X + 2, -2), (X + 3, -2)] + [(X + 3, z) for z in range(-1, 9)], 3, ban={(X + 3, 5): 'D'})
    p.cmp(X + 2, 8, 'w', CMPR, y=3); p.rblock(X + 1, 7, y=3); p.cmp(X + 1, 8, 's', y=3)
    p.base = STR8
    p.cmp(X + 1, 9, 'e', y=3); p.cmp(X + 2, 9, 'e', y=3); p.cmp(X + 2, 10, 'n', CMPR, y=3); p.barrel(X + 2, 11, 4, y=3)
    p.rep(X + 3, 9, 'e', y=3); p.dust(X + 4, 9, y=3)
    p.base = WHEEL                                       # MID goes through the support block of the LOW line
    p.rep(X + 1, 5, 'e', y=3); p.blk(X + 2, 5, y=3); p.dust(X + 2, 5, y=2); p.blk(X + 3, 5, y=2); p.rep(X + 4, 5, 'e', y=2); p.blk(X + 5, 5, y=2)
    p.torch(X + 5, 5, y=3); p.dust(X + 5, 6, y=3); p.dust(X + 5, 7, y=3); p.rep(X + 5, 8, 's', y=3)
    p.base = STR8; p.cmp(X + 5, 9, 'e', y=3)             # not a straight
    zs = ZT - 4
    c = [(X + 6, 3, 9)] + [(x, 2, 9) for x in range(X + 7, X + 12)] + [(X + 12, 3, 9)] + [(X + 12, 4, z) for z in range(10, zs + 1)] \
        + [(x, 4, zs) for x in range(X + 11, X + 6, -1)]
    digline(p, c, {9, 22, 34, len(c) - 1})
    # LOW over 13: a card is missing.  LOW over 5: lowest card under 10, so not a royal flush
    p.base = LO
    p.cmp(X + 4, -2, 'e', CMPR, y=3); p.blk(X + 5, -2, y=3)
    p.base = BLANK
    p.cmp(X + 6, -2, 'e', y=3); p.cmp(X + 6, -1, 'n', CMPR, y=3); p.barrel(X + 6, 0, 13, y=3); p.rep(X + 7, -2, 'e', y=3)
    zb = ZT - 23
    c = [(X + 8, 3, -2)] + [(X + 8, 4, z) for z in range(-1, zb + 1)] + [(x, 4, zb) for x in (X + 7, X + 6, X + 5)]
    digline(p, c, {11, 22, len(c) - 1} - {22 if len(c) - 1 <= 24 else -1})
    p.base = ROYAL
    p.cmp(X + 5, -3, 'n', y=3); p.cmp(X + 6, -3, 'w', CMPR, y=3); p.barrel(X + 7, -3, 5, y=3); p.rep(X + 5, -4, 'n', y=3)
    zr = ZT - 12
    c = [(x, 3, -5) for x in range(X + 5, X + 11)] + [(X + 10, 4, z) for z in range(-4, zr + 1)] + [(x, 4, zr) for x in (X + 9, X + 8, X + 7)]
    digline(p, c, {13, 27, 39, len(c) - 1})


def flushes(p, X):
    """East of the suit level: not a flush when highest and lowest suit differ, or a suit is missing."""
    p.base = LO
    hexline(p, [(X + 1, -2), (X + 2, -2), (X + 3, -2)] + [(X + 3, z) for z in range(-1, 9)], 7)
    p.cmp(X + 2, 8, 'w', CMPR, y=7); p.rblock(X + 1, 7, y=7); p.cmp(X + 1, 8, 's', y=7)
    p.base = FLUSH
    p.cmp(X + 1, 9, 'e', y=7); p.rep(X + 2, 9, 'e', y=7); p.blk(X + 3, 9, y=7); p.dust(X + 4, 9, y=7); p.rep(X + 5, 9, 'e', y=7)
    p.cmp(X + 4, -2, 'e', y=7); p.cmp(X + 4, -1, 'n', CMPR, y=7); p.barrel(X + 4, 0, 14, y=7); p.rep(X + 5, -2, 'e', y=7)
    c = [(X + 6, 7, z) for z in range(-2, 9)]
    digline(p, c, {5})
    c = [(X + 6, 7, 9), (X + 7, 7, 9), (X + 8, 7, 9)] + [(X + 9, 7, z) for z in range(9, ZT - 10)]
    digline(p, c, {5, 17})
    for k, last in ((20, 5), (8, 7)):                    # two staircases down to the result gates
        z = ZT - k
        for n in range(4): p.dust(X + 8, z - 3 + n, y=7 - n)
        if k == 20: p.dust(X + 7, z, y=4); p.dust(X + 6, z, y=4); p.blk(X + 5, z, y=4)
        else: p.rep(X + 7, z, 'w', y=4)


def result(p, X):
    """Pair total and the three flags -> hand rank 1-10 as the highest of all hands that apply. Runs north from ZT."""
    q = lambda k: ZT - k
    cmp_ = lambda x, k, d, m='subtract': p.cmp(X + x, q(k), FLIP[d], m, y=4)
    rep = lambda x, k, d: p.rep(X + x, q(k), FLIP[d], y=4)
    blk = lambda x, k: p.blk(X + x, q(k), y=4)
    dust = lambda x, k: p.dust(X + x, q(k), y=4)
    bar = lambda x, k, v: p.barrel(X + x, q(k), v, y=4)
    p.base = PAIRS
    p.cmp(X, ZT, 'e', CMPR, y=4); blk(1, 0)
    hexline(p, [(X + 1, q(k)) for k in range(1, 3)], 4, ban={(X + 1, q(1)): "D"})
    hexline(p, [(X + 1, q(k)) for k in range(3, 8)], 4, ban={(X + 1, q(6)): 'D', (X + 1, q(4)): ''})
    hexline(p, [(X + 1, q(k)) for k in range(8, 15)], 4, ban={(X + 1, q(13)): 'D'})
    cmp_(2, 0, 'e'); cmp_(2, -1, 's', CMPR); bar(2, -2, 14)                 # no matches at all
    p.base = STR8
    rep(3, 0, 'e'); dust(4, 0); rep(5, 0, 'e'); dust(6, 0); dust(6, 1); dust(6, 2); rep(6, 3, 's')
    cmp_(6, 4, 's'); blk(6, 5); cmp_(6, 6, 's', CMPR); blk(6, 7); cmp_(6, 8, 's')
    p.base = FLUSH
    blk(6, 9); cmp_(6, 10, 's', CMPR); blk(6, 11); cmp_(6, 12, 's')
    p.base = ROYAL; blk(6, 13)
    p.base = NUM
    for k, v in ((5, 5), (9, 9), (13, 10)):                                 # straight 5, straight flush 9, royal 10
        cmp_(5, k, 'w'); cmp_(5, k + 1, 'n', CMPR); bar(5, k + 2, 15 - v)
    bar(6, 18, 6); cmp_(5, 18, 'w'); rep(5, 19, 'n')                        # flush 6
    dust(2, 2); dust(3, 2); bar(2, 3, 15); cmp_(3, 3, 'e')                  # matches + 1
    for t, c, v in ((7, 9, 8), (14, 11, 7)):                                # 6 matches: four of a kind 8; 4: full house 7
        bar(2, t - 2, c); cmp_(2, t - 1, 's', CMPR); cmp_(2, t, 'e'); blk(3, t); rep(3, t + 1, 's')
        bar(2, t + 2, v); cmp_(3, t + 2, 'e')
    for k, c in zip(range(3, 23), 'DCDCSCDCSCDCSDCDCSDB'):
        if c == 'C': cmp_(4, k, 's', CMPR)
        elif c == 'D': dust(4, k)
        else: blk(4, k)
    cmp_(4, 23, 's'); blk(4, 24); p.pr('NUM', X + 4, q(24), 4)


def board(p, X):
    """Carry the hand rank up over the suit level and light one of ten lamps above the card inputs."""
    p.base = NUM
    z, y = ZT - 24, 4
    for _ in range(5):
        p.dust(X + 4, z, y=y + 1); p.cmp(X + 4, z - 1, 'n', CMPR, y=y + 1); p.blk(X + 4, z - 2, y=y + 1); z -= 2; y += 1
    zl = -1; xa = X - 1                                  # decoder: word k at x = xa - k, lamps on the north side
    hexline(p, [(X + 4, k) for k in range(z - 1, zl - 1, -1)] + [(X + 3, zl), (X + 2, zl), (X + 1, zl)], 9)
    xc = xa + 2
    p.cmp(xc - 1, zl, 'w', CMPR, y=9); p.cmp(xa, zl, 'w', CMPR, y=9)
    p.cmp(xc, zl + 1, 's', CMPR, y=9); p.blk(xc, zl + 2, y=9); p.cmp(xc - 1, zl + 2, 'w', CMPR, y=9); p.blk(xa, zl + 2, y=9)
    p.dust(xa, zl + 2, y=10); p.cmp(xa, zl + 1, 'n', CMPR, y=10); p.blk(xa, zl, y=10); p.dust(xa, zl, y=11)
    names = ['HIGH CARD', 'PAIR', 'TWO PAIR', 'THREE OF|A KIND', 'STRAIGHT', 'FLUSH', 'FULL HOUSE', 'FOUR OF|A KIND', 'STRAIGHT|FLUSH', 'ROYAL|FLUSH']
    for k, n in enumerate(names, 1):
        x = xa - k
        for yy in (9, 11): p.dust(x, zl, y=yy); p.rep(x, zl - 1, 'n', y=yy)
        p.blk(x, zl - 2, y=9); p.torch(x, zl - 2, y=10); p.blk(x, zl - 2, y=11); p.torch(x, zl - 2, y=12)
        p.lamp(x, zl - 3, y=12, name=f'H{k}'); p.blk(x, zl - 3, y=11, block='black_concrete')
        wall_sign(p, x, 11, zl - 4, [str(k)] + n.split('|'))


def wall_sign(p, x, y, z, lines):
    put_sign(p, x, y, z, lines); p.put(x, y, z, 'oak_wall_sign[facing=north]', over=True)


def lever_panel(p, i, pitch):
    """Test inputs: 13 rank levers (ace nearest) on the ground, 4 suit levers on the deck above. One of each per card."""
    x = pitch * i; n = i + 1
    p.base = f'{CARD[i]}_concrete'
    p.dust(x, -4, y=2)
    for v in range(14, 1, -1):
        p.dust(x, v - 19, y=2); p.lever(x + 1, v - 19, f'R{n}_{v}', y=2)
    p.blk(x + 1, -18, y=2); put_sign(p, x + 1, 3, -18, [f'CARD {n} RANK', '2 at this end', 'ace at the far', 'end'])
    p.blk(x, -4, y=6); p.cmp(x, -5, 's', y=6); p.cmp(x + 1, -5, 'w', CMPR, y=6); p.barrel(x + 2, -5, 11, y=6)
    for v in range(1, 5):
        p.dust(x, v - 10, y=6); p.lever(x + 1, v - 10, f'S{n}_{v}', y=6)
    p.blk(x + 1, -10, y=6); put_sign(p, x + 1, 7, -10, [f'CARD {n} SUIT', '1 at this end', '4 at the far', 'end'])


def core(p, pitch, levers=False):
    X = 4 * pitch + 5
    for i in range(5): column(p, i, pitch, 2, True, levers); column(p, i, pitch, 6, False, levers)
    for i in range(5): span(p, i, pitch, 2, True); span(p, i, pitch, 6, False)
    grid(p, pitch); straights(p, X); flushes(p, X); result(p, X); board(p, X)


def main():
    for pitch in [int(a) for a in sys.argv[1:]] or [5, 6]:
        p = P(f'poker_hand_{pitch}'); core(p, pitch)
        for i in range(5):
            put_sign(p, pitch * i, 3, -4, [f'CARD {i + 1} RANK', 'signal 2-14', 'J11 Q12 K13 A14'])
            put_sign(p, pitch * i, 7, -4, [f'CARD {i + 1} SUIT', 'signal 1-4'])
        print(p.save(os.path.join(HERE, f'poker_hand_{pitch}.schem')))
        p = P(f'poker_hand_{pitch}_levers'); core(p, pitch, True)
        for i in range(5): lever_panel(p, i, pitch)
        print(p.save(os.path.join(HERE, f'poker_hand_{pitch}_levers.schem')))


if __name__ == '__main__':
    main()

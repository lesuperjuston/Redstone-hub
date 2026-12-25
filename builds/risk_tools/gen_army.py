"""Army counter tile: python3 gen_army.py -> army_counter.schem, army_counter_x3.schem

North is the player side. AMOUNT is a signal-strength bus that runs through every tile, east to west."""
import os
from core import P, register, put_sign, button, CMPR, VAL, ADD, SUB, AMT, TRIG, HERE

PITCH = 20
AGLASS = 'light_blue_stained_glass'


def tile(p, ox, n):
    p.ox = ox
    register(p)
    t = f'T{n}_'
    # S - n, blocked by 15 unless REMOVE is held
    p.base = AMT
    p.dust(0, 0); p.cmp(-1, 0, 'e', CMPR); p.blk(-2, 0); p.cmp(-3, 0, 'e', CMPR); p.blk(-4, 0)
    p.base = SUB
    p.cmp(1, 0, 's'); p.blk(-1, -2); p.torch(0, -2, wall='e'); p.rep(0, -1, 's')
    for z in (-6, -5, -4): p.dust(-1, z, y=0)
    p.dust(-1, -3); p.blk(-1, -7, y=0, block='red_wool'); button(p, ox - 1, 1, -7, t + 'SUB')
    # ADD held -> gate
    p.base = ADD
    p.blk(6, -7, y=0, block='lime_wool'); button(p, ox + 6, 1, -7, t + 'ADD')
    for z in (-6, -5, -4): p.dust(6, z, y=0)
    p.rep(6, -3, 's', y=0); p.dust(6, -2, y=0)
    for z in (-1, 0, 1): p.dust(6, z)
    p.dust(5, 1); p.rep(4, 1, 'w')
    # either button -> trigger; this dust sits under the two button blocks
    p.base = TRIG
    for x in range(-7, 7): p.dust(x, -7, y=-1)
    p.rep(-7, -6, 's', y=-1); p.dust(-7, -5, y=-1); p.dust(-7, -4, y=0)
    for z in (-3, -2, -1): p.dust(-7, z)
    # amount bus at y=3 with two exact drops
    p.base = AMT
    for x in range(9, -11, -1):
        k = (9 - x) % 4
        if k == 0: p.put(ox + x, 2, 0, AGLASS); p.cmp(x, 0, 'w', CMPR, y=3)
        elif k == 2: p.dust(x, 0, y=3, sup=AGLASS)
        else: p.blk(x, 0, y=3)
    for x in (4, -4): p.dust(x, 0, y=2)
    p.blk(4, 0)
    # bar: dust falls by 1 per block, so exactly S lamps are lit
    p.base = VAL
    p.blk(8, -5); p.pr(t + 'S', 8, -5)
    for x in range(8, -7, -1):
        p.dust(x, -5, y=2)
        i = 8 - x
        p.lamp(x, -6, name=t + f'L{i + 1}')
        if (x, 0) not in ((6, 0), (-1, 0)):
            p.blk(x, -6, y=0, block=('white', 'yellow', 'orange')[i // 5] + '_concrete')
    for x in range(8, -7, -1):
        if x not in (6, -1): p.blk(x, -7, y=0, block='light_gray_wool')
    put_sign(p, ox + 6, 2, -6, ['ADD', 'armies']); put_sign(p, ox - 1, 2, -6, ['REMOVE', 'armies'])
    put_sign(p, ox + 2, 2, -6, ['ARMIES', '1 lamp = 1', 'colour = 5'])


def amount(p, ox):
    """Test input: levers 1-5, 10, 15 on a dust row; the highest one on wins, all off = 1."""
    p.ox = ox; p.base = AMT
    p.blk(10, 0, y=3)
    p.cmp(11, 0, 'w', CMPR, y=3)
    for x in range(12, 27): p.dust(x, 0, y=3)
    p.rblock(27, 0, y=3)                            # 15 blocks away: the default 1
    for v in (2, 3, 4, 5, 10, 15):
        x = 27 - v                                  # 15 - v blocks from the comparator
        p.blk(x, -1, y=3, block='light_blue_wool'); p.lever(x, -1, f'N{v}', y=4)
        p.blk(x, -2, y=2); put_sign(p, ox + x, 3, -2, ['', str(v)])
    p.blk(20, -2, y=2); put_sign(p, ox + 20, 3, -2, ['ARMIES PER PRESS', 'highest lever', 'all off = 1'])


def build(n):
    p = P(f'army_counter_x{n}')
    for i in range(n): tile(p, -PITCH * i, i + 1)
    amount(p, 0)
    out = os.path.join(HERE, 'army_counter.schem' if n == 1 else f'army_counter_x{n}.schem')
    print(p.save(out), out)


if __name__ == '__main__':
    build(1); build(3)

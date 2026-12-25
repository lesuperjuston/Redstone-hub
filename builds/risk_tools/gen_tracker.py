"""One-lamp-at-a-time trackers: python3 gen_tracker.py
  turn_tracker_2p..6p.schem   player lamps + phase lamps; finishing the last phase moves to the next player
  card_tracker.schem          card-set value 4 6 8 10 12 15, stops at the last one

A tracker is the shared register counting 0, 3, 6 ... 15 with a one-lamp decoder in front (north = player side)."""
import os
import sys
from core import P, register, put_sign, button, CMPR, VAL, ADD, AMT, TRIG, HERE

DEC, WRAP = 'light_gray_concrete', 'pink_concrete'
Y = 'yellow_stained_glass'


def tracker(p, ox, name, colors, signs, btn, wrap=True):
    n = len(colors)
    p.ox = ox
    register(p, tap=wrap)
    p.base = AMT; p.barrel(4, 0, 3)
    p.base = ADD
    # button column at the left end (x=11), under the value lane at z=-1, up to the add gate
    p.blk(11, -11, block='lime_wool'); button(p, ox + 11, 2, -11, name + '_BTN')
    put_sign(p, ox + 11, 1, -12, btn); p.blk(11, -12, y=0, block='light_gray_wool')
    p.rep(11, -10, 's')
    for z in range(-9, 0):
        if z == -4: p.rep(11, z, 's')
        else: p.dust(11, z)
    p.dust(10, -1)
    for x in (9, 8, 7): p.dust(x, -1, y=0)
    for z in (-1, 0, 1): p.dust(6, z)
    p.rep(5, 1, 'w')
    # add gate; blocked while the register is on its last step, so the new value is 0
    p.cmp(4, 1, 'w')
    # trigger over the top
    p.base = TRIG
    p.dust(10, -2, y=2)
    for x in range(9, -7, -1):
        if x == 1: p.put(ox + x, 2, -2, Y); p.rep(x, -2, 'w', y=3)
        else: p.dust(x, -2, y=3, sup=Y)
    p.dust(-7, -2, y=3); p.dust(-7, -1, y=2)
    if wrap:
        p.base = WRAP
        p.cmp(7, 5, 'w'); p.cmp(7, 4, 's', CMPR); p.barrel(7, 3, 3 * (n - 1) - 1)
        p.rep(6, 5, 'w')
        for x, z in ((5, 5), (5, 4), (5, 3), (4, 3)): p.dust(x, z)
        p.rep(4, 2, 'n')
    # decoder. i counts right from x=8, j counts toward the player from z=-5
    X, Z = (lambda i: 8 - i), (lambda j: -5 - j)
    p.base = VAL
    for i in range(max(3 * n - 3, 1)): p.dust(X(i), Z(0))
    p.pr(name + '_S', X(0), Z(0))
    p.base = DEC
    for k in range(n):
        i = 3 * k - 1
        if k:
            p.rep(X(i), Z(1), 'n'); p.blk(X(i), Z(2))                       # on when value >= k
            p.dust(X(i - 1), Z(2)); p.dust(X(i - 1), Z(3)); p.rep(X(i - 2), Z(3), 'e')
        else:
            p.rblock(X(i), Z(2))
        p.cmp(X(i), Z(3), 'n'); p.rep(X(i), Z(4), 'n')                      # ... and not >= k+1
        p.lamp(X(i), Z(5), name=f'{name}_{k + 1}')
        p.blk(X(i), Z(5), y=0, block=colors[k]); p.blk(X(i), Z(5), y=2, block=colors[k])
        put_sign(p, ox + X(i), 3, Z(5), signs[k])


def carry(p, a, b):
    """Phase tracker at ox=a, player tracker at ox=b > a. When the phase drops from last to first,
    `not last` rises; an 8 rt pulse from that edge presses the player tracker."""
    p.ox = a; p.base = WRAP
    p.cmp(9, 5, 'e'); p.cmp(9, 4, 's', CMPR); p.barrel(9, 3, 5)
    p.blk(10, 5); p.torch(11, 5, wall='e')
    p.dust(12, 4); p.dust(12, 5); p.dust(12, 6); p.dust(13, 6); p.dust(13, 4)
    p.rep(14, 6, 'e', 4); p.dust(15, 6); p.rep(16, 6, 'e', 4); p.dust(17, 6); p.dust(17, 5)
    p.rep(14, 4, 'e'); p.dust(15, 4); p.dust(16, 4)
    p.cmp(17, 4, 'e')
    p.blk(18, 4)


def turn(n):
    p = P(f'turn_tracker_{n}p')
    phases = ['REINFORCE', 'ATTACK', 'FORTIFY']
    cols = ['red', 'blue', 'lime', 'yellow', 'purple', 'black'][:n]
    b = 32
    tracker(p, 0, 'PH', ['white_concrete', 'orange_concrete', 'cyan_concrete'], [['', x] for x in phases], ['NEXT', 'PHASE'])
    tracker(p, b, 'PL', [c + '_concrete' for c in cols], [['PLAYER', str(i + 1), c.upper()] for i, c in enumerate(cols)],
            ['SKIP', 'PLAYER'])
    carry(p, 0, b)
    # behind the player tracker to its button column
    p.ox = 0; p.base = WRAP
    p.rep(19, 4, 'e'); p.dust(20, 4)
    for z in range(5, 10): p.dust(20, z)
    p.dust(21, 9)
    p.rep(22, 9, 'e')
    for x in range(23, 36): p.dust(x, 9)
    p.rep(36, 9, 'e')
    for x in range(37, b + 12): p.dust(x, 9)
    p.rep(b + 11, 8, 'n')
    for z in range(2, 8): p.dust(b + 11, z)
    p.rep(b + 11, 1, 'n'); p.dust(b + 11, 0)
    out = os.path.join(HERE, f'turn_tracker_{n}p.schem')
    print(p.save(out), out)


def cards():
    p = P('card_tracker')
    v = ['4', '6', '8', '10', '12', '15']
    tracker(p, 0, 'CD', [c + '_concrete' for c in ('white', 'light_blue', 'lime', 'yellow', 'orange', 'red')],
            [['NEXT SET', x, 'armies'] for x in v[:-1]] + [['NEXT SET', '15 armies', 'then +5', 'each time']], ['SET', 'TRADED IN'], wrap=False)
    out = os.path.join(HERE, 'card_tracker.schem')
    print(p.save(out), out)


if __name__ == '__main__':
    for n in range(2, 7): turn(n)
    cards()

"""Risk dice battle comparator: 1-3 attacker dice vs 1-2 defender dice, ties to the defender.

  python3 gen.py      -> risk_battle.schem (wool ports) and risk_battle_levers.schem (6 levers per die)

Dice are signal strengths 1-6; 0 = die not rolled. See README.md for the logic.
y=1 is the logic layer, y=3 carries the five dice lanes in from the sides and holds the scoreboard.
x runs west (attacker) to east (defender), z north to south.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'hex_counter'))
from parts import P  # noqa: E402
from schem import Tag  # noqa: E402

# signal colours: support blocks under each group
RED, BLUE, HI, LO = 'red_concrete', 'blue_concrete', 'orange_concrete', 'purple_concrete'
RGLASS, BGLASS = 'red_stained_glass', 'blue_stained_glass'
CMPR = 'compare'


def sort_attack1(p):
    """s1: A1, A2 -> hi (dust -7,7), lo (block -8,9)."""
    p.base = RED
    p.blk(-9, 7)                                   # A1, strong
    p.cmp(-8, 7, 'e', CMPR)                        # A1 -> hi merge
    p.dust(-10, 7); p.cmp(-10, 8, 's', CMPR); p.blk(-10, 9)      # A1 -> rear of lo comparator
    p.cmp(-9, 8, 's')                              # A1 - A2
    p.cmp(-9, 9, 'e')                              # lo = A1 - (A1 - A2)
    p.blk(-7, 8)                                   # A2, strong
    p.cmp(-8, 8, 'w', CMPR)                        # A2 -> side (a diode: lo next door must not leak back in)
    p.base = HI; p.dust(-7, 7)                     # hi = max(A1, A2)
    p.base = LO; p.blk(-8, 9)


def sort_attack2(p):
    """s2: A3 with s1.hi -> highest (dust -5,6), other (block -4,8)."""
    p.base = RED
    p.cmp(-3, 5, 's', CMPR); p.blk(-3, 6)          # A3, strong
    p.cmp(-4, 6, 'w', CMPR)
    p.dust(-2, 6); p.cmp(-2, 7, 's', CMPR); p.blk(-2, 8)
    p.cmp(-3, 7, 's'); p.cmp(-3, 8, 'w')
    p.base = HI
    p.cmp(-6, 7, 'e', CMPR); p.blk(-5, 7); p.cmp(-4, 7, 'e', CMPR)         # s1.hi, strong
    p.dust(-5, 6)                                  # highest attacker
    p.cmp(-5, 5, 'n', CMPR); p.blk(-5, 4); p.dust(-5, 3); p.blk(-5, 2)
    p.cmp(-5, 1, 'n', CMPR); p.blk(-5, 0); p.dust(-4, 0); p.blk(-3, 0); p.cmp(-2, 0, 'e', CMPR)
    p.base = LO
    p.blk(-4, 8); p.dust(-4, 9); p.blk(-4, 10)     # min(A3, s1.hi)
    p.cmp(-7, 9, 'e', CMPR); p.blk(-6, 9); p.dust(-6, 10); p.cmp(-5, 10, 'e', CMPR)   # s1.lo merges here
    p.cmp(-3, 10, 'e', CMPR); p.blk(-2, 10)        # second-highest attacker


def sort_defend(p):
    """s3: D1, D2 -> highest (dust 4,2), lowest (block 5,4)."""
    p.base = BLUE
    p.cmp(6, 1, 's', CMPR); p.blk(6, 2)            # D1, strong
    p.cmp(5, 2, 'w', CMPR)
    p.dust(7, 2); p.cmp(7, 3, 's', CMPR); p.blk(7, 4)
    p.cmp(6, 3, 's'); p.cmp(6, 4, 'w')
    p.cmp(4, 4, 'n', CMPR); p.blk(4, 3); p.cmp(5, 3, 'e', CMPR)            # D2, strong
    p.base = HI; p.dust(4, 2); p.cmp(3, 2, 'w', CMPR)
    p.base = LO
    p.blk(5, 4); p.cmp(5, 5, 's', CMPR); p.blk(5, 6); p.dust(5, 7); p.cmp(5, 8, 's', CMPR)
    p.blk(5, 9); p.dust(4, 9); p.cmp(3, 9, 'w', CMPR)


def judge(p, z0, m, base):
    """One dice pair. a on block (-1,z0), d on block (2,z0+2m); m = 1, or -1 for the mirrored cell.
    a* = a, or 13 when a is 0 (torch), so an empty slot can never lose; same for d*.
    defender loses: a - d* > 0.   attacker loses: d >= a*."""
    z = lambda k: z0 + m * k
    N, S = ('n', 's') if m == 1 else ('s', 'n')
    p.base = base
    p.blk(-1, z0); p.dust(-1, z(1)); p.cmp(-1, z(2), S); p.rep(-1, z(3), S)
    p.cmp(0, z0, 'e', CMPR); p.dust(1, z0); p.torch(-1, z(-1), wall=N); p.dust(0, z(-1)); p.dust(1, z(-1))
    p.blk(2, z(2)); p.dust(2, z(1)); p.cmp(2, z0, N, CMPR); p.rep(2, z(-1), N)
    p.cmp(1, z(2), 'w', CMPR); p.dust(0, z(2)); p.torch(2, z(3), wall=S); p.dust(1, z(3)); p.dust(0, z(3))
    # outputs: repeater -> block -> dust on top -> glass step up to the scoreboard
    p.base = BLUE; p.blk(-1, z(4)); p.dust(-1, z(4), y=2)
    p.dust(0, z(4), y=3, sup=BGLASS); p.lamp(1, z(4), y=3)
    p.base = RED; p.blk(2, z(-2)); p.dust(2, z(-2), y=2)
    for k in range(-2, 4): p.dust(3, z(k), y=3, sup=RGLASS)
    p.lamp(3, z(4), y=3)          # one column of air between the lamps: a lit lamp lights its neighbour


def lanes(p):
    """Dice lanes at y=3 (exact strength: comparator, block, dust, block), dropping onto the logic layer
    through a powered block, dust and block column."""
    def drop(x, z):
        p.blk(x, z); p.dust(x, z, y=2); p.blk(x, z, y=3)
    def lane(x0, x1, z, g):
        d = 1 if x1 > x0 else -1
        out = 'e' if d == 1 else 'w'
        k = 0
        for x in range(x0 + d, x1 + d, d):
            if k % 4 == 0: p.put(x, 2, z, g); p.cmp(x, z, out, CMPR, y=3)
            elif k % 4 == 2: p.dust(x, z, y=3, sup=g)
            else: p.blk(x, z, y=3)
            k += 1
    p.base = RED
    p.cmp(-9, 6, 's', CMPR); drop(-9, 5); lane(-11, -10, 5, RGLASS)                       # A1
    p.cmp(-6, 8, 'w', CMPR); drop(-5, 8); lane(-11, -6, 8, RGLASS)                        # A2
    drop(-3, 4); p.put(-3, 2, 3, RGLASS); p.cmp(-3, 3, 's', CMPR, y=3); lane(-11, -3, 2, RGLASS)   # A3
    p.base = BLUE
    drop(6, 0); p.put(6, 2, 1, BGLASS); p.cmp(6, 1, 'n', CMPR, y=3); lane(10, 6, 2, BGLASS)         # D1
    drop(4, 5); lane(10, 5, 5, BGLASS)                                                     # D2


PORTS = {'A3': (-11, 2), 'A1': (-11, 5), 'A2': (-11, 8), 'D1': (10, 2), 'D2': (10, 5)}


def core(p):
    lanes(p); sort_attack1(p); sort_attack2(p); sort_defend(p)
    judge(p, 0, 1, 'light_gray_concrete'); judge(p, 11, -1, 'light_gray_concrete')
    p.pr('DEF1', 1, 4, 3); p.pr('ATT1', 3, 4, 3); p.pr('DEF2', 1, 7, 3); p.pr('ATT2', 3, 7, 3)


def put_sign(p, x, y, z, lines, rot):
    p.put(x, y, z, f'oak_sign[rotation={rot}]')
    msgs = ['{"text":"%s"}' % t for t in (list(lines) + [''] * 4)[:4]]
    blank = ['{"text":""}'] * 4
    p.s.entities[(x, y, z)] = {'id': 'minecraft:sign', 'is_waxed': Tag(1, 0),
        'front_text': {'messages': msgs, 'color': 'black', 'has_glowing_text': Tag(1, 0)},
        'back_text': {'messages': blank, 'color': 'black', 'has_glowing_text': Tag(1, 0)}}


def labels(p):
    # scoreboard signs stand between the two lamp rows; text faces south
    p.blk(1, 5, y=3, block='blue_wool'); p.blk(3, 5, y=3, block='red_wool')
    p.blk(1, 6, y=3, block='blue_wool'); p.blk(3, 6, y=3, block='red_wool')
    put_sign(p, 1, 4, 5, ['DEFENDER', 'LOSES', '1 army per lamp'], 0)
    put_sign(p, 3, 4, 5, ['ATTACKER', 'LOSES', '1 army per lamp'], 0)


NAME = {'A1': 'ATTACK 1', 'A2': 'ATTACK 2', 'A3': 'ATTACK 3', 'D1': 'DEFEND 1', 'D2': 'DEFEND 2'}


def main():
    p = P('risk_battle'); core(p); labels(p)
    for n, (x, z) in PORTS.items():
        west = n[0] == 'A'
        p.wool(x, z, y=3, name=n, color='red' if west else 'blue')
        put_sign(p, x, 4, z, [NAME[n], 'signal 1-6', '0 = no die'], 4 if west else 12)
    print(p.save(os.path.join(HERE, 'risk_battle.schem')))

    p = P('risk_battle_levers'); core(p); labels(p)
    for n, (x, z) in PORTS.items():
        d, out = (-1, 'e') if n[0] == 'A' else (1, 'w')
        p.base = RED if d == -1 else BLUE
        # dust row with six levers gives 15..10; minus the constant 9 = 6..1
        p.blk(x, z, y=3)
        p.cmp(x + d, z, out, y=3); p.cmp(x + d, z + 1, 'n', CMPR, y=3); p.barrel(x + d, z + 2, 9, y=3)
        for v in range(6, 0, -1):
            q = x + d * (8 - v)
            p.dust(q, z, y=3); p.lever(q, z + 1, f'{n}_{v}', y=3)
        p.blk(x + 8 * d, z, y=3)
        put_sign(p, x + 8 * d, 4, z, [NAME[n], 'one lever = value', '1 is this end', 'all off = no die'], 4 if d == -1 else 12)
        p.pr(n, x, z, 3)
    print(p.save(os.path.join(HERE, 'risk_battle_levers.schem')))


if __name__ == '__main__':
    main()

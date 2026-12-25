"""Shared core of the Risk game machines: a 0-15 register that a button press changes once.

Two hex latches in a row (M then S). A press opens M on `new value`, closes it, then opens S on M, so the
value moves by exactly one step however long the button is held. y=1 is the logic layer.
  value S:  block (8,1,-3) strong, dust (1,1,-1)      new value enters at dust D (1,1,1)
  add:      block (3,1) powered -> D = min(15, S + n)   n read by the comparator at (3,0) from (4,0)
  trigger:  dust (-7,1,0) goes high (any length from 8 rt)
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'hex_counter'))
from parts import P  # noqa: E402,F401
from schem import Tag  # noqa: E402

CMPR = 'compare'
VAL, NEW, TRIG, ADD, SUB, AMT = ('orange_concrete', 'purple_concrete', 'yellow_concrete', 'lime_concrete',
                                 'red_concrete', 'light_blue_concrete')
GLASS = 'yellow_stained_glass'


def register(p, tap=False):
    """tap: read the value from block (8,1,5) without comparators bending the lane dust at (8,1,4)."""
    # M latch: R dust = 15 while closed, I = 15 - max(D, M), M = R - I
    p.base = NEW
    p.dust(1, 1)
    p.cmp(1, 2, 's'); p.cmp(1, 3, 'w'); p.rblock(2, 3); p.cmp(0, 3, 's'); p.blk(0, 4); p.dust(1, 4)
    # S latch, mirrored
    p.base = VAL
    p.cmp(1, 5, 's'); p.cmp(1, 6, 'e'); p.rblock(0, 6); p.cmp(2, 6, 's'); p.blk(2, 7); p.dust(1, 7)
    # trigger: 4 rt pulse from the rising edge
    p.base = TRIG
    for z in (0, 1, 2): p.dust(-7, z)
    p.dust(-6, 0); p.rep(-6, 1, 's', 4); p.cmp(-6, 2, 'e'); p.blk(-5, 2)
    p.rep(-4, 2, 'e'); p.dust(-3, 2); p.blk(-2, 2)
    p.torch(-1, 2, wall='e'); p.dust(0, 2)          # next to the latch: it must be the full 15
    # same pulse, later, over the top to the S latch
    p.rep(-5, 3, 's', 4); p.blk(-5, 4); p.dust(-5, 4, y=2)
    for x in range(-4, 4): p.dust(x, 4, y=3, sup=GLASS)
    p.dust(3, 5, y=3); p.torch(2, 5, y=2, wall='w'); p.dust(2, 5)      # torch right above: full 15
    # value lane: back to front along x=8, then west to the arithmetic (exact strength)
    p.base = VAL
    p.cmp(3, 7, 'e', CMPR); p.blk(4, 7); p.dust(5, 7); p.blk(6, 7); p.cmp(7, 7, 'e', CMPR); p.blk(8, 7)
    for z in (6, 2, -2): p.cmp(8, z, 'n', CMPR); p.blk(8, z - 1)
    p.cmp(8, 4, 'n', CMPR) if tap else p.dust(8, 4)
    p.dust(8, 0); p.blk(8, 3); p.blk(8, -1)
    p.cmp(7, -3, 'w', CMPR); p.blk(6, -3); p.dust(5, -3); p.blk(4, -3); p.cmp(3, -3, 'w', CMPR); p.blk(2, -3)
    p.dust(1, -3); p.cmp(1, -2, 's', CMPR); p.dust(1, -1)
    p.cmp(8, -4, 'n', CMPR)
    # S + n = 15 - ((15 - S) - n)
    p.base = ADD
    p.b15(2, -2); p.cmp(2, -1, 's'); p.cmp(2, 0, 's'); p.cmp(2, 1, 'w'); p.blk(3, 1)
    p.base = AMT
    p.cmp(3, 0, 'w', CMPR)


def put_sign(p, x, y, z, lines, rot=8, color='black'):
    p.put(x, y, z, f'oak_sign[rotation={rot}]')
    msgs = ['{"text":"%s"}' % t for t in (list(lines) + [''] * 4)[:4]]
    blank = ['{"text":""}'] * 4
    p.s.entities[(x, y, z)] = {'id': 'minecraft:sign', 'is_waxed': Tag(1, 0),
        'front_text': {'messages': msgs, 'color': color, 'has_glowing_text': Tag(1, 0)},
        'back_text': {'messages': blank, 'color': 'black', 'has_glowing_text': Tag(1, 0)}}


def button(p, x, y, z, name):
    p.put(x, y, z, 'stone_button[face=floor,facing=north,powered=false]')
    p.probe(name, x, y, z)

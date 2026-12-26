"""Look-only mockup of the Fat Dice board: python3 board.py -> board.schem. No circuit: a redstone block behind each lit lamp keeps it lit.
Floor is y=0. The wall is z=0 and the player stands south of it, looking north. The 3x3 dice stand in for J's display."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic  # noqa: E402
W, D, H = 25, 10, 17
PIPS = {1: '....x....', 2: '..x...x..', 3: '..x.x.x..', 4: 'x.x...x.x', 5: 'x.x.x.x.x', 6: 'x.xx.xx.x'}
FONT = {'1': '.x.xx..x..x.xxx', '7': 'xxx..x..x..x..x'}
C = 'minecraft:{}_concrete'
s = Schematic() if not hasattr(Schematic, 'empty') else Schematic.empty()
def put(x, y, z, b): s.set(x, y, z, b)
def lamp(x, y, z, on):
    put(x, y, z, f'minecraft:redstone_lamp[lit={"true" if on else "false"}]')
    if on: put(x, y - 1, z, 'minecraft:redstone_block') if y == 0 else put(x, y, z - 1, 'minecraft:redstone_block')
for x in range(W):
    for z in range(D): put(x, 0, z, C.format('black' if x in (0, W - 1) or z == D - 1 else 'gray'))
    for y in range(1, H): put(x, y, 0, C.format('black'))
def die(x, y, v):
    for i, p in enumerate(PIPS[v] if v else '.' * 9):
        if v: lamp(x + i % 3, y + 2 - i // 3, 0, True) if p == 'x' else put(x + i % 3, y + 2 - i // 3, 0, C.format('white'))
        else: put(x + i % 3, y + 2 - i // 3, 0, C.format('gray'))
def digit(x, y, c):
    for i, p in enumerate(FONT[c]): lamp(x + i % 3, y + 4 - i // 3, 0, p == 'x')
TARGET, HAND, SIGN, LEFT, ROUND, SCORE = [6, 5, 4, 2], [6, 6, 5, 4, 1, 3], '+++-++', 2, 4, 3
assert sum(TARGET) == 17 == sum(h if g == '+' else -h for h, g in zip(HAND, SIGN))
digit(1, 10, '1'); digit(5, 10, '7')
for i in range(8): die(9 + 4 * (i % 4), 13 - 4 * (i // 4), TARGET[i] if i < len(TARGET) else 0)
for i in range(6):
    x = 1 + 4 * i
    die(x, 1, HAND[i])
    for dx in range(3): lamp(x + dx, 6, 0, True)                  # the bar is always lit: a minus
    lamp(x + 1, 5, 0, SIGN[i] == '+'); lamp(x + 1, 7, 0, SIGN[i] == '+')   # these two make it a plus
    put(x, 0, 2, 'minecraft:note_block'); put(x, 0, 3, C.format('light_blue'))   # reroll this die
    put(x + 2, 0, 2, 'minecraft:note_block'); put(x + 2, 0, 3, C.format('orange'))  # flip its sign
for k in range(10):                                               # ten rounds: played on top, won below
    lamp(1 + k, 0, 6, k < ROUND); lamp(1 + k, 0, 8, k < SCORE)
    put(1 + k, 0, 7, C.format(('lime', 'lime', 'lime', 'yellow', 'yellow', 'yellow', 'orange', 'orange', 'red', 'red')[k]))
for k in range(4): lamp(12 + k, 0, 6, k < LEFT)
for x, c in ((12, 'yellow'), (15, 'lime'), (22, 'white')):          # next round, check, new game
    put(x, 0, 8, 'minecraft:note_block'); put(x + 1, 0, 8, C.format(c))
for x in (17, 18, 19): lamp(x, 0, 6, True); put(x, 0, 7, C.format('lime'))
for x in (21, 22, 23): lamp(x, 0, 6, False); put(x, 0, 7, C.format('red'))
s.save(os.path.join(HERE, 'board.schem'))

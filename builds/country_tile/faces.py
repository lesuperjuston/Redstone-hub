"""Look-only mockups of the 21x21 country interface: python3 faces.py -> face_*.schem
y=4 is the walking surface. Lit wells use a hidden torch, not the real circuit. North (z=0) is up in the top view."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'hex_counter'))
from grid import Build
N = 21
PLAYERS = ['red', 'blue', 'lime', 'yellow', 'purple', 'orange']
PLUS = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]


class Face(Build):
    def __init__(self, name, floor='gray_concrete', trim='black_concrete'):
        super().__init__(name); self.cells = {}; self.floor, self.trim = floor, trim

    def well(self, x, z, color, lit):
        assert (x, z) not in self.cells, (x, z)
        self.cells[x, z] = 1
        y = 4 if color == 'lamp' else 3              # army lamps are floor level; owner lamps sit under tinted glass
        if y == 3: self.put(x, 4, z, color + '_stained_glass')
        self.put(x, y, z, 'redstone_lamp')
        if lit: self.put(x, y - 1, z, 'stone'); self.put(x, y - 2, z, 'redstone_torch[lit=true]')

    def top(self, x, z, block):
        assert (x, z) not in self.cells, (x, z)
        self.cells[x, z] = 1; self.put(x, 4, z, block)

    def plus(self, x, z, k, owner):
        self.top(x, z, 'note_block')                # click your colour to take the country
        for dx, dz in PLUS[1:]: self.well(x + dx, z + dz, PLAYERS[k], k == owner)

    def key(self, x, z, sign, big):
        """Note-block key. Inlay beside it: one tile = 1 army, a pair = 5."""
        self.top(x, z, 'note_block')
        c = ('lime' if sign == '+' else 'red') + '_concrete'
        for d in ((-1, 1) if big else (1,)): self.top(x, z + d, c)

    def fill(self, border=True):
        for x in range(N):
            for z in range(N):
                if (x, z) in self.cells: continue
                edge = border and (x in (0, N - 1) or z in (0, N - 1))
                self.top(x, z, self.trim if edge else self.floor)
        self.save(os.path.join(HERE, self.name + '.schem'))


def flower(f, cx, cz, owner):
    for k in range(6): f.plus(cx + 4 * (k % 3 - 1), cz - 2 + 4 * (k // 3), k, owner)


def crest(armies, owner):
    f = Face('face_a_crest', trim='light_gray_concrete', floor='black_concrete'); f.name = 'face_a_crest'
    i = 0
    bars = [[(3, z) for z in range(12, 7, -1)], [(x, 3) for x in range(8, 13)], [(17, z) for z in range(8, 13)]]
    for b, col in zip(bars, ('lamp',) * 3):
        for x, z in b: i += 1; f.well(x, z, col, i <= armies)
    flower(f, 10, 9, owner)
    for x, s, big in ((5, '-', 1), (8, '-', 0), (12, '+', 0), (15, '+', 1)): f.key(x, 17, s, big)
    for x in range(2, 19):
        for z in range(2, 19):
            if (x, z) not in f.cells and 3 < x < 17 and 3 < z < 15: f.top(x, z, 'gray_concrete')
    f.fill()


def horizon(armies, owner):
    f = Face('face_b_horizon', floor='green_concrete'); f.name = 'face_b_horizon'
    for x in range(N):
        for z in range(14, N):
            if z in (14, 20) or x in (0, 20): f.top(x, z, 'black_concrete')
    for i in range(15): f.well(3 + i, 18, 'lamp', i < armies)
    for k in range(6):
        f.top(4 + 2 * k + (k > 2), 16, 'note_block'); f.well(5 + 2 * k + (k > 2), 16, PLAYERS[k], k == owner)
    for x, s in ((5, '-'), (8, '-'), (12, '+'), (15, '+')):
        f.top(x, 19, 'note_block')
        for d in ((1, -1) if x in (5, 15) else (1,)): f.top(x + d, 19, ('lime' if s == '+' else 'red') + '_concrete')
    for x in range(1, 20):
        for z in range(15, 20):
            if (x, z) not in f.cells: f.top(x, z, 'gray_concrete')
    f.fill(border=False)


FONT = {'0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111', '4': '101101111001001',
        '5': '111100111001111', '6': '111100111101111', '7': '111001001001001', '8': '111101111101111', '9': '111101111001111'}


def number(armies, owner):
    f = Face('face_c_number', trim='light_gray_concrete', floor='black_concrete'); f.name = 'face_c_number'
    t = '%02d' % armies
    for d, ch in enumerate(t):
        for z in range(10):
            for x in range(6):
                on = FONT[ch][(z // 2) * 3 + x // 2] == '1' and not (d == 0 and ch == '0')
                f.well(3 + 9 * d + x, 5 + z, 'lamp', on)
    for k in range(6):
        f.top(2 + 3 * k, 2, 'note_block'); f.well(3 + 3 * k, 2, PLAYERS[k], k == owner)
    for x, s, big in ((5, '-', 1), (8, '-', 0), (12, '+', 0), (15, '+', 1)): f.key(x, 17, s, big)
    f.fill()


crest(12, 1); horizon(12, 1); number(12, 1)

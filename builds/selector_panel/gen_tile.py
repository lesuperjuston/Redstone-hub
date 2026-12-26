"""Tileable floor-flush selector: every option is the same slice, 1 block wide.

    python3 gen_tile.py 6 [out] --flush     2 to 10 options; writes out.schem + out.json (probes)

    --narrow                                same slices, end block 8 wide instead of 10 (under-glass version only)

--flush puts the lamps in the floor surface (5 deep). Without it the lamps sit one block down, under glass (4 deep).

The panel never stores "on/off" per option. It stores ONE number (0-15 signal) in one memory at the end of
the row, and every slice works out from its own position whether that number means it. So two options
can't both be on at rest.

Slice (x = option, y = height, F = floor, z = 0-3 front to back):
  stained glass with a lamp under it, and a note block, both level with the floor
  click -> observer -> repeater -> WRITE line (dust, falls by 1 per block: position becomes a number)
  A line and B line (dust, B one lower than A): lit when A is on here and B is not
End block, x = -10..-1: peak hold, hex D latch (layout from archive LFF003) and two "15 - n" comparators.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import BYTE, INT, Schematic, Tag, format_state, parse_state  # noqa: E402

F = 7
MAXN = 10
STRETCH, OPEN1, OPEN2 = (int(v) for v in os.environ.get('DELAYS', '4,1,1').split(','))
BARREL = 'barrel[facing=up,open=false]'
COLOURS = ['red', 'blue', 'lime', 'yellow', 'purple', 'orange', 'cyan', 'magenta', 'white', 'pink']
CLICK, WRITE, LINE_A, LINE_B, GATE, MEM, TIMING = ('orange_concrete', 'magenta_concrete', 'cyan_concrete', 'light_blue_concrete',
                                           'light_gray_concrete', 'white_concrete', 'green_concrete')
FLOOR, EDGE = 'black_concrete', 'gray_concrete'
INFACE = {'south': 'north', 'north': 'south', 'west': 'east', 'east': 'west'}   # flow -> facing (input side)


class B:
    def __init__(self, name):
        self.s = Schematic()
        self.s.name, self.s.author = name, 'Claude'
        self.p = {}

    def put(self, x, y, z, st):
        st = format_state(*parse_state(st))
        old = self.s.blocks.get((x, y, z))
        if old and old.endswith('_concrete') and st.endswith('_concrete'):
            return                                # shared support block
        if old and old != st:
            raise ValueError(f'collision at {(x, y, z)}: {old} vs {st}')
        self.s.set(x, y, z, st)

    def rep(self, x, y, z, to, sup, delay=1):
        self.put(x, y, z, f'repeater[delay={delay},facing={INFACE[to]},locked=false,powered=false]')
        self.put(x, y - 1, z, sup)

    def cmp(self, x, y, z, to, sup, mode='compare'):
        self.put(x, y, z, f'comparator[facing={INFACE[to]},mode={mode},powered=false]')
        self.put(x, y - 1, z, sup)

    def dust(self, x, y, z, sup):
        self.put(x, y, z, 'redstone_wire')
        if sup:
            old = self.s.blocks.get((x, y - 1, z))
            if not old or not old.endswith('_concrete'):
                self.put(x, y - 1, z, sup)


def tile(b, x, i, colour, flush):
    """One option: x is its column. 4 deep (z 0-3, or 5 with z -1 when flush), 7 below the floor."""
    if flush:
        b.put(x, F, 0, f'{colour}_concrete')
        b.put(x, F, -1, 'redstone_lamp[lit=false]')
    else:
        b.put(x, F, 0, f'{colour}_stained_glass')
        b.put(x, F - 1, 0, 'redstone_lamp[lit=false]')
    b.put(x, F, 1, 'note_block[instrument=basedrum,note=0,powered=false]')
    # click -> write line
    b.put(x, F - 1, 1, 'observer[facing=up,powered=false]')
    b.put(x, F - 2, 1, CLICK)
    b.rep(x, F - 2, 2, 'south', CLICK, STRETCH)
    b.dust(x, F - 2, 3, WRITE)
    # lit = A here and not B here. M is powered by B, or by the torch that is on when A is off
    b.dust(x, 3, 2, LINE_B)
    b.dust(x, 1, 2, LINE_A)
    b.rep(x, 3, 1, 'north', GATE, 2)
    b.put(x, 3, 0, GATE)                          # M
    lamp = (x, F, -1) if flush else (x, F - 1, 0)
    if flush:
        # three wall torches climb 3 blocks and invert 3 times. The last block powers the lamp from below: a torch
        # there would power the lamp itself, and a powered lamp lights the lamps beside it
        for y, z in ((3, -1), (4, 0), (5, -1)):
            b.put(x, y, z, f"redstone_wall_torch[facing={'south' if z == 0 else 'north'},lit={'false' if z == 0 else 'true'}]")
            b.put(x, y + 1, z, GATE)
        b.p.update({f'torch{i}b': (x, 4, 0), f'torch{i}c': (x, 5, -1)})
    else:
        b.put(x, 4, 0, 'redstone_torch[lit=true]')
        b.put(x, 5, 0, GATE)                      # powers the lamp without powering its neighbours
    b.rep(x, 1, 1, 'north', GATE)
    b.put(x, 1, 0, GATE)
    b.put(x, 2, 0, 'redstone_torch[lit=true]')
    b.p.update({f'note{i}': (x, F, 1), f'lamp{i}': lamp, f'torch{i}': (x, 3, -1) if flush else (x, 4, 0), f'inv{i}': (x, 2, 0)})


def end_block(b):
    # --- top layer (y 5): write line level -> peak hold (keeps the highest value while any click is active)
    b.dust(-1, 5, 3, WRITE)
    b.cmp(-2, 5, 3, 'west', WRITE)
    b.dust(-3, 5, 3, WRITE)
    b.cmp(-4, 5, 3, 'west', WRITE)
    b.put(-5, 5, 3, WRITE)
    b.dust(-5, 5, 2, WRITE)
    b.cmp(-4, 5, 2, 'east', WRITE, 'subtract')
    b.put(-3, 5, 2, WRITE)
    # to the latch, down 3 levels
    b.cmp(-6, 5, 3, 'west', WRITE)
    b.cmp(-7, 5, 3, 'west', WRITE)
    b.put(-8, 5, 3, WRITE)
    b.dust(-8, 4, 3, WRITE)
    b.dust(-8, 3, 2, WRITE)
    b.dust(-9, 2, 2, WRITE)
    b.dust(-9, 2, 1, WRITE)
    # second copy, 1 rt earlier, merged by maximum: if two overlapping clicks leave two values taking turns in the
    # peak hold, the latch still sees one steady value
    b.cmp(-6, 5, 2, 'west', WRITE)
    b.put(-7, 5, 2, WRITE)
    b.dust(-7, 4, 2, WRITE)
    # "any click" -> clears the peak hold when idle, and opens the latch
    b.rep(-1, 5, 2, 'north', TIMING)
    b.put(-1, 5, 1, TIMING)
    for x, z in ((-1, 1), (-2, 1), (-2, 0), (-3, 0)):
        b.dust(x, 4, z, TIMING)
    b.put(-2, 4, 2, GATE)                         # keeps this dust off the B line below
    b.put(-4, 4, 0, TIMING)
    b.put(-4, 5, 0, 'redstone_torch[lit=true]')
    b.dust(-4, 5, 1, TIMING)
    b.rep(-5, 5, 0, 'west', TIMING, OPEN1)
    for x in (-6, -7, -8, -9):
        b.dust(x, 5, 0, TIMING)
    b.dust(-10, 4, 0, TIMING)
    b.rep(-9, 3, 0, 'east', TIMING, OPEN2)
    b.put(-8, 3, 0, TIMING)
    # --- hex D latch (y 2)
    b.dust(-8, 2, 0, MEM)
    b.cmp(-8, 2, 1, 'east', MEM, 'subtract')
    b.cmp(-7, 2, 0, 'east', MEM, 'subtract')
    b.cmp(-7, 2, 1, 'north', MEM, 'subtract')
    b.put(-7, 2, 2, 'redstone_block')
    b.dust(-6, 2, 1, None)
    b.put(-6, 2, 0, MEM)                          # stored number, strongly powered
    # --- 15 - n, twice: A line (y 1) and B line (y 3, one block longer)
    for y, line in ((3, LINE_B), (1, LINE_A)):
        b.dust(-6, y, 0, MEM)
        b.dust(-5, y, 0, MEM)
        b.put(-6, y, 1, BARREL)                   # full barrel = 15 without powering the dust beside it
        b.cmp(-5, y, 1, 'east', line, 'subtract')
        for x in (-4, -3, -2, -1):
            b.dust(x, y, 2, line)
    b.dust(-4, 3, 1, LINE_B)
    b.put(-4, 1, 1, LINE_A)
    b.p.update({'mem': (-7, 2, 0), 'aline': (0, 1, 2), 'wtorch': (-4, 5, 0)})


def end_block_narrow(b):
    """The same circuit in x = -8..-1. The latch sits one block nearer the options: the A and B lines lose one step less
    and the way down to the latch one step less, so the numbers still match. The latch is opened by two torches
    (1 + 1 + 1 rt) instead of two repeaters, because its old feed came from x = -10."""
    # peak hold, as in end_block
    b.dust(-1, 5, 3, WRITE)
    b.cmp(-2, 5, 3, 'west', WRITE)
    b.dust(-3, 5, 3, WRITE)
    b.cmp(-4, 5, 3, 'west', WRITE)
    b.put(-5, 5, 3, WRITE)
    b.dust(-5, 5, 2, WRITE)
    b.cmp(-4, 5, 2, 'east', WRITE, 'subtract')
    b.put(-3, 5, 2, WRITE)
    # to the latch: two copies, 1 rt apart
    b.cmp(-6, 5, 3, 'west', WRITE)
    b.cmp(-7, 5, 3, 'west', WRITE)
    b.put(-8, 5, 3, WRITE)
    b.dust(-8, 4, 3, WRITE)
    b.cmp(-6, 5, 2, 'west', WRITE)
    b.put(-7, 5, 2, WRITE)
    b.dust(-7, 4, 2, WRITE)
    b.dust(-8, 3, 2, WRITE)
    b.dust(-8, 2, 1, WRITE)
    # "any click": clears the peak hold when idle, opens the latch
    b.rep(-1, 5, 2, 'north', TIMING)
    b.put(-1, 5, 1, TIMING)
    for x, z in ((-1, 1), (-2, 1), (-2, 0), (-3, 0)):
        b.dust(x, 4, z, TIMING)
    b.put(-2, 4, 2, GATE)                         # these two keep that dust off the B line below
    b.put(-3, 4, 1, GATE)
    b.put(-4, 4, 0, TIMING)
    b.put(-4, 5, 0, 'redstone_torch[lit=true]')
    b.dust(-4, 5, 1, TIMING)
    for x in (-5, -6):
        b.dust(x, 5, 0, TIMING)
    b.put(-7, 5, 0, TIMING)                       # nothing may go between this block and the torch two below it
    b.put(-8, 5, 0, 'redstone_wall_torch[facing=west,lit=false]')
    b.dust(-8, 4, 0, TIMING)
    b.put(-7, 3, 0, 'redstone_wall_torch[facing=east,lit=true]')      # powers the latch dust below it
    # hex D latch (y 2)
    b.dust(-7, 2, 0, MEM)
    b.cmp(-7, 2, 1, 'east', MEM, 'subtract')
    b.cmp(-6, 2, 0, 'east', MEM, 'subtract')
    b.cmp(-6, 2, 1, 'north', MEM, 'subtract')
    b.put(-6, 2, 2, 'redstone_block')
    b.dust(-5, 2, 1, None)
    b.put(-5, 2, 0, MEM)
    for y, line in ((3, LINE_B), (1, LINE_A)):
        b.dust(-5, y, 0, MEM)
        b.dust(-4, y, 0, MEM)
        b.put(-5, y, 1, BARREL)
        b.cmp(-4, y, 1, 'east', line, 'subtract')
        for x in (-3, -2, -1):
            b.dust(x, y, 2, line)
    b.dust(-3, 3, 1, LINE_B)
    b.put(-3, 1, 1, LINE_A)
    b.p.update({'mem': (-6, 2, 0), 'aline': (0, 1, 2), 'wtorch': (-4, 5, 0)})


def build(n, state=None, embed=False, flush=False, narrow=False):
    b = B(f'Tileable floor selector ({n} options)')
    for i in range(n):
        tile(b, i, i, COLOURS[i], flush)
    (end_block_narrow if narrow else end_block)(b)
    if not embed:
        # number output (option k = strength k) one block outside the body, and a plain floor
        b.cmp(0, 1, 3, 'south', LINE_A)
        b.put(0, 1, 4, 'white_wool')
        b.put(0, 2, 4, 'oak_sign[rotation=0]')
        b.p['out'] = (0, 1, 3)
        for x in range(-8 if narrow else -10, n + 1):
            for z in range(-1 if flush else 0, 4):
                if (x, F, z) not in b.s.blocks:
                    b.put(x, F, z, FLOOR)
    ox, oy, oz = b.s.bounds()[0]
    s = Schematic()
    s.name, s.author = b.s.name, 'Claude'
    for (x, y, z), st in b.s.blocks.items():
        s.set(x - ox, y - oy, z - oz, st)
    for (x, y, z), st in b.s.blocks.items():
        if st.startswith('minecraft:barrel'):
            s.entities[(x - ox, y - oy, z - oz)] = {'id': 'minecraft:barrel', 'Items': [
                {'Slot': Tag(BYTE, k), 'id': 'minecraft:cobblestone', 'count': Tag(INT, 64)} for k in range(27)]}
    if not embed:
        blank = {'messages': ['{"text":""}'] * 4, 'color': 'black', 'has_glowing_text': Tag(BYTE, 0)}
        s.entities[(0 - ox, 2 - oy, 4 - oz)] = {
            'id': 'minecraft:sign', 'is_waxed': Tag(BYTE, 0), 'back_text': blank,
            'front_text': {**blank, 'messages': ['{"text":"%s"}' % t for t in ('SELECTED', f'strength 1-{n}', '= option', '')]}}
    for key, props in (state or {}).items():          # settled state from the simulator, option 1 selected
        k = tuple(int(v) for v in key.split(','))
        name, old = parse_state(s.blocks[k])
        out = props.pop('_out', None)
        old.update(props)
        s.set(*k, format_state(name, old))
        if out is not None:
            s.entities[k] = {'id': 'minecraft:comparator', 'OutputSignal': Tag(INT, int(out))}
    return s, {k: [v[0] - ox, v[1] - oy, v[2] - oz] for k, v in b.p.items()}


if __name__ == '__main__':
    embed = '--embed' in sys.argv                 # no floor and no number output: body only
    flush = '--flush' in sys.argv
    narrow = '--narrow' in sys.argv
    argv = [v for v in sys.argv if v not in ('--embed', '--flush', '--narrow')]
    n = int(argv[1]) if len(argv) > 1 else 6
    if not 2 <= n <= MAXN:
        sys.exit(f'n must be 2 to {MAXN}')
    out = argv[2] if len(argv) > 2 else os.path.join(HERE, f"selector_{'flush' if flush else 'narrow' if narrow else 'tile'}_{n}" + ('_embed' if embed else ''))
    for state in (None, True):
        if state:
            state = json.loads(subprocess.check_output(['node', os.path.join(HERE, 'settle.mjs'), out + '.schem']))
        s, probes = build(n, state, embed, flush, narrow)
        s.save(out + '.schem')
        json.dump({'n': n, 'probes': probes}, open(out + '.json', 'w'))
    lo, hi = s.bounds()
    print(os.path.basename(out), 'size', [q - p + 1 for p, q in zip(lo, hi)], len(s.blocks), 'blocks')

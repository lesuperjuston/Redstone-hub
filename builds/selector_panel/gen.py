"""Floor-flush selector panel: N note-block buttons and N lamps set level with the floor.
Exactly one option is on; right-clicking a note block selects it and clears the others.

    python3 gen.py            writes selector_panel_4.schem (+ .json with the probe positions)
    python3 gen.py 3 out      any N from 2 to 4 (one bus dust run reaches 4 columns)

Each option is a slice 3 wide. x = 3*i is the signal column, +1 the lock repeater and output,
+2 the lock inverter. Heights: F = floor, everything else is below it. z runs away from the player.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import BYTE, Schematic, Tag, format_state, parse_state  # noqa: E402

F = 4
STRETCH, HOLD = 3, 3                 # repeater delays: click stretcher, data hold (2,3 is 1 rt faster but
                                     # clicks every 8 gt come close to burning out the lock torches)
COLOURS = ['red', 'blue', 'lime', 'yellow']
CLICK, BUS, LOCK, DATA, STORE = ('orange_concrete', 'purple_concrete', 'cyan_concrete',
                                 'orange_concrete', 'white_concrete')
FLOOR, EDGE = 'gray_concrete', 'black_concrete'
OX, OZ = 2, 2                        # shift so every coordinate is >= 0


def build(n, selected=0):
    s = Schematic()
    s.name, s.author = f'Floor-flush selector panel ({n} options)', 'Claude'
    probes = {}

    def put(x, y, z, st):
        k = (x + OX, y, z + OZ)
        st = format_state(*parse_state(st))
        if k in s.blocks:
            raise ValueError(f'collision at {(x, y, z)}: {s.blocks[k]} vs {st}')
        s.set(*k, st)

    def rep(x, y, z, to, sup, delay=1, on=False, locked=False):
        facing = {'south': 'north', 'north': 'south', 'west': 'east', 'east': 'west'}[to]   # facing = input side
        put(x, y, z, f'repeater[delay={delay},facing={facing},locked={str(locked).lower()},powered={str(on).lower()}]')
        if sup:
            put(x, y - 1, z, sup)

    def dust(x, y, z, sup, dirs='nsew'):
        con = ','.join(f'{d}={"side" if d[0] in dirs else "none"}' for d in ('north', 'south', 'east', 'west'))
        put(x, y, z, f'redstone_wire[{con},power=0]')
        put(x, y - 1, z, sup)

    for i in range(n):
        x, on, c = 3 * i, i == selected, COLOURS[i]
        # floor: button, lamp, colour tile
        put(x, F, 0, 'note_block[instrument=basedrum,note=0,powered=false]')
        put(x, F, 1, f'redstone_lamp[lit={str(on).lower()}]')
        put(x, F, 2, f'{c}_concrete')
        # click pulse -> stretcher -> bus above/below -> hold repeater -> data
        put(x, F - 1, 0, 'observer[facing=up,powered=false]')
        put(x, F - 2, 0, CLICK)
        rep(x, F - 2, 1, 'south', CLICK, delay=STRETCH)
        put(x, F - 2, 2, CLICK)                          # strongly powered; also carries the store repeater
        rep(x, F - 2, 3, 'south', DATA, delay=HOLD)
        put(x, F - 2, 4, DATA)
        put(x, F - 1, 4, 'redstone_wire[north=side,south=side,east=side,west=side,power=0]')
        put(x, F - 1, 3, DATA)
        # store: locked repeater, drives the block under the lamp
        rep(x, F - 1, 2, 'north', None, on=on, locked=True)
        put(x, F - 1, 1, STORE)
        # any-click bus
        for dx in range(3):
            if 3 * i + dx <= 3 * (n - 1) + 2:
                last = i == n - 1 and dx == 2
                dirs = ('w' if last else 'ew') + ('n' if dx == 2 else '')
                if i == 0 and dx == 0:
                    dirs = 'ew'
                dust(x + dx, F - 3, 2, BUS, dirs)
        # lock: idle = locked; a click on any column unlocks every store for 2 rt
        dust(x + 2, F - 3, 1, BUS, 'ns')
        put(x + 2, F - 3, 0, BUS)
        put(x + 2, F - 2, 0, 'redstone_torch[lit=true]')
        put(x + 2, F - 1, 0, LOCK)
        rep(x + 2, F - 1, 1, 'south', LOCK, on=True)
        put(x + 2, F - 1, 2, LOCK)
        rep(x + 1, F - 1, 2, 'west', LOCK, on=True)
        # output: tap the store, drop one level, come out under the front edge
        p = 15 if on else 0
        put(x + 1, F - 1, 1, f'redstone_wire[north=none,south=none,east=side,west=side,power={p and 15}]')
        put(x + 1, F - 2, 1, f'{c}_concrete')
        rep(x + 1, F - 2, 0, 'north', f'{c}_concrete', on=on)
        put(x + 1, F - 2, -1, f'{c}_wool')
        sk = (x + 1, F - 2, -2)
        put(*sk, 'oak_wall_sign[facing=north]')
        lines = [f'OUT {i + 1}', c.upper(), 'on = selected', '']
        blank = {'messages': ['{"text":""}'] * 4, 'color': 'black', 'has_glowing_text': Tag(BYTE, 0)}
        s.entities[(sk[0] + OX, sk[1], sk[2] + OZ)] = {
            'id': 'minecraft:sign', 'is_waxed': Tag(BYTE, 0), 'back_text': blank,
            'front_text': {**blank, 'messages': ['{"text":"%s"}' % t for t in lines]}}
        for name, pos in dict(note=(x, F, 0), lamp=(x, F, 1), store=(x, F - 1, 2), out=(x + 1, F - 2, 0),
                              lock=(x + 1, F - 1, 2), torch=(x + 2, F - 2, 0), obs=(x, F - 1, 0),
                              pulse=(x, F - 2, 1), data=(x, F - 2, 3)).items():
            probes[f'{name}{i}'] = [pos[0] + OX, pos[1], pos[2] + OZ]
    # floor around the buttons
    for x in range(-2, 3 * n):
        for z in range(-1, 5):
            if (x + OX, F, z + OZ) not in s.blocks:
                edge = x in (-2, 3 * n - 1) or z in (-1, 4)
                put(x, F, z, EDGE if edge else FLOOR)
    return s, probes


if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    if not 2 <= n <= 4:
        sys.exit('n must be 2 to 4')
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, f'selector_panel_{n}')
    s, probes = build(n)
    s.save(out + '.schem')
    json.dump({'n': n, 'probes': probes}, open(out + '.json', 'w'))
    lo, hi = s.bounds()
    print(out + '.schem', 'size', [b - a + 1 for a, b in zip(lo, hi)], len(s.blocks), 'blocks; min', lo)

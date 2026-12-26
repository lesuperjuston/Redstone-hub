"""Country tile, second version: number keys and owner row together at the player's feet.

  python3 tile_front.py          -> front_core.schem, front_core_buttons.schem (number, memory, keypad)
  python3 finish.py front        -> start state, MCHPRS replay
  python3 tile_front.py join     -> country_tile_front.schem: owner row added, then everything mirrored left to right

Built with the player on the z=0 side. The number is number.py's flipped version; the mirror at the end puts its digits
in reading order. Keypad: -1 +1 in the front row, -5 +5 behind them."""
import json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tile as T  # noqa: E402
import number as N  # noqa: E402
import owner as O  # noqa: E402
from tile import ADD, LOW, M, ONE, SUB, Shift, Wire  # noqa: E402

KEYS = {'M1': (1, 0), 'P1': (4, 0), 'M5': (1, 3), 'P5': (4, 3)}
TOP = T.TOP
SEL = os.path.join(HERE, '..', 'selector_panel', 'selector_narrow_6_embed')     # 14 wide: puts the colours at x 7..12, centred


def keys(p, real):
    for k, (x, z) in KEYS.items():
        c = SUB if k[0] == 'M' else ADD
        p.blk(x, z, y=-2, block=c)
        if real: p.put(x, -1, z, 'observer[facing=up,powered=false]'); p.put(x, 0, z, 'note_block'); p.probe(k, x, 0, z)
        else: p.put(x, -1, z, 'stone_button[face=floor,facing=north,powered=false]'); p.probe(k, x, -1, z)
    # each 1 key also drives the 5 key's block through repeaters (never the other way round); dust under a block reads it
    for x, c in ((1, SUB), (4, ADD)):
        p.base = c; p.rep(x, 1, 's', y=-2); p.rep(x, 2, 's', y=-2); p.dust(x, 3, y=-3)
    for x in range(1, 5): p.dust(x, 0, y=-3, sup=ONE)


def floor(p, clear):
    for x, z, c in ((2, 0, 'red'), (2, 2, 'red'), (2, 3, 'red'), (3, 0, 'lime'), (3, 2, 'lime'), (3, 3, 'lime')):
        p.put(x, 0, z, c + '_concrete')              # one inlay beside a 1 key, two beside a 5 key
    # The whole field is one sheet of glass over a black layer that is level with the lamps. Glass over the lamps alone
    # leaves each lamp in a hole, and from standing height its walls hide it.
    for x in range(21):
        for z in range(21):
            rim = x in (0, 20) or z == 20 or (z == 0 and x not in range(6, 14))      # open in front of the owner lamps
            if (x, 0, z) not in p.s.blocks: p.put(x, 0, z, 'light_gray_concrete' if rim else T.GLASS)
            if (x, -1, z) not in p.s.blocks and (x, -1, z) not in clear and not rim: p.put(x, -1, z, 'black_concrete')


def owner_row(top=0):
    """blocks, entities and the coordinate map of the owner row, for a tile whose floor is layer top"""
    r = O.row_blocks(SEL); mv = lambda q: (20 - q[0], q[1] + top - 7, q[2] + 1)     # one row in from the edge: the edge would hide the lamps
    return {mv(q): O.flip(b) for q, b in r.blocks.items()}, {mv(q): e for q, e in r.entities.items()}, mv


def build(real=True):
    p = Shift('front_core'); N.number(p, True); T.memory(p); p.lower(LOW); keys(p, real)
    s = T.stretch(p, 1, -15 - LOW, SUB); a = T.stretch(p, 10, -13 - LOW, ADD); o = T.stretch(p, 10, -11 - LOW, ONE)
    # the owner row stands in place while routing, so the wires keep clear of it; join() adds it for good
    row = [q for q in owner_row()[0].items() if q[0][1] < 0]
    for q, b in row: assert q not in p.s.blocks, (q, b, p.s.blocks[q]); p.s.blocks[q] = b
    mem = lambda x, y, z: (x + 10, y + M - LOW, z + 11)
    near = lambda c: [(c[0] + i, c[1] + j, c[2] + k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]
    jobs = {'sub key': [({(1, -3, 3): 15}, (1, -15 - LOW, 0), SUB, {(1, -2, 3)})],
            'add key': [({(4, -3, 3): 15}, (10, -13 - LOW, 0), ADD, {(4, -2, 3)})],
            'one key': [({(1, -3, 0): 12, (2, -3, 0): 13, (3, -3, 0): 13, (4, -3, 0): 12}, (10, -11 - LOW, 0), ONE, {(1, -2, 0), (4, -2, 0)})],
            'sub': [(s, mem(-1, 1, -3), SUB, set()), (s, mem(-7, 1, -4), SUB, set())],
            'add': [(a, mem(6, 0, -4), ADD, set()), (a, mem(-10, 1, -1), ADD, set())],
            'one': [(o, mem(7, 3, 1), ONE, set())]}
    start = dict(p.s.blocks); rnd = random.Random(int(os.environ.get('SEED', 1))); order = list(jobs)
    for attempt in range(T.TRIES):
        p.s.blocks = dict(start); w = Wire(p, ((0, 20), (-TOP, -2), (0, 20))); log = []
        if attempt: w.noise = {(x, y, z): rnd.choice((0, 0, 1, 3)) for x in range(21) for y in range(-TOP, -1) for z in range(21)}
        try:
            for name in order:
                for st, goal, base, extra in jobs[name]:
                    p.s.blocks.pop(goal, None)
                    log.append((name, *w.route(name, st, goal, allow=set(near(goal)) | extra, base=base)))
            r = {k: [q[2] for q in log if q[0] == k] for k in jobs}
            # the amount (1 or 5) may reach the memory up to 2 rt after add/remove (which has 2 rt more at the 1 keys), not before it
            lag = [r['one key'][0] + r['one'][0] - r[k + ' key'][0] - q - 2 for k in ('sub', 'add') for q in r[k]]
            gx, gy, gz = mem(-1, 1, -3)              # see tile.py: this dust must come in straight
            if any('redstone_wire' in p.s.blocks.get((gx + i, gy + j, gz), '') for i in (-1, 1) for j in (-1, 0, 1)): raise LookupError('sub gate dust bent')
            if max(lag) > 2 or min(lag) < -3: raise LookupError(f'lag {lag}')
            print('routed on attempt', attempt, 'lag', lag, log); break
        except LookupError as e:
            if T.VERBOSE: print(attempt, e)
            order.remove(name); order.insert(0, name)
            if rnd.random() < .3: rnd.shuffle(order)
    else: raise SystemExit('not routed')
    for q, _ in row: del p.s.blocks[q]
    p.probe('S', 18, -10 - LOW, 8)
    T.glass(p, real)
    if real: floor(p, {q for q, _ in row})
    return p


def join():
    s = O.load_typed(f'{HERE}/front_core.schem', 'country_tile_front'); m = json.load(open(f'{HERE}/front_core.json'))
    rm = json.load(open(SEL + '.json')); top = -m['origin'][1]; row, ent, mv = owner_row(top)
    taken = [(q, row[q], s.blocks[q]) for q in row if q in s.blocks and q[1] < top]
    if taken: raise SystemExit(f'{len(taken)} cells taken: {taken[:4]}')
    for c in O.contacts(row, {q: b for q, b in s.blocks.items() if q[1] < top}): print('touches', *c)
    s.blocks.update(row); s.entities.update(ent)
    for k, q in rm['probes'].items(): m['probes']['own_' + k] = mv(q)
    mx = lambda q: (20 - q[0], q[1], q[2])
    s.blocks = {mx(q): O.flip(b) for q, b in s.blocks.items()}; s.entities = {mx(q): e for q, e in s.entities.items()}
    m['probes'] = {k: mx(q) for k, q in m['probes'].items()}
    s.save(f'{HERE}/country_tile_front.schem'); json.dump(m, open(f'{HERE}/country_tile_front.json', 'w')); print('bounds', s.bounds())


if __name__ == '__main__':
    if 'join' in sys.argv: join()
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(2) as ex: a, b = ex.map(build, (True, False))
        print(a.save(os.path.join(HERE, 'front_core.schem'))); print(b.save(os.path.join(HERE, 'front_core_buttons.schem')))

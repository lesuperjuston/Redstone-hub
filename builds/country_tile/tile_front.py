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
from tile import ADD, M, ONE, SUB, Shift, Wire  # noqa: E402

KEYS = {'M1': (0, 0), 'P1': (3, 0), 'M5': (0, 3), 'P5': (3, 3)}
TOP = 18


def keys(p, real):
    for k, (x, z) in KEYS.items():
        c = SUB if k[0] == 'M' else ADD
        p.blk(x, z, y=-2, block=c)
        if real: p.put(x, -1, z, 'observer[facing=up,powered=false]'); p.put(x, 0, z, 'note_block'); p.probe(k, x, 0, z)
        else: p.put(x, -1, z, 'stone_button[face=floor,facing=north,powered=false]'); p.probe(k, x, -1, z)
    # each 1 key also drives the 5 key's block through repeaters (never the other way round); dust under a block reads it
    for x, c in ((0, SUB), (3, ADD)):
        p.base = c; p.rep(x, 1, 's', y=-2); p.rep(x, 2, 's', y=-2); p.dust(x, 3, y=-3)
    for x in range(4): p.dust(x, 0, y=-3, sup=ONE)


def floor(p):
    for x, z, c in ((1, 0, 'red'), (1, 2, 'red'), (1, 3, 'red'), (2, 0, 'lime'), (2, 2, 'lime'), (2, 3, 'lime')):
        p.put(x, 0, z, c + '_concrete')              # one inlay beside a 1 key, two beside a 5 key
    for x in range(21):
        for z in range(21):
            if (x, 0, z) not in p.s.blocks: p.put(x, 0, z, ('light_gray' if x in (0, 20) or z in (0, 20) else 'black') + '_concrete')


def owner_row(dy=0):
    r = O.load_typed(O.SEL + '.schem', 'row'); mv = lambda q: (20 - q[0], q[1] + TOP - 7 + dy, q[2])
    return {mv(q): O.flip(b) for q, b in r.blocks.items() if 'minecraft:air' not in b}, {mv(q): e for q, e in r.entities.items()}, mv


def build(real=True):
    p = Shift('front_core'); N.number(p, True); T.memory(p); keys(p, real)
    s = T.stretch(p, 1, -15, SUB); a = T.stretch(p, 10, -13, ADD); o = T.stretch(p, 10, -11, ONE)
    # the owner row stands in place while routing, so the wires keep clear of it; join() adds it for good
    row = [q for q in owner_row(-TOP)[0].items() if q[0][1] < 0]
    for q, b in row: assert q not in p.s.blocks, (q, b, p.s.blocks[q]); p.s.blocks[q] = b
    mem = lambda x, y, z: (x + 10, y + M, z + 11)
    near = lambda c: [(c[0] + i, c[1] + j, c[2] + k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]
    jobs = {'sub key': [({(0, -3, 3): 15}, (1, -15, 0), SUB, {(0, -2, 3)})],
            'add key': [({(3, -3, 3): 15}, (10, -13, 0), ADD, {(3, -2, 3)})],
            'one key': [({(0, -3, 0): 12, (1, -3, 0): 13, (2, -3, 0): 13, (3, -3, 0): 12}, (10, -11, 0), ONE, {(0, -2, 0), (3, -2, 0)})],
            'sub': [(s, mem(-1, 1, -3), SUB, set()), (s, mem(-7, 1, -4), SUB, set())],
            'add': [(a, mem(6, 0, -4), ADD, set()), (a, mem(-10, 1, -1), ADD, set())],
            'one': [(o, mem(7, 3, 1), ONE, set())]}
    start = dict(p.s.blocks); rnd = random.Random(int(os.environ.get('SEED', 2))); order = list(jobs)
    for attempt in range(T.TRIES):
        p.s.blocks = dict(start); w = Wire(p, ((0, 20), (-18, -2), (0, 20))); log = []
        if attempt: w.noise = {(x, y, z): rnd.choice((0, 0, 1, 3)) for x in range(21) for y in range(-18, -1) for z in range(21)}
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
    p.probe('S', 18, -10, 8)
    if real: floor(p)
    return p


def join():
    s = O.load_typed(f'{HERE}/front_core.schem', 'country_tile_front'); m = json.load(open(f'{HERE}/front_core.json'))
    rm = json.load(open(O.SEL + '.json')); row, ent, mv = owner_row()
    taken = [(q, row[q], s.blocks[q]) for q in row if q in s.blocks and q[1] < TOP]
    if taken: raise SystemExit(f'{len(taken)} cells taken: {taken[:4]}')
    for c in O.contacts(row, {q: b for q, b in s.blocks.items() if q[1] < TOP}): print('touches', *c)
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

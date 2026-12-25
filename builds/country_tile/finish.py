"""After tile.py: bake the settled start state (0 armies), replay key presses in MCHPRS on the button version, write dust shapes."""
import json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util
sp = importlib.util.spec_from_file_location('risk_finish', os.path.join(HERE, '..', 'risk_tools', 'finish.py'))
F = importlib.util.module_from_spec(sp); sp.loader.exec_module(F)
F.OUT = HERE
OFF = {'a': (1, 4), 'b': (5, 6), 'c': (2,), 'd': (1, 4, 7), 'e': (1, 3, 4, 5, 7, 9), 'f': (1, 2, 3, 7), 'g': (0, 1, 7)}
DELTA = {'M5': -5, 'M1': -1, 'P1': 1, 'P5': 5}


def script(name, pr):
    lamps = [k for k in pr if k[1:2] == '_']; v = 0; L = []
    exp = lambda: L.append('e ' + ''.join('01'[v > 9 if k[0] == 't' else v % 10 not in OFF[k[0]]] for k in lamps))
    def press(k):
        nonlocal v
        L.append('p %d %d %d' % tuple(pr[k])); v = max(0, min(15, v + DELTA[k])); exp()
    exp()
    for s in range(16):
        for k in DELTA:
            while v < s: press('P5' if s - v >= 5 else 'P1')
            while v > s: press('M5' if v - s >= 5 else 'M1')
            press(k)
    return lamps, L


F.script = script
MAIN = 'front_core' if 'front' in sys.argv else 'country_tile'          # 'front': the version from tile_front.py
BTN = MAIN + '_buttons'
for f in (MAIN, BTN): F.bake(f)
F.replay([BTN], f'{HERE}/mchprs_results' + ('_front' if MAIN == 'front_core' else '') + '.txt')
# the two versions differ only at the keys: copy the dust shapes across
a, b = (F.load_typed(f'{HERE}/{f}.schem', f) for f in (MAIN, BTN))
oa, ob = (json.load(open(f'{HERE}/{f}.json'))['origin'] for f in (MAIN, BTN))
for q, st in b.blocks.items():
    if 'redstone_wire' in st:
        t = tuple(v + n - m for v, n, m in zip(q, ob, oa)); assert 'redstone_wire' in a.blocks[t]; a.blocks[t] = st
a.save(f'{HERE}/{MAIN}.schem')

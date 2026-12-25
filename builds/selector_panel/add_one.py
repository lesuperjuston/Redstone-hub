"""Cuts the last column out of selector_tile_6 as a 1-wide add-on, and proves it by building 6 from 5 + add-on."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
import gen_tile as g
state = lambda f: json.loads(g.subprocess.check_output(['node', os.path.join(HERE, 'settle.mjs'), f]))
tmp = sys.argv[1]
def baked(n):
    f = f'{tmp}/a{n}.schem'
    for st in (None, 1):
        s, p = g.build(n, state(f) if st else None); s.save(f); json.dump({'n': n, 'probes': p}, open(f.replace('.schem', '.json'), 'w'))
    return s, p
six, p6 = baked(6); five, _ = baked(5)
x = p6['note5'][0]
one = g.Schematic(); one.name, one.author = 'Selector add-on: one more option', 'Claude'
for (a, y, z), st in six.blocks.items():
    if a == x: one.set(0, y, z, st)
one.save(os.path.join(HERE, 'selector_add_one.schem'))
for (_, y, z), st in one.blocks.items(): five.set(x, y, z, st)
five.save(f'{tmp}/joined.schem'); json.dump({'n': 6, 'probes': p6}, open(f'{tmp}/joined.json', 'w'))
print('add-on size', [b - a + 1 for a, b in zip(*one.bounds())], len(one.blocks), 'blocks')

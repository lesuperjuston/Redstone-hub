"""Four tiles in one file, for run_neighbours.mjs: one empty block between tiles both ways (pitch 22).
Without it wires at the edges touch the neighbour's."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools')); sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from typed import load_typed  # noqa: E402
SRC, OUT = ('country_tile_front', 'country_tile_front_2x2') if 'front' in sys.argv else ('country_tile_owner', 'country_tile_2x2')
s = load_typed(f'{HERE}/{SRC}.schem', OUT); m = json.load(open(f'{HERE}/{SRC}.json'))
B, E = dict(s.blocks), dict(s.entities); pr = {}
for i in range(4):
    d = (22 * (i % 2), 0, 22 * (i // 2)); mv = lambda q: tuple(a + b for a, b in zip(q, d))
    for q, b in B.items(): s.blocks[mv(q)] = b
    for q, e in E.items(): s.entities[mv(q)] = e
    for k, q in m['probes'].items(): pr[f'{i}{k}'] = mv(q)
s.save(f'{HERE}/{OUT}.schem')
json.dump(dict(m, probes=pr, size=[43, m['size'][1], 43]), open(f'{HERE}/{OUT}.json', 'w'))

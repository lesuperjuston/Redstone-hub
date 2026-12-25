"""Four tiles in one file, for run_neighbours.mjs: edge to edge front to back, one empty column left to right.
Without that column the wires at x=20 touch the neighbour's wires at x=0 and the numbers go wrong."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools')); sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from typed import load_typed  # noqa: E402
s = load_typed(f'{HERE}/country_tile.schem', 'country_tile_2x2'); m = json.load(open(f'{HERE}/country_tile.json'))
B, E = dict(s.blocks), dict(s.entities); pr = {}
for i in range(4):
    d = (22 * (i % 2), 0, 21 * (i // 2)); mv = lambda q: tuple(a + b for a, b in zip(q, d))
    for q, b in B.items(): s.blocks[mv(q)] = b
    for q, e in E.items(): s.entities[mv(q)] = e
    for k, q in m['probes'].items(): pr[f'{i}{k}'] = mv(q)
s.save(f'{HERE}/country_tile_2x2.schem')
json.dump(dict(m, probes=pr, size=[43, m['size'][1], 42]), open(f'{HERE}/country_tile_2x2.json', 'w'))

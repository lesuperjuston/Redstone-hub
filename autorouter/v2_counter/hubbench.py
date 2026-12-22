"""Bench for the V2 hub with its input header (hubface.py): the V1 hub bench (bench_hub.schem, the
exported tested bench) with its 8 control levers removed, the V2 risers + internal feeds + header pins
added, and one lever on the outer face of each header pin. Run with run_hubbench.mjs (same test as V1's
run_hub.mjs: 8 x 5 ops x 16 values with random candidates and clamp flags, gate -> latch, Q readback).

  python3 -I autorouter/v2_counter/hubbench.py && node autorouter/v2_counter/run_hubbench.mjs
"""
import json
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from cells import load_type  # noqa: E402
from schem import Schematic  # noqa: E402
from hubface import CTRL, FACE  # noqa: E402

BENCH = os.path.join(os.path.dirname(HERE), 'export', 'v1_modular', 'out', 'cells', 'hub')
OUT = os.path.join(HERE, 'out', 'hubbench')
NAME = os.environ.get('HB_NAME', 'hub2')


def offset(cell_blocks, bench):
    """cell frame -> bench frame: the shift that lines up the most comparators"""
    from collections import Counter
    cnt = Counter()
    for p, st in cell_blocks.items():
        if 'comparator' not in st: continue
        for q, s2 in bench.items():
            if s2.split('[')[0] == st.split('[')[0]: cnt[(q[0] - p[0], q[1] - p[1], q[2] - p[2])] += 1
    return cnt.most_common(1)[0][0]


def main():
    d = pickle.load(open(os.path.join(HERE, 'out', os.environ.get('HB_IN', 'hubface.pkl')), 'rb'))
    cell, rep = d['cell'], d['report']
    m, hub_blocks, _ = load_type('hub')
    hub_ports = {p['name']: p['pos'] for p in m['ports']}
    S = Schematic.load(os.path.join(BENCH, 'bench_hub.schem'))
    meta = json.load(open(os.path.join(BENCH, 'bench_hub.json')))
    off = offset(hub_blocks, S.blocks)
    sh = lambda q: (q[0] + off[0], q[1] + off[1], q[2] + off[2])
    blocks = dict(S.blocks)
    for nm in CTRL:                                         # V1 bench levers on the control spots
        p = tuple(meta['probes'][nm])
        assert 'lever' in blocks.get(p, ''), (nm, blocks.get(p))
        del blocks[p]
    clash = []
    for q, st in cell.blocks.items():
        Q = sh(q)
        if Q in blocks and blocks[Q] != st and q in hub_blocks: clash.append((Q, blocks[Q], st))
        blocks[Q] = st
    probes = {k: tuple(v) for k, v in meta['probes'].items()}
    out = FACE[rep['side']]
    for nm in CTRL:
        P = sh(cell.ports[nm].pos)
        L = (P[0] + out[0], P[1], P[2] + out[1])
        assert L not in blocks, ('lever spot taken', nm, L)
        facing = {(0, -1): 'north', (0, 1): 'south', (1, 0): 'east', (-1, 0): 'west'}[out]
        blocks[L] = f'minecraft:lever[face=wall,facing={facing},powered=false]'
        probes[nm] = L
        probes['pin_' + nm] = P
        probes['spot_' + nm] = sh((hub_ports[nm][0], 1, hub_ports[nm][2]))
    lo = [min(q[i] for q in blocks) for i in range(3)]
    s = Schematic(); s.name, s.author = 'hub2_bench', 'rsroute'
    for q, st in blocks.items(): s.set(q[0] - lo[0], q[1] - lo[1], q[2] - lo[2], st)
    for q, e in S.entities.items():                         # barrels (constant 15) keep their items
        if q in blocks: s.entities[(q[0] - lo[0], q[1] - lo[1], q[2] - lo[2])] = e
    os.makedirs(OUT, exist_ok=True)
    s.save(os.path.join(OUT, NAME + '.schem'))
    json.dump({'probes': {k: [v[0] - lo[0], v[1] - lo[1], v[2] - lo[2]] for k, v in probes.items()},
               'offset': off, 'clash': [str(c) for c in clash]},
              open(os.path.join(OUT, NAME + '.json'), 'w'), indent=1)
    print('bench', len(blocks), 'blocks, offset', off, 'clashes', clash)


if __name__ == '__main__':
    main()

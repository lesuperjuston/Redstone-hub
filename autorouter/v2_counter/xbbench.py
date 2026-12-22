"""Sim bench for the hand-laid hub-input template (crossbar.py): two copies of the exported V1 hub bench
(hL as is, hH mirrored like the template) with their control levers removed, the template blocks added,
and one lever on the outer face of each of the 8 entry pins. run_xbbench.mjs runs V1's hub test on both
hubs at once (same control inputs, separate random candidates).

  python3 -I autorouter/v2_counter/xbbench.py && node autorouter/v2_counter/run_xbbench.mjs
"""
import json
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from cells import load_type  # noqa: E402
from schem import Schematic  # noqa: E402
from crossbar import C_MIRROR, ORDER, mirror_state, mz  # noqa: E402
from hubbench import BENCH, offset  # noqa: E402

OUT = os.path.join(HERE, 'out', 'hubbench')
T2 = os.environ.get('XB_NAME') == 'template2'


def main():
    d = pickle.load(open(os.path.join(HERE, 'out', os.environ.get('XB_NAME', 'crossbar') + '.pkl'), 'rb'))
    cell = d['cell']
    _, hub_blocks, _ = load_type('hub')
    S = Schematic.load(os.path.join(BENCH, 'bench_hub.schem'))
    meta = json.load(open(os.path.join(BENCH, 'bench_hub.json')))
    off = offset(hub_blocks, S.blocks)
    tb = lambda q: (q[0] - off[0], q[1] - off[1], q[2] - off[2])         # bench frame -> template (hL) frame
    levers = {tuple(meta['probes'][nm]) for nm in ORDER}
    blocks, ents, probes = {}, {}, {}
    for h, f, fs in (('hL', lambda q: q, lambda s: s), ('hH', lambda q: mz(q, C_MIRROR), mirror_state)):
        for q, st in S.blocks.items():
            if q in levers: continue
            blocks[f(tb(q))] = fs(st)
        for q, e in S.entities.items(): ents[f(tb(q))] = e
        for k, v in meta['probes'].items():
            if k in ORDER: continue
            probes[f'{h}.{k}'] = f(tb(tuple(v)))
    for q, st in cell.blocks.items():
        if q in blocks and blocks[q] != st and not (st.startswith('minecraft:gray_concrete') or 'wire' in st):
            raise ValueError(('bench clash', q, blocks[q], st))
        blocks[q] = st
    if T2:      # full template: controller and flags removed, a lever on top of each of their stub ends
        own = d['own']
        for q in [q for q in blocks if own.get(q) in ('ctrl', 'k')]: del blocks[q]
        ents = {q: e for q, e in ents.items() if q in blocks}
        for nm, E in d['report']['stub_ends'].items():
            E = tuple(E)
            blocks[E] = 'minecraft:gray_concrete'
            L = (E[0], E[1] + 1, E[2])
            assert L not in blocks, (nm, L)
            blocks[L] = 'minecraft:lever[face=floor,facing=north,powered=false]'
            probes[nm] = L
        for q, o_ in own.items():
            if o_ == os.environ.get('T2_TRACE', 'FA') and q in blocks and ('wire' in blocks[q] or 'repeater' in blocks[q]):
                probes['tr%d_%d_%d' % q] = q
    else:
      for nm in ORDER:
        P = cell.ports[nm].pos
        s = -1 if P[0] < 0 else 1
        L = (P[0] + s, P[1], P[2])
        assert L not in blocks
        blocks[L] = 'minecraft:lever[face=wall,facing=%s,powered=false]' % ('west' if s < 0 else 'east')
        probes[nm] = L
    lo = [min(q[i] for q in blocks) for i in range(3)]
    sh = lambda q: (q[0] - lo[0], q[1] - lo[1], q[2] - lo[2])
    s = Schematic(); s.name, s.author = 'xb_bench', 'rsroute'
    for q, st in blocks.items(): s.set(*sh(q), st)
    for q, e in ents.items():
        if q in blocks: s.entities[sh(q)] = e
    os.makedirs(OUT, exist_ok=True)
    s.save(os.path.join(OUT, os.environ.get('XB_NAME', 'crossbar') + '.schem'))
    json.dump({'probes': {k: list(sh(v)) for k, v in probes.items()}}, open(os.path.join(OUT, os.environ.get('XB_NAME', 'crossbar') + '.json'), 'w'), indent=1)
    print('bench', len(blocks), 'blocks')


if __name__ == '__main__':
    main()

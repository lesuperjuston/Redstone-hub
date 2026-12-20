"""Extract V1's own routed controller-local wires (settle hold -> BLK row, RESET priority rx) from the
frozen machine, by following power edges from each source through interconnect (blocks no cell owns).

  python3 -I autorouter/v2_counter/v1_local_wires.py   -> data/ctrl_local_wires.json (ctrl-local coords)

V1 tested these wires in the full machine; V2 keeps them as part of the controller instead of rerouting
them through the crowded controller output area.
"""
import json
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'autorouter', 'bench', 'v1'))
sys.path.insert(0, os.path.join(ROOT, 'autorouter'))
import freeze  # noqa: E402
from rsroute.world import World  # noqa: E402

EXP = os.path.join(ROOT, 'autorouter', 'export', 'v1_modular', 'out')


def main():
    sys.dont_write_bytecode = True
    t = freeze.scratch()
    asm = os.path.join(t, 'builds/hex_counter/asm')
    sys.path[:0] = [asm, os.path.dirname(asm), os.path.join(t, 'baseline/rs_v1')]
    v1, r, fail = pickle.load(open(os.path.join(asm, 'v1.pkl'), 'rb'))
    from schem import Schematic
    cellblocks = set(Schematic.load(os.path.join(EXP, 'assembly_unwired.schem')).blocks)
    nl = json.load(open(os.path.join(EXP, 'netlist.json')))
    # assembly_unwired.schem is saved normalized; recover its offset from the V1 box
    xs = [k[0] for k in v1.s.blocks]
    A = Schematic.load(os.path.join(EXP, 'assembly_unwired.schem')).blocks
    # match one known block: the hub hL Q output
    off = None
    q = tuple(nl['nets'][[n['net'] for n in nl['nets']].index('L')]['driver_pos'][0])
    for k, v in A.items():
        pass
    # simpler: rebuild the cell set from export_check (cells are exactly V1 blocks at V1 positions)
    w = World()
    for p, st in v1.s.blocks.items(): w.blocks[p] = st
    ctrl_org = nl['instances']['ctl.']['v1_origin']
    res = {}
    for n in nl['nets']:
        if n['net'] not in ('settle', 'rx'): continue
        src = tuple(n['driver_pos'][0]); sinks = {tuple(p) for p in n['load_pos']}
        res[n['net']] = (src, sinks)
    # interconnect = V1 blocks minus cell blocks (cells re-derived from the exported instances)
    cells = set()
    for tag, info in nl['instances'].items():
        c = info['cell']
        m = json.load(open(os.path.join(EXP, 'cells', c, 'interface.json')))
        B = Schematic.load(os.path.join(EXP, 'cells', c, c + '.schem')).blocks
        o = info['v1_origin']
        cells |= {(k[0] + o[0], k[1] + o[1], k[2] + o[2]) for k in B}
    out = {}
    for name, (src, sinks) in res.items():
        seen, todo, reached = set(), [src], set()
        while todo:
            p = todo.pop()
            for q, how in w.edges_from(p):
                if q in sinks: reached.add(q)
                if q in cells or q in seen: continue
                seen.add(q); todo.append(q)
        sup = set()
        for p in seen:
            b = (p[0], p[1] - 1, p[2])
            if b in w.blocks and b not in cells: sup.add(b)
        blocks = {p: w.blocks[p] for p in seen | sup}
        out[name] = {'reached': sorted(map(list, reached)), 'missing': sorted(map(list, sinks - reached)),
                     'blocks': [[p[0] - ctrl_org[0], p[1] - ctrl_org[1], p[2] - ctrl_org[2], st] for p, st in sorted(blocks.items())]}
        print(name, 'blocks', len(blocks), 'reached', len(reached), 'missing', sinks - reached)
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, 'data', 'ctrl_local_wires.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()

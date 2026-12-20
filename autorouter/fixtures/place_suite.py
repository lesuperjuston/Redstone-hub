"""Placement fixtures: cells with ports, placed automatically, then routed.

  python3 -I autorouter/fixtures/place_suite.py [names...]
writes fixtures/out/<name>.schem/.json (same probe format as the routing fixtures, so
qualify/route_check.mjs and mchprs/qualify_mchprs.py check them) and <name>.place.json with metrics.

Each fixture is also routed from a naive placement (cells in a row, no rotation, same spacing) so the
placer's effect is measured: routing success, total and worst redstone latency, routing time.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from rsroute.blocks import E, N, S, W, comparator  # noqa: E402
from rsroute.place import CellSpec, PNet, Placer, Port, place_and_route  # noqa: E402
from rsroute.router import DIG_PROFILE, HEX_PROFILE, HEX_PROFILE_H03, Router  # noqa: E402

sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic  # noqa: E402

OUT = os.path.join(HERE, 'out')
FLOOR = 'minecraft:gray_stained_glass'
PAD = 'minecraft:gray_concrete'


def neg(d): return (-d[0], -d[1], -d[2])


def add(a, d, k=1): return (a[0] + k * d[0], a[1] + k * d[1], a[2] + k * d[2])


def cell(name, w, d, ports):
    """Rectangular test cell w x d (x 0..w-1, z 0..d-1), glass floor at y 0, ports at y 1 on its edge.
    ports: [(port name, (x, z), face, role, net, sink index)]; face points out of the cell.
    out port: wool -> comparator -> pad (pad on the edge);  in port: pad <- route, comparator reads it."""
    B = {(x, 0, z): FLOOR for x in range(w) for z in range(d)}
    P, probes = {}, {}
    for pn, (x, z), face, role, net, i in ports:
        pad = (x, 1, z)
        c = add(pad, neg(face))
        B[pad] = PAD
        if role == 'out':
            B[c] = comparator(face); B[add(c, neg(face))] = 'minecraft:white_wool'
            probes[f'src:{net}'] = add(c, neg(face))
        else:
            B[c] = comparator(neg(face))
            probes[f'snk:{net}:{i}'] = c
        P[pn] = Port(pn, pad, role)
    return CellSpec(name, B, P, probes)

# Test cells keep every internal comparator output pointing into air: a comparator output into another
# comparator's side would be a side input (found the hard way: first version zeroed the ALU output).


def p01_datapath():
    """Six-net datapath: a source bank, an ALU, a register and a display cell (ALU output fans out to
    the register and the display). Ports sit on different sides, so rotation matters."""
    cells = [
        cell('bank', 4, 9, [('o0', (3, 1), E, 'out', 'a', 0), ('o1', (3, 4), E, 'out', 'b', 0), ('o2', (3, 7), E, 'out', 'c', 0)]),
        cell('alu', 6, 6, [('a', (0, 1), W, 'in', 'a', 0), ('b', (0, 4), W, 'in', 'b', 0), ('y', (4, 5), S, 'out', 'y', 0)]),
        cell('reg', 6, 5, [('a', (1, 0), N, 'in', 'c', 0), ('b', (3, 0), N, 'in', 'y', 0), ('q', (5, 3), E, 'out', 'q', 0)]),
        cell('disp', 5, 5, [('a', (0, 1), W, 'in', 'q', 0), ('b', (0, 3), W, 'in', 'y', 1)]),
    ]
    nets = [PNet('a', 'hex', ('bank', 'o0'), [('alu', 'a')]), PNet('b', 'hex', ('bank', 'o1'), [('alu', 'b')]),
            PNet('c', 'hex', ('bank', 'o2'), [('reg', 'a')]),
            PNet('y', 'hex', ('alu', 'y'), [('reg', 'b'), ('disp', 'b')], criticality=2.0),
            PNet('q', 'hex', ('reg', 'q'), [('disp', 'a')])]
    return cells, nets, (0, 0, 60, 40), HEX_PROFILE + DIG_PROFILE


def p02_scattered():
    """Same netlist as p01 but the naive order is scrambled (display first, bank last): a placer that only
    lines cells up would make long crossing routes."""
    cells, nets, region, prof = p01_datapath()
    cells = [cells[3], cells[2], cells[0], cells[1]]
    return cells, nets, region, prof


def p03_bus():
    """Bigger: 7 cells, 7 hex nets incl. a 3-load fanout (critical) and a 2-load fanout."""
    cells = [
        cell('in0', 4, 6, [('o0', (3, 1), E, 'out', 'h0', 0), ('o1', (3, 4), E, 'out', 'h1', 0)]),
        cell('in1', 4, 6, [('o0', (3, 1), E, 'out', 'h2', 0), ('o1', (3, 4), E, 'out', 'h3', 0)]),
        cell('add', 7, 7, [('a', (0, 1), W, 'in', 'h0', 0), ('b', (0, 3), W, 'in', 'h2', 0), ('c', (0, 5), W, 'in', 'h1', 0),
                           ('s', (6, 3), E, 'out', 's', 0)]),
        cell('cmp', 6, 6, [('a', (0, 1), W, 'in', 'h3', 0), ('b', (0, 4), W, 'in', 's', 0), ('k', (5, 2), E, 'out', 'k', 0)]),
        cell('latA', 5, 5, [('d', (0, 1), W, 'in', 's', 1), ('q', (4, 3), E, 'out', 'qa', 0)]),
        cell('latB', 5, 5, [('d', (0, 1), W, 'in', 'k', 0), ('e', (0, 3), W, 'in', 'qa', 0)]),
        cell('out', 5, 6, [('a', (0, 1), W, 'in', 's', 2), ('b', (0, 4), W, 'in', 'qa', 1)]),
    ]
    nets = [PNet('h0', 'hex', ('in0', 'o0'), [('add', 'a')]), PNet('h1', 'hex', ('in0', 'o1'), [('add', 'c')]),
            PNet('h2', 'hex', ('in1', 'o0'), [('add', 'b')]), PNet('h3', 'hex', ('in1', 'o1'), [('cmp', 'a')]),
            PNet('s', 'hex', ('add', 's'), [('cmp', 'b'), ('latA', 'd'), ('out', 'a')], criticality=2.0),
            PNet('k', 'hex', ('cmp', 'k'), [('latB', 'd')]),
            PNet('qa', 'hex', ('latA', 'q'), [('latB', 'e'), ('out', 'b')])]
    return cells, nets, (0, 0, 70, 50), HEX_PROFILE + DIG_PROFILE


FIX = {'p01_datapath': p01_datapath, 'p02_scattered': p02_scattered, 'p03_bus': p03_bus}


def save(name, world, rnets, probes):
    s = Schematic(); s.name, s.author = name, 'rsroute'
    for p, st in world.blocks.items(): s.set(*p, st)
    lo, hi = s.bounds()
    path = os.path.join(OUT, name + '.schem')
    s.save(path)
    meta = {'probes': {k: [v[0] - lo[0], v[1] - lo[1], v[2] - lo[2]] for k, v in probes.items()},
            'size': [b - a + 1 for a, b in zip(lo, hi)], 'origin': list(lo),
            'nets': {n.name: dict(kind=n.kind, sinks=len(n.sinks), arrival=[n.arrival.get(t) for t in n.sinks]) for n in rnets}}
    json.dump(meta, open(path.replace('.schem', '.json'), 'w'), indent=1)
    return [b - a + 1 for a, b in zip(lo, hi)]


def summary(rnets, router, secs):
    arr = [a for n in rnets for a in n.arrival.values()]
    return dict(routed=sum(n.routed for n in rnets), nets=len(rnets), failed=[n.name for n in rnets if not n.routed],
                total_rt=sum(arr) if arr else None, worst_rt=max(arr) if arr else None, route_s=round(secs, 2),
                blocks=sum(len([p for p in n.cells]) for n in rnets))


def naive(cells, nets, region, prof, halo=3):
    pl = Placer(cells, nets, region, halo=halo)
    pl.initial()
    w, rnets, probes = pl.build()
    r = Router(w, rnets, profile=prof, log=lambda *a: None)
    t = time.time(); r.run(); secs = time.time() - t
    return summary(rnets, r, secs), pl


def run(name):
    cells, nets, region, prof = FIX[name]()
    base, plb = naive(cells, nets, region, prof)
    cells, nets, region, prof = FIX[name]()
    t = time.time()
    res = place_and_route(cells, nets, region, profile=prof, log=lambda *a: None)
    total = time.time() - t
    r = res['router']
    m = summary(res['nets'], r, res['rounds'][-1]['route_s'])
    m['place_s'] = sum(x['place_s'] for x in res['rounds'])
    m['rounds'] = res['rounds']
    m['placement'] = {k: v for k, v in res['placer'].pos.items()}
    m['size'] = save(name, res['world'], res['nets'], res['probes'])
    m['naive'] = base
    json.dump(m, open(os.path.join(OUT, name + '.place.json'), 'w'), indent=1)
    print(f"{name:16s} placed: routed {m['routed']}/{m['nets']} total {m['total_rt']} rt worst {m['worst_rt']} rt "
          f"route {m['route_s']}s place {m['place_s']:.1f}s size {m['size']} | naive: routed {base['routed']}/{base['nets']} "
          f"total {base['total_rt']} worst {base['worst_rt']} route {base['route_s']}s")
    return m


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for nm in sys.argv[1:] or list(FIX):
        run(nm)

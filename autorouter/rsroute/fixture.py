"""Test-cell helpers and schematic export for router fixtures.

Every fixture is a World with small tested cells that make the routed nets drivable and measurable in
the simulator:
  hex source : white wool (harness `fill`) -> compare comparator -> pad      (route starts at the pad, S)
  hex sink   : pad <- route ; comparator reads the pad                       (probe = that comparator)
  dig source : lever on a solid block (strongly powered)                      (route starts at the block)
  dig sink   : solid block <- route ; repeater reads it                       (probe = that repeater)
Probe names: src:<net>, snk:<net>:<i>.
"""
import json
import os
import sys

from .blocks import DOWN, UP, add, comparator, fmt, neg, repeater
from .world import World

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic  # noqa: E402

CELL_PAD = 'minecraft:gray_concrete'
CELL_SUP = 'minecraft:gray_stained_glass'
OBST = 'minecraft:black_concrete'


class Fixture:
    def __init__(self, name, bounds):
        self.name = name
        self.w = World(bounds)
        self.probes = {}
        self.nets = []
        self._n = 0

    def _cell(self, blocks, sinks=(), sources=()):
        self._n += 1
        self.w.add_cell(f'{self.name}.{self._n}', blocks, sinks, sources)

    def hex_source(self, net, pad, out):
        """pad = route start; wool two blocks behind it, comparator between (output toward the pad)."""
        c, wool = add(pad, neg(out)), add(pad, neg(out), 2)
        self._cell({wool: 'minecraft:white_wool', c: comparator(out), add(c, DOWN): CELL_SUP, pad: CELL_PAD},
                   sources=[(pad, net)])
        self.probes[f'src:{net}'] = wool
        return pad

    def hex_sink(self, net, pad, out, i):
        """pad fed by the route; comparator on side `out` reads it (probe)."""
        c = add(pad, out)
        self._cell({pad: CELL_PAD, c: comparator(out), add(c, DOWN): CELL_SUP}, sinks=[(pad, net)])
        self.probes[f'snk:{net}:{i}'] = c
        return pad

    def dig_source(self, net, blk):
        lev = add(blk, UP)
        self._cell({blk: CELL_PAD, lev: fmt('lever', {'face': 'floor', 'facing': 'north', 'powered': 'false'})},
                   sources=[(blk, net)])
        self.probes[f'src:{net}'] = lev
        return blk

    def dig_sink(self, net, blk, out, i):
        r = add(blk, out)
        self._cell({blk: CELL_PAD, r: repeater(out), add(r, DOWN): CELL_SUP}, sinks=[(blk, net)])
        self.probes[f'snk:{net}:{i}'] = r
        return blk

    def wall(self, x0, y0, z0, x1, y1, z1, block=OBST):
        self._cell({(x, y, z): block for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) for z in range(z0, z1 + 1)})

    def save(self, path):
        s = Schematic(); s.name, s.author = self.name, 'rsroute'
        for p, st in self.w.blocks.items(): s.set(*p, st)
        lo, hi = s.bounds()
        s.save(path)
        meta = {'probes': {k: [v[0] - lo[0], v[1] - lo[1], v[2] - lo[2]] for k, v in self.probes.items()},
                'size': [b - a + 1 for a, b in zip(lo, hi)], 'origin': list(lo),
                'nets': {n.name: dict(kind=n.kind, sinks=len(n.sinks), arrival=[n.arrival.get(t) for t in n.sinks])
                         for n in self.nets}}
        json.dump(meta, open(path.replace('.schem', '.json'), 'w'), indent=1)
        return lo, hi

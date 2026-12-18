"""Tiny schematic builder for v3 bench cells (no z offset, collision-checked)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic, format_state, parse_state  # noqa: E402

# colour code (stained glass + matching concrete): hex signal = red, rails = orange/yellow
HEX = 'red'


class B:
    def __init__(self, name):
        self.s = Schematic()
        self.s.name, self.s.author = name, 'Claude'
        self.probes = {}

    def put(self, x, y, z, st, over=False):
        st = st if ':' in st else 'minecraft:' + st
        norm = format_state(*parse_state(st))
        k = (x, y, z)
        if k in self.s.blocks and not over and self.s.blocks[k] != norm:
            raise ValueError(f'collision at {k}: {self.s.blocks[k]} vs {norm}')
        self.s.set(x, y, z, st)

    def rep(self, x, y, z, f, sup='gray_concrete'):
        self.put(x, y, z, f'repeater[facing={f},delay=1]')
        if sup:
            self.put(x, y - 1, z, sup)

    def cmp(self, x, y, z, f, mode='compare', sup='gray_concrete'):
        self.put(x, y, z, f'comparator[facing={f},mode={mode}]')
        if sup:
            self.put(x, y - 1, z, sup)

    def dust(self, x, y, z, sup='gray_concrete'):
        self.put(x, y, z, 'redstone_wire')
        if sup:
            self.put(x, y - 1, z, sup)

    def probe(self, name, x, y, z):
        self.probes[name] = (x, y, z)

    def save(self, path):
        lo = self.s.bounds()[0]
        self.s.save(path)
        meta = {k: [v[0] - lo[0], v[1] - lo[1], v[2] - lo[2]] for k, v in self.probes.items()}
        json.dump({'probes': meta, 'size': [b - a + 1 for a, b in zip(*self.s.bounds())]},
                  open(path.replace('.schem', '.json'), 'w'))
        return self.s.bounds()

"""ASCII-grid schematic builder for the hex counter.

Each layer is a list of strings: one string per z row (north at top), one char per x.
Legend (output direction for diodes):
  .  air          #  solid block (gray concrete)     -  redstone dust
  v ^ > <  repeater delay 1 (output south/north/east/west); 2-4 delays via overrides
  s n e w  comparator SUBTRACT mode (output dir)     S N E W  comparator COMPARE mode
  t  standing torch   k j h l  wall torch pointing north/south/west/east
  L  redstone lamp    x  lever on floor               @  test hex source block (white wool, 'fill')
  R  redstone block   o  oak button on floor
Supports (gray concrete) are added under dust/diodes/standing torches/levers/buttons when empty.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic, format_state, parse_state  # noqa: E402

OUT_FACING = {'v': 'north', '^': 'south', '>': 'west', '<': 'east'}   # facing = input side
CMP = {'s': 'north', 'n': 'south', 'e': 'west', 'w': 'east'}
TORCH = {'k': 'north', 'j': 'south', 'h': 'west', 'l': 'east'}
NEEDS_SUPPORT = set('-v^><snewSNEWtxo')


class Build:
    def __init__(self, name):
        self.s = Schematic()
        self.s.name, self.s.author = name, 'Claude'
        self.probes = {}
        self.base = 'gray_concrete'

    def put(self, x, y, z, st, over=False):
        st = st if ':' in st else 'minecraft:' + st
        norm = format_state(*parse_state(st))
        k = (x, y, z)
        if k in self.s.blocks and self.s.blocks[k] != norm and not over:
            raise ValueError(f'collision at {k}: {self.s.blocks[k]} vs {norm}')
        self.s.set(x, y, z, st)

    def state(self, ch, block):
        if ch == '#': return block
        if ch == '-': return 'redstone_wire'
        if ch in OUT_FACING: return f'repeater[facing={OUT_FACING[ch]},delay=1]'
        if ch in CMP: return f'comparator[facing={CMP[ch]},mode=subtract]'
        if ch.lower() in CMP: return f'comparator[facing={CMP[ch.lower()]},mode=compare]'
        if ch == 't': return 'redstone_torch'
        if ch in TORCH: return f'redstone_wall_torch[facing={TORCH[ch]}]'
        if ch == 'L': return 'redstone_lamp'
        if ch == 'x': return 'lever[face=floor,facing=north,powered=false]'
        if ch == 'o': return 'oak_button[face=floor,facing=north,powered=false]'
        if ch == '@': return 'white_wool'
        if ch == 'R': return 'redstone_block'
        raise ValueError(ch)

    def layer(self, ox, y, oz, rows, over=None, block=None, support=True):
        """Place one layer. over: {(dx,dz): state} replaces chars. Returns list of placed coords."""
        block = block or self.base
        over = over or {}
        for dz, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch in ' .' and (dx, dz) not in over: continue
                st = over.get((dx, dz)) or self.state(ch, block)
                x, z = ox + dx, oz + dz
                self.put(x, y, z, st)
                if support and ch in NEEDS_SUPPORT and (x, y - 1, z) not in self.s.blocks:
                    self.put(x, y - 1, z, block)

    def probe(self, name, x, y, z):
        self.probes[name] = (x, y, z)

    def save(self, path):
        lo = self.s.bounds()[0]
        self.s.save(path)
        meta = {k: [v[0] - lo[0], v[1] - lo[1], v[2] - lo[2]] for k, v in self.probes.items()}
        json.dump({'probes': meta, 'size': [b - a + 1 for a, b in zip(*self.s.bounds())],
                   'origin': list(lo)}, open(path.replace('.schem', '.json'), 'w'))
        return self.s.bounds()

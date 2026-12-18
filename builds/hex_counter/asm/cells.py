"""Gate 2 cells re-used in the assembly. Each cell is placed at an origin in a shared builder;
test inputs become routing endpoints:
  hex inputs  (wool / src)        -> hex[name] = (x, z) block position to feed
  digital inputs (ctl / lever)    -> dig[name] = (x, z) dust position feeding the cell
Probes are prefixed with the cell tag."""
import os, sys, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from parts import P

BENCH = os.path.join(os.path.dirname(HERE), 'bench')


class Asm(P):
    def __init__(self, name):
        super().__init__(name, y=1)
        self.hex, self.dig, self.tag = {}, {}, ''
    def _k(self, name): return self.tag + name
    def wool(self, x, z, y=None, name=None, color='white'):
        X, Y, Z = self.at(x, z, y); self.hex[self._k(name)] = (X, Z)
    def ctl(self, x, z, out, name, y=None):
        back = {'s': (0, -1), 'n': (0, 1), 'e': (-1, 0), 'w': (1, 0)}[out]
        self.rep(x, z, out, y=y); X, Y, Z = self.at(x + back[0], z + back[1], y); self.dig[self._k(name)] = (X, Z)
    def lever(self, x, z, name, y=None):
        # bench pattern: blk(x,z) then lever on top -> the block becomes a dust endpoint
        X, Y, Z = self.at(x, z, None); self.s.blocks.pop((X, Y, Z), None); self.dig[self._k(name)] = (X, Z)
    def probe(self, name, x, y, z): self.probes[self._k(name)] = (x, y, z)
    def save(self, path): return None


def place(a, cell, tag, ox, oz, file=None):
    """Exec a bench cell script into builder `a` with its local origin moved to (ox, oz)."""
    src = open(file or os.path.join(BENCH, cell + '.py')).read()
    m = re.search(r"p = P\('[^']*', y=1, ox=(-?\d+), oz=(-?\d+)\)", src) or re.search(r"p = P\('[^']*', y=1\)()()", src)
    bx, bz = int(m.group(1) or 0), int(m.group(2) or 0)
    src = src[:m.start()] + src[m.end():]
    a.ox, a.oz, a.tag = ox + bx, oz + bz, tag
    exec(compile(src, cell, 'exec'), {'p': a, 'P': P, 'os': os, 'sys': sys, '__file__': os.path.join(BENCH, cell + '.py')})
    a.ox = a.oz = 0; a.tag = ''

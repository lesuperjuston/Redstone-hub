"""Placement helpers on top of grid.Build: one call per component, layer y given explicitly."""
from grid import Build, OUT_FACING, CMP, TORCH

DIRV = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}
REP = {'s': 'v', 'n': '^', 'e': '>', 'w': '<'}


class P(Build):
    def __init__(self, name, y=1, ox=0, oz=0):
        super().__init__(name)
        self.y, self.ox, self.oz = y, ox, oz

    def at(self, x, z, y=None):
        return self.ox + x, (self.y if y is None else y), self.oz + z

    def _sup(self, x, y, z, block=None):
        if (x, y - 1, z) not in self.s.blocks:
            self.put(x, y - 1, z, block or self.base)

    def blk(self, x, z, y=None, block=None):
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, block or self.base)

    def dust(self, x, z, y=None, sup=None):
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, 'redstone_wire'); self._sup(X, Y, Z, sup)

    def cmp(self, x, z, out, mode='subtract', y=None):
        X, Y, Z = self.at(x, z, y)
        self.put(X, Y, Z, f'comparator[facing={CMP[out]},mode={mode}]'); self._sup(X, Y, Z)

    def rep(self, x, z, out, delay=1, y=None):
        X, Y, Z = self.at(x, z, y)
        self.put(X, Y, Z, f'repeater[facing={OUT_FACING[REP[out]]},delay={delay}]'); self._sup(X, Y, Z)

    def torch(self, x, z, y=None, wall=None):
        X, Y, Z = self.at(x, z, y)
        if wall: self.put(X, Y, Z, f'redstone_wall_torch[facing={TORCH[{"n":"k","s":"j","w":"h","e":"l"}[wall]]}]')
        else: self.put(X, Y, Z, 'redstone_torch'); self._sup(X, Y, Z)

    def rblock(self, x, z, y=None):
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, 'redstone_block')

    def wool(self, x, z, y=None, name=None, color='white'):
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, f'{color}_wool')
        if name: self.probe(name, X, Y, Z)

    def composter(self, x, z, level, y=None):
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, f'composter[level={level}]')

    def lever(self, x, z, name, y=None):
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, 'lever[face=floor,facing=north,powered=false]'); self._sup(X, Y, Z)
        self.probe(name, X, Y, Z)

    def lamp(self, x, z, y=None, name=None):
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, 'redstone_lamp')
        if name: self.probe(name, X, Y, Z)

    def pr(self, name, x, z, y=None):
        self.probe(name, *self.at(x, z, y))

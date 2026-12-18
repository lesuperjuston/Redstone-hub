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

    def barrel(self, x, z, k, y=None):
        """Barrel that a comparator reads as constant k (0-15), filled with non-stacking totems."""
        from schem import Tag
        X, Y, Z = self.at(x, z, y); self.put(X, Y, Z, 'barrel[facing=up,open=false]')
        if k == 0: return
        c = next(c for c in range(1, 28) if 1 + (14 * c) // 27 == k)
        self.s.entities[(X, Y, Z)] = {'id': 'minecraft:barrel', 'Items': [
            {'Slot': Tag(1, i), 'id': 'minecraft:totem_of_undying', 'count': Tag(3, 1)} for i in range(c)]}

    def halver(self, x0, z0, mirror_x=False):
        """Paste the archive HEX004 hex halver (Aminotreal), cake swapped for a 14 barrel.
        Unmirrored: occupies x0..x0+17, z0..z0+3, y = self.y-1 .. self.y+1; input comparator at
        (x0+16, z0+2) reads (x0+17, z0+2); output dust at (x0, z0+3) = floor(v/2).
        mirror_x: x' = x0 - lx (input reads x0-17, output dust at x0)."""
        import glob
        from schem import Schematic, parse_state, format_state
        src = Schematic.load(glob.glob('/tmp/lra/Archive/HEX_hex-gadgets/HEX004*/attachments/*.schem')[0])
        flip = {'east': 'west', 'west': 'east'}
        for (lx, ly, lz), st in src.blocks.items():
            name, props = parse_state(st)
            if name == 'minecraft:redstone_wire': name, props = 'minecraft:redstone_wire', {}
            props.pop('powered', None)
            if mirror_x and 'facing' in props: props['facing'] = flip.get(props['facing'], props['facing'])
            X = (x0 - lx if mirror_x else x0 + lx) + self.ox
            Y, Z = self.y - 1 + ly, self.oz + z0 + lz
            if name == 'minecraft:cake':
                self.barrel(X - self.ox, Z - self.oz, 14, y=Y); continue
            self.put(X, Y, Z, format_state(name, props))
            if name == 'minecraft:barrel':
                self.s.entities[(X, Y, Z)] = src.entities[(lx, ly, lz)]
        # input comparator (compare mode) reading the block 1 further out
        ix = x0 - 16 if mirror_x else x0 + 16
        self.cmp(ix, z0 + 2, 'e' if mirror_x else 'w', mode='compare')

    def src(self, x, z, out, name, y=None):
        """Test producer: compare comparator at (x,z) reading a fill wool directly behind it."""
        back = {'s': (0, -1), 'n': (0, 1), 'e': (-1, 0), 'w': (1, 0)}[out]
        self.wool(x + back[0], z + back[1], y=y, name=name); self.cmp(x, z, out, mode='compare', y=y)

    def ctl(self, x, z, out, name, y=None):
        """Test digital input: repeater at (x,z) fed by a lever on the block behind it."""
        back = {'s': (0, -1), 'n': (0, 1), 'e': (-1, 0), 'w': (1, 0)}[out]
        bx, bz = x + back[0], z + back[1]
        self.rep(x, z, out, y=y); self.blk(bx, bz, y=y); self.lever(bx, bz, name, y=(self.y if y is None else y) + 1)

    def b15(self, x, z, y=None):
        self.barrel(x, z, 15, y=y)

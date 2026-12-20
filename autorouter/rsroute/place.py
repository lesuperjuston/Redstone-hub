"""Basic automatic component placement.

Cells are rigid, tested blocks of circuitry with ports on them. The placer chooses a position and a
rotation (0/90/180/270 about the vertical axis) for every movable cell, so that the router gets short,
uncongested connections, then builds the World + Net list the router takes.

  cost = sum over nets of criticality * estimated delay (rt) of the net's span
       + W_AREA * bounding-box area of the whole layout
       + heavy penalty for overlapping keep-out boxes (cell footprint grown by `halo` blocks)
Estimated delay uses the fastest qualified macro for the span (H02 4 blocks/rt; H03 14 blocks/rt once a
run is long enough when the router profile allows it).

Search: simulated annealing over move / rotate / swap, then legalization (any remaining overlap is pushed
apart greedily). `place_and_route` closes the loop: nets that fail to route grow the halo of the cells they
touch and the design is placed again (a few rounds), so congestion feeds back into placement.
"""
import math
import random
import time

from .blocks import fmt, parse

ROT_FACING = ['north', 'east', 'south', 'west']


def rot_xz(x, z, k):
    for _ in range(k % 4):
        x, z = -z, x          # 90 degrees clockwise seen from above (north = -z -> east = +x)
    return x, z


def rot_state(state, k):
    """Rotate a block state k quarter turns clockwise (facing and dust sides)."""
    k %= 4
    if k == 0: return state
    name, props = parse(state)
    if not props: return state
    props = dict(props)
    if 'facing' in props and props['facing'] in ROT_FACING:
        props['facing'] = ROT_FACING[(ROT_FACING.index(props['facing']) + k) % 4]
    if all(s in props for s in ROT_FACING):
        old = {s: props[s] for s in ROT_FACING}
        for i, s in enumerate(ROT_FACING):
            props[ROT_FACING[(i + k) % 4]] = old[s]
    return fmt(name, props)


class Port:
    def __init__(self, name, pos, role, kind='hex'):
        self.name, self.pos, self.role, self.kind = name, pos, role, kind   # role: 'out' | 'in'


class CellSpec:
    """blocks: {local (x, y, z): state}; ports: {name: Port}; probes: {probe name: local pos} (test harness)."""
    def __init__(self, name, blocks, ports, probes=None, fixed=None):
        self.name, self.blocks, self.ports = name, dict(blocks), dict(ports)
        self.probes = dict(probes or {})
        self.fixed = fixed          # (x, z, rot) or None
        xs = [p[0] for p in blocks]; zs = [p[2] for p in blocks]
        self.box = (min(xs), min(zs), max(xs), max(zs))

    def footprint(self, x, z, k, halo=0):
        pts = [rot_xz(a, b, k) for a in (self.box[0], self.box[2]) for b in (self.box[1], self.box[3])]
        return (x + min(p[0] for p in pts) - halo, z + min(p[1] for p in pts) - halo,
                x + max(p[0] for p in pts) + halo, z + max(p[1] for p in pts) + halo)

    def world_pos(self, local, x, z, k):
        a, b = rot_xz(local[0], local[2], k)
        return (x + a, local[1], z + b)


class PNet:
    def __init__(self, name, kind, driver, loads, criticality=1.0, min_pulse_rt=None):
        self.name, self.kind = name, kind
        self.driver, self.loads = driver, list(loads)    # (cell, port)
        self.criticality, self.min_pulse_rt = criticality, min_pulse_rt


def _overlap(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0]) + 1
    h = min(a[3], b[3]) - max(a[1], b[1]) + 1
    return w * h if w > 0 and h > 0 else 0


class Placer:
    W_AREA = 0.002
    W_OVERLAP = 50.0

    def __init__(self, cells, nets, region, halo=3, seed=1, h03=False):
        self.cells = {c.name: c for c in cells}
        self.nets = nets
        self.region = region          # (x0, z0, x1, z1)
        self.halo = {c.name: halo for c in cells}
        self.rng = random.Random(seed)
        self.h03 = h03
        self.pos = {}

    # ------------------------------------------------------------------ cost
    def _span_rt(self, d):
        if self.h03 and d >= 18: return min(d / 4.0, 2 + d / 14.0)
        return d / 4.0

    def port_pos(self, cell, port, P=None):
        P = P or self.pos
        x, z, k = P[cell]
        return self.cells[cell].world_pos(self.cells[cell].ports[port].pos, x, z, k)

    def net_cost(self, n, P=None):
        pts = [self.port_pos(c, p, P) for c, p in [n.driver] + n.loads]
        d0 = pts[0]
        worst = max(abs(q[0] - d0[0]) + abs(q[2] - d0[2]) for q in pts[1:]) if len(pts) > 1 else 0
        xs = [q[0] for q in pts]; zs = [q[2] for q in pts]
        hpwl = (max(xs) - min(xs)) + (max(zs) - min(zs))
        return n.criticality * (self._span_rt(worst) + 0.05 * hpwl)

    def cost(self, P=None):
        P = P or self.pos
        c = sum(self.net_cost(n, P) for n in self.nets)
        fps = {nm: self.cells[nm].footprint(*P[nm], halo=self.halo[nm]) for nm in P}
        names = list(fps)
        ov = 0
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                ov += _overlap(fps[names[i]], fps[names[j]])
        x0, z0, x1, z1 = self.region
        out = 0
        for nm, f in fps.items():
            g = self.cells[nm].footprint(*P[nm])          # the cell itself must be inside; halo may stick out
            out += max(0, x0 - g[0]) + max(0, z0 - g[1]) + max(0, g[2] - x1) + max(0, g[3] - z1)
        bx = [f[0] for f in fps.values()] + [f[2] for f in fps.values()]
        bz = [f[1] for f in fps.values()] + [f[3] for f in fps.values()]
        area = (max(bx) - min(bx)) * (max(bz) - min(bz))
        return c + self.W_AREA * area + self.W_OVERLAP * (ov + 10 * out), ov + out

    # ------------------------------------------------------------------ search
    def initial(self):
        """Cells in a row in the order given, spaced by their footprints (also the naive baseline)."""
        x0, z0, x1, z1 = self.region
        order = list(self.cells)
        x = x0
        for nm in order:
            c = self.cells[nm]
            if c.fixed: self.pos[nm] = c.fixed; continue
            f = c.footprint(0, 0, 0, self.halo[nm])
            self.pos[nm] = (x - f[0], (z0 + z1) // 2, 0)
            x += f[2] - f[0] + 1
        return dict(self.pos)

    def anneal(self, iters=20000, t0=4.0, t1=0.02):
        if not self.pos: self.initial()
        movable = [nm for nm in self.cells if not self.cells[nm].fixed]
        cur, _ = self.cost()
        best, bestP = cur, dict(self.pos)
        x0, z0, x1, z1 = self.region
        span = max(x1 - x0, z1 - z0)
        for it in range(iters):
            T = t0 * (t1 / t0) ** (it / max(1, iters - 1))
            P = dict(self.pos)
            r = self.rng.random()
            a = self.rng.choice(movable)
            x, z, k = P[a]
            if r < 0.6:
                step = max(1, int(span * T / t0))
                P[a] = (x + self.rng.randint(-step, step), z + self.rng.randint(-step, step), k)
            elif r < 0.85:
                P[a] = (x, z, (k + self.rng.choice((1, 2, 3))) % 4)
            elif len(movable) > 1:
                b = self.rng.choice([m for m in movable if m != a])
                P[a], P[b] = (P[b][0], P[b][1], k), (x, z, P[b][2])
            c, _ = self.cost(P)
            if c <= cur or self.rng.random() < math.exp((cur - c) / T):
                self.pos, cur = P, c
                if c < best: best, bestP = c, dict(P)
        self.pos = bestP
        return best

    def legalize(self, rounds=200):
        """Push overlapping keep-out boxes apart along the axis of least overlap."""
        for _ in range(rounds):
            _, bad = self.cost()
            if bad == 0: return True
            names = [nm for nm in self.cells]
            moved = False
            for i in range(len(names)):
                for j in range(i + 1, len(names)):
                    a, b = names[i], names[j]
                    fa = self.cells[a].footprint(*self.pos[a], halo=self.halo[a])
                    fb = self.cells[b].footprint(*self.pos[b], halo=self.halo[b])
                    if not _overlap(fa, fb): continue
                    m = b if not self.cells[b].fixed else a
                    if self.cells[m].fixed: continue
                    dx = min(fa[2], fb[2]) - max(fa[0], fb[0]) + 1
                    dz = min(fa[3], fb[3]) - max(fa[1], fb[1]) + 1
                    x, z, k = self.pos[m]
                    sgn = 1 if (m == b) else -1
                    if dx <= dz: self.pos[m] = (x + sgn * dx * (1 if fb[0] >= fa[0] else -1), z, k)
                    else: self.pos[m] = (x, z + sgn * dz * (1 if fb[1] >= fa[1] else -1), k)
                    moved = True
            if not moved: break
        return self.cost()[1] == 0

    # ------------------------------------------------------------------ output
    def build(self, bounds_margin=4, y_range=(0, 5)):
        """World with every cell placed (rotated) + router Nets + world-space probes."""
        from .router import Net
        from .world import World
        fps = [self.cells[nm].footprint(*self.pos[nm], halo=self.halo[nm]) for nm in self.cells]
        bx0 = min(f[0] for f in fps) - bounds_margin; bz0 = min(f[1] for f in fps) - bounds_margin
        bx1 = max(f[2] for f in fps) + bounds_margin; bz1 = max(f[3] for f in fps) + bounds_margin
        w = World((bx0, y_range[0], bz0, bx1, y_range[1], bz1))
        probes = {}
        for nm, c in self.cells.items():
            x, z, k = self.pos[nm]
            blocks = {c.world_pos(p, x, z, k): rot_state(st, k) for p, st in c.blocks.items()}
            sinks, sources = [], []
            for n in self.nets:
                for cc, pp in [n.driver]:
                    if cc == nm: sources.append((c.world_pos(c.ports[pp].pos, x, z, k), n.name))
                for cc, pp in n.loads:
                    if cc == nm: sinks.append((c.world_pos(c.ports[pp].pos, x, z, k), n.name))
            w.add_cell(nm, blocks, sinks, sources)
            for pn, lp in c.probes.items(): probes[pn] = c.world_pos(lp, x, z, k)
        nets = []
        for n in self.nets:
            src = self.port_pos(*n.driver)
            nets.append(Net(n.name, n.kind, src, [self.port_pos(c, p) for c, p in n.loads],
                            criticality=n.criticality, min_pulse_rt=n.min_pulse_rt))
        return w, nets, probes


def place_and_route(cells, nets, region, profile=None, halo=3, rounds=3, iters=20000, seed=1, log=print):
    """Place, route; on failure grow the halo of the cells the failed nets touch and place again.
    Returns dict with placer, world, router nets, probes, router, and per-round metrics."""
    from .router import Router
    h03 = bool(profile) and ('H03' in profile or 'H03C' in profile)
    pl = Placer(cells, nets, region, halo=halo, seed=seed, h03=h03)
    pl.initial()
    hist = []
    for rd in range(rounds):
        t = time.time()
        pl.anneal(iters)
        legal = pl.legalize()
        t_place = time.time() - t
        w, rnets, probes = pl.build()
        r = Router(w, rnets, profile=profile, log=log)
        t = time.time()
        failed = r.run()
        t_route = time.time() - t
        cost = pl.cost()[0]
        hist.append(dict(round=rd, legal=legal, place_s=round(t_place, 2), route_s=round(t_route, 2),
                         failed=[n.name for n in failed], place_cost=round(cost, 2)))
        log(f'placement round {rd}: legal {legal}, place {t_place:.1f}s, route {t_route:.1f}s, failed {[n.name for n in failed]}')
        if not failed:
            return dict(placer=pl, world=w, nets=rnets, probes=probes, router=r, rounds=hist)
        touched = {c for n in nets if n.name in {f.name for f in failed} for c, _ in [n.driver] + n.loads}
        for c in touched: pl.halo[c] += 2
    return dict(placer=pl, world=w, nets=rnets, probes=probes, router=r, rounds=hist)

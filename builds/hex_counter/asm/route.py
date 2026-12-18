"""Auto-router for the hex counter assembly (one routing layer at y=1).

Hex nets: comparator chains (compare mode) with blocks at turns/branches. A block carries the exact
value v; each comparator reads the block or comparator behind it. Cost = comparators = rt.
Digital nets: dust with a repeater every <= 13 dust (1 rt per repeater).

Placement checks are exact, from the block states around a cell:
  comparator: no side neighbour that is dust / redstone block / a diode pointing into it
  block (strongly powered): no neighbour dust, no foreign diode pointing into it or reading it,
                            no torch attached to it, no dust above or below
  dust: all four neighbours empty (except its own path), no redstone in the columns around it
"""
import heapq

DIRS = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}
FACE = {'north': (0, -1), 'south': (0, 1), 'east': (1, 0), 'west': (-1, 0)}
Y = 1


def _props(st):
    if '[' not in st: return st, {}
    n, r = st.split('[', 1)
    return n, dict(kv.split('=') for kv in r.rstrip(']').split(','))


class Router:
    def __init__(self, p, bounds):
        self.p = p
        self.x0, self.z0, self.x1, self.z1 = bounds
        self.net = {}          # (x,z) -> (net, kind)
        self.lvl = {}          # dust cell -> dust count since last repeater
        self.zone, self.pend = set(), {}
        self.bridged = set()
        self.Y = 1
        self.dsrc = {}         # digital net -> source cell (kept clear of other nets)

    # ------------------------------------------------------------ block-state helpers
    def st(self, x, z, y=None):
        return self.p.s.blocks.get((x, self.Y if y is None else y, z))
    def kind(self, x, z, y=None):
        s = self.st(x, z, y)
        if s is None: return None, {}
        n, pr = _props(s)
        return n.split(':')[-1], pr
    def diode_io(self, x, z):
        """(input cell, output cell) for a repeater/comparator at (x,z,Y); facing = input side."""
        k, pr = self.kind(x, z)
        if k not in ('repeater', 'comparator'): return None
        dx, dz = FACE[pr['facing']]
        return (x + dx, z + dz), (x - dx, z - dz)
    def nb(self, c):
        return [(c[0] + dx, c[1] + dz) for dx, dz in DIRS.values()]
    def inb(self, c):
        return self.x0 <= c[0] <= self.x1 and self.z0 <= c[1] <= self.z1
    def empty(self, c):
        """Free to place a y1 component: y1 empty, y0 empty or plain base block."""
        if not self.inb(c) or self.st(*c) is not None: return False
        if self.Y < 5 and c in self.pend: return False     # another route's endpoint cell is never taken
        s0 = self.st(c[0], c[1], self.Y - 1)
        if self.Y > 1 and s0 is None:   # a new support block: not above anything that powers or cuts
            k = self.kind(c[0], c[1], self.Y - 2)[0]
            if k in ('redstone_wire', 'redstone_torch', 'redstone_wall_torch', 'lever', 'redstone_block'): return False
        return s0 is None or s0 == 'minecraft:' + self.p.base

    def ok_cmp(self, c, pred, succ):
        if not self.empty(c): return False
        for n in self.nb(c):
            if n in (pred, succ): continue
            k, _ = self.kind(*n)
            if k in ('redstone_wire', 'redstone_block'): return False
            io = self.diode_io(*n)
            if io and io[1] == c: return False
        return True

    def ok_blk(self, c, pred, target=False):
        if not target and not self.empty(c): return False
        for y in (self.Y - 1, self.Y + 1):
            if self.kind(c[0], c[1], y)[0] in ('redstone_wire', 'redstone_torch', 'redstone_wall_torch'): return False
        for n in self.nb(c):
            if n == pred: continue
            k, pr = self.kind(*n)
            if k == 'redstone_wire': return False
            if k == 'redstone_wall_torch':
                dx, dz = FACE[pr['facing']]
                if (n[0] - dx, n[1] - dz) == c: return False
            io = self.diode_io(*n)
            if io and io[1] == c: return False
            if io and io[0] == c and not target: return False
        return True

    def ok_dust(self, c, allow):
        above = self.st(c[0], c[1], self.Y + 1)
        if not self.empty(c) or (above is not None and not (getattr(self, 'cover_ok', False) and above == 'minecraft:' + self.p.base)): return False
        for n in self.nb(c):
            if n in allow: continue
            if self.st(*n) is not None: return False
            for y in (self.Y - 1, self.Y + 1):
                k = self.kind(n[0], n[1], y)[0]
                if k and k != self.p.base: return False
        return True

    def ok_drop(self, t):
        if self.st(t[0], t[1], self.Y) is not None or self.st(t[0], t[1], self.Y - 1) is not None: return False
        if self.Y - 1 != 2: return False
        for n in self.nb(t):
            if self.st(n[0], n[1], 2) not in (None, 'minecraft:' + self.p.base): return False
            if self.kind(n[0], n[1], 1)[0] == 'redstone_wire': return False
            if self.kind(n[0], n[1], 1)[0] in ('redstone_torch',): return False
        return True

    def ok_bridge(self, b, X, Lc, dn):
        if b in self.bridged or X in self.bridged or not self.ok_blk(Lc, X): return False
        dx, dz = DIRS[dn]
        for c in (b, X, Lc):
            if self.st(c[0], c[1], 2) is not None or self.st(c[0], c[1], 3) is not None: return False
        # nothing redstone at y2 around the three cells except each other
        for c in (b, X, Lc):
            for n in self.nb(c):
                if n in (b, X, Lc): continue
                if self.st(n[0], n[1], 2) is not None: return False
        # the comparator at y2 must not be fed from the sides at y1? (no: side inputs are same-level only)
        return True

    # ------------------------------------------------------------ pending targets
    def reserve(self, targets):
        self.pend = {}
        for t in targets:
            z = set()
            for a in self.nb(t):
                if self.st(*a) is None: z |= {a} | set(self.nb(a))
            self.pend[t] = z - {t}
        self._zone()
    def _zone(self):
        self.zone = set().union(*self.pend.values()) if self.pend else set()

    # ------------------------------------------------------------ hex
    def hex(self, net, sources, target, maxrun=6, tries=30, layer=1, drop=True):
        self.Y, self.drop = layer, drop
        try:
            return self._hex_try(net, sources, target, maxrun, tries)
        finally:
            self.Y = 1

    def _hex_try(self, net, sources, target, maxrun, tries):
        mine = self.pend.pop(target, None); self._zone()
        banned = set()
        try:
            for _ in range(tries):
                res = self._hex(net, sources, target, maxrun, banned)
                if res is True: continue
                return res
            raise RuntimeError(f'hex route self-overlap: {net} -> {target}')
        except RuntimeError:
            if mine is not None: self.pend[target] = mine; self._zone()
            raise

    def _hex(self, net, sources, target, maxrun, banned):
        cb, cc = {}, {}
        okb = lambda c, p: cb[(c, p)] if (c, p) in cb else cb.setdefault((c, p), self.ok_blk(c, p))
        okc = lambda c, p, s: cc[(c, p, s)] if (c, p, s) in cc else cc.setdefault((c, p, s), self.ok_cmp(c, p, s))
        srcs = set(sources) | {c for c, o in self.net.items() if o == (net, 'b')}
        dist, prev, pq = {}, {}, []
        for s in srcs:
            dist[s] = 0; heapq.heappush(pq, (0, s))
        seen = set()
        while pq:
            d, b = heapq.heappop(pq)
            if b in seen: continue
            seen.add(b)
            if b == target: break
            for dn, (dx, dz) in DIRS.items():
                # bridge: dust on b, comparator at y2 on a foreign hex block X, land on block L (dust on top)
                X, Lc = (b[0] + dx, b[1] + dz), (b[0] + 2 * dx, b[1] + 2 * dz)
                o = self.net.get(X)
                if o and o[1] == 'b' and o[0] != net and b not in srcs and self.ok_bridge(b, X, Lc, dn) and Lc not in banned:
                    nd = d + 2 + 4 * (Lc in self.zone)
                    if nd < dist.get(Lc, 1e9):
                        dist[Lc] = nd; prev[Lc] = (b, dn, -1); heapq.heappush(pq, (nd, Lc))
                cells = []
                for k in range(1, maxrun + 2):
                    c = (b[0] + dx * k, b[1] + dz * k)
                    if c in banned: break
                    if cells:   # c may end the run as a block
                        is_t = c == target
                        if is_t and self.Y > 1 and self.drop and not self.ok_drop(c): break
                        if is_t or okb(c, cells[-1]):
                            nd = d + len(cells) + 4 * sum(1 for q in cells + [c] if q in self.zone)
                            if nd < dist.get(c, 1e9):
                                dist[c] = nd; prev[c] = (b, dn, len(cells))
                                heapq.heappush(pq, (nd, c))
                        if is_t: break
                    pred = cells[-1] if cells else b
                    succ = (c[0] + dx, c[1] + dz)
                    if c == target or not okc(c, pred, succ): break
                    cells.append(c)
        if target not in prev: raise RuntimeError(f'hex route failed: {net} -> {target}')
        b, segs = target, []
        while b in prev:
            pb, dn, k = prev[b]; segs.append((pb, dn, k, b)); b = pb
        allc = []
        for pb, dn, k, bb in segs:
            dx, dz = DIRS[dn]; allc += [(pb[0] + dx * i, pb[1] + dz * i) for i in range(1, (k if k > 0 else 1) + 2)]
        dup = {c for c in allc if allc.count(c) > 1}
        if dup:
            banned |= dup; return True
        for pb, dn, k, bb in reversed(segs):
            dx, dz = DIRS[dn]
            if k < 0:
                X = (pb[0] + dx, pb[1] + dz)
                self.p.dust(pb[0], pb[1], y=2); self.p.cmp(X[0], X[1], dn, mode='compare', y=2)
                if self.st(*bb) is None: self.p.blk(bb[0], bb[1])
                self.p.dust(bb[0], bb[1], y=2); self.net[bb] = (net, 'b'); self.bridged |= {pb, X, bb}
                continue
            for i in range(1, k + 1):
                c = (pb[0] + dx * i, pb[1] + dz * i)
                self.p.cmp(c[0], c[1], dn, mode='compare', y=self.Y); self.net[c] = (net, 'c')
            if self.st(*bb) is None: self.p.blk(bb[0], bb[1], y=self.Y)
            self.net[bb] = (net, 'b')
        if self.Y > 1 and self.drop:   # feed the y1 target through dust under the layer block
            for y in range(self.Y - 1, 1, -1): self.p.dust(target[0], target[1], y=y, sup='minecraft:' + self.p.base) if False else None
            self.p.put(target[0], self.Y - 1, target[1], 'redstone_wire')
            if (target[0], 1, target[1]) not in self.p.s.blocks: self.p.blk(target[0], target[1], y=1)
        return dist[target]

    # ------------------------------------------------------------ digital
    def dig(self, net, source, target, every=13):
        """Dust from cell `source` (in front of a powered output; dust placed there) to `target`
        (dust placed there, feeding the target component). Branches from the net's existing dust."""
        goal = target
        mine = self.pend.pop(target, None); self._zone()
        starts = [source] + [c for c, o in self.net.items() if o == (net, 'd')]
        dist, prev, pq = {}, {}, []
        for s in starts:
            dist[s] = self.lvl.get(s, 0); heapq.heappush(pq, (dist[s], s))
        while pq:
            d, c = heapq.heappop(pq)
            if c == goal: break
            if d > dist.get(c, 1e9): continue
            for n in self.nb(c):
                if n != goal:
                    if not self.ok_dust(n, {c}): continue
                    if any(abs(n[0] - q[0]) + abs(n[1] - q[1]) <= 3 for k2, q in self.dsrc.items() if k2 != net): continue
                    if any(m in self.net and self.net[m][0] == net and m != c for m in self.nb(n)): continue
                pc = prev.get(c)
                nd = d + 1 + (4 if n in self.zone else 0) + (0.05 if pc and (c[0] - pc[0], c[1] - pc[1]) != (n[0] - c[0], n[1] - c[1]) else 0)
                if nd < dist.get(n, 1e9):
                    dist[n] = nd; prev[n] = c; heapq.heappush(pq, (nd, n))
        if goal not in prev:
            if mine is not None: self.pend[target] = mine; self._zone()
            raise RuntimeError(f'dig route failed: {net} {source}->{target}')
        path = [goal]
        while path[-1] in prev: path.append(prev[path[-1]])
        path.reverse()
        run = self.lvl.get(path[0], 0)
        for i, c in enumerate(path):
            run += 1
            straight = 0 < i < len(path) - 1 and (path[i - 1][0] - c[0], path[i - 1][1] - c[1]) == (c[0] - path[i + 1][0], c[1] - path[i + 1][1])
            if run >= every and straight and self.st(*c) is None:
                dx, dz = path[i + 1][0] - c[0], path[i + 1][1] - c[1]
                dn = next(k for k, v in DIRS.items() if v == (dx, dz))
                self.p.rep(c[0], c[1], dn); self.net[c] = (net, 'r'); run = 0
            else:
                if self.st(*c) is None: self.p.dust(c[0], c[1])
                if self.net.get(c, (0, 0))[1] != 'r': self.net[c] = (net, 'd')
            self.lvl[c] = run
        return len(path)


def _dig3(self, net, src_block, target, every=10):
    """Digital route on the upper layer (dust at y3 on supports at y2).
    src_block: y1 block that is strongly powered by the source (dust is put on top of it, climbing to y3).
    target: y1 cell the cell reads; it becomes a block powered from above: repeater(y3) -> block(T,y3) -> dust(T,y2)."""
    self.Y = 3
    try:
        mine = self.pend.pop(target, None); self._zone()
        S = src_block
        # goals: P cells two away from T with the approach repeater A between
        goals = {}
        if self.st(target[0], target[1], 3) is None and self.st(target[0], target[1], 2) is None:
            for dn, (dx, dz) in DIRS.items():
                A = (target[0] - dx, target[1] - dz); P = (A[0] - dx, A[1] - dz)
                if self.ok_dust(A, {P, target}) and all(self.st(n[0], n[1], 2) in (None, 'minecraft:' + self.p.base) for n in self.nb(target)):
                    goals[P] = (A, dn)
        Acells = {v[0] for v in goals.values()} | {target}
        starts = []
        if self.st(S[0], S[1], 2) is None and self.st(S[0], S[1], 3) is None:
            starts = [n for n in self.nb(S) if self.ok_dust(n, {S})]
        starts += [c for c, o in self.net.items() if o == (net, 'd3')]
        dist, prev, pq = {}, {}, []
        for s in starts:
            dist[s] = self.lvl.get(('3',) + s, 1); heapq.heappush(pq, (dist[s], s))
        hit = None
        while pq:
            d, c = heapq.heappop(pq)
            if d > dist.get(c, 1e9): continue
            if c in goals:
                hit = c; break
            for n in self.nb(c):
                if n in Acells: continue
                if not self.ok_dust(n, {c} | ({goals[n][0]} if n in goals else set())): continue
                if any(abs(n[0] - q[0]) + abs(n[1] - q[1]) <= 2 for k2, q in self.dsrc.items() if k2 != net): continue
                if any(m in self.net and self.net[m][0] == net and m != c for m in self.nb(n)): continue
                pc = prev.get(c)
                nd = d + 1 + (4 if n in self.zone else 0) + (0.05 if pc and (c[0] - pc[0], c[1] - pc[1]) != (n[0] - c[0], n[1] - c[1]) else 0)
                if nd < dist.get(n, 1e9):
                    dist[n] = nd; prev[n] = c; heapq.heappush(pq, (nd, n))
        if hit is None:
            if mine is not None: self.pend[target] = mine; self._zone()
            raise RuntimeError(f'dig3 route failed: {net} {S}->{target}')
        path = [hit]
        while path[-1] in prev: path.append(prev[path[-1]])
        path.reverse()
        run = self.lvl.get(('3',) + path[0], 1)
        for i, c in enumerate(path):     # dry run: a repeater must fit before the dust runs dry
            run += 1
            straight = 0 < i < len(path) - 1 and (path[i - 1][0] - c[0], path[i - 1][1] - c[1]) == (c[0] - path[i + 1][0], c[1] - path[i + 1][1])
            if run >= every and straight: run = 0
            if run >= 14:
                if mine is not None: self.pend[target] = mine; self._zone()
                raise RuntimeError(f'dig3 dust run too long: {net} {S}->{target}')
        if self.st(S[0], S[1], 2) is None: self.p.put(S[0], 2, S[1], 'redstone_wire')
        run = self.lvl.get(('3',) + path[0], 1)
        for i, c in enumerate(path):
            run += 1
            straight = 0 < i < len(path) - 1 and (path[i - 1][0] - c[0], path[i - 1][1] - c[1]) == (c[0] - path[i + 1][0], c[1] - path[i + 1][1])
            if run >= every and straight:
                dx, dz = path[i + 1][0] - c[0], path[i + 1][1] - c[1]
                dn = next(k for k, v in DIRS.items() if v == (dx, dz))
                self.p.rep(c[0], c[1], dn, y=3); self.net[c] = (net, 'r3'); run = 0
            else:
                self.p.dust(c[0], c[1], y=3); self.net[c] = (net, 'd3')
            self.lvl[('3',) + c] = run
        A, dn = goals[hit]
        self.p.rep(A[0], A[1], dn, y=3); self.net[A] = (net, 'r3')
        self.p.blk(target[0], target[1], y=3); self.p.put(target[0], 2, target[1], 'redstone_wire')
        if (target[0], 1, target[1]) not in self.p.s.blocks: self.p.blk(target[0], target[1], y=1)
        return len(path) + 1
    finally:
        self.Y = 1


Router.dig3 = _dig3


def _dig5(self, net, target, every=12, count_only=False, only=None, avoid=frozenset(), L=5):
    """Control trunk on the top layer (dust at y5 on y4 supports), branching from the net's existing y5 dust.
    Ends in a straight drop line toward target T (a y1 cell read by the cell):
        P2 dust y5 -> P1 dust y4 -> P0 dust y3 -> repeater A y3 -> block T y3 -> dust T y2 -> block T y1 (weak)."""
    E = lambda c, y: self.st(c[0], c[1], y) is None
    EB = lambda c, y: self.st(c[0], c[1], y) in (None, 'minecraft:' + self.p.base)
    T = target
    W = 'minecraft:redstone_wire'
    solid = lambda c, y: self.st(c[0], c[1], y) not in (None, W) and not self.kind(c[0], c[1], y)[0] in ('repeater', 'comparator', 'redstone_torch', 'redstone_wall_torch', 'lever')
    def chain_ok(own):
        ownset = set(own)
        for (c, y) in own:
            if not E(c, y): return False
            if y > 2 and not EB(c, y - 1): return False
            for n in self.nb(c):
                if (n, y) in ownset: continue
                if not EB(n, y): return False
                if (n, y - 1) not in ownset and self.st(n[0], n[1], y - 1) == W and not solid(n, y): return False
                if (n, y + 1) not in ownset and self.st(n[0], n[1], y + 1) == W and not solid(c, y + 1): return False
        return True
    goals = {}
    def ext(chain):
        c, y = chain[-1]
        if y == L:
            if self.inb(c) and E(c, L + 1) and c not in goals and chain_ok(chain):
                goals[c] = tuple(q for q, _ in reversed(chain[1:-1]))
            return
        prevc = chain[-2][0] if len(chain) > 1 else None
        for n in self.nb(c):
            if n == prevc or any(n == q for q, _ in chain): continue
            if not E(n, y + 1) or not E(n, y + 2) and y + 1 < L: continue
            if len(chain) >= 2 and not chain_ok(chain + [(n, y + 1)]) and y + 1 < L: continue
            ext(chain + [(n, y + 1)])
    if E(T, 2) and E(T, 3):
        ext([(T, 2)])
    if count_only == 'goals': return goals
    if count_only: return len(goals)
    if only is not None: goals = {k: v for k, v in goals.items() if k == only}
    self.Y = L
    try:
        Acells = set()
        for g, qs in goals.items(): Acells |= set(qs)
        N5 = self.__dict__.setdefault('n%d' % L, {})
        starts = [c for c, o in N5.items() if o == (net, 'd5')]
        dist, prev, pq = {}, {}, []
        for s in starts:
            dist[s] = self.lvl.get((str(L),) + s, 1); heapq.heappush(pq, (dist[s], s))
        hit = None
        while pq:
            d, c = heapq.heappop(pq)
            if d > dist.get(c, 1e9): continue
            if c in goals: hit = c; break
            for n in self.nb(c):
                if n in Acells or (n in avoid and n not in goals): continue
                if n in N5 and N5[n] not in ((net, 'd5'), (net, 'r5')): continue   # other nets' trunks and every drop column
                allow = {c} | ({goals[n][0]} if n in goals else set())
                if not self.ok_dust(n, allow): continue
                if any(m in N5 and N5[m][0] == net and m != c for m in self.nb(n)): continue
                pc = prev.get(c)
                nd = d + 1 + (0.05 if pc and (c[0] - pc[0], c[1] - pc[1]) != (n[0] - c[0], n[1] - c[1]) else 0)
                if nd < dist.get(n, 1e9):
                    dist[n] = nd; prev[n] = c; heapq.heappush(pq, (nd, n))
        if hit is None: raise RuntimeError(f'dig5 route failed: {net} -> {T} ({len(goals)} drop spots)')
        path = [hit]
        while path[-1] in prev: path.append(prev[path[-1]])
        path.reverse()
        qs = goals[hit]
        nxt = lambda i: path[i + 1] if i + 1 < len(path) else qs[0]
        def plan():
            run, reps = self.lvl.get((str(L),) + path[0], 1), set()
            for i, c in enumerate(path):
                run += 1
                if i == 0: continue
                pv, nx = path[i - 1], nxt(i)
                straight = (pv[0] - c[0], pv[1] - c[1]) == (c[0] - nx[0], c[1] - nx[1])
                if run >= every and straight and c not in N5 and i < len(path) - 1: reps.add(c); run = 0
                if run >= 14: raise RuntimeError(f'dig5 dust run too long: {net} -> {T}')
            if run + (L - 2) > 15: raise RuntimeError(f'dig5 dust run too long at drop: {net} -> {T}')
            return reps
        reps = None
        for ev in (every, 9, 6, 4):
            every = ev
            try: reps = plan(); break
            except RuntimeError as e: err = e
        if reps is None: raise err
        run = self.lvl.get((str(L),) + path[0], 1)
        for i, c in enumerate(path):
            run += 1
            if c in N5: continue
            if c in reps:
                nx = nxt(i); ddx, ddz = nx[0] - c[0], nx[1] - c[1]
                self.p.rep(c[0], c[1], next(k for k, v in DIRS.items() if v == (ddx, ddz)), y=L); N5[c] = (net, 'r5'); run = 0
            else:
                self.p.dust(c[0], c[1], y=L); N5[c] = (net, 'd5')
            self.lvl[(str(L),) + c] = run
        # drop staircase
        for k, q in enumerate(qs): self.p.dust(q[0], q[1], y=L - 1 - k)
        self.p.put(T[0], 2, T[1], 'redstone_wire')
        if (T[0], 1, T[1]) not in self.p.s.blocks: self.p.blk(T[0], T[1], y=1)
        for c in list(qs) + [T]: N5[c] = (net, 'drop')
        return len(path) + 4
    finally:
        self.Y = 1


Router.dig5 = _dig5


def _stairs(self, g, S):
    """climb from a strongly powered y1 source block to the top layers: dust y2 on S, then y3..y7 in a straight line"""
    W = 'minecraft:redstone_wire'
    for dx, dz in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        cells = [(S[0] + k * dx, S[1] + k * dz) for k in range(1, 7)]
        if self.p.s.blocks.get((S[0], 2, S[1])) not in (None, W): return False
        ok = all((c[0], y, c[1]) not in self.p.s.blocks for k, c in enumerate(cells[:5]) for y in range(k + 2, 9)) and \
             all((c[0], y, c[1]) not in self.p.s.blocks for y in range(6, 9) for c in cells[4:]) and \
             all(self.st(n[0], n[1], y) is None for k, c in enumerate(cells[:5]) for n in self.nb(c) if n not in cells and n != S for y in (k + 2, k + 3))
        if not ok: continue
        self.p.put(S[0], 2, S[1], W)
        for k, y in ((1, 3), (2, 4), (3, 5), (4, 6), (5, 7)): self.p.dust(S[0] + k * dx, S[1] + k * dz, y=y)
        c5, c7 = cells[2], cells[4]
        self.__dict__.setdefault('n5', {})[c5] = (g, 'd5'); self.lvl[('5',) + c5] = 4
        nxt = cells[5]; self.p.rep(nxt[0], nxt[1], {(0, 1): 's', (0, -1): 'n', (1, 0): 'e', (-1, 0): 'w'}[(dx, dz)], y=7)
        c8 = (nxt[0] + dx, nxt[1] + dz); self.p.dust(c8[0], c8[1], y=7)
        self.__dict__.setdefault('n7', {})[c8] = (g, 'd5'); self.lvl[('7',) + c8] = 1
        return True
    return False


Router.stairs = _stairs

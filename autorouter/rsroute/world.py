"""Unified 3D resource model and electrical rule check.

Every placed block has an owner: a net name, a cell id ('cell:<id>'), or INERT for supports that can
never carry power (glass). Legality is decided by one electrical model shared by the router, fixed
cells and hand-placed macros, so nothing bypasses the checks (V1 log entries 12 and 16):

* `edges_from(p)` lists every neighbour that the block at p can power or feed, following the same rules
  as src/sim.js (dust powers the block under it, the blocks it points at, neighbouring dust including
  diagonal steps; diodes feed their front; torches feed neighbours and the block above; strongly
  powered blocks feed dust; any powered block feeds diodes reading it, attached torches and lamps).
  Dust is treated as cross-shaped (points at all four sides), which is conservative.
* A power edge between two owners is legal only from a net into one of its declared sink ports, or
  from a declared source port into its net.
* Inside one net only the edges a macro declared (its own internal edges plus the edge from the anchor
  it grows from) are legal, so a net can never feed back into itself and latch an old value. The one
  exception is a compare-mode comparator's side input fed by its own net (side = rear, no effect).
* Placing a block must also not REMOVE an existing intended edge (a block that cuts a dust step).
"""
from .blocks import (ALL6, DOWN, HORIZ, UP, CONTAINERS, add, diode_in, diode_out, kind, parse, solid,
                     transparent)

INERT = '~inert'
# every power edge joins 6-neighbours or a dust diagonal step; these offsets cover all edges that a new
# block can create, remove or change (strong power of a neighbour block, cut of a diagonal step)
AFF = [(0, 0, 0)] + list(ALL6) + [(dx, dy, dz) for dy in (-1, 1) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]


def is_cell(owner):
    return isinstance(owner, str) and owner.startswith('cell:')


class Conflict:
    __slots__ = ('rule', 'pos', 'other', 'detail')

    def __init__(self, rule, pos, other=None, detail=''):
        self.rule, self.pos, self.other, self.detail = rule, pos, other, detail

    def __repr__(self):
        return f'Conflict({self.rule} at {self.pos} vs {self.other} {self.detail})'


class World:
    def __init__(self, bounds=None):
        self.blocks = {}       # pos -> state string
        self.owner = {}        # pos -> owner
        self.intended = set()  # (a, b) same-owner power edges declared legal
        self.sinks = {}        # pos -> set of nets allowed to power this (cell-owned) block
        self.sources = {}      # pos -> set of nets this (cell-owned) block may feed
        self.reserved = {}     # pos -> net (escape corridors, pending ports): other nets may not build here
        self.users = {}        # inert support pos -> set of nets standing on it (refcount; removed at zero)
        self.bounds = bounds   # (x0, y0, z0, x1, y1, z1) inclusive, or None
        self.strong_sinks = set()  # sink pins that only count as reached when strongly powered (riser blocks)
        self._ov = None        # overlay used while checking a candidate
        self._anchor = None

    # ------------------------------------------------------------------ access
    def state(self, p):
        if self._ov is not None and p in self._ov: return self._ov[p][0]
        return self.blocks.get(p)

    def own(self, p):
        if self._ov is not None and p in self._ov: return self._ov[p][1]
        return self.owner.get(p)

    def name(self, p):
        return parse(self.state(p))[0]

    def inb(self, p):
        b = self.bounds
        return b is None or (b[0] <= p[0] <= b[3] and b[1] <= p[1] <= b[4] and b[2] <= p[2] <= b[5])

    # ------------------------------------------------------------------ fixed content
    def add_cell(self, cell_id, blocks, sinks=(), sources=()):
        """Place a tested cell. blocks: {pos: state}. sinks/sources: [(pos, net)]."""
        oid = 'cell:' + cell_id
        for p, st in blocks.items():
            if p in self.blocks and self.blocks[p] != st:
                raise ValueError(f'cell {cell_id} collides at {p}')
            self.blocks[p] = st; self.owner[p] = oid
        for p in list(blocks):
            for q, _ in self.edges_from(p):
                if self.owner.get(q) == oid: self.intended.add((p, q))
        for p, net in sinks: self.sinks.setdefault(p, set()).add(net)
        for p, net in sources: self.sources.setdefault(p, set()).add(net)

    def reserve(self, cells, net):
        for p in cells: self.reserved[p] = net

    # ------------------------------------------------------------------ electrical model
    def strong(self, p):
        """Is the solid block at p strongly powerable (a diode, torch below or lever attached feeds it)?"""
        for d in ALL6:
            q = add(p, d); st = self.state(q)
            if st is None: continue
            n, pr = parse(st); k = kind(n)
            if k in ('repeater', 'comparator') and add(q, diode_out(pr)) == p: return True
            if k == 'torch' and d == DOWN and self._torch_att(q, n, pr) != p: return True
            if k in ('lever', 'button') and self._lever_att(q, pr) == p: return True
        return False

    @staticmethod
    def _torch_att(q, n, pr):
        if n == 'redstone_torch': return add(q, DOWN)
        from .blocks import NAMEDIR, neg
        return add(q, neg(NAMEDIR[pr['facing']]))

    @staticmethod
    def _lever_att(q, pr):
        from .blocks import NAMEDIR, neg
        f = pr.get('face', 'wall')
        if f == 'floor': return add(q, DOWN)
        if f == 'ceiling': return add(q, UP)
        return add(q, neg(NAMEDIR[pr['facing']]))

    def _reads(self, q, p):
        """Does the component at q take input from p (diode rear, diode side, torch attachment, lamp)?"""
        st = self.state(q)
        if st is None: return None
        n, pr = parse(st); k = kind(n)
        if k in ('repeater', 'comparator'):
            if add(q, diode_in(pr)) == p: return 'rear'
            if p[1] == q[1] and add(q, diode_out(pr)) != p: return 'side'
            return None
        if k == 'torch' and self._torch_att(q, n, pr) == p: return 'torch'
        if n == 'redstone_lamp': return 'lamp'
        return None

    def dust_dirs(self, w):
        """Directions dust at w points into (same rules as sim.js connects/dustDirs)."""
        up_solid = solid(self.name(add(w, UP)))
        con = []
        for d in HORIZ:
            q = add(w, d); n = self.name(q); k = kind(n) if n else None
            c = False
            if n == 'redstone_wire' or k in ('torch', 'lever', 'button', 'redstone_block', 'comparator', 'target', 'observer'):
                c = True
            elif k == 'repeater':
                c = d in (diode_in(parse(self.state(q))[1]), diode_out(parse(self.state(q))[1]))
            else:
                if (n is None or not solid(n)) and self.name(add(q, DOWN)) == 'redstone_wire': c = True
                if not up_solid and self.name(add(q, UP)) == 'redstone_wire': c = True
            if c: con.append(d)
        if len(con) == 1: con.append((-con[0][0], 0, -con[0][2]))
        return con or list(HORIZ)

    def edges_from(self, p):
        """[(q, how)] for every neighbour q the block at p can power or feed."""
        st = self.state(p)
        if st is None: return []
        n, pr = parse(st); k = kind(n); out = []
        if n == 'redstone_wire':
            below = add(p, DOWN)
            if solid(self.name(below)): out.append((below, 'weak'))
            up_cut = solid(self.name(add(p, UP)))
            on_glass = transparent(self.name(below))
            dirs = self.dust_dirs(p)
            for d in HORIZ:
                q = add(p, d); qn = self.name(q)
                if qn == 'redstone_wire': out.append((q, 'dust'))
                elif qn is not None:
                    how = self._reads(q, p)
                    pts = d in dirs
                    if how in ('rear', 'side'): out.append((q, how))
                    elif how == 'lamp': out.append((q, 'lamp' if pts else 'lamp?'))
                    elif solid(qn): out.append((q, 'weak' if pts else 'weak?'))   # '?': only if the shape changes
                if not solid(qn) and not on_glass:
                    q2 = add(q, DOWN)
                    if self.name(q2) == 'redstone_wire': out.append((q2, 'dust'))
                if not up_cut:
                    q3 = add(q, UP)
                    if self.name(q3) == 'redstone_wire': out.append((q3, 'dust'))
            return out
        if k in ('repeater', 'comparator'):
            f = add(p, diode_out(pr)); fn = self.name(f)
            if fn == 'redstone_wire': out.append((f, 'dust'))
            elif fn is not None:
                how = self._reads(f, p)
                if how: out.append((f, how))
                elif solid(fn): out.append((f, 'strong'))
            return out
        if k == 'torch':
            att = self._torch_att(p, n, pr)
            for d in ALL6:
                q = add(p, d)
                if q == att: continue
                qn = self.name(q)
                if qn == 'redstone_wire': out.append((q, 'dust'))
                elif qn is not None:
                    how = self._reads(q, p)
                    if how in ('rear', 'lamp'): out.append((q, how))
                    elif d == UP and solid(qn): out.append((q, 'strong'))
            return out
        if k in ('lever', 'button', 'redstone_block'):
            att = self._lever_att(p, pr) if k != 'redstone_block' else None
            for d in ALL6:
                q = add(p, d); qn = self.name(q)
                if qn == 'redstone_wire': out.append((q, 'dust'))
                elif qn is not None:
                    how = self._reads(q, p)
                    if how in ('rear', 'lamp') or (how == 'side' and k == 'redstone_block'): out.append((q, how))
                    elif q == att and solid(qn): out.append((q, 'strong'))
            return out
        if solid(n) or n in CONTAINERS:
            st_ = solid(n) and self.strong(p)
            for d in ALL6:
                q = add(p, d); qn = self.name(q)
                if qn is None: continue
                if qn == 'redstone_wire':
                    if st_: out.append((q, 'dust'))
                    continue
                how = self._reads(q, p)
                if how == 'rear' or (solid(n) and how in ('torch', 'lamp')): out.append((q, how))
            return out
        return out

    # ------------------------------------------------------------------ legality
    def _weak_readers(self, b, a):
        return [q for q, h in self.edges_from(b) if h in ('rear', 'torch', 'lamp') and q != a]

    def edge_ok(self, a, b, how, intended):
        oa, ob = self.own(a), self.own(b)
        if oa == ob:
            if (a, b) in intended or (a, b) in self.intended: return None
            if how == 'side' and parse(self.state(b))[1].get('mode') == 'compare' and not is_cell(oa): return None
            if is_cell(oa) and a in self.sinks: return None   # a route strongly powers a declared sink block
            return 'self-feed'
        if not is_cell(oa) and is_cell(ob) and oa in self.sinks.get(b, ()): return None
        if how in ('weak', 'weak?') and is_cell(ob) and solid(self.name(b)) and not self._weak_readers(b, a):
            return None   # weak power into a fixed cell block nothing reads (diode rear, torch, lamp): electrically dead
        if not is_cell(oa) and is_cell(ob) and how in ('weak', 'weak?') and oa in self.sources.get(b, ()): return None  # dust back into its own source pad
        if not is_cell(oa) and is_cell(ob) and how == 'dust' and (b == self._anchor or self._ov is None) and oa in self.sources.get(b, ()):
            return None   # a branch tapped off an existing dust line of the same signal (dust-dust is two-way)
        if is_cell(oa) and not is_cell(ob) and ob in self.sources.get(a, ()): return None
        return 'cross-net'

    def check(self, cells, net, anchor=None, soft=None):
        """Would placing cells ({pos: state}) for `net` be legal?  Returns (conflicts, intended_edges, hits)
        where hits are this net's sink ports that the new cells power.

        Edges among the new cells and from `anchor` (an existing block of the same net, or a source
        port) into them are the macro's intended edges."""
        conf = []
        for p, st in cells.items():
            if not self.inb(p): conf.append(Conflict('bounds', p)); continue
            cur = self.blocks.get(p)
            if cur is not None:
                if cur == st and (self.owner.get(p) == INERT or self.owner.get(p) == net) and transparent(parse(st)[0]):
                    continue                                    # shared inert support
                conf.append(Conflict('occupied', p, self.owner.get(p), cur)); continue
            r = self.reserved.get(p)
            if r is not None and r != net: conf.append(Conflict('reserved', p, r))
        if conf and not (soft and all(c.rule == 'occupied' and soft(c.other) for c in conf)):
            return conf, set(), set()
        aff = set()
        for p in cells:
            for o in AFF: aff.add((p[0] + o[0], p[1] + o[1], p[2] + o[2]))
        before = {(a, b, h) for a in aff for b, h in self.edges_from(a)}
        self._ov = {p: (st, INERT if self._inert(st) else net) for p, st in cells.items()}
        self._anchor = anchor
        try:
            after = {(a, b, h) for a in aff for b, h in self.edges_from(a)}
            src = set(cells) | ({anchor} if anchor else set())
            under = add(anchor, DOWN) if anchor else None     # dust staircases also point into the anchor's pad
            intended = {(a, b) for a, b, h in after if a in src and (b in cells or b == anchor or
                        (b == under and h == 'weak' and self.own(b) == net))}
            hits = set()
            self.last_true = {(a, b) for a, b, h in after if not h.endswith('?')}
            for a, b, h in after - before:
                if a in cells and net in self.sinks.get(b, ()) and h != 'side' and not h.endswith('?') \
                        and (h == 'strong' or b not in self.strong_sinks): hits.add(b)   # a side input is not a delivery
                why = self.edge_ok(a, b, h, intended)
                if why: conf.append(Conflict(why, b, self.own(a) if self.own(b) == net else self.own(b), f'{a}->{b} {h}'))
            lost = {(a, b) for a, b, h in before if not h.endswith('?')} - self.last_true
            for a, b in lost:
                if (a, b) in self.intended:
                    conf.append(Conflict('cut', b, self.owner.get(a), f'{a}->{b}'))
        finally:
            self._ov = None; self._anchor = None
        return conf, intended, hits

    @staticmethod
    def _inert(st):
        n = parse(st)[0]
        return transparent(n) and 'redstone' not in n

    def place(self, cells, net, anchor=None, force=False):
        conf, intended, hits = self.check(cells, net, anchor)
        if conf and not force: raise ValueError(f'illegal placement for {net}: {conf[:4]}')
        self.push(cells, net, intended)
        return hits

    def push(self, cells, net, intended=()):
        """Place without checking (already checked). Returns an undo record for pop()."""
        new = [p for p in cells if p not in self.blocks]
        for p in new:
            st = cells[p]; self.blocks[p] = st; self.owner[p] = INERT if self._inert(st) else net
        users = [p for p in cells if self.owner.get(p) == INERT and net not in self.users.setdefault(p, set())]
        for p in users: self.users[p].add(net)
        added = set(intended) - self.intended
        self.intended |= added
        return new, added, users, net

    def pop(self, rec):
        new, added, users, net = rec
        for p in users: self.users.get(p, set()).discard(net)
        for p in new: self.blocks.pop(p, None); self.owner.pop(p, None); self.users.pop(p, None)
        self.intended -= added

    def release(self, net, cells):
        """Remove a net: its own blocks go; shared inert supports go only when no other net uses them."""
        gone = []
        for p in cells:
            o = self.owner.get(p)
            if o == net: gone.append(p)
            elif o == INERT:
                u = self.users.get(p, set()); u.discard(net)
                if not u: gone.append(p); self.users.pop(p, None)
        self.remove(gone)
        return gone

    def snapshot(self):
        return (dict(self.blocks), dict(self.owner), set(self.intended), {p: set(u) for p, u in self.users.items()},
                dict(self.reserved))

    def restore(self, snap):
        self.blocks, self.owner, self.intended, users, self.reserved = (dict(snap[0]), dict(snap[1]), set(snap[2]),
                                                                         snap[3], dict(snap[4]))
        self.users = {p: set(u) for p, u in users.items()}

    def remove(self, cells):
        for p in cells:
            self.blocks.pop(p, None); self.owner.pop(p, None)
        cs = set(cells)
        self.intended = {e for e in self.intended if e[0] not in cs and e[1] not in cs}

    # ------------------------------------------------------------------ independent lint
    def lint(self, nets=None):
        """Full recheck of the finished layout. nets: {net: (source_positions, sink_positions)} to also
        verify connectivity. Returns a list of problems (empty = clean)."""
        probs = []
        for a in list(self.blocks):
            for b, h in self.edges_from(a):
                why = self.edge_ok(a, b, h, set())
                if why: probs.append(('edge:' + why, a, b, self.owner.get(a), self.owner.get(b), h))
            n = self.name(a); k = kind(n)
            if n == 'redstone_wire' or k in ('repeater', 'comparator') or n == 'redstone_torch':
                if self.state(add(a, DOWN)) is None: probs.append(('no-support', a))
        if nets:
            for net, (srcs, snks) in nets.items():
                seen, todo = set(srcs), list(srcs)
                while todo:
                    a = todo.pop()
                    for b, h in self.edges_from(a):
                        if b in seen or h.endswith('?'): continue
                        if self.owner.get(b) == net or b in snks:
                            seen.add(b)
                            if self.owner.get(b) == net: todo.append(b)
                for t in snks:
                    if t not in seen: probs.append(('unreached-sink', net, t))
        return probs

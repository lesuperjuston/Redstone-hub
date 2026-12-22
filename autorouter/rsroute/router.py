"""Timing-aware macro router with negotiated rip-up and reroute.

Search: A* over complete macros (macros.py), never single blocks. Each net is grown as a tree: the
first search starts at the source, every later sink is reached from the cheapest node already in the
tree, so fan-out shares trunks and every sink's arrival delay is known exactly (sum of macro delays).

Cost of a move = W_DELAY * arrival_delay + W_BLOCK * new_blocks + HIST * history(pos) for new blocks.
Hard rules come from World.check (one electrical model for everything). The path being searched is
overlaid on the world while its successors are checked, so a route cannot collide with itself.

Negotiation: nets are routed in priority order. A net that fails reports which routed nets blocked it
(conflict tallies from every rejected move). The router rips up the worst blockers, raises the
history cost of the contested blocks for everyone, reroutes the failed net first and then the ripped
ones. Bounded by max_iters; a net that still fails is reported with its blockers, never emitted
half-routed.
"""
import heapq
import itertools
import time
from collections import Counter, defaultdict

from .macros import MACROS, Node, dig_moves, dig_starts, h03_moves, hex_moves, terminal_moves
from .world import INERT, is_cell

HEX_PROFILE = ('H01', 'H01c', 'H02a', 'H02b', 'H02c')
HEX_PROFILE_H03 = HEX_PROFILE + ('H03', 'H03C')
DIG_PROFILE = ('D01', 'D01r', 'D03')


class Net:
    def __init__(self, name, kind, source, sinks, source_kind='S', criticality=1.0, min_pulse_rt=None, taps=()):
        self.name, self.kind = name, kind
        self.source, self.source_kind = source, source_kind
        self.sinks = list(sinks)
        self.criticality = criticality
        self.taps = list(taps)   # [(pos, strength)] existing dust of the same signal a digital net may branch from
        self.locked = False      # True: never displaced by negotiation (pre-routed / hand-approved)
        self.min_pulse_rt = min_pulse_rt
        self.min_arrival = {}    # sink -> rt: timing alignment, the sink may not be reached earlier
        # results
        self.moves = []          # [(macro, cells, anchor)]
        self.cells = []          # positions this net placed (in order)
        self.arrival = {}        # sink -> rt from the source pad
        self.routed = False
        self.blockers = Counter()
        self.expanded = 0

    def __repr__(self):
        return f'Net({self.name}, {self.kind}, {len(self.sinks)} sinks)'


class Router:
    W_DELAY = 1.0
    W_BLOCK = 0.06
    HIST = 0.5

    def __init__(self, world, nets, profile=None, max_expand=60000, max_iters=6, log=print, layers=None,
                 layer_slack=3):
        self.w, self.log = world, log
        # optional layer assignment (V2 integration): {'hex': (y0, y1), 'dig': (y0, y1)}. A move may only
        # place its signal blocks (not supports) inside its kind's band, except within layer_slack blocks
        # (x/z) of the net's source or sinks, where it has to reach the cell pins. V1 did this by hand
        # (hex on y1-y3, digital on y3/y5/y7); without it the two kinds fight for the same space.
        self.layers, self.layer_slack = layers, layer_slack
        self.nets = {n.name: n for n in nets}
        self.profile = set(profile or (HEX_PROFILE + DIG_PROFILE))
        self.max_expand, self.max_iters = max_expand, max_iters
        self._displaced = set()
        self._txlock = set()
        self.hist = defaultdict(float)
        self._contested = Counter()
        self._banned = set()
        self.stats = dict(iterations=0, ripups=0, searches=0, expansions=0, seconds=0.0)
        for n in nets:
            self.w.sources.setdefault(n.source, set()).add(n.name)
            for tp, *_ in n.taps: self.w.sources.setdefault(tp, set()).add(n.name)
            for t in n.sinks: self.w.sinks.setdefault(t, set()).add(n.name)

    # ------------------------------------------------------------------ one net
    def _moves(self, net, node, goals):
        mv = self._moves_all(net, node, goals)
        band = getattr(net, 'band', None)          # optional per-net band (overrides its kind's band)
        if band is None:
            if not self.layers or net.kind not in self.layers: return mv
            band = self.layers[net.kind]
        y0, y1 = band; sl = getattr(net, 'band_slack', None) or self.layer_slack
        ends = [net.source] + list(net.sinks)
        def ok(m):
            for p, st in m.cells.items():
                if y0 <= p[1] <= y1 or 'glass' in st or 'concrete' in st: continue
                if any(abs(p[0] - e[0]) <= sl and abs(p[2] - e[2]) <= sl for e in ends): continue
                return False
            return True
        return [m for m in mv if ok(m)]

    def _moves_all(self, net, node, goals):
        if node.kind == 'T': return []
        if node.kind == 'src':
            return dig_starts(self.w, node.pos, self.profile)
        t = terminal_moves(self.w, node, net.kind, goals)
        if net.kind == 'hex': return hex_moves(self.w, node, self.profile) + h03_moves(self.w, node, self.profile, goals) + t
        md = 1
        if net.min_arrival:       # F07: a repeater of delay d swallows pulses shorter than d
            md = max(1, min(4, net.min_pulse_rt or 1))
        return dig_moves(self.w, node, self.profile, md) + t

    def _key(self, node):
        if node.kind in ('S', 'W'): return (node.kind, node.pos)
        return (node.kind, node.pos, None if node.s is None else (node.s + 4) // 5, node.head)

    def _h(self, net, pos, goals):
        d = min(abs(pos[0] - g[0]) + abs(pos[1] - g[1]) + abs(pos[2] - g[2]) for g in goals)
        wd = self.W_DELAY * net.criticality      # same delay weight as the path cost g (V2: critical nets were
        if net.kind == 'hex':                     # under-estimated 2-3x, so A* flooded the whole region)
            if 'H03' in self.profile or 'H03C' in self.profile: return wd * max(0, d - 2) / 14.0 + self.W_BLOCK * d
            return wd * max(0, d - 2) / 4.0 + self.W_BLOCK * d
        return d * (2 * self.W_BLOCK + wd / 15.0)   # dust + support per step, a repeater every ~15

    def _search(self, net, tree, goals, pres=None):
        """A* from every tree node to any sink in goals.
        Returns (path, sink, arrival, origin, displaced_nets) or None.

        pres = present-congestion factor: a move that collides with another ROUTED net is allowed at a
        cost of pres * (1 + history) per contested block; those nets are ripped up if the path wins.
        Collisions with cells, bounds or the net itself are always illegal."""
        w = self.w; tie = itertools.count(); pq = []; best = {}
        ma = {t: v for t, v in net.min_arrival.items() if t in goals}
        cap = max(ma.values()) if ma else None
        key = (lambda n, dl: self._key(n)) if cap is None else (lambda n, dl: self._key(n) + (min(dl, cap),))
        displaceable = lambda o: o is not None and o != INERT and not is_cell(o) and o != net.name and o in self.nets \
            and not self.nets[o].locked and o not in self._txlock
        for node, delay in tree:
            g = self.W_DELAY * delay * net.criticality
            heapq.heappush(pq, (g + self._h(net, node.pos, goals), next(tie), g, delay, node, None, None, node, frozenset()))
        expanded = 0
        while pq and expanded < self.max_expand:
            f, _, g, delay, node, move, parent, origin, disp = heapq.heappop(pq)
            k = key(node, delay)
            if k in best and best[k] <= g: continue
            best[k] = g; expanded += 1
            chain = []
            rec = parent
            while rec is not None:
                chain.append(rec[0]); rec = rec[1]
            here = (move, parent) if move else None
            undo = []
            seq = ([move] if move else []) + chain
            np_ = node.pos
            for mv in reversed(seq):     # overlay the path near this node (the full path is rechecked on replay)
                if any(abs(c[0] - np_[0]) <= 4 and abs(c[1] - np_[1]) <= 4 and abs(c[2] - np_[2]) <= 4 for c in mv.cells):
                    if not any(c in w.blocks and w.owner.get(c) != INERT for c in mv.cells):
                        undo.append(w.push(mv.cells, net.name, set(mv.required)))
            try:
                for mv in self._moves(net, node, goals):
                    if self._banned and any(c in self._banned for c in mv.cells): continue
                    penalty, nd_ = 0.0, set()
                    occ = [p for p, st in mv.cells.items() if p in w.blocks and not (w.owner.get(p) == INERT and w.blocks[p] == st)]
                    if occ and (pres is None or not all(displaceable(w.owner.get(p)) for p in occ)):
                        for p in occ:
                            o = w.owner.get(p)
                            if displaceable(o): net.blockers[o] += 1; self._contest(p)
                        continue
                    conf, intended, hits = w.check(mv.cells, net.name, node.pos, soft=displaceable if pres else None)
                    bad = False
                    for c in conf:
                        if displaceable(c.other):
                            net.blockers[c.other] += 1; self._contest(c.pos); nd_.add(c.other)
                            penalty += 0.1 * self.hist.get(c.pos, 0)
                        else: bad = True
                    # ripping a net up is paid once per path, scaled by how critical / big that net is
                    penalty += sum(1.0 + 0.5 * self.nets[o].criticality for o in nd_ - disp)
                    if bad or (nd_ and pres is None): continue
                    if not all(e in intended and e in w.last_true for e in mv.required): continue
                    nd = delay + mv.delay
                    if net.kind == 'dig' and mv.node.s is not None and mv.node.s < 1: continue
                    ng = g + self.W_DELAY * mv.delay * net.criticality + self.W_BLOCK * MACROS.get(mv.macro, {}).get('block_w', 1.0) * len(mv.cells) \
                        + self.HIST * sum(self.hist.get(p, 0) for p in mv.cells) + (pres or 0) * penalty
                    hit = hits & goals
                    if any(nd < ma.get(t, 0) for t in hit): continue      # too early for an aligned sink
                    if mv.node.kind == 'T' and not hit: continue
                    if hit:
                        path = [mv] + seq
                        self.stats['expansions'] += expanded; net.expanded += expanded
                        return list(reversed(path)), next(iter(hit)), nd, origin, disp | nd_
                    if mv.node.kind == 'T': continue
                    k2 = key(mv.node, nd)
                    if k2 in best and best[k2] <= ng: continue
                    heapq.heappush(pq, (ng + self._h(net, mv.node.pos, goals), next(tie), ng, nd, mv.node, mv, here, origin, disp | nd_))
            finally:
                for u in reversed(undo): w.pop(u)
        self.stats['expansions'] += expanded; net.expanded += expanded
        return None

    def _resupport(self, net, mv):
        """Supports can vanish between search and replay (a displaced net took its glass with it)."""
        from .blocks import DOWN, add, kind, parse
        from .macros import STYLE
        for p, st in list(mv.cells.items()):
            n = parse(st)[0]
            if n == 'redstone_wire' or kind(n) in ('repeater', 'comparator'):
                q = add(p, DOWN)
                if q not in mv.cells and q not in self.w.blocks: mv.cells[q] = STYLE[net.kind]['support']

    def _contest(self, p):
        self._contested[p] += 1

    def route_net(self, net, pres=None):
        w = self.w
        entry = getattr(net, 'tap_entry', None)   # bundle wire: taps are live only once its entry is powered
        taps = lambda base: [(Node('d', t[0], t[1], None), base + (t[2] if len(t) > 2 else 0)) for t in net.taps]
        if net.kind == 'dig': tree = [(Node('src', net.source, 15, None), 0)] + ([] if entry else taps(0))
        else: tree = [(Node(net.source_kind, net.source, None, None), 0)]
        left = set(net.sinks)
        net.moves, net.cells, net.arrival = [], [], {}
        net.blockers = Counter()
        self._banned = set(); retries = 0
        while left:
            self.stats['searches'] += 1
            order = getattr(net, '_sink_order', None)
            goals = {entry} if entry in left else ({next(t for t in order if t in left)} if order else left)
            r = self._search(net, tree, goals, pres)
            if r is None:
                self.rip(net)
                # bundle wire: its branches to different loads can wall each other off. Before giving up,
                # try once with the loads in the opposite order to the one that failed.
                if entry is not None and order is None and len(net.sinks) > 2:
                    done = [t for t in net.sinks if t != entry and t not in left]
                    net._sink_order = list(left - {entry}) + done
                    try:
                        return self.route_net(net, pres)
                    finally:
                        net._sink_order = None
                return False
            path, sink, arrival, start, disp = r
            for o in disp:               # negotiated: the winning path displaces these nets
                self.rip(self.nets[o]); self._displaced.add(o); self.stats['ripups'] += 1
            # replay the path for real: recheck each move against the committed world
            delays = dict(((self._key(n), d) for n, d in tree))
            prev = start; d = delays[self._key(start)]
            recs, mark = [], (len(net.moves), len(net.cells), len(tree), dict(net.arrival), set(left))
            for mv in path:
                self._resupport(net, mv)
                conf, intended, hits = w.check(mv.cells, net.name, prev.pos)
                if not conf and not all(e in intended and e in w.last_true for e in mv.required):
                    from .world import Conflict
                    conf = [Conflict('broken-link', p, None) for p in mv.cells]
                if conf:      # the path ran into itself far from the node, or the world changed: undo, ban, retry
                    for rec in reversed(recs): w.pop(rec)
                    del net.moves[mark[0]:]; del net.cells[mark[1]:]; del tree[mark[2]:]
                    net.arrival, left = mark[3], mark[4]
                    self._banned |= {c.pos for c in conf} | set(mv.cells)
                    retries += 1
                    if retries > 4:
                        self.log(f'  replay failed for {net.name}: {conf[:3]}'); self.rip(net); return False
                    break
                recs.append(w.push(mv.cells, net.name, intended))
                net.moves.append((mv.macro, mv.cells, prev.pos))
                net.cells.extend(p for p in mv.cells)
                d += mv.delay
                if mv.node.kind not in ('src', 'T') and not (entry is not None and entry not in left):
                    tree.append((mv.node, d))      # bundle wire past its entry: loads branch from exit stairs only
                for t in hits & left: net.arrival[t] = d
                left -= hits
                prev = mv.node
            else:
                left.discard(sink); net.arrival.setdefault(sink, arrival)
                if entry is not None and sink == entry:   # the loads hang off the bundle only (no bypass
                    tree[:] = taps(net.arrival[entry])     # around it from the driver: that is the point)
        net.routed = True
        return True

    def rip(self, net):
        w = self.w
        w.release(net.name, net.cells)
        net.cells, net.moves, net.arrival, net.routed = [], [], {}, False

    # ------------------------------------------------------------------ transactions
    def _snapshot(self):
        return self.w.snapshot(), {n: (list(x.cells), list(x.moves), dict(x.arrival), x.routed) for n, x in self.nets.items()}

    def _restore(self, snap):
        ws, ns = snap
        self.w.restore(ws)
        for n, (c, m, a, r) in ns.items():
            x = self.nets[n]; x.cells, x.moves, x.arrival, x.routed = list(c), list(m), dict(a), r

    def _transaction(self, net, pres):
        """Route `net` allowing displacement, reroute everything it displaced (one more level of
        displacement allowed, never of nets already in the transaction), lint every routed net, and
        commit only if all affected nets are routed and the layout is clean; otherwise restore."""
        snap = self._snapshot()
        self._contested = Counter(); self._displaced = set()
        ok = self.route_net(net, pres)
        for p, c in self._contested.most_common(40): self.hist[p] += 0.5
        affected = set(self._displaced)
        if ok:
            todo, done = sorted(affected), {net.name}
            while ok and todo:
                o = todo.pop(0); done.add(o)
                self._txlock = set(done)
                self._displaced = set()
                ok = self.route_net(self.nets[o], pres) or self.route_net(self.nets[o], None)
                self._txlock = set()
                new = self._displaced - done
                affected |= new; todo += sorted(new - set(todo))
                if len(affected) > 2 * len(self.nets): ok = False
        why = 'route' if not ok else ''
        if ok:
            bad = self._lint_nets()
            if bad: ok = False; why = f'lint {bad}'
        elif affected: why = f'reroute of displaced {sorted(affected)}' if self.nets[net.name].routed else 'no path'
        if not ok:
            self.log(f'    rollback reason: {why}')
            blockers = net.blockers
            self._restore(snap)
            net.blockers = blockers
            return False, affected
        return True, affected

    def _lint_nets(self):
        nets = {n.name: ([n.source] + [t[0] for t in getattr(n, "taps", [])], n.sinks) for n in self.nets.values() if n.routed}
        bad = set()
        for pr in self.w.lint(nets):
            if pr[0] == 'unreached-sink': bad.add(pr[1])
            elif pr[0] == 'no-support': bad.add(self.w.owner.get(pr[1]))
            else:
                for o in (pr[3], pr[4]):
                    if o in self.nets: bad.add(o)
        return sorted(b for b in bad if b in self.nets)

    def _restore_supports(self, removed):
        """Anything left standing on a removed block gets a glass support back."""
        from .blocks import kind, parse
        from .macros import STYLE
        for p in removed:
            above = (p[0], p[1] + 1, p[2])
            n = parse(self.w.blocks.get(above))[0]
            if p not in self.w.blocks and n and (n == 'redstone_wire' or kind(n) in ('repeater', 'comparator', 'torch')):
                self.w.blocks[p] = STYLE['hex']['support']; self.w.owner[p] = INERT

    # ------------------------------------------------------------------ all nets
    def run(self, order=None, restarts=2):
        """Route all nets; if some fail, start over from the original world with a new net order
        (history costs are cleared: on the V1 regression, history learned under a stuck order made the
        good order fail too, while a fresh pass with that order routes). Candidate orders,
        first one not yet tried wins: failed nets first, failed nets first with the rest reversed,
        failed nets last, then seeded shuffles."""
        import random
        snap = self._snapshot(); t0 = time.time(); first = None
        span = lambda n: max((sum(abs(a - b) for a, b in zip(self.nets[n].source, t)) for t in self.nets[n].sinks), default=0)
        default = sorted(self.nets, key=lambda n: (-self.nets[n].criticality, -span(n), n))
        cur = list(order or default); seen = set(); rng = random.Random(1)
        for k in range(restarts + 1):
            seen.add(tuple(cur))
            failed = self._run_once(cur)
            if first is None: first = [n.name for n in failed]
            if not failed or k == restarts: break
            names = [n.name for n in failed]
            rest = [n for n in cur if n not in names]
            cands = [names + rest, names + rest[::-1], rest + names]
            for _ in range(50):
                sh = list(cur); rng.shuffle(sh); cands.append(sh)
            nxt = next((c for c in cands if tuple(c) not in seen), None)
            if nxt is None: break
            cur = nxt
            self.log(f'  restart {k + 1}: failed {names}; new order {cur}')
            self._restore(snap); self.hist.clear()
            self.stats['restarts'] = k + 1
        self.stats['order'] = cur
        self.stats['first_pass_failed'] = first
        self.stats['seconds'] = round(time.time() - t0, 2)
        return [n for n in self.nets.values() if not n.routed]

    def _run_once(self, order=None):
        """Negotiated routing. First pass is strictly legal (no displacement). Nets that fail are retried
        with displacement allowed at a present-congestion factor that grows every round; displaced nets
        go back on the queue. History cost accumulates on contested blocks so nets learn to avoid them."""
        from collections import deque
        t0 = time.time()
        span = lambda n: max((sum(abs(a - b) for a, b in zip(self.nets[n].source, t)) for t in self.nets[n].sinks), default=0)
        # most critical first, then longest span first (long nets have the fewest alternatives)
        queue = deque(order or sorted(self.nets, key=lambda n: (-self.nets[n].criticality, -span(n), n)))
        tries = Counter(); rnd = 0; stall = 0
        stall_limit = max(3, len(self.nets))
        limit = self.max_iters * max(1, len(self.nets))
        while queue and sum(tries.values()) < limit:
            if stall >= stall_limit:
                # no commit for a whole round of rollbacks: this order is stuck, let run() restart
                self.log(f'  stalled after {stall} rollbacks without a commit'); self.stats['stalls'] = self.stats.get('stalls', 0) + 1
                break
            name = queue.popleft(); net = self.nets[name]
            if net.routed: continue
            tries[name] += 1
            pres = None if tries[name] == 1 else 0.6 * 1.6 ** (tries[name] - 2)
            if pres is None:
                self._contested = Counter(); self._displaced = set()
                if not self.route_net(net, None):
                    for p, c in self._contested.most_common(40): self.hist[p] += 0.5
                    self.log(f'  {name} failed (try 1), blockers {dict(net.blockers.most_common(3))}')
                    queue.append(name)
                continue
            ok, affected = self._transaction(net, pres)
            if ok:
                self.stats['commits'] = self.stats.get('commits', 0) + 1; stall = 0
                if affected: self.log(f'  {name} (try {tries[name]}, pres {pres:.2f}) committed, rerouted {sorted(affected)}')
            else:
                self.stats['rollbacks'] = self.stats.get('rollbacks', 0) + 1; stall += 1
                self.log(f'  {name} (try {tries[name]}) rolled back, blockers {dict(net.blockers.most_common(3))}')
                if tries[name] < self.max_iters: queue.append(name)
        # safety net: an independent lint of the whole layout; nets it flags are ripped and rerouted
        for rep in range(3):
            bad = self._lint_nets()
            if not bad: break
            self.stats['repairs'] = self.stats.get('repairs', 0) + len(bad)
            for nm in bad:
                self.log(f'  lint repair: reroute {nm}'); self.rip(self.nets[nm])
            for nm in bad: self.route_net(self.nets[nm], None)
        self.stats['iterations'] = max(tries.values()) if tries else 0
        self.stats['attempts'] = sum(tries.values())
        self.stats['seconds'] = round(time.time() - t0, 2)
        return [n for n in self.nets.values() if not n.routed]

    # ------------------------------------------------------------------ timing alignment
    def align(self, groups, target=None):
        """Automatic timing alignment. groups = [[(net_name, sink), ...], ...]; every sink in a group should
        arrive at the same rt (the group's latest arrival, or `target`). Early sinks get their net rerouted
        with a minimum arrival: the search then has to spend the extra delay itself (slower hex macros,
        comparator steps, digital repeaters with a longer delay where the pulse rule allows). Each reroute
        is transactional: if the net cannot be rerouted cleanly, the previous layout is kept.
        Returns a report per group: arrivals before/after and skew."""
        t0 = time.time(); out = []
        for grp in groups:
            before = {f'{n}:{t}': self.nets[n].arrival.get(t) for n, t in grp}
            T = target if target is not None else max(v for v in before.values() if v is not None)
            fixed, failed = [], []
            for name in sorted({n for n, _ in grp}):
                net = self.nets[name]
                early = {t: T for n, t in grp if n == name and net.arrival.get(t, T) < T}
                if not early: continue
                snap = self._snapshot()
                old = dict(net.min_arrival)
                net.min_arrival.update(early)
                self.rip(net)
                self._contested = Counter(); self._displaced = set()
                self._txlock = {o for o in self.nets if o != name}    # alignment never displaces other nets
                ok = self.route_net(net, None)
                self._txlock = set()
                ok = ok and all(net.arrival.get(t, -1) >= T for t in early) and not self._lint_nets()
                if ok: fixed.append(name)
                else:
                    self._restore(snap); net.min_arrival = old; failed.append(name)
                    self.log(f'  align: {name} could not reach {T} rt, kept previous route')
            after = {f'{n}:{t}': self.nets[n].arrival.get(t) for n, t in grp}
            vals = [v for v in after.values() if v is not None]
            out.append(dict(target_rt=T, before=before, after=after, rerouted=fixed, failed=failed,
                            skew_before=max(before.values()) - min(before.values()), skew_after=max(vals) - min(vals)))
        self.stats['align_seconds'] = round(time.time() - t0, 2)
        return out

    # ------------------------------------------------------------------ reporting
    def report(self):
        rows = []
        for n in self.nets.values():
            arr = list(n.arrival.values())
            rows.append(dict(net=n.name, kind=n.kind, routed=n.routed, sinks=len(n.sinks),
                             blocks=sum(1 for p in n.cells if self.w.owner.get(p) == n.name),
                             macros=dict(Counter(m for m, _, _ in n.moves)),
                             max_rt=max(arr) if arr else None, min_rt=min(arr) if arr else None,
                             skew_rt=(max(arr) - min(arr)) if arr else None,
                             blockers=dict(n.blockers.most_common(3)) if not n.routed else {}))
        return rows

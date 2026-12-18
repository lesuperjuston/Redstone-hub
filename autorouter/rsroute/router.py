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

from .macros import Node, dig_moves, dig_starts, hex_moves, terminal_moves
from .world import INERT, is_cell

HEX_PROFILE = ('H01', 'H01c', 'H02a', 'H02b', 'H02c')
DIG_PROFILE = ('D01', 'D01r')


class Net:
    def __init__(self, name, kind, source, sinks, source_kind='S', criticality=1.0, min_pulse_rt=None):
        self.name, self.kind = name, kind
        self.source, self.source_kind = source, source_kind
        self.sinks = list(sinks)
        self.criticality = criticality
        self.min_pulse_rt = min_pulse_rt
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

    def __init__(self, world, nets, profile=None, max_expand=60000, max_iters=12, log=print):
        self.w, self.log = world, log
        self.nets = {n.name: n for n in nets}
        self.profile = set(profile or (HEX_PROFILE + DIG_PROFILE))
        self.max_expand, self.max_iters = max_expand, max_iters
        self.hist = defaultdict(float)
        self._contested = Counter()
        self._banned = set()
        self.stats = dict(iterations=0, ripups=0, searches=0, expansions=0, seconds=0.0)
        for n in nets:
            self.w.sources.setdefault(n.source, set()).add(n.name)
            for t in n.sinks: self.w.sinks.setdefault(t, set()).add(n.name)

    # ------------------------------------------------------------------ one net
    def _moves(self, net, node, goals):
        if node.kind == 'T': return []
        if node.kind == 'src':
            return dig_starts(self.w, node.pos, self.profile)
        t = terminal_moves(self.w, node, net.kind, goals)
        if net.kind == 'hex': return hex_moves(self.w, node, self.profile) + t
        return dig_moves(self.w, node, self.profile) + t

    def _key(self, node):
        if node.kind in ('S', 'W'): return (node.kind, node.pos)
        return (node.kind, node.pos, None if node.s is None else (node.s + 4) // 5, node.head)

    def _h(self, net, pos, goals):
        d = min(abs(pos[0] - g[0]) + abs(pos[1] - g[1]) + abs(pos[2] - g[2]) for g in goals)
        if net.kind == 'hex': return self.W_DELAY * max(0, d - 2) / 4.0 + self.W_BLOCK * d
        return self.W_DELAY * (max(0, d - 16) // 16) + 1.8 * self.W_BLOCK * d   # dust + support per step

    def _search(self, net, tree, goals):
        """A* from every tree node to any sink in goals. Returns (path, sink, arrival) or None."""
        w = self.w; tie = itertools.count(); pq = []; best = {}
        for node, delay in tree:
            g = self.W_DELAY * delay * net.criticality
            heapq.heappush(pq, (g + self._h(net, node.pos, goals), next(tie), g, delay, node, None, None, node))
        expanded = 0
        while pq and expanded < self.max_expand:
            f, _, g, delay, node, move, parent, origin = heapq.heappop(pq)
            k = self._key(node)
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
                    undo.append(w.push(mv.cells, net.name, set(mv.required)))
            try:
                for mv in self._moves(net, node, goals):
                    if self._banned and any(c in self._banned for c in mv.cells): continue
                    if any(p in w.blocks and not (w.owner.get(p) == INERT and w.blocks[p] == st) for p, st in mv.cells.items()):
                        for p in mv.cells:
                            o = w.owner.get(p)
                            if o is not None and o != INERT and not is_cell(o) and o != net.name: net.blockers[o] += 1; self._contest(p)
                        continue
                    anchor = node.pos
                    conf, intended, hits = w.check(mv.cells, net.name, anchor)
                    if conf:
                        for c in conf:
                            if c.other and c.other != INERT and not is_cell(c.other) and c.other != net.name:
                                net.blockers[c.other] += 1; self._contest(c.pos)
                        continue
                    if not all(e in intended for e in mv.required): continue
                    nd = delay + mv.delay
                    if net.kind == 'dig' and mv.node.s is not None and mv.node.s < 1: continue
                    ng = g + self.W_DELAY * mv.delay * net.criticality + self.W_BLOCK * len(mv.cells) \
                        + self.HIST * sum(self.hist.get(p, 0) for p in mv.cells)
                    hit = hits & goals
                    if mv.node.kind == 'T' and not hit: continue
                    if hit:
                        path = [mv] + seq
                        self.stats['expansions'] += expanded; net.expanded += expanded
                        return list(reversed(path)), next(iter(hit)), nd, origin
                    k2 = self._key(mv.node)
                    if k2 in best and best[k2] <= ng: continue
                    heapq.heappush(pq, (ng + self._h(net, mv.node.pos, goals), next(tie), ng, nd, mv.node, mv, here, origin))
            finally:
                for u in reversed(undo): w.pop(u)
        self.stats['expansions'] += expanded; net.expanded += expanded
        return None

    def _contest(self, p):
        self._contested[p] += 1

    def route_net(self, net):
        w = self.w
        if net.kind == 'dig': tree = [(Node('src', net.source, 15, None), 0)]
        else: tree = [(Node(net.source_kind, net.source, None, None), 0)]
        left = set(net.sinks)
        net.moves, net.cells, net.arrival = [], [], {}
        net.blockers = Counter()
        self._banned = set(); retries = 0
        while left:
            self.stats['searches'] += 1
            r = self._search(net, tree, left)
            if r is None:
                self.rip(net); return False
            path, sink, arrival, start = r
            # replay the path for real: recheck each move against the committed world
            delays = dict(((self._key(n), d) for n, d in tree))
            prev = start; d = delays[self._key(start)]
            recs, mark = [], (len(net.moves), len(net.cells), len(tree), dict(net.arrival), set(left))
            for mv in path:
                conf, intended, hits = w.check(mv.cells, net.name, prev.pos)
                if conf:      # the path ran into itself far from the node being expanded: undo, ban, retry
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
                if mv.node.kind not in ('src', 'T'): tree.append((mv.node, d))
                for t in hits & left: net.arrival[t] = d
                left -= hits
                prev = mv.node
            else:
                left.discard(sink); net.arrival.setdefault(sink, arrival)
        net.routed = True
        return True

    def rip(self, net):
        w = self.w
        mine = [p for p in net.cells if w.owner.get(p) == net.name]
        inert = [p for p in net.cells if w.owner.get(p) == INERT]
        w.remove(mine)
        for p in inert:   # drop our glass supports unless something else now stands on them
            above = (p[0], p[1] + 1, p[2])
            if above not in w.blocks: w.remove([p])
        net.cells, net.moves, net.routed = [], [], False

    # ------------------------------------------------------------------ all nets
    def run(self, order=None):
        t0 = time.time()
        queue = list(order or sorted(self.nets, key=lambda n: -self.nets[n].criticality))
        for it in range(self.max_iters):
            self.stats['iterations'] = it + 1
            failed = []
            for name in queue:
                net = self.nets[name]
                if net.routed: continue
                self._contested = Counter()
                if not self.route_net(net):
                    failed.append(name)
                    for p, c in self._contested.most_common(40): self.hist[p] += 1
            if not failed: break
            ripped = []
            for name in failed:
                net = self.nets[name]
                top = [b for b, _ in net.blockers.most_common(3) if self.nets[b].routed]
                self.log(f'  iter {it + 1}: {name} blocked by {dict(net.blockers.most_common(3))}; rip up {top}')
                for b in top:
                    self.rip(self.nets[b]); ripped.append(b); self.stats['ripups'] += 1
            queue = failed + [b for b in ripped if b not in failed] + [n for n in queue if n not in failed and n not in ripped]
        self.stats['seconds'] = round(time.time() - t0, 2)
        return [n for n in self.nets.values() if not n.routed]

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

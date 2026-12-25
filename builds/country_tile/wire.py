"""Small digital wire router for tight builds: dust (flat, one up, one down) and delay-1 repeaters.
Conservative: a new dust never touches foreign dust or any foreign block that is powered strongly or read by something."""
import heapq
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'baseline', 'rs_v1'))
from schem import parse_state  # noqa: E402

V = {'north': (0, 0, -1), 'south': (0, 0, 1), 'east': (1, 0, 0), 'west': (-1, 0, 0)}
H = list(V.values()); ALL = H + [(0, 1, 0), (0, -1, 0)]
OUT = {(0, 0, -1): 'n', (0, 0, 1): 's', (1, 0, 0): 'e', (-1, 0, 0): 'w'}
add = lambda a, b: (a[0] + b[0], a[1] + b[1], a[2] + b[2])
neg = lambda a: (-a[0], -a[1], -a[2])


class Wire:
    def __init__(self, p, box):
        self.p, self.box, self.own, self.noise = p, box, {}, {}     # noise: extra cost per cell, for retries

    def scan(self):
        """hot = cells a dust must not sit next to; rear/front cells of diodes must stay free of new blocks"""
        B = {k: parse_state(v) for k, v in self.p.s.blocks.items()}
        self.B = {k: n.split(':')[1] for k, (n, _) in B.items()}
        self.hot, self.keep = set(), set()
        for k, (n, q) in B.items():
            n = n.split(':')[1]
            if n in ('repeater', 'comparator'):
                f = V[q['facing']]; self.hot |= {k, add(k, f), add(k, neg(f))}; self.keep |= {add(k, f), add(k, neg(f))}
            elif n == 'redstone_torch': self.hot |= {k, add(k, (0, -1, 0)), add(k, (0, 1, 0))}; self.keep.add(add(k, (0, 1, 0)))
            elif n == 'redstone_wall_torch': self.hot |= {k, add(k, neg(V[q['facing']])), add(k, (0, 1, 0))}; self.keep.add(add(k, (0, 1, 0)))
            elif n in ('redstone_lamp', 'redstone_block', 'note_block', 'observer', 'lever', 'stone_button'):
                self.hot.add(k); self.keep |= {add(k, d) for d in ALL}
        self.dust = {k for k, n in self.B.items() if n == 'redstone_wire'}

    def free(self, c):
        return c not in self.B and all(a <= v <= b for v, (a, b) in zip(c, self.box))

    def ok_block(self, c):
        return self.free(c) and c not in self.keep and add(c, (0, -1, 0)) not in self.dust

    def ok_dust(self, c, net, solid):
        s = add(c, (0, -1, 0))
        if not self.free(c) or c in self.keep and c not in self.allow or c != self.goal and not self.ok_block(s): return False
        for d in ALL:
            if add(c, d) in self.hot and add(c, d) not in self.allow: return False
        for d in H:
            for e in ((0, 0, 0), (0, 1, 0), (0, -1, 0)):
                q = add(add(c, d), e)
                if q in self.dust and q not in net: return False
        return True

    def route(self, name, starts, goal, allow=(), base='white_concrete', reach=None):
        """starts {dust cell: worst strength} (placed), goal: dust cell to create; allow: hot cells this net may touch"""
        self.scan(); self.allow, self.goal = set(allow), goal; net = self.own.setdefault(name, dict(starts)); net.update(starts)
        pq, best, prev = [], {}, {}
        for c, s in net.items():
            heapq.heappush(pq, (0, 0, c, s, None)); prev[c, s] = None
        h = lambda c: sum(abs(a - b) for a, b in zip(c, goal))
        tie = 0
        while pq:
            f, g, c, s, _ = heapq.heappop(pq)
            if best.get(c, -1) >= s: continue
            best[c] = s
            if c == goal: break
            path = []; k = (c, s)
            while k and len(path) < 60: path.append(k[0]); k = prev[k] and prev[k][0]
            used = set(path); sup = {add(q, (0, -1, 0)) for q in path}
            up1 = add(c, (0, 1, 0))
            def push(q, t, cost, mv):
                if (q, t) in prev or best.get(q, -1) >= t: return
                cost += self.noise.get(q, 0); prev[q, t] = ((c, s), mv); heapq.heappush(pq, (g + cost + h(q), g + cost, q, t, None))
            def clash(q, last=c):
                # new dust may only touch the path at its last cell
                if q in used or q in sup or add(q, (0, -1, 0)) in used or add(q, (0, 1, 0)) in used: return True
                for d in H:
                    for e in ((0, 0, 0), (0, 1, 0), (0, -1, 0)):
                        r = add(add(q, d), e)
                        if r != last and r in used: return True
                return False
            for d in H:
                if s > 1:
                    for e in (0, 1, -1):
                        q = add(add(c, d), (0, e, 0))
                        if clash(q): continue
                        if e == 1 and (up1 in self.B or up1 in sup): continue
                        if e == -1 and (add(c, d) in self.B or add(c, d) in sup): continue
                        if q in self.dust or not self.ok_dust(q, net, None): continue
                        push(q, s - 1, 1, 'd')
                r = add(c, d); q = add(r, d)
                if s <= 9 and not clash(q, r) and r not in used and self.ok_block(add(r, (0, -1, 0))) and self.free(r) \
                        and r not in self.keep and self.ok_dust(q, net, None) \
                        and not any(add(r, x) in self.hot and self.B.get(add(r, x)) in ('repeater', 'comparator') for x in H):
                    push(q, 15, 5, ('r', r, d))
        else: raise LookupError(f'no route {name} -> {goal}; reached {len(best)} cells, nearest {min(best, key=h)}')
        k = (goal, best[goal]); n = reps = 0
        self.p.base = base
        while prev[k]:
            q, mv = k[0], prev[k][1]; y = self.p.y
            self.put(q, 'redstone_wire', base); net[q] = k[1]; n += 1
            if mv != 'd':
                reps += 1
                f = [a for a, v in V.items() if v == neg(mv[2])][0]
                self.put(mv[1], f'repeater[facing={f},delay=1]', base)
            k = prev[k][0]
        return n, reps, best[goal]

    def put(self, c, st, base):
        self.p.put(*c, st)
        s = add(c, (0, -1, 0))
        if s not in self.p.s.blocks: self.p.put(*s, base)

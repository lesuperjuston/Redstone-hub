"""Gate macros + 2-layer coarse-grid router -> Schematic.

Grid: L layer = dust at y=1 on floor y=0. U layer = dust at y=3 on support blocks at y=2.
Nodes sit at even (x,z); the odd cell between two adjacent nodes is the 'edge'. Different nets
never touch, because each node/edge belongs to one net per layer and odd/odd cells stay empty.
Crossings: U over L. Vias: 3-cell staircase L node -> ramp -> U node (solid wool, so it works
both up and down). All macros face east.
"""
import heapq, itertools
from schem import Schematic

E, W, S, N = (1, 0), (-1, 0), (0, 1), (0, -1)

class Layout:
    def __init__(self):
        self.cells = {}          # (x,y,z) -> state
        self.occ = {}            # ((x,z),layer) -> owner ('#'=blocked)
        self.nets = {}           # name -> {'drivers':[(x,z)], 'sinks':[(x,z,entry_dirs)], 'color':str}
        self.colors = {}
        self.pins = {}           # pin node -> net
        self.forbid_u = set()    # (x,z) where U layer must stay empty
        self.repeaters = []

    # ---------- placement helpers ----------
    def put(self, x, y, z, st): self.cells[(x, y, z)] = st
    def block(self, x, z, layer="L"): self.occ[((x, z), layer)] = "#"
    def net(self, name, color):
        self.nets.setdefault(name, {"drivers": [], "sinks": [], "color": color})
        return name

    def SUB(self, ox, oz, rear, side, out):
        self.put(ox+1, 1, oz, "repeater[delay=1,facing=west]")
        self.put(ox+2, 1, oz, "comparator[facing=west,mode=subtract]")
        self.put(ox+3, 1, oz, "repeater[delay=1,facing=west]")
        self.put(ox+2, 1, oz-1, "repeater[delay=1,facing=north]")
        for c in [(ox+1, oz), (ox+2, oz), (ox+3, oz), (ox+2, oz-1)]: self.block(*c)
        self.sink(rear, (ox, oz)); self.sink(side, (ox+2, oz-2), d=N); self.driver(out, (ox+4, oz))

    def NOT(self, ox, oz, inp, out):
        self.put(ox+1, 1, oz, "white_wool")
        self.put(ox+2, 1, oz, "redstone_wall_torch[facing=east,lit=true]")
        self.put(ox+3, 1, oz, "repeater[delay=1,facing=west]")
        for c in [(ox+1, oz), (ox+2, oz), (ox+3, oz)]: self.block(*c)
        self.forbid_u.add((ox+2, oz))
        self.sink(inp, (ox, oz), only=[W]); self.driver(out, (ox+4, oz))

    def SRC(self, ox, oz, out, label=None):
        self.put(ox, 1, oz, "lever[face=floor,facing=east,powered=false]")
        self.put(ox+1, 1, oz, "repeater[delay=1,facing=west]")
        for c in [(ox, oz), (ox+1, oz)]: self.block(*c)
        self.forbid_u.add((ox, oz)); self.driver(out, (ox+2, oz))

    def LAMP(self, ox, oz, inp):
        self.put(ox+1, 1, oz, "repeater[delay=1,facing=west]")
        self.put(ox+2, 1, oz, "redstone_lamp[lit=false]")
        for c in [(ox+1, oz), (ox+2, oz)]: self.block(*c)
        self.forbid_u.update({(ox+2, oz), (ox+1, oz)})
        self.sink(inp, (ox, oz))
        return (ox+2, 1, oz)

    def reserve(self, net, node, edge):
        # keep one approach lane free for this pin (both layers), so other nets can't wall it in
        for c in (node, edge):
            for lay in ("L", "U"):
                if self.occ.get((c, lay)) in (None, net): self.occ[(c, lay)] = net
    def driver(self, net, p, d=E):
        self.nets[net]["drivers"].append(p); self.pins[p] = net
        self.reserve(net, (p[0] + 2*d[0], p[1] + 2*d[1]), (p[0] + d[0], p[1] + d[1]))
    def sink(self, net, p, only=None, d=W):
        self.nets[net]["sinks"].append((p, only)); self.pins[p] = net
        self.reserve(net, (p[0] + 2*d[0], p[1] + 2*d[1]), (p[0] + d[0], p[1] + d[1]))

    # ---------- routing ----------
    def free(self, cell, layer, net):
        o = self.occ.get((cell, layer))
        return o is None or o == net

    def set_bounds(self, margin=8):
        xs = [c[0] for (c, _) in self.occ] + [p[0] for p in self.pins]
        zs = [c[1] for (c, _) in self.occ] + [p[1] for p in self.pins]
        self.bounds = (min(xs) - margin, max(xs) + margin, min(zs) - margin, max(zs) + margin)

    def neighbours(self, node, layer, net, entry_only=None):
        x, z = node
        bx0, bx1, bz0, bz1 = self.bounds
        for d in (E, W, S, N):
            nx, nz = x + 2*d[0], z + 2*d[1]; mid = (x + d[0], z + d[1])
            if not (bx0 <= nx <= bx1 and bz0 <= nz <= bz1): continue
            # same layer
            if self.free(mid, layer, net) and self.free((nx, nz), layer, net) and not (layer == "L" and self._pin_clash((nx, nz), net)):
                if layer == "U" and ((nx, nz) in self.forbid_u or mid in self.forbid_u): pass
                else: yield (nx, nz), layer, 1.0 if layer == "L" else 1.3, ("edge", mid, layer)
            # via
            lo, hi = ((x, z), (nx, nz)) if layer == "L" else ((nx, nz), (x, z))
            other = "U" if layer == "L" else "L"
            ok = (self.free(mid, "L", net) and self.free(mid, "U", net) and
                  self.free(lo, "L", net) and self.free(lo, "U", net) and
                  self.free(hi, "U", net) and hi not in self.forbid_u and mid not in self.forbid_u and lo not in self.forbid_u
                  and not self._pin_clash(lo, net))
            if ok: yield (nx, nz), other, 4.0, ("via", mid, lo, hi)

    def _pin_clash(self, node, net):
        return node in self.pins and self.pins[node] != net

    def route_net(self, name):
        n = self.nets[name]
        terms = [(p, None, "drv") for p in n["drivers"]] + [(p, only, "snk") for p, only in n["sinks"]]
        tree = {(terms[0][0], "L")}
        self.claim_node(terms[0][0], "L", name)
        segs = []
        for p, only, kind in terms[1:]:
            path = self.astar(tree, (p, "L"), name, only)
            if path is None: raise RuntimeError(f"cannot route {name} to {p}")
            for st in path: tree.add(st[0])
            segs.append((kind, path))
        return segs

    def astar(self, sources, target, net, only):
        tgt, tl = target
        cnt = itertools.count()
        h = lambda nd: (abs(nd[0]-tgt[0]) + abs(nd[1]-tgt[1])) / 2
        pq, best, prev = [], {}, {}
        for s in sorted(sources):
            st = (s[0], s[1], None)
            best[st] = 0; heapq.heappush(pq, (h(s[0]), next(cnt), st))
        while pq:
            _, _, cur = heapq.heappop(pq)
            if (cur[0], cur[1]) == (tgt, tl):
                path, c = [], cur
                while c in prev: path.append(((c[0], c[1]), prev[c][1])); c = prev[c][0]
                path.append(((c[0], c[1]), None)); path.reverse()
                for st, how in path: self.claim(st, how, net)
                return path
            for nd, lay, cost, how in self.neighbours(cur[0], cur[1], net):
                if how[0] == "edge" and how[1] == cur[2]: continue      # don't walk back through our own ramp
                if how[0] == "via" and cur[2] is not None: continue      # no via straight after a via
                nxt = (nd, lay, how[1] if how[0] == "via" else None)
                if (nd, lay) == (tgt, tl) and only is not None and how[0] == "edge":
                    d = ((cur[0][0] - nd[0]) // 2, (cur[0][1] - nd[1]) // 2)
                    if d not in only: continue
                if (nd, lay) == (tgt, tl) and how[0] == "via": continue
                g = best[cur] + cost
                if g < best.get(nxt, 1e9):
                    best[nxt] = g; prev[nxt] = (cur, how)
                    heapq.heappush(pq, (g + h(nd), next(cnt), nxt))
        return None

    def claim_node(self, node, layer, net): self.occ[(node, layer)] = net
    def claim(self, st, how, net):
        node, layer = st
        self.claim_node(node, layer, net)
        if how is None: return
        if how[0] == "edge": self.occ[(how[1], how[2])] = net
        else:
            _, mid, lo, hi = how
            # ramp cell and the air above the low end are reserved even from this net
            self.occ[(mid, "L")] = net + "!"; self.occ[(mid, "U")] = net + "!"
            self.occ[(lo, "L")] = net; self.occ[(lo, "U")] = net + "!"
            self.occ[(hi, "U")] = net

    def route_all(self, order, verbose=True):
        self.set_bounds()
        self.segments = {}
        for name in order:
            self.segments[name] = self.route_net(name)
            if verbose: print("  routed", name, flush=True)

    # ---------- materialise ----------
    @staticmethod
    def _cells(path):
        """Expand a routed path into (pos3d, kind, dir) cells. kind: node/edge/ramp."""
        Y = {"L": 1, "U": 3}
        (n0, l0), _ = path[0]
        out = [((n0[0], Y[l0], n0[1]), "node", None)]
        for (node, layer), how in path[1:]:
            prev = out[-1][0]
            d = ((node[0] - prev[0]) // 2, (node[1] - prev[2]) // 2)
            if how[0] == "edge": out.append(((how[1][0], Y[layer], how[1][1]), "edge", d))
            else: out.append(((how[1][0], 2, how[1][1]), "ramp", d))
            out.append(((node[0], Y[layer], node[1]), "node", d))
        return out

    def build(self, rep_at=12):
        from collections import deque
        s = Schematic(); s.name = "3N multiplier (4-bit in, 6-bit out)"
        FACE = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}
        self.report = []
        for name, segs in self.segments.items():
            col = self.nets[name]["color"]
            graph, reps = {}, {}
            def link(a, b): graph.setdefault(a, set()).add(b); graph.setdefault(b, set()).add(a)
            seqs = [(k, self._cells(p)) for k, p in segs]
            first = self._cells([segs[0][1][0]])[0][0] if segs else None
            start = (self.nets[name]["drivers"][0][0], 1, self.nets[name]["drivers"][0][1])
            graph[start] = set()
            for k, cells in seqs:
                if k != "drv": continue
                for a, b in zip(cells, cells[1:]): link(a[0], b[0])
            drv_pos = [(x, 1, z) for x, z in self.nets[name]["drivers"]]
            dist = {}
            for dp in drv_pos:
                seen = {dp: 0}; q = deque([dp])
                while q:
                    c = q.popleft()
                    for nb in graph.get(c, ()):
                        if nb not in seen: seen[nb] = seen[c] + 1; q.append(nb)
                for c, v in seen.items(): dist[c] = max(dist.get(c, 0), v)
            if dist and max(dist.values()) > 14: self.report.append(f"{name}: driver tree too long ({max(dist.values())})")
            for k, cells in seqs:
                if k != "snk": continue
                d = dist.get(cells[0][0], 0)
                for c, kind, dr in cells[1:]:
                    if kind == "edge" and d >= rep_at:
                        reps[c] = FACE[dr]; d = 0
                    else: d += 1
                    if kind == "node": dist[c] = min(dist.get(c, 99), d)
                if d > 14: self.report.append(f"{name}: sink weak ({d})")
            # place blocks
            for k, cells in seqs:
                for c, kind, dr in cells:
                    x, y, z = c
                    if kind == "ramp":
                        self.put(x, 1, z, f"{col}_wool"); self.put(x, 2, z, "redstone_wire")
                        # the upper end of a ramp sits on solid wool: glass would block the downward signal
                        ux, uz = x + dr[0], z + dr[1]
                        if (ux, 3, uz) in [cc for cc, _, _ in cells]: self.put(ux, 2, uz, f"{col}_wool")
                        lx, lz = x - dr[0], z - dr[1]
                        if (lx, 3, lz) in [cc for cc, _, _ in cells]: self.put(lx, 2, lz, f"{col}_wool")
                        continue
                    st = f"repeater[delay=1,facing={reps[c]}]" if c in reps else "redstone_wire"
                    if (x, y, z) in self.cells and "redstone_wire" not in self.cells[(x, y, z)] and c not in reps: continue
                    if y == 1:
                        self.put(x, 1, z, st); self.put(x, 0, z, f"{col}_wool")
                    else:
                        self.put(x, 3, z, st)
                        if (x, 2, z) not in self.cells: self.put(x, 2, z, f"{col}_stained_glass")
        xs = [p[0] for p in self.cells]; zs = [p[2] for p in self.cells]
        for x in range(min(xs) - 1, max(xs) + 2):
            for z in range(min(zs) - 1, max(zs) + 2):
                if (x, 0, z) not in self.cells: self.put(x, 0, z, "smooth_stone")
        for p, st in self.cells.items(): s.set(*p, st)
        return s

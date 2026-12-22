"""Bundle routing: a group of parallel digital wires routed as one stacked ribbon.

Why (V2 counter integration, 12-21): the controller sends 5 gate wires to both hubs. Routed one at a
time, the first wire takes the shared corridor and walls off the rest, and negotiation only swaps which
wire is blocked. A bundle finds ONE path for all of them.

Geometry: one column wide, one wire per height, pitch 2 (wire i: dust at y0 + 2i on a solid support at
y0 + 2i - 1, which sits on top of wire i-1's dust). A block over dust cuts every diagonal dust link, a
weakly powered support powers neither the dust on it nor the dust under it, and repeaters read only
from behind, so the stacked wires are electrically independent. Every column is checked with the
normal electrical model (World.check) before the bundle is committed.

    column 0    entry blocks E_i (solid): the route from each driver powers E_i strongly (a repeater into it)
    column 1    a delay-1 repeater per wire (restores 15)
    column 2..  dust per wire; a repeater column wherever the run is straight and strength gets low

The ribbon visits the sink clusters in order (it runs above the cells: they end at y3). Each wire then
offers every dust block as a tap, with its strength and its delay from the entry, so the normal router
connects every load with a short local branch. The bundle is registered as a fixed cell, so
negotiation never rips it up.
"""
import heapq
import itertools

from .blocks import add, repeater, DUST
from .macros import STYLE

H4 = ((0, -1), (0, 1), (1, 0), (-1, 0))
SUP = STYLE['dig']['pad']
DEBUG = False


class Bundle:
    def __init__(self, names, y0):
        self.names, self.y0 = list(names), y0
        self.blocks = {}
        self.entry = {}        # net -> entry block position
        self.taps = {}         # net -> [(pos, strength, delay from entry)]
        self.path = []         # [(x, z)]
        self.delay = 0
        self.own = {}          # block -> wire (net) it belongs to
        self.exit_taps = {}    # net -> taps on its exit stairs only (what loads should branch from)
        self.exits = []        # (net, cluster index, ribbon column, side)


def _redstone(st):
    return st is not None and any(k in st for k in ('redstone', 'repeater', 'comparator', 'observer'))


def route_bundle(w, names, sources, clusters, y0=5, goal_r=1, entry_r=8, turn_cost=3.0, stagger=2, exits=True, exit_y=4,
                 max_expand=400000, tries=6, log=print):
    """names: net names (bottom wire first); sources: their driver positions; clusters: [{net: sink pos}]
    in visiting order. Returns a Bundle (already placed in w as a cell) or None."""
    k = len(names)
    ylo, yhi = y0 - 1, y0 + 2 * (k - 1)
    x0, _, z0, x1, y1, z1 = w.bounds
    if yhi + 1 > y1: raise ValueError('bundle needs y up to %d, world ends at %d' % (yhi + 1, y1))
    banned = set()

    pinxz = {(q[0] + dx, q[2] + dz) for cl in clusters for q in cl.values() for dx, dz in H4 + ((0, 0),)}

    taken = set()        # columns of the ribbon so far and their neighbours: it may not touch itself

    def free(x, z):
        if (x, z) in pinxz or (x, z) in taken: return False            # keep the space right above each load pin open
        if (x, z) in banned or not (x0 + 1 <= x <= x1 - 1 and z0 + 1 <= z <= z1 - 1): return False
        for y in range(ylo, yhi + 1):
            if (x, y, z) in w.blocks or w.reserved.get((x, y, z)): return False
        for dx, dz in H4:          # no foreign redstone beside the ribbon (diagonal dust links, side inputs)
            for y in range(ylo, yhi + 2):
                if _redstone(w.blocks.get((x + dx, y, z + dz))): return False
        return True

    sc = (sum(p[0] for p in sources) / k, sum(p[2] for p in sources) / k)
    setback = 2 + (2 * k - 1) + 2      # repeater + first dust + the top wire's stair + 2 blocks to the pins

    def leg(starts, goal_pts, first):
        """A* over columns. starts: [((x, z), dir, g)]. A first leg needs two straight columns after the
        entry (entry -> repeater -> dust in line)."""
        tie = itertools.count(); pq = []; best = {}
        h = lambda x, z: min(abs(x - g[0]) + abs(z - g[2]) for g in goal_pts)
        need = stagger * (k - 1) + 2 if first else 0
        for (x, z), d, g in starts:
            heapq.heappush(pq, (g + h(x, z), next(tie), g, (x, z), d, 0 if first else need, None))
        n = 0
        while pq and n < max_expand:
            f, _, g, (x, z), d, run, par = heapq.heappop(pq)
            key = (x, z, d, min(run, need))
            if key in best and best[key] <= g: continue
            best[key] = g; n += 1
            node = ((x, z), d, par)
            if run >= need and h(x, z) <= goal_r: return node
            for nd in H4:
                if d is not None and nd == (-d[0], -d[1]): continue
                if run < need and d is not None and nd != d: continue
                q = (x + nd[0], z + nd[1])
                if not free(*q): continue
                ng = g + 1 + (turn_cost if d is not None and nd != d else 0)
                heapq.heappush(pq, (ng + h(*q), next(tie), ng, q, nd, run + 1 if nd == d or d is None else 1, node))
        return None

    for attempt in range(tries):
        cand = [((x, z), None, 0.3 * (abs(x - sc[0]) + abs(z - sc[1])))
                for x in range(int(sc[0]) - entry_r, int(sc[0]) + entry_r + 1)
                for z in range(int(sc[1]) - entry_r, int(sc[1]) + entry_r + 1) if free(x, z)]
        path, ok, leg_ends = [], True, []
        taken.clear()
        starts, first = cand, True
        for cl in clusters:
            # run ALONG the cluster: first to its load nearest to where the ribbon is, then on to the
            # load farthest from that one, so every pin has a ribbon column beside it for its exit stair
            # The ribbon runs parallel to the row of pins at a set-back D, on the side it comes from, so
            # every exit stair can drop straight towards its pin and land just short of the row.
            ref = starts[0][0] if not first else (sc[0], sc[1])
            near = min(cl.values(), key=lambda q: abs(q[0] - ref[0]) + abs(q[2] - ref[1]))
            far = max(cl.values(), key=lambda q: abs(q[0] - near[0]) + abs(q[2] - near[2]))
            xs = [q[0] for q in cl.values()]; zs = [q[2] for q in cl.values()]
            if max(xs) - min(xs) >= max(zs) - min(zs):      # row along x: set back in z
                sgn = 1 if ref[1] > sum(zs) / len(zs) else -1; off = (0, sgn * setback)
            else:
                sgn = 1 if ref[0] > sum(xs) / len(xs) else -1; off = (sgn * setback, 0)
            wps = [(q[0] + off[0], q[1], q[2] + off[1]) for q in ([near, far] if far != near else [near])]
            if len(wps) == 2:      # overshoot the end pins by 2 along the row so they get aligned exit columns too
                ux = (far[0] > near[0]) - (far[0] < near[0]); uz = (far[2] > near[2]) - (far[2] < near[2])
                if off[0]: ux = 0
                else: uz = 0
                wps = [(wps[0][0] - 2 * ux, wps[0][1], wps[0][2] - 2 * uz), (wps[1][0] + 2 * ux, wps[1][1], wps[1][2] + 2 * uz)]
            for wp in wps:
                r = leg(starts, [wp], first)
                if r is None: ok = False; break
                seg = []
                while r is not None: seg.append(r[0]); r = r[2]
                seg.reverse()
                path += seg if first else seg[1:]
                taken.clear()
                taken.update((c[0] + dx, c[1] + dz) for c in path[:-2] for dx, dz in H4 + ((0, 0),))
                last, prev = path[-1], path[-2]
                starts = [(last, (last[0] - prev[0], last[1] - prev[1]), 0)]
                first = False
            if not ok: break
            leg_ends.append(len(path) - 1)
        if not ok:
            log(f'  bundle: no ribbon path (attempt {attempt})'); return None
        if len(set(path)) != len(path):
            log('  bundle: ribbon crosses itself, retrying'); banned |= {p for p in path if path.count(p) > 1}; continue
        b = _build(path, names, y0, stagger)
        if b is None and DEBUG: print('    strength runs out')
        if b is not None and exits:
            b = _exits(w, b, leg_ends, clusters, min(y0 - 1, exit_y))
        if b is None:
            log('  bundle: strength runs out or no clean exit column on a winding path; retrying with higher turn cost')
            turn_cost *= 2; continue
        bad = _check(w, b)
        if bad:
            log(f'  bundle: {len(bad)} columns conflict, banning and retrying')
            banned |= bad; continue
        sinks = [(b.entry[n], n) for n in names]
        srcs = [(p, n) for n in names for p, _, _ in (b.exit_taps or b.taps).get(n, [])]
        w.add_cell('bundle:' + '+'.join(names), b.blocks, sinks, srcs)
        for n in names: w.strong_sinks.add(b.entry[n])
        return b
    return None


def _build(path, names, y0, stagger=2):
    """Blocks for a column path. Entries are staggered: wire j starts `stagger` columns after wire j-1,
    so each entry block has its own column and the routes from the drivers do not converge on one spot
    (before its entry a wire's height is empty, so its driver route can come in along the ribbon too).
    Shared repeater columns wherever the run is straight and some wire's strength would get low; every
    wire's delay from its own entry is tracked for its taps."""
    b = Bundle(names, y0); b.path = path
    dirs = [(path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]) for i in range(len(path) - 1)]
    s = {n: None for n in names}; dl = {n: 0 for n in names}
    for i, (x, z) in enumerate(path):
        live = [n for j, n in enumerate(names) if i >= stagger * j + 2]
        straight = 0 < i < len(path) - 1 and dirs[i - 1] == dirs[i]
        rep = straight and any(s[n] is not None and s[n] <= 4 for n in live)
        for j, n in enumerate(names):
            e = stagger * j
            if i < e: continue
            y = y0 + 2 * j
            b.blocks[(x, y - 1, z)] = SUP
            if i == e:
                b.blocks[(x, y, z)] = SUP; b.entry[n] = (x, y, z)
            elif i == e + 1 or (rep and n in live):
                b.blocks[(x, y, z)] = repeater((dirs[i - 1][0], 0, dirs[i - 1][1]), 1)
                dl[n] += 1; s[n] = 15
            else:
                if not _was_rep(b, path[i - 1], y): s[n] -= 1     # dust right after a repeater carries 15
                if s[n] < 1: return None
                b.blocks[(x, y, z)] = DUST
                b.taps.setdefault(n, []).append(((x, y, z), s[n], dl[n]))
    for p in b.blocks: b.own[p] = names[min(len(names) - 1, (p[1] - y0 + 1) // 2)]
    b.delay = max(dl.values())
    return b


def _was_rep(b, col, y):
    st = b.blocks.get((col[0], y, col[1]))
    return st is not None and 'repeater' in st


def _exits(w, b, leg_ends, clusters, yt):
    """Exit stairs: for each cluster, every wire gets a branch out of the side of the ribbon facing the
    cluster (repeater, then dust stepping down one level per block on solid pads to height yt), at its
    own ribbon column near the end of the leg, 2 columns apart. The upper wires sit up to 2k levels
    above the cell pins; without these each load would need its own long staircase in the crowded space
    around the pins. Returns the bundle with exits, or None if some wire found no clean column."""
    path = b.path
    dirs = [(path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]) for i in range(len(path) - 1)]
    used = set()                                   # (x, z) of exit cells, with 1 block clearance
    pathset = set(path)
    start = 0
    for ci, (end, cl) in enumerate(zip(leg_ends, clusters)):
        # wires in the order their loads lie along the ribbon, so exit stairs and the short branches
        # from them to the pins never have to cross
        for n in sorted(b.names, key=lambda n: -_proj(path, end, cl[n])):
            j = b.names.index(n); y = b.y0 + 2 * j; pin = cl[n]
            cand = []
            for i in range(start + 1, min(end + 1, len(path) - 1)):
                if dirs[i - 1] != dirs[i] or 'redstone_wire' not in (b.blocks.get((path[i][0], y, path[i][1])) or ''): continue
                x, z = path[i]; d = dirs[i]
                for v in ((-d[1], d[0]), (d[1], -d[0])):
                    back = (pin[0] - x) * v[0] + (pin[2] - z) * v[1] < 0
                    for L in range(min(y - yt, 14), -1, -1):   # 15 - L >= 1 at the bottom     # full drop first; shorter stairs leave the rest to the branch
                        bx, bz = x + (2 + L) * v[0], z + (2 + L) * v[1]
                        cost = abs(bx - pin[0]) + abs(bz - pin[2]) + 2 * (y - yt - L) + (6 if back else 0)
                        cand.append((cost, i, v, L))
            for _, i, v, L in sorted(cand):
                x, z = path[i]
                s0 = [t for t in b.taps[n] if t[0] == (x, y, z)][0]
                cells = {(x + v[0], y, z + v[1]): repeater((v[0], 0, v[1]), 1), (x + v[0], y - 1, z + v[1]): SUP,
                         (x + 2 * v[0], y, z + 2 * v[1]): DUST, (x + 2 * v[0], y - 1, z + 2 * v[1]): SUP}
                taps = [((x + 2 * v[0], y, z + 2 * v[1]), 15, s0[2] + 1)]
                for t in range(1, L + 1):
                    q = (x + (2 + t) * v[0], y - t, z + (2 + t) * v[1])
                    cells[q] = DUST; cells[(q[0], q[1] - 1, q[2])] = SUP
                    taps.append((q, 15 - t, s0[2] + 1))
                cols = {(q[0], q[2]) for q in cells}
                if any(q in w.blocks or q in b.blocks for q in cells): continue
                if any((c[0] + dx, c[1] + dz) in used for c in cols for dx in (-1, 0, 1) for dz in (-1, 0, 1)): continue
                near = {(c[0] + dx, c[1] + dz) for c in cols if c != (x + v[0], z + v[1]) for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
                if near & pathset: continue                 # the stair may touch the ribbon only at its root
                b.blocks.update(cells); b.own.update({q: n for q in cells}); b.taps[n] += taps; b.exit_taps.setdefault(n, []).extend(taps); used |= cols
                b.exits.append((n, ci, (x, z), v))
                break
            else:
                if DEBUG: print('    no exit for', n, 'cluster', ci, 'pin', pin, 'candidates', len(cand))
                return None
        start = end
    return b


def _proj(path, end, p):
    """How far along the ribbon (towards the leg end) a point lies."""
    d = (path[end][0] - path[max(0, end - 1)][0], path[end][1] - path[max(0, end - 1)][1])
    return p[0] * d[0] + p[2] * d[1]


def _check(w, b):
    """Place the ribbon wire by wire with the normal rules (each wire as its own net, so any link between
    wires or to the surroundings shows up as a conflict). Returns the conflicting columns."""
    recs, bad = [], set()
    k = len(b.names)
    try:
        for j, n in enumerate(b.names):
            cells = {p: st for p, st in b.blocks.items() if b.own[p] == n}
            conf, intended, _ = w.check(cells, '~bundle%d' % j)
            if conf and DEBUG: print('   ', n, conf[:4])
            for c in conf:      # ban the ribbon columns next to each conflict
                bad |= {q for q in b.path if abs(q[0] - c.pos[0]) + abs(q[1] - c.pos[2]) <= 1}
            if conf: continue
            recs.append(w.push(cells, '~bundle%d' % j, intended))
    finally:
        for r in reversed(recs): w.pop(r)
    return bad

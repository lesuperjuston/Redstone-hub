"""Hub input face (V2, J's choice 12-22 "Redesign the hub input face").

The V1 hub takes its 8 control inputs (nadd nsub ndbl nhalf nw FA FD ZC) on three sides, 1-3 blocks apart.
Each one is reachable alone, but 8 external wires cannot all arrive at once. This module adds an input
header: 8 pin blocks in one straight row at pitch 2 beside the hub, and routes one short internal feed
from each header pin to its V1 riser, inside a world that holds only the hub. The hub's own blocks are
not changed (same tested logic); the header pins replace the 8 control ports.

Header pins are strong sinks like the V1 risers: the outside wire ends in a repeater that points into
the pin block (on the bench, a lever on the pin does the same).

  python3 -I autorouter/v2_counter/hubface.py   -> out/hubface.pkl, out/hubface.json
"""
import itertools
import json
import os
import pickle
import sys
import time

os.environ['RISER'] = 'block'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from cells import PIN, build_cells  # noqa: E402
from rsroute.place import CellSpec, Port  # noqa: E402
from rsroute.router import DIG_PROFILE, Net, Router  # noqa: E402
from rsroute.world import World  # noqa: E402

OUT = os.path.join(HERE, 'out')
CTRL = ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw', 'FA', 'FD', 'ZC')
HEX_IN = ('a', 'd', 'h', 's')
FACE = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}


def header_slots(box, side, n, pitch, gap, y):
    """n pin positions in a row parallel to `side` of box, `gap` blocks out, centred on that side."""
    x0, z0, x1, z1 = box
    if side in 'ns':
        z = z0 - gap if side == 'n' else z1 + gap
        c = (x0 + x1) // 2 - (n - 1) * pitch // 2
        return [(c + i * pitch, y, z) for i in range(n)]
    x = x0 - gap if side == 'w' else x1 + gap
    c = (z0 + z1) // 2 - (n - 1) * pitch // 2
    return [(x, y, c + i * pitch) for i in range(n)]


FAR = 4


def dist(hub, side, nm):
    """how far a pin sits from the header side of the hub"""
    x0, z0, x1, z1 = hub.box; x, _, z = hub.ports[nm].pos
    return {'n': z - z0, 's': z1 - z, 'w': x - x0, 'e': x1 - x}[side]


def try_face(hub, side, order, pitch=2, gap=4, y=4, log=print, max_expand=40000, bands=True):
    box = hub.box
    slots = header_slots(box, side, len(order), pitch, gap, y)
    xs = [p[0] for p in slots] + [box[0], box[2]]; zs = [p[2] for p in slots] + [box[1], box[3]]
    w = World((min(xs) - 4, 0, min(zs) - 4, max(xs) + 4, 15, max(zs) + 4))
    sinks = [(hub.ports[nm].pos, nm) for nm in order]
    w.add_cell('hub', hub.blocks, sinks, [])
    for nm in order: w.strong_sinks.add(hub.ports[nm].pos)
    w.add_cell('hdr', {q: PIN for q in slots}, [], [(q, nm) for q, nm in zip(slots, order)])
    # outside wires reach each pin from the far side: keep that approach and the pins' row free
    d = FACE[side]
    for q in slots:
        for k in (1, 2):
            for dy in (0, 1, -1):
                r = (q[0] + d[0] * k, q[1] + dy, q[2] + d[1] * k)
                if r not in w.blocks: w.reserved[r] = '~hdr'
    # hex inputs and Q keep their y0-2 approach free (5 blocks out of every open face)
    for nm, p in hub.ports.items():
        if p.kind != 'hex': continue
        x, _, z = p.pos
        for dx, dz in FACE.values():
            for k in range(1, 6):
                for yy in (0, 1, 2):
                    r = (x + dx * k, yy, z + dz * k)
                    if r not in w.blocks: w.reserved.setdefault(r, '~hex')
    nets = [Net(nm, 'dig', q, [hub.ports[nm].pos]) for q, nm in zip(slots, order)]
    # the far pins cross over the hub: each on its own level above the near feeds, dropping only beside its pin
    far = sorted((nm for nm in order if dist(hub, side, nm) > FAR), key=lambda nm: dist(hub, side, nm))
    for n in nets:
        if not bands: continue
        if n.name in far:
            k = far.index(n.name)
            n.band, n.band_slack = (6 + 2 * k, 7 + 2 * k), 4
        else:
            n.band, n.band_slack = (3, 5), 3
    R = Router(w, nets, profile=DIG_PROFILE, max_expand=max_expand, max_iters=6, log=log,
               layers={'dig': (3, 10)})
    ro = sorted(order, key=lambda nm: -dist(hub, side, nm))
    failed = R.run(order=ro, restarts=int(os.environ.get('HF_RESTARTS', 1)))
    if failed or R._lint_nets(): return None
    return w, nets, slots


def build(log=print):
    cells, where, ents = build_cells()
    hub = cells['hL']
    t = time.time()
    rows = {nm: hub.ports[nm].pos for nm in CTRL}
    for side in os.environ.get('HF_SIDES', 'nesw'):
        # header order follows the pins around the hub as seen from that side (no crossings needed)
        ax = 0 if side in 'ns' else 2
        base = sorted(CTRL, key=lambda nm: (rows[nm][ax], rows[nm][2 - ax]))
        for order in (base, base[::-1]):
            log(f'side {side} order {order}')
            res = try_face(hub, side, order, log=log)
            if res is None: continue
            w, nets, slots = res
            blocks = dict(w.blocks)
            ports = {nm: p for nm, p in hub.ports.items() if nm not in CTRL}
            for q, nm in zip(slots, order):
                ports[nm] = Port(nm, q, 'in', 'dig'); ports[nm].strong = True
            cell = CellSpec('hub2', blocks, ports, dict(hub.probes))
            rep = dict(side=side, order=order, route_s=round(time.time() - t, 1),
                       feed_rt={n.name: n.arrival[n.sinks[0]] for n in nets},
                       feed_blocks=len(blocks) - len(hub.blocks) - len(slots), box=cell.box, hub_box=hub.box)
            return cell, rep
    return None, dict(route_s=round(time.time() - t, 1), error='no face routed')




# ---------------------------------------------------------------------------------------------- straight stubs
W_ = 'minecraft:redstone_wire'
REP = 'minecraft:repeater[delay=1,facing=%s]'
FACING = {(0, -1): 'north', (0, 1): 'south', (1, 0): 'east', (-1, 0): 'west'}


def stub_blocks(pos, o, K, end):
    """riser PIN <- repeater (y3) <- K dust steps up <- flat dust at y3+K out to coordinate `end` along o,
    ending in a new strong-sink PIN. Supports (PIN) under every dust/repeater."""
    x, y, z = pos
    at = lambda k, yy: (x + k * o[0], yy, z + k * o[1])
    k_end = (end - x) * o[0] if o[0] else (end - z) * o[1]
    if k_end < K + 2: return None
    st = {at(1, 3): REP % FACING[o]}     # MC 'facing' names the input side
    for j in range(1, K + 1): st[at(1 + j, 3 + j)] = W_
    for k in range(K + 2, k_end): st[at(k, 3 + K)] = W_
    P = at(k_end, 3 + K)
    st[P] = PIN
    for q in [q for q in st if q != P]:
        u = (q[0], q[1] - 1, q[2])
        if u not in st and u != tuple(pos): st[u] = PIN
    return st, P


def clean(B, st, pin, feed=None):
    """no electrical edge between the stub and anything but its own riser (as add_access_stubs); `feed` = the one
    stub block the pin itself may power (output stubs)"""
    from rsroute.world import World
    if any(q in B for q in st): return False
    Wd = World(); Wd.blocks = dict(B); Wd.blocks.update(st)
    dead = lambda q, h: h in ('weak', 'weak?') and Wd.blocks.get(q) == PIN and \
        not any(hh in ('rear', 'torch', 'lamp') for _, hh in Wd.edges_from(q))
    for a in st:
        for q, h in Wd.edges_from(a):
            if q not in st and q != pin and not h.endswith('?') and not dead(q, h): return False
    for a in B:
        for q, h in Wd.edges_from(a):
            if a == tuple(pin) and q == feed: continue
            if q in st and not h.endswith('?') and not dead(q, h): return False
    return True


STAGGER = int(os.environ.get('HF_STAGGER', 0))   # higher stubs end this much further out per level


def straight_face(hub, side, gap=2, Ks=(0, 2, 4, 6, 8), log=print):
    """All 8 control pins leave the hub on one side as straight stubs at different heights, ending in one
    row `gap` blocks past that edge. Depth-first over the height of each stub (pins nearest the edge first)."""
    o = FACE[side]
    x0, z0, x1, z1 = hub.box
    end = {'n': z0 - gap, 's': z1 + gap, 'w': x0 - gap, 'e': x1 + gap}[side]
    hexes = [p.pos for p in hub.ports.values() if p.kind == 'hex']
    pins = sorted(CTRL, key=lambda nm: dist(hub, side, nm))
    B0 = dict(hub.blocks)

    corr = set()             # each hex input / Q keeps a straight y0-2 corridor 4 blocks out of every open face
    for h in hexes:
        for d in FACE.values():
            if (h[0] + d[0], h[1], h[2] + d[1]) in B0: continue
            for k in range(1, 5):
                for yy in (0, 1, 2): corr.add((h[0] + d[0] * k, yy, h[2] + d[1] * k))

    def hex_ok(st):
        return not any(q in corr for q in st)

    def dfs(i, B, got):
        if i == len(pins): return got
        nm = pins[i]; pos = hub.ports[nm].pos
        for K in Ks:
            e = end + o[0] * STAGGER * (K // 2) if o[0] else end + o[1] * STAGGER * (K // 2)
            r = stub_blocks(pos, o, K, e)
            if r is None: continue
            st, P = r
            if not hex_ok(st) or not clean(B, st, pos): continue
            B2 = dict(B); B2.update(st)
            res = dfs(i + 1, B2, {**got, nm: (P, K, st)})
            if res: return res
        return None
    return dfs(0, B0, {})


def build_straight(log=print):
    cells, where, ents = build_cells()
    hub = cells['hL']
    for side in os.environ.get('HF_SIDES', 'nesw'):
        res = straight_face(hub, side, log=log)
        log(f'side {side}: {"ok" if res else "no"}')
        if not res: continue
        blocks = dict(hub.blocks)
        for nm, (P, K, st) in res.items(): blocks.update(st)
        ports = {nm: p for nm, p in hub.ports.items() if nm not in CTRL}
        for nm, (P, K, st) in res.items():
            ports[nm] = Port(nm, P, 'in', 'dig'); ports[nm].strong = True
        cell = CellSpec('hub2', blocks, ports, dict(hub.probes))
        if os.environ.get('HF_HOP', '1') == '1':
            ends = sorted(CTRL, key=lambda nm: (ports[nm].pos[0], ports[nm].pos[1]))
            for gap in (6, 8):
                hop = try_face(cell, side, ends, gap=gap, y=int(os.environ.get('HF_Y', 5)), log=lambda *a: None, bands=False)
                log(f'hop gap {gap}: {"ok" if hop else "no"}')
                if hop: break
            if hop:
                w, nets, slots = hop
                blocks = dict(w.blocks)
                for q, nm in zip(slots, ends):
                    ports[nm] = Port(nm, q, 'in', 'dig'); ports[nm].strong = True
                cell = CellSpec('hub2', blocks, ports, dict(hub.probes))
                return cell, dict(kind='straight+hop', side=side, order=ends, header={nm: q for q, nm in zip(slots, ends)},
                                  stub_ends={nm: P for nm, (P, K, st) in res.items()},
                                  hop_rt={n.name: n.arrival[n.sinks[0]] for n in nets}, box=cell.box, hub_box=hub.box,
                                  feed_blocks=len(blocks) - len(hub.blocks))
        rep = dict(kind='straight', side=side, ends={nm: P for nm, (P, K, st) in res.items()},
                   feed_rt={nm: 1 for nm in res}, box=cell.box, hub_box=hub.box,
                   feed_blocks=len(blocks) - len(hub.blocks))
        return cell, rep
    return None, dict(error='no straight face')


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    cell, rep = (build_straight if os.environ.get('HF_MODE', 'straight') == 'straight' else build)()
    print(json.dumps(rep, default=str), flush=True)
    if cell is not None:
        pickle.dump(dict(cell=cell, report=rep), open(os.path.join(OUT, 'hubface.pkl'), 'wb'))
        json.dump(rep, open(os.path.join(OUT, 'hubface.json'), 'w'), indent=1, default=str)


# ---------------------------------------------------------------------------------------------- source stubs
def out_stub_blocks(pos, o, K, end, feed='top'):
    """output port block (strongly powered) -> dust along o (K steps up first) -> repeater -> new PIN at `end`.
    With K > 0 the first stair dust is only diagonal to the port block (12-23 sim), so it is fed either by dust
    on top of the port block (feed 'top') or by one flat dust beside it before the stair starts (feed 'flat')"""
    x, y, z = pos
    at = lambda k, yy: (x + k * o[0], yy, z + k * o[1])
    k_end = (end - x) * o[0] if o[0] else (end - z) * o[1]
    s0 = 1 if (K and feed == 'flat') else 0
    if k_end < K + 3 + s0 or k_end - 1 > 15: return None
    st = {}
    if K and feed == 'top': st[at(0, y + 1)] = W_
    if s0: st[at(1, y)] = W_
    for j in range(1, K + 1): st[at(j + s0, y + j)] = W_
    for k in range(K + 1 + s0, k_end - 1): st[at(k, y + K)] = W_
    st[at(k_end - 1, y + K)] = REP % FACING[(-o[0], -o[1])]
    P = at(k_end, y + K)
    st[P] = PIN
    for q in [q for q in st if q != P]:
        u = (q[0], q[1] - 1, q[2])
        if u not in st and u != tuple(pos): st[u] = PIN
    return st, P


def out_stubs(B, ports, names, side, gap=2, Ks=(0, 2, 4), log=print):
    """straight output stubs for `names` out of one side of a cell, depth-first over heights"""
    o = FACE[side]
    xs = [p[0] for p in B]; zs = [p[2] for p in B]
    x0, z0, x1, z1 = min(xs), min(zs), max(xs), max(zs)
    end = {'n': z0 - gap, 's': z1 + gap, 'w': x0 - gap, 'e': x1 + gap}[side]
    edge = lambda nm: {'n': ports[nm].pos[2] - z0, 's': z1 - ports[nm].pos[2], 'w': ports[nm].pos[0] - x0, 'e': x1 - ports[nm].pos[0]}[side]
    pins = sorted(names, key=edge)

    def dfs(i, BB, got):
        if i == len(pins): return got
        nm = pins[i]; pos = ports[nm].pos
        for K, feed in [(K, f) for K in Ks if K for f in ('top', 'flat')]:
            r = out_stub_blocks(pos, o, K, end, feed)
            if r is None: continue
            st, P = r
            x, y, z = pos
            fq = (x, y + 1, z) if feed == 'top' else (x + o[0], y, z + o[1])
            if not clean(BB, st, pos, fq): continue
            B2 = dict(BB); B2.update(st)
            res = dfs(i + 1, B2, {**got, nm: (P, st)})
            if res: return res
        return None
    return dfs(0, dict(B), {})

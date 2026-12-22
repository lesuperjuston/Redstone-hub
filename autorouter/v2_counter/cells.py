"""V2 counter: the exported V1 cells as placer/router cells, and the V1 netlist as placer nets.

Cells come from autorouter/export/v1_modular/out (block-identical to frozen V1). Changes for routing:
* every used input spot gets a pin block (gray concrete), as V1's own router did: the wiring powers
  the pin, the cell's comparator or repeater reads it (place_suite convention: port = pin block);
* the controller and the settle hold are one rigid cell 'ctrl' (they share the nw source block);
* the hub's nsub pin must only be weakly powered (latch dust touches it); the world model already
  rejects any new power edge from a pin into cell dust, so a strongly powered pin cannot be routed.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
EXP = os.path.join(ROOT, 'autorouter', 'export', 'v1_modular', 'out')
sys.path.insert(0, os.path.join(ROOT, 'autorouter'))
sys.path.insert(0, os.path.join(ROOT, 'baseline', 'rs_v1'))
from rsroute.place import CellSpec, PNet, Port  # noqa: E402
from schem import Schematic  # noqa: E402

PIN = 'minecraft:gray_concrete'

# netlist criticality (placement weight; also the order the router sees them)
CRIT = {'cand': 2.0, 'fb': 2.0, 'flag': 1.5, 'static': 1.0, 'ctrl': 3.0, 'n': 0.5, 'local': 1.0}


def load_type(cell):
    """Interface + blocks, shifted so that every cell's cell layer is y = 1 (the export frame is per cell)."""
    d = os.path.join(EXP, 'cells', cell)
    m = json.load(open(os.path.join(d, 'interface.json')))
    s = Schematic.load(os.path.join(d, cell + '.schem'))
    dy = 1 - m['cell_layer_y']
    sh = lambda p: (p[0], p[1] + dy, p[2])
    for p in m['ports']: p['pos'] = list(sh(p['pos']))
    m['probes'] = {k: list(sh(v)) for k, v in m['probes'].items()}
    m['v1_origin'] = [m['instances'][0]['v1_origin'][0], m['instances'][0]['v1_origin'][1] - dy, m['instances'][0]['v1_origin'][2]]
    return m, {sh(k): v for k, v in s.blocks.items()}, {sh(k): v for k, v in s.entities.items()}


def add_escape_stairs(B, ports):
    """The first steps of V1's up-stairs from each controller output (asm/final.py): dust on the source
    block, one dust step south up to y3, then (V2) a repeater into a block at y3 that becomes the port.
    The outputs sit deep inside the controller (nothing of it is above y3 there); without these the
    router cannot climb out over it. V1 climbed to y7 for its top routing layers; V2 does not need that.
    The last two pieces turn west or east when going straight would touch other controller wiring."""
    from rsroute.world import World
    FACE = {(0, 1): 'north', (-1, 0): 'east', (1, 0): 'west'}     # repeater facing = input side
    for g in ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw'):
        x, y, z = ports[g].pos
        W_ = 'minecraft:redstone_wire'
        a = (x, 3, z + 1)
        cands = []
        for d in ((0, 1), (-1, 0), (1, 0)):
            r, b = (a[0] + d[0], 3, a[2] + d[1]), (a[0] + 2 * d[0], 3, a[2] + 2 * d[1])
            cands.append(({(x, 2, z): W_, a: W_, r: 'minecraft:repeater[delay=1,facing=%s]' % FACE[d], b: PIN}, b, (a, r)))
        a2 = (x, 4, z + 2)       # one more V1 stair step (y4), then the repeater and port
        cands.append(({(x, 2, z): W_, a: W_, a2: W_, (x, 4, z + 3): 'minecraft:repeater[delay=1,facing=north]',
                       (x, 4, z + 4): PIN}, (x, 4, z + 4), (a, a2, (x, 4, z + 3))))
        a3, a4 = (x, 4, z + 2), (x, 5, z + 3)    # climb to y5 (over V1's y3 RESET-priority wire), then south
        cands.append(({(x, 2, z): W_, a: W_, a3: W_, a4: W_, (x, 5, z + 4): 'minecraft:repeater[delay=1,facing=north]',
                       (x, 5, z + 5): PIN}, (x, 5, z + 5), (a, a3, a4, (x, 5, z + 4))))
        for st, b, needs in cands:
            st = dict(st)
            for p in needs:
                q = (p[0], p[1] - 1, p[2])
                if q not in B and q not in st: st[q] = PIN
            if any(p in B for p in st): continue
            W = World(); W.blocks = dict(B); W.blocks.update(st)
            src = (x, 1, z)
            dead = lambda q, h: h in ('weak', 'weak?') and W.blocks.get(q) == PIN and \
                not any(hh in ('rear', 'torch', 'lamp') for _, hh in W.edges_from(q))   # unread plain block
            bad = [(p, q, h) for p in st for q, h in W.edges_from(p)
                   if q not in st and q != src and not h.endswith('?') and not dead(q, h)]
            bad += [(p, q, h) for p in B for q, h in W.edges_from(p)
                    if q in st and p != src and not h.endswith('?') and not dead(q, h)]
            if os.environ.get('STAIR_DEBUG'): print(g, d, bad)
            if bad: continue
            B.update(st)
            ports[g] = Port(g, b, 'out', 'dig')
            break
        else:
            raise ValueError('no clean escape stair for ' + g)


LOCAL = ('settle', 'rx')     # controller-internal nets kept as V1 routed them (data/ctrl_local_wires.json)


def add_v1_local_wires(B, dy):
    w = json.load(open(os.path.join(HERE, 'data', 'ctrl_local_wires.json')))
    for name in LOCAL:
        for x, y, z, st in w[name]['blocks']:
            p = (x, y + dy, z)
            if p in B and B[p] != st: raise ValueError(('local wire clash', name, p, B[p], st))
            B[p] = st


RISER_CELLS = ('hub', 'highc', 'flags2', 'dbll')
OUT_STUB = {'ctrl': (('nadd', 'nsub', 'ndbl', 'nhalf', 'nw'), 's', (0, 2, 4)), 'k': (('FA', 'FD', 'ZC'), 's', (0, 2, 4, 6))}


RISER = os.environ.get('RISER', 'block')


def add_risers(B, ports):
    """Lift each digital input to y3 with V1's tested riser (asm/dp.py test mode fed every hub control
    input this way, 20,480 cases): dust on the pin block (y2) and a block above it (y3). The y3 block is
    the new port; it must be strongly powered (a repeater into it), which world.strong_sinks enforces.
    Digital wires then stay on their own layers (y3+) instead of diving into the crowded cell layer."""
    for nm, p in list(ports.items()):
        if p.kind != 'dig' or p.role != 'in': continue
        x, y, z = p.pos
        if (x, y, z) not in B: continue                       # unused pin (no pin block)
        if (x, 2, z) in B or (x, 3, z) in B: continue
        nb2 = [B.get((x + dx, 2, z + dz)) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        if any(q and q != PIN for q in nb2): continue         # only plain blocks beside the riser dust
        B[(x, 2, z)] = 'minecraft:redstone_wire'
        if RISER in ('block', 'stub'):                                # V1 form: strong-only block above the dust
            B[(x, 3, z)] = PIN
            ports[nm] = Port(nm, (x, 3, z), 'in', 'dig'); ports[nm].strong = True
        else:                                                 # the riser dust itself is the sink: a route
            ports[nm] = Port(nm, (x, 2, z), 'in', 'dig')      # steps down onto it from any side, or powers a block above it


FACING = {(0, -1): 'north', (0, 1): 'south', (1, 0): 'east', (-1, 0): 'west'}


STUB_GROUPS = (('nadd', 'nsub', 'ndbl', 'nhalf', 'nw'), ('FA', 'FD', 'ZC'))   # hub: gate inputs, flag inputs


def add_access_stubs(B, ports, groups=STUB_GROUPS):
    """Pin access (V2 integration): the riser blocks of a cell sit 1-3 blocks apart, and a wire that
    reaches one of them walls off its neighbours. Each riser gets a fixed stub instead, the mirror of the
    controller's escape stairs: riser block <- repeater <- 0-10 dust flat at y3 <- 0-2 dust stair steps
    up, then a new port block. The route powers that block strongly (a repeater into it), so the stub
    always carries 15 to its repeater.
    Pins of one group (wires that arrive together, e.g. one bundle) leave on the same side of the cell,
    away from the other group, and run out to the cell edge, so two groups never meet at the pins.
    Stubs are kept only when, like the escape stairs, they touch no other wiring of the cell."""
    from rsroute.world import World
    W_ = 'minecraft:redstone_wire'
    xs = [p[0] for p in B]; zs = [p[2] for p in B]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    pins = [(nm, p) for nm, p in ports.items() if getattr(p, 'strong', False) and p.role == 'in']
    present = [[nm for nm in g if any(nm == q for q, _ in pins)] for g in groups]
    present = [g for g in present if g]
    side = {}
    if len(present) == 2:
        cen = [(sum(ports[n].pos[0] for n in g) / len(g), sum(ports[n].pos[2] for n in g) / len(g)) for g in present]
        dx, dz = cen[0][0] - cen[1][0], cen[0][1] - cen[1][1]
        o0 = ((1 if dx > 0 else -1), 0) if abs(dx) >= abs(dz) else (0, (1 if dz > 0 else -1))
        for n in present[0]: side[n] = o0
        for n in present[1]: side[n] = (-o0[0], -o0[1])
    beyond = lambda q, o: (o[0] > 0 and q[0] > x1) or (o[0] < 0 and q[0] < x0) or (o[1] > 0 and q[2] > z1) or (o[1] < 0 and q[2] < z0)
    # pins nearest their exit edge first: they have the fewest ways out
    def edge_d(t):
        q = t[1].pos; o = side.get(t[0])
        if o is None: return min(q[0] - x0, x1 - q[0], q[2] - z0, z1 - q[2])
        return (x1 - q[0]) if o[0] > 0 else (q[0] - x0) if o[0] < 0 else (z1 - q[2]) if o[1] > 0 else (q[2] - z0)
    pins.sort(key=edge_d)
    for nm, port in pins:
        x, y, z = port.pos
        if nm in side:
            o0 = side[nm]; dirs = [o0, (o0[1], o0[0]), (-o0[1], -o0[0]), (-o0[0], -o0[1])]   # own side, sideways, theirs last
        else:
            dirs = sorted(FACING, key=lambda o: -((x - cx) * o[0] + (z - cz) * o[1]))
        done = False
        for o in dirs:
            for F in range(0, 13):
                for K in (0, 1, 2):
                    at = lambda k, yy: (x + k * o[0], yy, z + k * o[1])
                    st = {at(1, 3): 'minecraft:repeater[delay=1,facing=%s]' % FACING[o]}
                    for k in range(2, 3 + F): st[at(k, 3)] = W_
                    for k in range(1, K + 1): st[at(2 + F + k, 3 + k)] = W_
                    P = at(3 + F + K, 3 + K)
                    if nm in side and not beyond(P, o): continue     # group stubs always run out past the cell edge
                    st[P] = PIN
                    for q in [q for q in st if q != P]:
                        u = (q[0], q[1] - 1, q[2])
                        if u not in st and u not in B: st[u] = PIN
                        elif u in B and B[u] != PIN and 'concrete' not in B[u]: st = None; break
                    if st is None or any(q in B for q in st): continue
                    Wd = World(); Wd.blocks = dict(B); Wd.blocks.update(st)
                    dead = lambda q, h: h in ('weak', 'weak?') and Wd.blocks.get(q) == PIN and \
                        not any(hh in ('rear', 'torch', 'lamp') for _, hh in Wd.edges_from(q))
                    bad = [(a, q, h) for a in st for q, h in Wd.edges_from(a)
                           if q not in st and q != port.pos and not h.endswith('?') and not dead(q, h)]
                    bad += [(a, q, h) for a in B for q, h in Wd.edges_from(a)
                            if q in st and not h.endswith('?') and not dead(q, h)]
                    if bad: continue
                    B.update(st)
                    ports[nm] = Port(nm, P, 'in', 'dig'); ports[nm].strong = True
                    done = True; break
                if done: break
            if done: break
        if not done: raise ValueError('no clean access stub for ' + nm)

def netlist():
    return json.load(open(os.path.join(EXP, 'netlist.json')))


def build_cells():
    """-> {instance name: CellSpec}, port map {netlist endpoint 'tag.port': (instance, port)}"""
    nl = netlist()
    used_in = {l for n in nl['nets'] for l in n['loads']}
    cells, where, entities = {}, {}, {}
    # instance origins in V1 coordinates (for merging ctrl + settle)
    inst = nl['instances']
    for tag, info in inst.items():
        if tag == 'st.': continue
        cell = info['cell']
        m, blocks, ents = load_type(cell)
        name = tag.rstrip('.') if tag != 'ctl.' else 'ctrl'
        ports, probes = {}, {}
        B = dict(blocks)
        for p in m['ports']:
            pos = tuple(p['pos'])
            key = ('ctl.' if cell == 'ctrl' else tag) + p['name']
            if p['dir'] == 'in' and p['type'] in ('hex', 'digital'):
                if key not in used_in: continue
                B[pos] = PIN
            if p['type'] in ('hex', 'digital'):
                ports[p['name']] = Port(p['name'], pos, p['dir'], 'hex' if p['type'] == 'hex' else 'dig')
                where[key] = (name, p['name'])
        for k, v in m['probes'].items(): probes[name + '.' + k] = tuple(v)
        if cell == 'ctrl':
            sm, sb, se = load_type('settle')
            off = [sm['v1_origin'][i] - m['v1_origin'][i] for i in (0, 1, 2)]
            assert off[1] == 0
            for q, st in sb.items():
                qq = (q[0] + off[0], q[1], q[2] + off[2])
                if qq in B and B[qq] != st: raise ValueError(('settle clash', qq))
                B[qq] = st
            for q, e in se.items(): ents[(q[0] + off[0], q[1], q[2] + off[2])] = e
            for p in sm['ports']:
                if p['name'] == 'OUT':
                    pos = (p['pos'][0] + off[0], p['pos'][1], p['pos'][2] + off[2])
                    ports['settle_out'] = Port('settle_out', pos, 'out', 'dig'); where['st.OUT'] = (name, 'settle_out')
            for k, v in sm['probes'].items(): probes['st.' + k] = (v[0] + off[0], v[1], v[2] + off[2])
        if cell == 'ctrl':
            add_v1_local_wires(B, 1 - m['cell_layer_y'])
            add_escape_stairs(B, ports)
        if cell in RISER_CELLS:
            add_risers(B, ports)
            if RISER == 'stub': add_access_stubs(B, ports)
        if os.environ.get('OUT_STUBS') == '1' and name in OUT_STUB:      # V2 template (J 12-22): straight
            from hubface import out_stubs                                  # output stubs to one cell edge
            names, side, Ks = OUT_STUB[name]
            r = out_stubs(B, ports, names, side, Ks=Ks)
            if r is None: raise ValueError('no output stubs for ' + name)
            for nm, (P, st) in r.items():
                B.update(st); ports[nm] = Port(nm, P, 'out', 'dig')
        cells[name] = CellSpec(name, B, ports, probes)
        entities[name] = ents
    return cells, where, entities


def build_nets(where):
    nl = netlist()
    out = []
    for n in nl['nets']:
        if n['net'] in LOCAL: continue
        c = n['critical']
        cls = ('ctrl' if n['net'] in ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw') else
               'cand' if n['net'] in ('a.out', 's.out', 'd.out', 'f.outL', 'g.add', 'g.sub', 'g.dbl', 'f.outH') else
               'fb' if n['net'] in ('L', 'H') else 'n' if n['net'] == 'n' else
               'static' if n['net'] in ('FA', 'FD', 'ZC') else 'local' if n['net'] in ('settle', 'rx') else 'flag')
        drv = n['driver'].split('|')[0]
        if drv == 'n.n1': drv_ep = ('n', 'n1')
        else: drv_ep = where[drv]
        loads = [where[l] for l in n['loads']]
        kind = 'hex' if n['type'] == 'hex' else 'dig'
        # digital fan-out: one net per load from the same source block (a digital source has free faces,
        # and rsroute V0.2 grows digital trees poorly over long spans; separate nets also align per hub)
        split = os.environ.get('SPLIT', '1') == '1'
        groups = [(n['net'], loads)] if kind == 'hex' or len(loads) == 1 or not split else \
            [(n['net'] + '@' + l, [ld]) for l, ld in zip(n['loads'], loads)]
        for nm, ls in groups:
            out.append(PNet(nm, kind, drv_ep, ls, criticality=CRIT[cls], min_pulse_rt=2 if n['net'] == 'nw' else None))
            out[-1].cls = cls; out[-1].logical = n['net']
    return out

"""Hub-input template (J chose 12-22): the controller, both hubs and the flags cell as one rigid block.

The 8 wires into the hubs (5 controller gate wires nadd/nsub/ndbl/nhalf/nw and 3 flag wires FA/FD/ZC)
never converged inside the full V2 route: each hub has 8 inputs 1-3 blocks apart. Here they are routed
once, on their own (only these 4 cells in the world), with the gate wires as a bundle, the write-timing
rule applied (nw no more than 2 rt faster than the slowest gate wire at each hub), and frozen. The
result is saved as one CellSpec; propose.py (CORE=...) places it like any other cell and routes the
rest of the netlist around it.

  RISER=stub SPLIT=0 python3 -I autorouter/v2_counter/core.py [seeds...]   -> out/core.pkl, out/core.json
"""
import json
import os
import pickle
import sys
import time

os.environ.setdefault('RISER', 'stub'); os.environ.setdefault('SPLIT', '0');  # SPLIT=1: one wire per hub input, no bundle
os.environ.setdefault('RS_TURN_T', '1')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from cells import build_cells, build_nets  # noqa: E402
from rsroute.bundle import route_bundle  # noqa: E402
from rsroute.place import CellSpec, Placer, Port  # noqa: E402
from rsroute.router import DIG_PROFILE, HEX_PROFILE_H03, Router  # noqa: E402

OUT = os.path.join(HERE, 'out')
XB = os.environ.get('XB') == '1'       # hub template (crossbar.py) + controller + flags cell, J 12-22
MEMBERS = ('xb', 'ctrl', 'k') if XB else ('hL', 'hH', 'ctrl', 'k')
HUBS = ('xb',) if XB else ('hL', 'hH')
GATE = ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw')
FLAGS = ('FA', 'FD', 'ZC')
INTERNAL = GATE + FLAGS
LAYERS = {'hex': (0, 2), 'dig': (3, 10)}


def external_ports(nets):
    ext = set()
    for n in nets:
        if getattr(n, 'logical', n.name) in INTERNAL: continue
        for c, p in [n.driver] + n.loads:
            if c in MEMBERS: ext.add((c, p))
    return ext


def build(seed, log=print):
    cells, where, ents = build_cells()
    if XB:
        from propose import use_crossbar, dedupe
        use_crossbar(cells, where, ents)
    if os.environ.get('HUB2'):              # redesigned hub input face (hubface.py), same hub logic
        import copy
        h2 = pickle.load(open(os.path.join(OUT, os.environ['HUB2']), 'rb'))['cell']
        for h in ('hL', 'hH'):
            c = copy.deepcopy(h2); c.name = h; cells[h] = c
    nets = build_nets(where)
    if XB: nets = dedupe(nets)
    inets = [n for n in nets if getattr(n, 'logical', n.name) in INTERNAL]
    split = os.environ.get('SPLIT') == '1'
    ext = external_ports(nets)
    side = int(os.environ.get('CORE_REGION', 70))
    pl = Placer([cells[m] for m in MEMBERS], inets, (0, 0, side, side), halo=int(os.environ.get('CORE_HALO', 4)),
                seed=seed, h03=False)
    pl.W_AREA = 0.01
    pl.initial(); pl.anneal(int(os.environ.get('CORE_ITERS', 20000)))
    if not pl.legalize(): return None, 'placement not legal'
    w, rn, probes = pl.build(bounds_margin=8, y_range=(0, int(os.environ.get('CORE_YMAX', 18))))
    for n in inets:
        for c, p in n.loads:
            if getattr(cells[c].ports[p], 'strong', False): w.strong_sinks.add(pl.port_pos(c, p))
    if os.environ.get('HUB2'):              # each header pin keeps a 3-block landing lane for its own wire
        for h in ('hL', 'hH'):              # and nothing routes through the hub or its feeds: pins are reached from the header side only
            x, z, k = pl.pos[h]
            bx = cells[h].box
            for lx in range(bx[0], bx[2] + 1):
                for lz in range(bx[1] + 1, bx[3] + 1):
                    for yy in range(0, int(os.environ.get('HUB_KEEP_Y', 11))):
                        r = cells[h].world_pos((lx, yy, lz), x, z, k)
                        if r not in w.blocks: w.reserved.setdefault(r, '~cell')
        for n in inets:
            for c, p in n.loads:
                if c not in ('hL', 'hH'): continue
                lx, ly, lz = cells[c].ports[p].pos
                x, z, k = pl.pos[c]
                for d in (1, 2, 3):
                    for dy in (0, -1):
                        r = cells[c].world_pos((lx, ly + dy, lz - d), x, z, k)
                        if r not in w.blocks: w.reserved[r] = n.name
    # keep every port the rest of the netlist needs free of template wiring
    for c, p in ext:
        q = pl.port_pos(c, p)
        for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            for dy in (0, 1):
                r = (q[0] + dx, q[1] + dy, q[2] + dz)
                if r not in w.blocks: w.reserved[r] = '~ext'
    t = time.time()
    by = {n.name: n for n in rn}
    pn = {n.name: n for n in inets}
    layered = os.environ.get('CORE_LAYERED') == '1'
    if layered:            # hub2 face: pins come in flat layers (y3 / y5 / y7); each wire keeps to its pin's layer
        sl = int(os.environ.get('CORE_SLACK', 4))
        for nm, n in pn.items():
            ys = {cells[c].ports[p].pos[1] for c, p in n.loads}
            y = min(ys)
            by[nm].band, by[nm].band_slack = (y, y + 1), sl
    BN = tuple(x for x in os.environ.get('CORE_BUNDLE', ','.join(GATE)).split(',') if x)
    if not split and not layered:
        bn = [by[g] for g in BN]
        srcs = [n.source for n in bn]
        cl = {}
        for n in bn:
            for (c, p), sk in zip(pn[n.name].loads, n.sinks): cl.setdefault(c, {})[n.name] = sk
        sx = sum(q[0] for q in srcs) / len(srcs); sz = sum(q[2] for q in srcs) / len(srcs)
        clusters = sorted(cl.values(), key=lambda d: min(abs(q[0] - sx) + abs(q[2] - sz) for q in d.values()))
        bb = route_bundle(w, list(BN), srcs, clusters, y0=int(os.environ.get('BUNDLE_Y0', 5)),
                          exit_y=int(os.environ.get('BUNDLE_EXIT_Y', 4)), log=log)
        if bb is None: return None, 'no bundle'
        top = bb.y0 + 2 * len(BN)
        for n in bn:
            n.sinks = [bb.entry[n.name]] + n.sinks
            n.taps, n.tap_entry, n.band = bb.exit_taps[n.name], bb.entry[n.name], (3, top)
    order = sorted(pn, key=lambda nm: (INTERNAL.index(pn[nm].logical), nm))
    R = Router(w, [by[x] for x in order], profile=HEX_PROFILE_H03 + DIG_PROFILE, max_expand=60000, max_iters=8,
               log=log, layers=LAYERS)
    failed = R.run(order=order, restarts=int(os.environ.get('CORE_RESTARTS', 2)))
    if failed: return None, 'failed ' + ','.join(n.name for n in failed)
    netof = lambda g, h: by.get(f'{g}@{h}.{g}') or by[g]
    # write timing (see propose.py): at each hub nw may be at most 2 rt faster than the slowest gate wire
    need, groups = {}, []
    for h in HUBS:
        arr = lambda g: netof(g, h).arrival[pl.port_pos(h, g)]
        slow = max(arr(g) for g in GATE if g != 'nw')
        need[h] = dict(slowest_na=slow, nw=arr('nw'), min_nw=slow - 2 + int(os.environ.get('W_MARGIN', 1)))
        if arr('nw') < need[h]['min_nw']: groups.append(([(netof('nw', h).name, pl.port_pos(h, 'nw'))], need[h]['min_nw']))
    align = [R.align([g], target=T) for g, T in groups]
    for h in HUBS: need[h]['nw_after'] = netof('nw', h).arrival[pl.port_pos(h, 'nw')]
    if R._lint_nets(): return None, 'lint'
    rep = dict(seed=seed, route_s=round(time.time() - t, 1), bundle=None if (split or layered) else dict(columns=len(bb.path), rt=bb.delay),
               write_timing=need, align=align,
               arrival={n: {f'{c}.{p}': by[n].arrival[pl.port_pos(c, p)] for c, p in pn[n].loads} for n in pn},
               expansions=R.stats['expansions'])
    return (pl, w, probes, cells, ents, ext), rep


def freeze(res):
    """World -> one CellSpec in local coordinates (x/z shifted, y kept)."""
    pl, w, probes, cells, ents, ext = res
    x0 = min(p[0] for p in w.blocks); z0 = min(p[2] for p in w.blocks)
    sh = lambda q: (q[0] - x0, q[1], q[2] - z0)
    blocks = {sh(q): st for q, st in w.blocks.items()}
    ports = {}
    for c, p in sorted(ext):
        src = cells[c].ports[p]
        P = Port(f'{c}.{p}', sh(pl.port_pos(c, p)), src.role, src.kind)
        if getattr(src, 'strong', False): P.strong = True
        ports[P.name] = P
    core = CellSpec('core', blocks, ports, {k: sh(v) for k, v in probes.items()})
    cents = {}
    for m in MEMBERS:
        x, z, k = pl.pos[m]
        for q, v in ents.get(m, {}).items(): cents[sh(cells[m].world_pos(q, x, z, k))] = v
    return core, cents


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    seeds = [int(s) for s in sys.argv[1:]] or [1, 2, 3, 4]
    for s in seeds:
        res, rep = build(s)
        print('seed', s, rep if res is None else json.dumps(rep), flush=True)
        if res is None: continue
        core, cents = freeze(res)
        pickle.dump(dict(core=core, ents=cents, members=MEMBERS, internal=INTERNAL, report=rep),
                    open(os.path.join(OUT, 'core.pkl'), 'wb'))
        json.dump(rep, open(os.path.join(OUT, 'core.json'), 'w'), indent=1, default=str)
        print('core', core.box, len(core.blocks), 'blocks,', len(core.ports), 'ports', flush=True)
        break

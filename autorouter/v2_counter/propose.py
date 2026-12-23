"""V2 counter proposal: automatic placement + routing of the exported V1 cells with Autorouter V0.2.

  python3 -I autorouter/v2_counter/propose.py place          # placement only (fast), prints the floorplan
  python3 -I autorouter/v2_counter/propose.py route          # placement + full routing + timing estimate

Writes out/<name>.schem/.json (probes in the V1 harness format) and out/<name>.report.json.
Nothing here is the full V2 build: J reviews this proposal first.
"""
import json
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cells import ROOT, build_cells, build_nets  # noqa: E402
from rsroute.place import Placer, rot_state  # noqa: E402
from rsroute.router import DIG_PROFILE, HEX_PROFILE_H03, Router  # noqa: E402
from schem import Schematic  # noqa: E402

OUT = os.path.join(HERE, 'out')
NAME = os.environ.get('NAME', 'v2_proposal')
SEEDS = [int(s) for s in os.environ.get('SEEDS', '1,2,3,4,5,6').split(',')]
ITERS = int(os.environ.get('ITERS', 40000))
HALO = int(os.environ.get('HALO', 3))
REGION = (0, 0, int(os.environ.get('RW', 90)), int(os.environ.get('RD', 90)))
# bus-aware mode (J chose 12-21): the digit buses L and H (13 loads each) weigh more in placement, are
# routed first on an empty layout and locked; every other net then routes around them.
BUS = tuple(os.environ.get('BUS', 'L,H').split(',')) if os.environ.get('BUS', 'L,H') else ()
BUS_W = float(os.environ.get('BUS_W', 4))
# controller gate wires leave a crowded output cluster for both hubs: pull the controller in next to them
BUNDLE = [tuple(x for x in g.split(',') if x) for g in os.environ.get('BUNDLE', '').split(';') if g]
PRE = tuple(x for x in os.environ.get('PRE', '').split(',') if x)
STAGE2 = tuple(x for x in os.environ.get('STAGE2', '').split(',') if x)
CTRL_W = float(os.environ.get('CTRL_W', 1))
N_W = float(os.environ.get('N_W', 1))
NET_W = {k: float(v) for k, v in (e.split(':') for e in os.environ.get('NET_W', '').split(',') if e)}   # 'f.outL:3,..'      # placement weight of the n input tree (keep its loads together)


XB = os.environ.get('XB') == '1'      # hand-laid hub-input template (crossbar.py) replaces hL + hH (J 12-22)
XB_CTRL = ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw', 'FA', 'FD', 'ZC')


def use_crossbar(cells, where, ents):
    d = pickle.load(open(os.path.join(OUT, os.environ.get('XB_NAME', 'crossbar') + '.pkl'), 'rb'))
    for h in ('hL', 'hH'):
        cells.pop(h); ents.pop(h, None)
    cells['xb'] = d['cell']; ents['xb'] = d['ents']
    for k, (c, p) in list(where.items()):
        if c in ('hL', 'hH'): where[k] = ('xb', p if p in XB_CTRL else f'{c}.{p}')


def dedupe(nets):
    out, seen = [], set()
    for n in nets:
        ls = []
        for l in n.loads:
            if l not in ls: ls.append(l)
        n.loads = ls
        key = (n.driver, tuple(ls))
        if key in seen: continue
        seen.add(key)
        if '@' in n.name and n.loads[0][0] == 'xb': n.name = n.logical
        out.append(n)
    return out


CORE = os.environ.get('CORE') == '1'   # full hand-laid template (template2.py): crossbar + ctrl + flags as one cell


def use_core(cells, where, ents):
    d = pickle.load(open(os.path.join(OUT, 'template2.pkl'), 'rb'))
    for m in ('xb', 'ctrl', 'k'):
        cells.pop(m); ents.pop(m, None)
    cells['core'] = d['cell']; ents['core'] = d['ents']
    for key, (c, p) in list(where.items()):
        if c in ('xb', 'ctrl', 'k'): where[key] = ('core', f'{c}.{p}')


def place(seed):
    cells, where, ents = build_cells()
    if XB or CORE: use_crossbar(cells, where, ents)
    if CORE: use_core(cells, where, ents)
    nets = build_nets(where)
    if XB or CORE: nets = dedupe(nets)
    if CORE:     # the 8 controller/flag -> hub wires are part of the template
        nets = [n for n in nets if getattr(n, 'logical', n.name) not in XB_CTRL]
        bad = [(n.name, l) for n in nets for l in [n.driver] + n.loads if l[0] == 'core' and l[1] not in cells['core'].ports]
        assert not bad, bad
    pl = Placer(list(cells.values()), nets, REGION, halo=HALO, seed=seed, h03=True)
    pl.W_AREA = float(os.environ.get('W_AREA', 0.004))
    keep = {n.name: n.criticality for n in nets}
    for n in nets:
        if n.name in BUS: n.criticality *= BUS_W
        elif n.driver[0] == 'ctrl': n.criticality *= CTRL_W
        elif n.name == 'n': n.criticality *= N_W
        n.criticality *= NET_W.get(n.name, 1.0)
    pl.initial()
    pl.anneal(ITERS)
    legal = pl.legalize()
    for n in nets: n.criticality = keep[n.name]
    return pl, cells, nets, ents, legal


def floorplan(pl):
    fps = {nm: pl.cells[nm].footprint(*pl.pos[nm]) for nm in pl.cells}
    x0 = min(f[0] for f in fps.values()); z0 = min(f[1] for f in fps.values())
    x1 = max(f[2] for f in fps.values()); z1 = max(f[3] for f in fps.values())
    g = [['.'] * (x1 - x0 + 1) for _ in range(z1 - z0 + 1)]
    for i, (nm, f) in enumerate(fps.items()):
        ch = nm[0].upper() if nm not in ('hL', 'hH') else ('L' if nm == 'hL' else 'H')
        if nm == 'ctrl': ch = '#'
        if nm == 'c': ch = 'Y'
        if nm == 'n': ch = 'N'
        for z in range(f[1], f[3] + 1):
            for x in range(f[0], f[2] + 1): g[z - z0][x - x0] = ch
    return (x1 - x0 + 1, z1 - z0 + 1), '\n'.join(''.join(r) for r in g[::2])   # every 2nd row (aspect)


def net_estimates(pl, nets):
    rows = []
    for n in nets:
        pts = [pl.port_pos(c, p) for c, p in [n.driver] + n.loads]
        d0 = pts[0]
        worst = max(abs(q[0] - d0[0]) + abs(q[2] - d0[2]) for q in pts[1:])
        rows.append((n.name, n.kind, worst, round(pl._span_rt(worst) if n.kind == 'hex' else worst / 15.0, 1)))
    return rows


def main(mode):
    os.makedirs(OUT, exist_ok=True)
    best = None
    for seed in SEEDS:
        t = time.time()
        pl, cells, nets, ents, legal = place(seed)
        c = pl.cost()[0]
        (w, d), _ = floorplan(pl)
        print(f'seed {seed}: legal {legal} cost {c:.1f} footprint {w}x{d} ({time.time() - t:.1f}s)', flush=True)
        if legal and (best is None or c < best[0]): best = (c, seed, pl, cells, nets, ents)
    c, seed, pl, cells, nets, ents = best
    (w, d), art = floorplan(pl)
    print(f'best seed {seed}: footprint {w} x {d}\n{art}')
    for r in net_estimates(pl, nets): print('  net %-7s %-3s span %3d  est %4.1f rt' % r)
    meta = dict(seed=seed, footprint=[w, d], pos={k: list(v) for k, v in pl.pos.items()},
                est=net_estimates(pl, nets))
    if mode == 'place':
        json.dump(meta, open(os.path.join(OUT, 'place.json'), 'w'), indent=1); return
    wld, rnets, probes = pl.build(bounds_margin=6, y_range=(0, int(os.environ.get('YMAX', 10))))
    for n in nets:
        for c, p in n.loads:
            if getattr(cells[c].ports[p], 'strong', False): wld.strong_sinks.add(pl.port_pos(c, p))
    print('riser sinks', len(wld.strong_sinks), flush=True)
    crit = {n.name: n.criticality for n in nets}
    order = [n.name for n in sorted(nets, key=lambda n: -crit[n.name])]
    layers = {'hex': (0, 2), 'dig': (3, 10)} if os.environ.get('LAYERS', '1') == '1' else None
    lg = lambda *a: print(*a, flush=True)
    t = time.time()
    bus_failed, bus_report = [], []
    cache = os.environ.get('BUS_CACHE')     # reuse a routed bus stage for the same placement (it takes 10-30 min)
    if BUS and cache and os.path.exists(cache):
        import pickle
        wld, rnets, meta['bus_route_s'] = pickle.load(open(cache, 'rb'))
        for n in rnets:
            if n.name in BUS: n.locked = True
        print('buses from cache', cache, flush=True)
    elif BUS:
        # keep the buses off every other net's pins: the free blocks around each non-bus port (2 out, same
        # level and one above) are reserved while the buses route, then released (cD was walled in, 12-23)
        pinres = []
        if os.environ.get('PIN_KEEP', '1') == '1':
            busp = [pl.port_pos(c, p) for n in nets if n.name in BUS for c, p in [n.driver] + n.loads]
            near_bus = lambda r: any(abs(r[0] - b[0]) + abs(r[2] - b[2]) <= 2 and abs(r[1] - b[1]) <= 1 for b in busp)
            for n in nets:
                if n.name in BUS: continue
                for c, p in [n.driver] + n.loads:
                    q = pl.port_pos(c, p)
                    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        for k in (1, 2):
                            for dy in (0, 1):
                                r = (q[0] + dx * k, q[1] + dy, q[2] + dz * k)
                                if r not in wld.blocks and r not in wld.reserved and not near_bus(r):
                                    wld.reserved[r] = '~pin'; pinres.append(r)
        RB = Router(wld, [n for n in rnets if n.name in BUS], profile=HEX_PROFILE_H03 + DIG_PROFILE,
                    max_expand=int(os.environ.get('BUS_EXPAND', 150000)), max_iters=4, log=lg, layers=layers)
        bus_failed = RB.run(order=[b for b in BUS], restarts=1)
        for n in RB.nets.values(): n.locked = True
        for r in pinres:
            if wld.reserved.get(r) == '~pin': del wld.reserved[r]
        bus_report = RB.report()
        meta['bus_route_s'] = round(time.time() - t, 1)
        print('buses', [(r['net'], r['routed'], r['min_rt'], r['max_rt'], r['macros']) for r in bus_report],
              round(time.time() - t), 's', flush=True)
        if cache and not bus_failed:
            import pickle
            pickle.dump((wld, rnets, meta['bus_route_s']), open(cache, 'wb'))
        if bus_failed:
            meta['failed'] = [n.name for n in bus_failed]; meta['report'] = bus_report
            json.dump(meta, open(os.path.join(OUT, NAME + '.report.json'), 'w'), indent=1, default=str); return
    # PIN_OWN=1: after the buses, the free blocks next to each non-bus driver pin (same level and one above)
    # belong to that net, so rip-up can't let a neighbour wall an output in (cD, 12-23)
    if os.environ.get('PIN_OWN', '0') == '1':
        ports = {}
        for n in nets:
            if n.name in BUS: continue
            for c, p in [n.driver] + n.loads: ports[tuple(pl.port_pos(c, p))] = n.name
        for n in nets:
            if n.name in BUS: continue
            q = pl.port_pos(*n.driver)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dy in (0, 1):
                    r = (q[0] + dx, q[1] + dy, q[2] + dz)
                    if r in wld.blocks or r in wld.reserved: continue
                    if any(v != n.name and abs(r[0] - k[0]) + abs(r[2] - k[2]) <= 1 and abs(r[1] - k[1]) <= 1
                           for k, v in ports.items()): continue
                    wld.reserved[r] = n.name
    # NET_BANDS='n:0:12,...': per-net level band override (lets a slack net such as the n input climb over others)
    for spec in filter(None, os.environ.get('NET_BANDS', '').split(',')):
        nm, a, b = spec.split(':')
        for n in rnets:
            if n.name == nm: n.band = (int(a), int(b))
    # bundle (J chose 12-21): the controller gate wires as one stacked ribbon, entries near the controller,
    # exit stairs at each hub; their nets then only route driver -> entry and exit stair -> pin
    if PRE:      # nets routed and locked before the bundles are laid (V2: the flag wires to both hubs)
        t4 = time.time()
        RP = Router(wld, [n for n in rnets if n.name in PRE], profile=HEX_PROFILE_H03 + DIG_PROFILE,
                    max_expand=int(os.environ.get('S2_EXPAND', 60000)), max_iters=6, log=lg, layers=layers)
        pre_failed = RP.run(order=list(PRE), restarts=2)
        for n in RP.nets.values(): n.locked = True
        meta['pre_route_s'] = round(time.time() - t4, 1)
        print('pre', [(r['net'], r['routed'], r['min_rt'], r['max_rt']) for r in RP.report()], round(time.time() - t4), 's', flush=True)
        if pre_failed:
            meta['failed'] = [n.name for n in pre_failed]
            json.dump(meta, open(os.path.join(OUT, NAME + '.report.json'), 'w'), indent=1, default=str); return
    if BUNDLE:
        from rsroute.bundle import route_bundle
        t3 = time.time(); pn = {n.name: n for n in nets}; meta['bundle'] = []; ytop = 0
        for grp in BUNDLE:
            bn = [next(n for n in rnets if n.name == nm) for nm in grp]
            srcs = [n.source for n in bn]
            cl = {}
            for n in bn:
                for (c, p), sk in zip(pn[n.name].loads, n.sinks): cl.setdefault(c, {})[n.name] = sk
            sx = sum(q[0] for q in srcs) / len(srcs); sz = sum(q[2] for q in srcs) / len(srcs)
            clusters = sorted(cl.values(), key=lambda d: min(abs(q[0] - sx) + abs(q[2] - sz) for q in d.values()))
            bb = None
            for y0 in sorted({int(os.environ.get('BUNDLE_Y0', 5)), ytop + 3} - {3}):   # same layer, else above
                if y0 + 2 * (len(grp) - 1) + 1 > wld.bounds[4]: continue
                bb = route_bundle(wld, list(grp), srcs, clusters, y0=y0, exit_y=int(os.environ.get('BUNDLE_EXIT_Y', 4)), log=lg)
                if bb: break
            if bb is None:
                meta['failed'] = list(grp)
                json.dump(meta, open(os.path.join(OUT, NAME + '.report.json'), 'w'), indent=1, default=str); return
            top = bb.y0 + 2 * len(grp); ytop = max(ytop, top - 1)
            for n in bn:
                n.sinks = [bb.entry[n.name]] + n.sinks
                n.taps, n.tap_entry, n.band = bb.exit_taps[n.name], bb.entry[n.name], (3, top)
            meta['bundle'].append(dict(nets=list(grp), y0=bb.y0, columns=len(bb.path), rt=bb.delay))
        print('bundles', meta['bundle'], round(time.time() - t3, 1), 's', flush=True)
    # optional second locked stage (V2: the controller -> hub gate wires and flag wires, which leave and
    # enter crowded pin clusters and thrash when negotiated against everything else)
    if STAGE2:
        t2 = time.time()
        R2 = Router(wld, [n for n in rnets if n.name in STAGE2], profile=HEX_PROFILE_H03 + DIG_PROFILE,
                    max_expand=int(os.environ.get('S2_EXPAND', 60000)), max_iters=6, log=lg, layers=layers)
        s2_failed = R2.run(order=[o for o in STAGE2], restarts=int(os.environ.get('S2_RESTARTS', 3)))
        for n in R2.nets.values(): n.locked = True
        meta['stage2_route_s'] = round(time.time() - t2, 1)
        print('stage2', [(r['net'], r['routed'], r['min_rt'], r['max_rt']) for r in R2.report()],
              round(time.time() - t2), 's', flush=True)
        if os.environ.get('DUMP'):
            import pickle
            pickle.dump((wld, rnets, pl.pos), open(os.path.join(OUT, NAME + '.s2.pkl'), 'wb'))
        if s2_failed or os.environ.get('STOP_AFTER_S2'):
            meta['failed'] = [n.name for n in s2_failed]
            meta['stage2'] = R2.report()
            json.dump(meta, open(os.path.join(OUT, NAME + '.report.json'), 'w'), indent=1, default=str); return
    R = Router(wld, [n for n in rnets if n.name not in BUS and n.name not in STAGE2 and n.name not in PRE], profile=HEX_PROFILE_H03 + DIG_PROFILE,
               max_expand=int(os.environ.get('RS_EXPAND', 80000)),
               max_iters=int(os.environ.get('RS_ITERS', 8)), log=lg, layers=layers)
    failed = R.run(order=[o for o in order if o not in BUS and o not in STAGE2 and o not in PRE], restarts=int(os.environ.get('RS_RESTARTS', 3)))
    meta['route_s'] = round(time.time() - t, 1)
    meta['failed'] = [n.name for n in failed]
    # write timing: the latch captures D at the end of the 2 rt nw pulse. The controller drops NWL 4 rt
    # after NA (V1: NA 7 rt, NWL 11 rt) and the hub needs 3 rt from gate open to D, so at each hub the nw
    # wire may be at most 2 rt faster than its slowest NA wire (V1 needed 13 rt of hand padding for this).
    if not failed and not CORE:
        groups, need = [], {}
        for h in (('xb',) if XB else ('hL', 'hH')):
            def arr(g):
                n = R.nets.get(f'{g}@{h}.{g}') or R.nets[g]
                t = [pl.port_pos(h, g)]
                return n, n.arrival[t[0]]
            slow = max(arr(g)[1] for g in ('nadd', 'nsub', 'ndbl', 'nhalf'))
            nw, t_nw = arr('nw')
            need[h] = dict(slowest_na=slow, nw=t_nw, min_nw=slow - 2 + int(os.environ.get('W_MARGIN', 1)))
            if t_nw < need[h]['min_nw']:
                groups.append(([(nw.name, pl.port_pos(h, 'nw'))], need[h]['min_nw']))
        meta['write_timing_before'] = need
        meta['align'] = [R.align([g], target=T) for g, T in groups]
        for h in need:
            need[h]['nw_after'] = arr('nw')[1]
        print('write timing', json.dumps(need), flush=True)
        meta['report'] = bus_report + R.report()
    meta['report'] = bus_report + R.report()
    meta['stats'] = R.stats
    print(json.dumps({k: meta[k] for k in ('route_s', 'failed')}), flush=True)
    s = Schematic(); s.name, s.author = 'counter_v2_proposal', 'Claude'
    s.blocks = dict(wld.blocks)
    for nm, e in ents.items():
        x, z, k = pl.pos[nm]
        for q, v in e.items(): s.entities[cells[nm].world_pos(q, x, z, k)] = v
    s.save(os.path.join(OUT, NAME + '.schem'))
    o = s.bounds()[0]     # the schem is stored from its min corner: probes must be relative to it
    json.dump({'origin': list(o), 'probes': {k: [v[0] - o[0], v[1] - o[1], v[2] - o[2]] for k, v in probes.items()}},
              open(os.path.join(OUT, NAME + '.json'), 'w'))
    json.dump(meta, open(os.path.join(OUT, NAME + '.report.json'), 'w'), indent=1, default=str)
    R.log = None
    pickle.dump((pl.pos, wld, rnets), open(os.path.join(OUT, NAME + '.pkl'), 'wb'))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'place')

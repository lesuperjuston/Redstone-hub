"""Regression R01: the three V1 datapath nets that the frozen router no longer routes (cA, NcD, cD).

Rebuilds the V1 datapath from committed source in a scratch copy (freeze.py), where those 3 digital
nets are left unrouted, freezes everything V1 placed as one fixed cell, routes only the 3 missing nets
with rsroute, and writes dpR.schem/json into the scratch dir. Then run the frozen V1 test on it:
  node <scratch>/builds/hex_counter/asm/run_dp.mjs <scratch>/builds/hex_counter/asm/dpR.schem
V1 targets are dust positions feeding a cell repeater, so each sink is that repeater (rear input only).
"""
import json, os, pickle, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, '..', '..'))]
import freeze  # noqa: E402
from rsroute.blocks import HORIZ, add, diode_in, kind, parse  # noqa: E402
from rsroute.router import Net, Router  # noqa: E402
from rsroute.world import World  # noqa: E402


def v1_taps(w, r, b, src):
    """Existing V1 dust of logical net b, with its strength (15 at a repeater/source, -1 per dust)."""
    from rsroute.blocks import DUST
    mine = set()
    for (x, z), (nm, k) in r.net.items():
        if nm in (b, 'D' + b):
            for y in range(1, 9):
                if w.blocks.get((x, y, z)) == DUST: mine.add((x, y, z))
    for key, (nm, k) in getattr(r, 'n5', {}).items() if hasattr(r, 'n5') else []:
        pass
    strength, todo = {}, []
    for p in mine:
        if any(q == p for q, h in w.edges_from(src)): strength[p] = 15; todo.append(p)
    while todo:
        p = todo.pop(0)
        for q, h in w.edges_from(p):
            if q in mine and strength.get(q, -1) < strength[p] - 1:
                strength[q] = strength[p] - 1; todo.append(q)
    return [(p, s) for p, s in strength.items() if s >= 2]


def main():
    t = freeze.scratch()
    asm = freeze.run(t, 'dp.py', dict(LAYOUT='1', S0='4', S1='5', OUT='repro_dp'))
    sys.path[:0] = [asm, os.path.dirname(asm)]
    a, r, failed, dsrc = pickle.load(open(os.path.join(asm, 'repro_dp.pkl'), 'rb'))
    w = World((-62, 0, -40, 140, 8, 92))
    w.add_cell('v1', dict(a.s.blocks))
    nets = []
    for nm, b, (x, z) in failed:
        # V1 pins are a block at the target read by the cell's repeater, powered weakly from above
        # (dpA put gray_concrete there + dust on top). Place that pin block as part of the cell; it is the sink.
        tgt = (x, 1, z); sink = tgt
        w.add_cell('v1', {tgt: 'minecraft:gray_concrete'})
        a.s.blocks[tgt] = 'minecraft:gray_concrete'
        sx, sz = dsrc[b]
        taps = v1_taps(w, r, b, (sx, 1, sz))
        nets.append(Net(nm, 'dig', (sx, 1, sz), [sink], taps=taps))
        print(nm, 'taps', len(taps))
        print(nm, 'source', (sx, 1, sz), 'pin', sink)
    t0 = time.time()
    R = Router(w, nets, max_expand=int(os.environ.get('RS_EXPAND', 60000)), max_iters=int(os.environ.get('RS_ITERS', 12)),
               log=lambda *a: print(*a, flush=True))
    only = os.environ.get('RS_ONLY')
    if only: nets = [n for n in nets if n.name in only.split(',')]; R = Router(w, nets, log=lambda *a: print(*a, flush=True))
    order = os.environ.get('RS_ORDER')
    fail = R.run(order=order.split(',') if order else None, restarts=int(os.environ.get('RS_RESTARTS', 5)))
    lint = w.lint({n.name: ([n.source] + [tp for tp, _ in getattr(n, "taps", [])], n.sinks) for n in nets if n.routed})
    res = dict(routed=[n.name for n in nets if n.routed], failed=[n.name for n in fail], lint=len(lint), lint_first=[str(x) for x in lint[:8]],
               seconds=round(time.time() - t0, 1), report=R.report(), stats=R.stats, scratch=t)
    print(json.dumps(res, indent=1, default=str))
    added = {p: st for p, st in w.blocks.items() if p not in a.s.blocks}
    for p, st in added.items(): a.s.blocks[p] = st
    a.save = type(a).__mro__[1].save.__get__(a)    # V1 Asm.save is a no-op; use the builder's real save
    a.save(os.path.join(asm, 'dpR.schem'))
    json.dump(res, open(os.path.join(HERE, 'regress_dpA.json'), 'w'), indent=1, default=str)
    print('wrote', os.path.join(asm, 'dpR.schem'), len(added), 'new blocks')


if __name__ == '__main__':
    main()

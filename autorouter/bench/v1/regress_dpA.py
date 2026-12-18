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


def main():
    t = freeze.scratch()
    asm = freeze.run(t, 'dp.py', dict(LAYOUT='1', S0='4', S1='5', OUT='repro_dp'))
    sys.path[:0] = [asm, os.path.dirname(asm)]
    a, r, failed, dsrc = pickle.load(open(os.path.join(asm, 'repro_dp.pkl'), 'rb'))
    w = World((-62, 0, -40, 140, 8, 92))
    w.add_cell('v1', dict(a.s.blocks))
    nets = []
    for nm, b, (x, z) in failed:
        tgt = (x, 1, z); sink = None
        for d in HORIZ:
            q = add(tgt, d); n, pr = parse(w.blocks.get(q))
            if n and kind(n) in ('repeater', 'comparator') and add(q, diode_in(pr)) == tgt: sink = q
        sx, sz = dsrc[b]
        nets.append(Net(nm, 'dig', (sx, 1, sz), [sink]))
        print(nm, 'source', (sx, 1, sz), 'sink diode', sink)
    t0 = time.time()
    R = Router(w, nets)
    fail = R.run()
    lint = w.lint({n.name: ([n.source], n.sinks) for n in nets if n.routed})
    res = dict(routed=[n.name for n in nets if n.routed], failed=[n.name for n in fail], lint=len(lint),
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

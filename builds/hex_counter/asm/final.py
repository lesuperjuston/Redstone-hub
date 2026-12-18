"""Final machine: frozen datapath routing (dpA) + controller, closed latch loop.

Steps: load the routed test-mode datapath, close both hub latches (q wool -> block), remove the test
levers on the hub control inputs, place the controller north of the hubs, route its outputs
(NA per op, NWL write) to both hubs on the y3 control layer."""
import os, sys, pickle, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from cells import place
from parts import P

SRC = os.environ.get('SRC', 'dpA')
CX, CZ = int(os.environ.get('CX', 25)), int(os.environ.get('CZ', -40))


def build(seed):
    a, r, failed, dsrc = pickle.load(open(os.path.join(HERE, SRC + '.pkl'), 'rb'))
    assert not failed
    rng = random.Random(seed)
    # close the latch loops
    for t in ('hL.', 'hH.'):
        x, y, z = a.probes[t + 'q']; a.s.blocks[(x, y, z)] = 'minecraft:' + a.base
    # remove test levers / stacks on hub control inputs -> plain dig3 targets
    CTRL = ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw')
    tg = {}
    for t in ('hL.', 'hH.'):
        for g in CTRL:
            x, _, z = a.probes.pop(t + g)
            for y in (2, 3, 4): a.s.blocks.pop((x, y, z), None)
            tg[t + g] = (x, z)
    # controller
    os.environ.setdefault('A_DELAY', '1')
    place(a, 'ctrl', '', CX, CZ)
    src = {}
    for op, x0 in zip(('add', 'sub', 'dbl', 'half'), (0, 4, 16, 20)):
        lane = x0 + 2
        a.blk(CX + lane, CZ + 11); src['n' + op] = (CX + lane, CZ + 11)
    a.blk(CX + 11, CZ + 15); src['nw'] = (CX + 11, CZ + 15)
    # settle hold: W+ from the NWL source -> latch -> OUTB; OUTB -> BLK row (north side of the spacer)
    os.environ.setdefault('SETTLE_N', os.environ.get('SETTLE_N', '28')); os.environ.setdefault('SETTLE_SET', '1')
    place(a, 'settle', 'st.', CX + 10, CZ + 12)
    a.lamp(CX + 15, CZ + 16, name='SETTLING')
    a.rep(CX + 10, CZ + 2, 'n'); a.lamp(CX + 10, CZ + 1, name='BUSY')          # BUSY lamp from the LOCK row
    a.rep(CX + 10, CZ - 1, 's')                                                 # feed into the BLK row block (10,0)
    r.dsrc['settle'] = (CX + 15, CZ + 15)
    r.dig3('settle', (CX + 15, CZ + 15), (CX + 10, CZ - 2))
    # up-stairs from each controller output to the top control layer (y5), heading south
    r.n5 = {}
    for g, (x, z) in src.items():
        a.dust(x, z, y=2)
        for k, y in ((1, 3), (2, 4), (3, 5), (4, 6), (5, 7)): a.dust(x, z + k, y=y)
        r.n5[(x, z + 3)] = (g, 'd5'); r.lvl[('5', x, z + 3)] = 4
        a.rep(x, z + 6, 's', y=7); a.dust(x, z + 7, y=7)
        r.__dict__.setdefault('n7', {})[(x, z + 7)] = (g, 'd5'); r.lvl[('7', x, z + 7)] = 1
    cost, fail = {}, []
    left = list(tg.items()); rng.shuffle(left)
    while left:     # most constrained target (fewest drop spots) first; top layer y5, else y7
        left.sort(key=lambda kv: r.dig5(kv[0].split('.')[1], kv[1], count_only=True) + rng.random())
        nm, t = left.pop(0); g = nm.split('.')[1]
        try: cost[nm] = r.dig5(g, t); continue
        except RuntimeError as e: pass
        try: cost[nm] = r.dig5(g, t, L=7)
        except RuntimeError as e: fail.append((nm, str(e)))
    return a, r, cost, fail


if __name__ == '__main__':
    best = None
    for seed in range(int(os.environ.get('S0', 0)), int(os.environ.get('S1', 20))):
        a, r, cost, fail = build(seed)
        print(seed, 'fail', fail, flush=True)
        if best is None or len(fail) < len(best[3]): best = (seed, a, r, cost, fail)
        if not fail: break
    seed, a, r, cost, fail = best
    print('seed', seed, 'cost', cost, 'fail', fail)
    out = os.environ.get('OUT', 'counter')
    P.save(a, os.path.join(HERE, out + '.schem'))
    pickle.dump((a, r, fail), open(os.path.join(HERE, out + '.pkl'), 'wb'))

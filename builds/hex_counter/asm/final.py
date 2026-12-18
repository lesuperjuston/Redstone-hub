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
    os.environ.setdefault('SETTLE_N', os.environ.get('SETTLE_N', '28')); os.environ.setdefault('SETTLE_SET', '1'); os.environ.setdefault('SETTLE_E', '8')
    place(a, 'settle', 'st.', CX + 10, CZ + 12)
    a.lamp(CX + 15, CZ + 16, name='SETTLING')
    a.rep(CX + 10, CZ + 2, 'n'); a.lamp(CX + 10, CZ + 1, name='BUSY')          # BUSY lamp from the LOCK row
    a.rep(CX + 10, CZ - 1, 's')                                                 # feed into the BLK row block (10,0)
    # up-stairs from each controller output to the top control layer (y5), heading south
    r.__dict__.setdefault('n5', {})
    for g, (x, z) in src.items():
        a.dust(x, z, y=2)
        for k, y in ((1, 3), (2, 4), (3, 5), (4, 6), (5, 7)): a.dust(x, z + k, y=y)
        r.n5[(x, z + 3)] = (g, 'd5'); r.lvl[('5', x, z + 3)] = 4
        a.rep(x, z + 6, 's', y=7); a.dust(x, z + 7, y=7)
        r.__dict__.setdefault('n7', {})[(x, z + 7)] = (g, 'd5'); r.lvl[('7', x, z + 7)] = 1
    r.dsrc['settle'] = (CX + 15, CZ + 15)
    if not r.stairs('settle', (CX + 15, CZ + 15)): raise RuntimeError('no stair room at OUTB')
    for L in (5, 7):
        try: r.dig5('settle', (CX + 10, CZ - 2), L=L); break
        except RuntimeError as e: err = e
    else: raise err
    # the BLK row only carries ~15 blocks from one feed: a second feed from T into the rst end (x 26)
    a.rep(CX + 10, CZ - 3, 'n')
    for x in range(10, 27): (a.rep(CX + x, CZ - 4, 'e') if x == 18 else a.dust(CX + x, CZ - 4))
    a.dust(CX + 26, CZ - 3); a.dust(CX + 26, CZ - 2); a.rep(CX + 26, CZ - 1, 's')
    cost, fail = {}, []
    left = list(tg.items()); rng.shuffle(left)
    while left:     # most constrained target (fewest drop spots) first; top layer y5, else y7
        left.sort(key=lambda kv: r.dig5(kv[0].split('.')[1], kv[1], count_only=True) + rng.random())
        nm, t = left.pop(0); g = nm.split('.')[1]
        try: cost[nm] = r.dig5(g, t); continue
        except RuntimeError as e: pass
        try: cost[nm] = r.dig5(g, t, L=7)
        except RuntimeError as e: fail.append((nm, str(e)))
    # RESET priority over a simultaneous arithmetic press: while RST is latched (A+ of the rst column, AR),
    # force every NA lane high (gate closed): a repeater into each lane's source block from the east.
    # East lanes (dbl, half) by hand on y1; west lanes (add, sub) via dig3 on y3 from block S2.
    for lane in (2, 6, 18, 22): a.rep(CX + lane + 1, CZ + 11, 'w')
    a.dust(CX + 25, CZ + 10); a.dust(CX + 24, CZ + 10); a.dust(CX + 24, CZ + 11)          # AR -> rep (23,11)
    a.rep(CX + 24, CZ + 12, 's'); a.blk(CX + 24, CZ + 13)                                  # S2
    a.rep(CX + 23, CZ + 13, 'w')
    for c in ((22, 13), (21, 13), (20, 13), (20, 12), (20, 11)): a.dust(CX + c[0], CZ + c[1])  # -> rep (19,11)
    r.dsrc['rx'] = (CX + 24, CZ + 13)
    r.cover_ok = True     # y3 dust may run under the plain y4 supports of the top-layer trunks
    for t in ((CX + 4, CZ + 11), (CX + 8, CZ + 11)):
        try: r.dig3('rx', (CX + 24, CZ + 13), t)
        except RuntimeError as e: fail.append(('rx', str(e)))
    r.cover_ok = False
    # retime the write: the slowest gate-open (NA) wire reaches its hub ~11 rt after the fastest, so every
    # path from the nw stair to a hub gets NW_EXTRA more delay-1 repeaters on straight trunk cells
    # (delay>1 repeaters would swallow the 2 rt active-low write pulse)
    extra = int(os.environ.get('NW_EXTRA', 13))
    D = {(0, 1): 's', (0, -1): 'n', (1, 0): 'e', (-1, 0): 'w'}
    sx, sz = src['nw']
    for L, root in ((5, (sx, sz + 3)), (7, (sx, sz + 7))):
        N = getattr(r, 'n%d' % L, {})
        cells = {c for c, o in N.items() if o in (('nw', 'd5'), ('nw', 'r5'))}
        if root not in cells: continue
        par, order, q = {root: None}, [root], [root]
        while q:
            c = q.pop(0)
            for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
                if n in cells and n not in par: par[n] = c; order.append(n); q.append(n)
        kids = {c: [n for n in order if par[n] == c] for c in order}
        leaves = [c for c in order if not kids[c]]
        if len(leaves) == 1 and leaves[0] == root: continue
        def below(c):
            out, st = [], [c]
            while st:
                x = st.pop(); out.append(x); st += kids[x]
            return [x for x in out if not kids[x]]
        got = {l: 0 for l in leaves}
        for c in order[1:]:
            if len(kids[c]) != 1 or N[c][1] == 'r5': continue
            p, ch = par[c], kids[c][0]
            d1, d2 = (c[0] - p[0], c[1] - p[1]), (ch[0] - c[0], ch[1] - c[1])
            if d1 != d2 or not kids[ch] or N[p][1] == 'r5' or N[ch][1] == 'r5': continue
            ls = below(c)
            if all(got[l] >= extra for l in ls): continue
            a.s.blocks.pop((c[0], L, c[1])); a.rep(c[0], c[1], D[d1], y=L); N[c] = ('nw', 'r5')
            for l in ls: got[l] += 1
        assert all(v >= extra for v in got.values()), ('not enough straight nw trunk', L, got)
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

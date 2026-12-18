"""Full datapath (both digits): candidate cells -> hubs (op gates, clamp, latch).

MODE=test : hub latches open-loop (Q driven by fill wool hL.q / hH.q), levers for every control line.
            Exhaustive combinational test via probes hL.db / hH.db (run_dp.mjs).
The routing is seeded; the first seed that routes everything is saved."""
import os, sys, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ['HUB_TESTQ'] = '1'
from cells import Asm, place
from route import Router
from parts import P

OUTN = os.environ.get('OUT', 'dp')


def lev(a, name, x, z):
    """digital test source: lever on a block, repeater east, strongly powered block = route source"""
    a.blk(x - 1, z); a.put(x - 1, 2, z, 'lever[face=floor,facing=north,powered=false]'); a.probe(name, x - 1, 2, z)
    a.rep(x, z, 'e'); a.blk(x + 1, z); return (x + 1, z)


def nroot(a, x, z):
    """N input: fill wool -> comparator -> block R (y1 root); stair up to a y3 root:
    dust on R (y2) -> comparator y2 -> block -> dust y3 -> comparator y3 -> block (y3 root)."""
    a.put(x - 1, 1, z, 'white_wool'); a.probe('n', x - 1, 1, z); a.cmp(x, z, 'e', mode='compare'); a.blk(x + 1, z)
    a.dust(x + 1, z, y=2); a.cmp(x + 2, z, 'e', mode='compare', y=2); a.blk(x + 3, z, y=2)
    a.dust(x + 3, z, y=3); a.cmp(x + 4, z, 'e', mode='compare', y=3); a.blk(x + 5, z, y=3)
    a.blk(x + 4, z, y=2) if (x + 4, 2, z) not in a.s.blocks else None
    return (x + 1, z), (x + 5, z)


def build(seed):
    a = Asm(OUTN); rng = random.Random(seed)
    LAY = os.environ.get('LAYOUT', '2')
    if LAY == '1':
        HL, HH, DB = (0, 0), (60, 0), (30, 30)
        P_ = dict(addl=(-34, 30), subl=(-6, 30), highc=(56, 30), halfc=(-8, 62), carry=(92, 30), flags2=(112, 30))
        NR = (-56, 46)
    else:   # compact: carry between the digits, flags under the high hub
        HL, HH, DB = (0, 0), (46, 0), (24, 22)
        P_ = dict(addl=(-28, 22), subl=(-6, 22), highc=(42, 22), halfc=(-4, 52), carry=(26, 40), flags2=(56, 40))
        NR = (-40, 38)
    place(a, 'hub', 'hL.', *HL)
    place(a, 'hub', 'hH.', *HH)
    place(a, 'addl', 'a.', *P_['addl'])
    place(a, 'subl', 's.', *P_['subl'])
    place(a, 'dbll', 'd.', *DB)
    place(a, 'highc', 'g.', *P_['highc'])
    place(a, 'halfc', 'f.', *P_['halfc'])
    place(a, 'carry', 'c.', *P_['carry'])
    place(a, 'flags2', 'k.', *P_['flags2'])
    # NcD source: torch -> repeater -> block (dbll local origin is +2,+3)
    a.rep(DB[0] + 6, DB[1] + 12, 's'); a.blk(DB[0] + 6, DB[1] + 13)
    # hub Q wools (test mode): not routing targets
    for t in ('hL.', 'hH.'):
        x, z = a.hex.pop(t + 'q'); a.put(x, 1, z, 'white_wool'); a.probe(t + 'q', x, 1, z)
    pos = lambda k: (a.probes[k][0], a.probes[k][2])
    CTRL = ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw')
    for t in ('hL.', 'hH.'):
        for g in CTRL:      # test mode: lever straight on the hub input (block weakly powered from above)
            x, z = a.dig.pop(t + g)
            a.blk(x, z); a.dust(x, z, y=2); a.blk(x, z, y=3)
            a.put(x, 4, z, 'lever[face=floor,facing=north,powered=false]'); a.probe(t + g, x, 4, z)
    r = Router(a, (-62, -40, 140, 92))
    n1, n3 = nroot(a, *NR)
    srcs = {'L': pos('hL.Q'), 'H': pos('hH.Q'), 'n': n3, 'n1': n1}
    outs = {'a.out': 'hL.a', 's.out': 'hL.s', 'd.out': 'hL.d', 'f.outL': 'hL.h',
            'g.add': 'hH.a', 'g.sub': 'hH.s', 'g.dbl': 'hH.d', 'f.outH': 'hH.h'}
    for k in outs: r.net[pos(k)] = (k, 'b')
    for q in ('hL.Q', 'hH.Q'): r.net[pos(q)] = ('L' if q[1] == 'L' else 'H', 'b')
    r.net[n1] = ('n1', 'b'); r.net[n3] = ('n', 'b')
    cost = {}; failed = []
    tg = {k: v for k, v in a.hex.items()}
    r.reserve(list(tg.values()) + list(a.dig.values()))
    for k, t in outs.items():
        cost[k] = r.hex(k, [pos(k)], tg.pop(t))
    # digital sources
    dsrc = {}
    dsrc.update({'cA': pos('c.cA'), 'NcA': pos('c.NcA'), 'bS': pos('c.bS'), 'NB': pos('c.NB'),
                 'FA': pos('k.FA'), 'FD': pos('k.FD'), 'ZC': pos('k.ZC'),
                 'cD': (DB[0] + 6, DB[1] + 10), 'NcD': (DB[0] + 6, DB[1] + 13)})
    for k, v in dsrc.items(): r.dsrc[k] = v; r.net[v] = ('D' + k, 'b')
    ORDER = os.environ.get('ORDER', 'hCA')
    def do_hex():
        items = sorted(tg.items()); rng.shuffle(items)
        for nm, t in items:
            b = nm.split('.')[1]
            net = 'H' if b.startswith('H') else b.rstrip('0123456789')
            if net == 'n':
                try: cost[nm] = r.hex('n1', [n1], t); continue
                except RuntimeError as e3: print('   L1 fail', nm)
                cost[nm] = r.hex('n', [n3], t, layer=3)
            else:
                cost[nm] = r.hex(net, [srcs[net]], t)
            if os.environ.get("V"): print("  ok", nm, cost[nm], flush=True)
    def stairs(g, S):
        """climb from a strongly powered y1 source block to the top layers: dust y2 on S, then y3..y7 in a straight line"""
        W = 'minecraft:redstone_wire'
        for dx, dz in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            cells = [(S[0] + k * dx, S[1] + k * dz) for k in range(1, 7)]
            if a.s.blocks.get((S[0], 2, S[1])) not in (None, W): return False
            ok = all((c[0], y, c[1]) not in a.s.blocks for k, c in enumerate(cells[:5]) for y in range(k + 2, 9)) and \
                 all((c[0], y, c[1]) not in a.s.blocks for y in range(6, 9) for c in cells[4:]) and \
                 all(r.st(n[0], n[1], y) is None for k, c in enumerate(cells[:5]) for n in r.nb(c) if n not in cells and n != S for y in (k + 2, k + 3))
            if not ok: continue
            a.put(S[0], 2, S[1], W)
            for k, y in ((1, 3), (2, 4), (3, 5), (4, 6), (5, 7)): a.dust(S[0] + k * dx, S[1] + k * dz, y=y)
            c5, c7 = cells[2], cells[4]
            r.__dict__.setdefault('n5', {})[c5] = (g, 'd5'); r.lvl[('5',) + c5] = 4
            nxt = cells[5]; a.rep(nxt[0], nxt[1], {(0, 1): 's', (0, -1): 'n', (1, 0): 'e', (-1, 0): 'w'}[(dx, dz)], y=7)
            c8 = (nxt[0] + dx, nxt[1] + dz); a.dust(c8[0], c8[1], y=7)
            r.__dict__.setdefault('n7', {})[c8] = (g, 'd5'); r.lvl[('7',) + c8] = 1
            return True
        return False

    def do_top():
        """hub-side static lines (FA, FD, ZC) on the fast top layers"""
        for g in ('FA', 'FD', 'ZC'):
            if not stairs(g, dsrc[g]): raise RuntimeError('no stair room at ' + g)
        left = [(nm, t) for nm, t in a.dig.items() if nm[0] == 'h']
        for nm, t in left: a.dig.pop(nm)
        while left:
            left.sort(key=lambda kv: r.dig5(kv[0].split('.')[1], kv[1], count_only=True) + rng.random())
            nm, t = left.pop(0); g = nm.split('.')[1]
            try: cost[nm] = r.dig5(g, t); continue
            except RuntimeError: pass
            try: cost[nm] = r.dig5(g, t, L=7)
            except RuntimeError: failed.append((nm, g, t))

    def do_dig(which):
        alias = {'ncA': 'NcA', 'cDin': 'cD'}
        skip = {'a.nadd', 's.nsub', 'd.ndbl', 'f.nhalf', 'f.nhalf2'}     # in-cell gates stay open (gating is in the hubs)
        digs = [(nm, t) for nm, t in a.dig.items() if nm not in skip and (nm[0] == 'h') == (which == 'A')]
        rng.shuffle(digs)
        pri = lambda nm: 0 if alias.get(nm.split('.')[1], nm.split('.')[1]) in ('cA', 'NcA', 'bS', 'NB') else 1
        digs.sort(key=lambda d: pri(d[0]))      # carry outputs first (they sit deep inside their cell)
        for nm, t in digs:
            b = nm.split('.')[1]; b = alias.get(b, b)
            try: cost[nm] = r.dig3(b, dsrc[b], t); continue      # dust first: fast (1 rt per ~10 blocks)
            except RuntimeError: pass
            if b != 'nsub':     # digital as a comparator chain (15 in, 15 out); nsub must stay weak (latch dust next to it)
                try: cost[nm] = r.hex('D' + b, [dsrc[b]], t); print('   slow chain', nm, flush=True); continue
                except RuntimeError: pass
            failed.append((nm, b, t))
    for o in ORDER: do_hex() if o == 'h' else do_top() if o == 'T' else do_dig(o)
    return a, r, cost, failed, dsrc


if __name__ == '__main__':
    import pickle
    best = None
    for seed in range(int(os.environ.get('S0', 0)), int(os.environ.get('S1', 60))):
        try:
            res = build(seed)
        except RuntimeError as e:
            print(seed, e); continue
        print(seed, 'digital failures', len(res[3]), res[3], flush=True)
        if best is None or len(res[3]) < len(best[1][3]): best = (seed, res)
        if len(res[3]) <= int(os.environ.get('ACCEPT', 0)): break
    seed, (a, r, cost, failed, dsrc) = best
    print('seed', seed, 'total', sum(cost.values()), 'failed', failed)
    P.save(a, os.path.join(HERE, OUTN + '.schem'))
    pickle.dump((a, r, failed, dsrc), open(os.path.join(HERE, OUTN + '.pkl'), 'wb'))

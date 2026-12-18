"""Assembly step 1: low digit candidates (add, sub, dbl, half) routed from single L / n / H roots into a merge block."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from cells import Asm, place
from route import Router


def root(name, x, z, y=1):
    """test hex source: wool -> compare comparator -> block (x+1, z)"""
    a.put(x - 1, y, z, 'white_wool'); a.probe(name, x - 1, y, z); a.cmp(x, z, 'e', mode='compare', y=y); a.blk(x + 1, z, y=y)
    if y > 1: a.blk(x - 1, z, y=y - 1)
    return (x + 1, z)


def lev(name, x, z):
    """test digital source: lever on a block, repeater east; returns the cell after the repeater"""
    a.blk(x - 1, z); a.put(x - 1, 2, z, 'lever[face=floor,facing=north,powered=false]'); a.probe(name, x - 1, 2, z)
    a.rep(x, z, 'e'); a.blk(x + 1, z); return (x + 1, z)


import random

def build(seed):
    global a
    a = Asm('lowtest'); rng = random.Random(seed)
    place(a, 'addl', 'a.', 0, 0)
    place(a, 'subl', 's.', 26, 0)
    place(a, 'dbll', 'd.', 0, 26)
    place(a, 'halfc', 'h.', 24, 30)
    # merge block M <- add (N side), sub (E), dbl (W); half via M0 -> comparator -> M (S side is the reader)
    MX, MZ = 18, 18
    a.blk(MX, MZ); a.cmp(MX + 1, MZ, 'e', mode='compare'); a.blk(MX + 2, MZ); a.pr('db', MX + 2, MZ)
    r = Router(a, (-26, -16, 76, 48))
    srcs = {'L': root('L', -10, 12), 'n': root('n', -10, -4, 3), 'n1': root('n_b', -10, 20), 'H': root('H', 70, 44)}
    # outputs of cells are blocks carrying their own nets
    outs = {'a.out': (6, 6), 's.out': (32, 6), 'd.out': (10, 32), 'h.outL': (41, 36)}
    for k, v in outs.items(): r.net[v] = (k, 'b')
    cost = {}
    r.reserve(list(a.hex.values()) + list(a.dig.values()) + [(MX, MZ), (MX + 2, MZ)])
    for k in ('a.out', 's.out', 'd.out'):
        cost[k] = r.hex(k, [outs[k]], (MX, MZ))
    cost['h.outL'] = r.hex('h.outL', [outs['h.outL']], (MX + 2, MZ))
    # digital: levers for op gates (15 = closed), cD looped from the dbl cell
    dsrc = {}
    z = -12
    for nm in ('nadd', 'nsub', 'ndbl', 'nhalf'):
        dsrc[nm] = lev(nm, -22, z); r.dsrc[nm] = dsrc[nm]; z += 9
    items = sorted(a.hex.items()); rng.shuffle(items)
    for nm, tgt in items:
        net = nm.split('.')[1].rstrip('0123456789')
        try: cost[nm] = r.hex(net, [srcs[net]], tgt, layer=3 if net == 'n' else 1)
        except RuntimeError as e3:
            if net != 'n': raise
            print('   L3 fail', nm, e3)
            cost[nm] = r.hex('n1', [srcs['n1']], tgt, layer=1)
    for nm, tgt in a.dig.items():
        base = nm.split('.')[1]
        if base == 'cDin': cost[nm] = r.dig3('cD', (6, 36), tgt); continue
        base = {'nhalf2': 'nhalf'}.get(base, base)
        cost[nm] = r.dig3(base, dsrc[base], tgt)
    print(cost)

    return a, r, cost


for seed in range(int(os.environ.get("S0", 0)), int(os.environ.get("S1", 200))):
    try:
        a, r, cost = build(seed); break
    except RuntimeError as e:
        print(seed, e)
print('seed', seed, cost)
from parts import P
P.save(a, os.path.join(HERE, 'lowtest.schem'))

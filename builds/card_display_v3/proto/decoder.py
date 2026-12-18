"""v3 input stage: HEX IN -> lower decoder (ranks 1-7, reads n) and upper decoder (ranks 8-D,
reads max(n-7, 0)). Both are v2 slice decoders (two decaying dust lines + per-word slice); the
upper one is a mirror image at x = 0..2 and shares the same 7 word planes (z = hA-1 .. hA-7).
The n-7 offset is a dust run: 7 blocks of dust lose exactly 7 (floored at 0), so no constant
source is needed.
Selects: torch at (10, y+3, z_k) for lower word k, (0, y+3, z_k) for upper word k (lit = selected)."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bench'))
from lib import B  # noqa: E402

D = dict(line='red_concrete', x='cyan_concrete', sup='gray_concrete', inp='red_wool', hub='pink_concrete')
NL, NU = 7, 6                       # words per decoder


def slice_dec(b, xs, y, hA, n, inp_is_dust=False, offset=0):
    """One v2-style decoder. xs = (line x, repeater x, gate x); words k = 1..n at z = hA - k.
    Hub at rows hA, hB = hA+1, hC = hA+2 on the inner side (line x, line x -/+ 1, -/+ 2)."""
    xl, xr, xg = xs
    d = 1 if xg > xl else -1                       # direction from line toward the gate side
    out_f = 'west' if d > 0 else 'east'            # repeater input side (toward the line)
    hB, hC = hA + 1, hA + 2
    for k in range(1, offset + 1):                 # extra line cells before word 1 (shifts words by offset)
        b.dust(xl, y, hA - k, D['sup']); b.dust(xl, y + 2, hA - k, D['sup'])
    for k in range(1, n + 1):
        z = hA - offset - k
        b.dust(xl, y, z, D['sup']); b.dust(xl, y + 2, z, D['sup'])     # lower / upper line
        b.rep(xr, y, z, out_f, D['sup']); b.rep(xr, y + 2, z, out_f, D['sup'])
        b.put(xg, y, z, D['line']); b.put(xg, y + 1, z, 'redstone_torch[lit=true]')   # not A
        b.put(xg, y + 2, z, D['x']); b.put(xg, y + 3, z, 'redstone_torch[lit=true]')  # select
    # hub (v2): INP (xl, y, hC) -> Cb -> Cl -> lower line = s;  INP -> Ce -> Q0 -> Cz -> Q,
    # dust on Q, comparator -> K, dust on K = s -> upper line = s - 1 at word 1
    xe, xq = xl - d, xl - 2 * d
    if not inp_is_dust:
        b.put(xl, y, hC, D['inp'])
    b.cmp(xl, y, hB, 'south', sup=D['sup'])
    b.cmp(xl, y, hA, 'south', sup=D['sup'])
    b.cmp(xe, y, hC, 'east' if d > 0 else 'west', sup=D['sup'])
    b.put(xq, y, hC, D['hub'])
    b.cmp(xq, y, hB, 'south', sup=D['sup'])
    b.put(xq, y, hA, D['hub'])
    b.dust(xq, y + 1, hA, None)
    b.cmp(xe, y + 1, hA, 'west' if d > 0 else 'east', sup=None)
    b.put(xl, y + 1, hA, D['hub'])
    b.dust(xl, y + 2, hA, None)
    return {k: (xg, y + 3, hA - offset - k) for k in range(1, n + 1)}


def decoders(b, y=2, hA=8):
    hC, hD, hE = hA + 2, hA + 3, hA + 4
    lo = slice_dec(b, (8, 9, 10), y, hA, NL)
    # n-7 run: from Q0 (6, y, hC), which carries n, 8 dust cells end at the upper INP (2, y, hC)
    run = [(6, hD), (6, hE), (5, hE), (4, hE), (3, hE), (2, hE), (2, hD), (2, hC)]
    for x, z in run:
        b.dust(x, y, z, D['sup'])
    up = slice_dec(b, (2, 1, 0), y, hA, NU, inp_is_dust=True)
    b.sign = getattr(b, 'sign', None)
    return lo, up, (8, y, hC)


def test_bench():
    b = B('v3_decoders')
    lo, up, inp = decoders(b)
    x, y, z = inp
    b.cmp(x, y, z + 1, 'south', sup=D['sup'])               # test source: comparator reading fill
    b.put(x, y, z + 2, 'white_wool'); b.probe('in', x, y, z + 2)
    for k, p in lo.items():
        b.probe(f'lo{k}', *p)
    for k, p in up.items():
        b.probe(f'up{k}', *p)
    return b


if __name__ == '__main__':
    b = test_bench()
    print(b.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'v3_decoders.schem')))

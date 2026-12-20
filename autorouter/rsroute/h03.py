"""H03: analog repeater wire (ARW), full-range hex (0..15) for long straight runs.

One segment = 15 repeaters (delay 1) bridging two parallel dust lines:
    v=0  A  input dust line, u = 0..14 (strength x at u=0, x-u further on)
    v=1  15 repeaters facing +v: tap i is on iff x - i >= 1, i.e. x > i
    v=2  B  output dust line, u = 0..14: tap i puts 15 on B[i]; at B[14] the strongest is
         15 - (14 - i) = i + 1 for the furthest active tap, so B[14] = x (0 if no tap is on)
The next segment uses B as its A starting at u = 14 (B[14] = A'[0]), so each segment advances 14
blocks along and drifts 2 blocks sideways, for 1 rt. Width 3, height 2 (glass supports).

Adapters (both already part of hex chains): a comparator facing +u into A[0] (gives exactly x),
and B[14] of the last segment pointing into a comparator rear (reads exactly x).
Reference: minecraft.wiki "Redstone circuits/Transmission", analog repeater wire.
"""
from .blocks import DUST, add, comparator, repeater

SUPPORT = 'minecraft:light_blue_stained_glass'
SEG_ALONG, SEG_SIDE, SEG_DELAY = 14, 2, 1


def trunk(a0, U, V, nseg, y_sup=-1):
    """Blocks for nseg chained segments whose first A dust is at a0. U = run direction, V = drift
    direction (perpendicular, horizontal). Returns (blocks, b_end) with b_end = last B[14]."""
    def at(u, v, dy=0):
        return (a0[0] + u * U[0] + v * V[0], a0[1] + dy, a0[2] + u * U[2] + v * V[2])
    B = {}
    for s in range(nseg):
        u0, v0 = s * SEG_ALONG, s * SEG_SIDE
        for i in range(15):
            for dv, st in ((0, DUST), (1, repeater(V)), (2, DUST)):
                p = at(u0 + i, v0 + dv)
                if p in B and B[p] != st:
                    raise ValueError(f'H03 overlap at {p}')
                B[p] = st
                B[at(u0 + i, v0 + dv, y_sup)] = SUPPORT
    return B, at((nseg - 1) * SEG_ALONG + 14, (nseg - 1) * SEG_SIDE + 2)


def with_adapters(a0, U, V, nseg):
    """Trunk plus input comparator (at a0 - U, output +U) and output comparator (after b_end, output +U).
    Returns (blocks, in_comparator, out_comparator); delay = nseg + 2 rt including both comparators."""
    B, b_end = trunk(a0, U, V, nseg)
    cin = add(a0, (-U[0], 0, -U[2]))
    cout = add(b_end, U)
    for c in (cin, cout):
        B[c] = comparator(U)
        B[add(c, (0, -1, 0))] = SUPPORT
    return B, cin, cout

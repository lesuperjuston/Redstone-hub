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


VARIANTS = {
    # name: (blocks along per segment, sideways drift per segment, rt per segment, height)
    'A': (14, 2, 1, 2),      # chained on the B line: drifts 2 sideways per segment
    'C': (16, 0, 2, 2),      # alternating orientation, comparator junction (B[14] -> comparator -> next A[0])
}


def trunk(a0, U, V, nseg, y_sup=-1, variant='A'):
    """Blocks for nseg chained segments whose first A dust is at a0. U = run direction, V = the side the
    first segment's repeaters face. Returns (blocks, b_end) with b_end = last segment's B[14].

    A: segment s starts at u = 14 s on lane 2 s (its A line is the previous B line).
    C: segment s starts at u = 16 s; even segments face +V (A lane 0, B lane 2), odd ones face -V
       (A lane 2, B lane 0); between segments a comparator on the B lane at u = 16 s + 15 restores the
       full value into the next A[0]. Width 3, no drift, 2 rt per 16 blocks."""
    def at(u, v, dy=0):
        return (a0[0] + u * U[0] + v * V[0], a0[1] + dy, a0[2] + u * U[2] + v * V[2])
    negV = (-V[0], 0, -V[2])
    B = {}

    def put(p, st):
        if p in B and B[p] != st:
            raise ValueError(f'H03 overlap at {p}')
        B[p] = st
    for s in range(nseg):
        if variant == 'A':
            u0, lanes = s * 14, ((2 * s, DUST), (2 * s + 1, repeater(V)), (2 * s + 2, DUST))
        elif variant == 'C':
            u0 = s * 16
            lanes = ((0, DUST), (1, repeater(V)), (2, DUST)) if s % 2 == 0 else ((2, DUST), (1, repeater(negV)), (0, DUST))
        else:
            raise ValueError(variant)
        for i in range(15):
            for v, st in lanes:
                put(at(u0 + i, v), st); put(at(u0 + i, v, y_sup), SUPPORT)
        b_lane = lanes[2][0]
        if variant == 'C' and s < nseg - 1:
            c = at(u0 + 15, b_lane)
            put(c, comparator(U)); put(at(u0 + 15, b_lane, y_sup), SUPPORT)
    if variant == 'A':
        return B, at((nseg - 1) * 14 + 14, (nseg - 1) * 2 + 2)
    return B, at((nseg - 1) * 16 + 14, 2 if (nseg - 1) % 2 == 0 else 0)


def with_adapters(a0, U, V, nseg, variant='A'):
    """Trunk plus input comparator (at a0 - U, output +U) and output comparator (after b_end, output +U).
    Returns (blocks, in_comparator, out_comparator); delay = nseg + 2 rt including both comparators."""
    B, b_end = trunk(a0, U, V, nseg, variant=variant)
    cin = add(a0, (-U[0], 0, -U[2]))
    cout = add(b_end, U)
    for c in (cin, cout):
        B[c] = comparator(U)
        B[add(c, (0, -1, 0))] = SUPPORT
    return B, cin, cout

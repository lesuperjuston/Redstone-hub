"""Transmission macros: the only moves the router may make.

Each move is a complete, self-contained piece (blocks + supports) grown from an anchor of the same
net. The library ids follow J's V2 plan (section 4). Every macro below must pass qualification in the
simulator (qualify/) before a profile enables it; `MACROS[...]['qualified']` is filled from
qualify/results.json.

Hex (exact 0..15) nodes:
  S = solid pad strongly powered with value v (a comparator points into it). Feeds comparators and dust.
  W = solid pad weakly powered with v (dust points into it). Feeds comparators only.

  H01  S|W -> comparator -> pad            -> S     2 blocks, 1 rt   (V1's chain; turns at every pad)
  H02a S   -> dust -> pad                  -> W     2 blocks, 0 rt   (dust may turn: pad ahead/left/right)
  H02b S   -> dust on top of pad -> pad    -> W     up one level
  H02c S   -> dust beside pad, on a pad    -> W     down one level (the dust's support is the W pad)
  H02 = H02a + H01 gives J's four-block pitch: pad, dust, pad, comparator = 4 blocks per rt.

Digital (0/15) nodes: d = dust with known strength s and heading.
  D01  dust step (same level, up or down one), strength - 1
  D01r repeater (delay 1, straight only) + dust after it, strength back to 15, 1 rt

Pulse rule (F07): routes only ever use delay-1 repeaters unless the net allows longer pulses.
"""
import os
from collections import namedtuple

from .blocks import DOWN, DUST, HORIZ, UP, add, comparator, left, neg, repeater, right

Node = namedtuple('Node', 'kind pos s head')     # kind: 'S', 'W' (hex) or 'd' (digital)
Move = namedtuple('Move', 'macro cells node delay required')

STYLE = {
    'hex': {'pad': 'minecraft:light_blue_concrete', 'support': 'minecraft:light_blue_stained_glass'},
    'dig': {'pad': 'minecraft:lime_concrete', 'support': 'minecraft:lime_stained_glass'},
}

MACROS = {
    'H01': dict(kind='hex', pitch=2, delay=1, doc='comparator + pad'),
    'H01c': dict(kind='hex', pitch=3, delay=2, doc='comparator + comparator + pad (parity change)'),
    'H02a': dict(kind='hex', pitch=2, delay=0, doc='dust + pad (flat, may turn)'),
    'H02b': dict(kind='hex', pitch=2, delay=0, doc='dust on top of S pad, pad one level up'),
    'H02c': dict(kind='hex', pitch=2, delay=0, doc='dust beside S pad, its support pad one level down'),
    'H03': dict(kind='hex', pitch=14, delay=1, block_w=0.3, doc='analog repeater wire: comparator, n x 15-repeater segments, comparator, pad (n+2 rt, 14n+4 along, 2n sideways)'),
    'H03C': dict(kind='hex', pitch=16, delay=2, block_w=0.3, doc='analog repeater wire, alternating segments joined by comparators: no drift, 2 rt per 16 blocks'),
    'D01': dict(kind='dig', pitch=1, delay=0, doc='dust step'),
    'D01r': dict(kind='dig', pitch=2, delay=1, doc='delay-1 repeater + dust'),
    'D03': dict(kind='dig', pitch=2, delay=1, doc='repeater + strong block + dust under it (drop one level)'),
}


FULL_OK = None


def _sup(w, cells, p, style):
    """Support under p: keep an existing full block of a cell, glass, or our own; else a glass support.
    Anything else below (dust, a diode, another net's pad) is claimed with glass, which makes the move
    collide with it: illegal, or a displacement during negotiation."""
    q = add(p, DOWN)
    if q in cells: return
    st = w.state(q)
    if st is None: cells[q] = style['support']; return
    from .blocks import parse, solid, transparent
    from .world import INERT, is_cell
    n = parse(st)[0]; o = w.own(q)
    if is_cell(o) and (solid(n) or transparent(n)): return
    if o == INERT: cells[q] = st; return          # shared glass: listed so the net is counted as a user
    cells[q] = style['support']


def hex_moves(w, node, profile):
    st = STYLE['hex']; p = node.pos; out = []
    heads = HORIZ
    # H01: comparator reads the pad, outputs into a new pad (S)
    if 'H01' in profile:
        for d in heads:
            c, q = add(p, d), add(p, d, 2)
            cells = {c: comparator(d), q: st['pad']}; _sup(w, cells, c, st)
            out.append(Move('H01', cells, Node('S', q, None, d), 1, [(p, c), (c, q)]))
    # H01c: two comparators back to back + pad: odd step (3 blocks, 2 rt). Lattice moves above all
    # keep x+y+z parity, so without this a sink on the other parity could never be reached.
    if 'H01c' in profile:
        for d in heads:
            c1, c2, q = add(p, d), add(p, d, 2), add(p, d, 3)
            cells = {c1: comparator(d), c2: comparator(d), q: st['pad']}; _sup(w, cells, c1, st); _sup(w, cells, c2, st)
            out.append(Move('H01c', cells, Node('S', q, None, d), 2, [(p, c1), (c1, c2), (c2, q)]))
    if node.kind != 'S': return out
    if 'H02a' in profile:
        for d in heads:
            dd = add(p, d)
            for d2 in (d, left(d), right(d)):
                q = add(dd, d2)
                cells = {dd: DUST, q: st['pad']}; _sup(w, cells, dd, st)
                out.append(Move('H02a', cells, Node('W', q, None, d2), 0, [(p, dd), (dd, q)]))
    if 'H02b' in profile:
        dd = add(p, UP)
        for d2 in heads:
            q = add(dd, d2)
            cells = {dd: DUST, q: st['pad']}
            out.append(Move('H02b', cells, Node('W', q, None, d2), 0, [(p, dd), (dd, q)]))
    if 'H02c' in profile:
        for d in heads:
            dd = add(p, d); q = add(dd, DOWN)
            cells = {dd: DUST, q: st['pad']}
            out.append(Move('H02c', cells, Node('W', q, None, d), 0, [(p, dd), (dd, q)]))
    return out


TURN_T = os.environ.get('RS_TURN_T', '0') == '1'


def terminal_moves(w, node, kind, goals):
    """End pieces that power a sink pin directly (the pin already exists, so no new pad after them):
    a comparator (hex/dig) or a lone dust (from an S pad) or a repeater (digital). Only generated when
    a goal is within reach."""
    p = node.pos; out = []
    near = [g for g in goals if abs(g[0] - p[0]) + abs(g[1] - p[1]) + abs(g[2] - p[2]) <= 3]
    if not near: return out
    st = STYLE[kind]
    for d in HORIZ:
        c = add(p, d)
        if kind == 'hex' and node.kind in ('S', 'W'):
            cells = {c: comparator(d)}; _sup(w, cells, c, st)
            out.append(Move('H01t', cells, Node('T', c, None, d), 1, [(p, c)]))
            if node.kind == 'S':
                cells = {c: DUST}; _sup(w, cells, c, st)
                out.append(Move('H02t', cells, Node('T', c, None, d), 0, [(p, c)]))
        if kind == 'dig' and node.kind == 'd' and (node.head == d or TURN_T):   # TURN_T: dust bends into the repeater's rear
            cells = {c: repeater(d, 1)}; _sup(w, cells, c, st)
            out.append(Move('D01t', cells, Node('T', c, None, d), 1, [(p, c)]))
    if kind == 'hex' and node.kind == 'S':
        c = add(p, UP)
        out.append(Move('H02t', {c: DUST}, Node('T', c, None, None), 0, [(p, c)]))
    return out


def dig_moves(w, node, profile, max_delay=1):
    st = STYLE['dig']; p = node.pos; out = []
    if node.s is None: return out
    if 'D01' in profile and node.s > 1:
        for d in HORIZ:
            q = add(p, d)
            cells = {q: DUST}; _sup(w, cells, q, st)
            out.append(Move('D01', cells, Node('d', q, node.s - 1, d), 0, [(p, q)]))
            # same level on a solid pad: needed before a downhill step (dust on glass can't feed down)
            if w.state(add(q, DOWN)) is None:
                cells = {q: DUST, add(q, DOWN): st['pad']}
                out.append(Move('D01', cells, Node('d', q, node.s - 1, d), 0, [(p, q)]))
            # up one level: the support of the new dust is a solid pad so the step can also run downhill
            qu = add(q, UP)
            cells = {qu: DUST, q: st['pad']}
            out.append(Move('D01', cells, Node('d', qu, node.s - 1, d), 0, [(p, qu)]))
            qd = add(q, DOWN)
            cells = {qd: DUST}; _sup(w, cells, qd, st)
            out.append(Move('D01', cells, Node('d', qd, node.s - 1, d), 0, [(p, qd)]))
            if w.state(add(qd, DOWN)) is None:     # landing on a pad so the staircase can keep descending
                cells = {qd: DUST, add(qd, DOWN): st['pad']}
                out.append(Move('D01', cells, Node('d', qd, node.s - 1, d), 0, [(p, qd)]))
    # D03 drop: repeater -> solid block (strongly powered) -> dust directly under that block, one level
    # down (V1 dig3 piece). Avoids the downhill-dust rule, so it can descend beside crowded layers.
    if 'D03' in profile and node.head is not None:
        d = node.head
        r, b = add(p, d), add(p, d, 2); q = add(b, DOWN)
        cells = {r: repeater(d, 1), b: st['pad'], q: DUST}; _sup(w, cells, r, st); _sup(w, cells, q, st)
        out.append(Move('D03', cells, Node('d', q, 15, d), 1, [(p, r), (r, b), (b, q)]))
    if 'D01r' in profile and node.head is not None:
        d = node.head
        r, q = add(p, d), add(p, d, 2)
        for dl in range(1, max_delay + 1):     # longer delays only for timing alignment, within the pulse rule
            cells = {r: repeater(d, dl), q: DUST}; _sup(w, cells, r, st); _sup(w, cells, q, st)
            out.append(Move('D01r', cells, Node('d', q, 15, d), dl, [(p, r), (r, q)]))
    return out


def dig_starts(w, src, profile):
    """First moves from a digital source block (strongly powered cell output)."""
    st = STYLE['dig']; out = []
    for d in HORIZ:
        q = add(src, d)
        cells = {q: DUST}; _sup(w, cells, q, st)
        out.append(Move('D01', cells, Node('d', q, 15, d), 0, [(src, q)]))
        r, q2 = add(src, d), add(src, d, 2)
        cells = {r: repeater(d, 1), q2: DUST}; _sup(w, cells, r, st); _sup(w, cells, q2, st)
        out.append(Move('D01r', cells, Node('d', q2, 15, d), 1, [(src, r), (r, q2)]))
    q = add(src, UP)
    out.append(Move('D01', {q: DUST}, Node('d', q, 15, None), 0, [(src, q)]))
    return out


def h03_moves(w, node, profile, goals, max_seg=8):
    """H03 trunks from a hex pad: comparator -> n ARW segments -> comparator -> S pad. Variants:
    H03 (A, drifts 2 sideways per segment, 1 rt per 14 blocks) and H03C (alternating segments with a
    comparator junction, no net drift, 2 rt per 16 blocks). Only offered in a direction where some goal
    lies at least one full trunk ahead (long straight runs)."""
    from .h03 import VARIANTS, trunk
    if node.kind not in ('S', 'W'): return []
    vs = [(m, v) for m, v in (('H03', 'A'), ('H03C', 'C')) if m in profile]
    if not vs: return []
    st = STYLE['hex']; p = node.pos; out = []
    for d in HORIZ:
        ahead = max(((g[0] - p[0]) * d[0] + (g[2] - p[2]) * d[2]) for g in goals)
        for macro, var in vs:
            along, _, rt, _ = VARIANTS[var]
            n_max = min(max_seg, (ahead - 4) // along)
            for V in (left(d), right(d)):
                for n in range(1, n_max + 1):
                    if var == 'C' and n == 1 and 'H03' in profile and V == right(d): continue   # same as A n=1
                    c1, a0 = add(p, d), add(p, d, 2)
                    try:
                        cells, b_end = trunk(a0, d, V, n, variant=var)
                    except ValueError:
                        continue
                    c2 = add(b_end, d); q = add(c2, d)
                    cells[c1] = comparator(d); cells[c2] = comparator(d); cells[q] = st['pad']
                    _sup(w, cells, c1, st); _sup(w, cells, c2, st)
                    delay = rt * n - (1 if var == 'C' else 0) + 2
                    out.append(Move(macro, cells, Node('S', q, None, d), delay, [(p, c1), (c1, a0), (b_end, c2), (c2, q)]))
    return out

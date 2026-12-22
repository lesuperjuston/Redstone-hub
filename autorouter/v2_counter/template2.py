"""Full hand-laid hub-input template (V2, J 12-22; coordinator go-ahead 12-22 17:01Z for this option):
the hub crossbar (crossbar.py) + the controller and the flags cell at fixed offsets beside it, with their
8 control wires laid by this script instead of the router.

  * The controller (5 gate outputs) sits west of the crossbar, the flags cell (FA FD ZC) east of it.
    Both get straight output stubs (cells.OUT_STUB) so all their outputs leave one edge.
  * The crossbar's entry rows are assigned in the same z order as the stub ends, so every wire is a
    non-crossing L: climb in its own row to level L, flat toward the crossbar, one jog in z at its own
    column, flat to its entry row, step down to y7, repeater into the entry pin. Repeaters are added on
    straight runs whenever the signal would run out. Levels are searched (7/9/11) under a world-model lint.

  OUT_STUBS=1 RISER=stub python3 -I autorouter/v2_counter/template2.py -> out/template2.pkl / .json
"""
import itertools
import json
import os
import pickle
import sys

os.environ.setdefault('OUT_STUBS', '1'); os.environ.setdefault('RISER', 'stub')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import crossbar as XB  # noqa: E402
from cells import PIN, build_cells  # noqa: E402
from rsroute.place import CellSpec, Port, rot_state, rot_xz  # noqa: E402

OUT = os.path.join(HERE, 'out')
W_ = 'minecraft:redstone_wire'
FAC = {(0, -1): 'north', (0, 1): 'south', (1, 0): 'east', (-1, 0): 'west'}
GATE = ('nadd', 'nsub', 'ndbl', 'nhalf', 'nw')
FLAGS = ('FA', 'FD', 'ZC')
WEST_ROWS = (-26, -24, -22, -20, -18)        # ascending z
EAST_ROWS = (-20, -18, -16)
ENTRY_Y = 7


def place_cell(c, ox, oz, k):
    return {c.world_pos(q, ox, oz, k): rot_state(st, k) for q, st in c.blocks.items()}


def wire(S, o, L, xj, zt, xe, ys):
    """cells (in order) from stub end S (exclusive) to the dust just before the entry repeater.
    o: flow direction along x (+1 / -1); xj: jog column; xe: x of the last dust (entry - 2*o)."""
    path = []
    x, y, z = S
    K = L - ys
    if K < 0: return None
    x += o; path.append((x, y, z))
    for j in range(K):
        x += o; y += 1; path.append((x, y, z))
    xd = xe - o * (L - ENTRY_Y)                 # descent starts after this x
    if (xj - x) * o < 0 or (xd - xj) * o < 0: return None
    while x != xj: x += o; path.append((x, y, z))
    dz = 1 if zt > z else -1
    while z != zt: z += dz; path.append((x, y, z))
    while x != xd: x += o; path.append((x, y, z))
    while y > ENTRY_Y: x += o; y -= 1; path.append((x, y, z))
    assert (x, y, z) == (xe, ENTRY_Y, zt), ((x, y, z), (xe, ENTRY_Y, zt))
    return path


def lay(path, entry_rep, o):
    """blocks for a path: dust + repeaters where strength would run out + supports; strength left at the end"""
    st = {}
    s = 15
    for i, q in enumerate(path):
        prev = path[i - 1] if i else None
        nxt = path[i + 1] if i + 1 < len(path) else entry_rep
        s -= 1 if i else 0
        straight = prev is not None and prev[1] == q[1] == nxt[1] and \
            (q[0] - prev[0], q[2] - prev[2]) == (nxt[0] - q[0], nxt[2] - q[2])
        if s <= 2 and straight:
            d = (prev[0] - q[0], prev[2] - q[2])
            st[q] = 'minecraft:repeater[delay=1,facing=%s]' % FAC[d]
            s = 15 + 1                       # the next dust gets 15
            continue
        if s < 1: return None, 0
        st[q] = W_
    d = (-o, 0)
    st[entry_rep] = 'minecraft:repeater[delay=1,facing=%s]' % FAC[d]
    if s < 1: return None, 0
    for q in list(st):
        u = (q[0], q[1] - 1, q[2])
        if u not in st: st[u] = PIN
    reps = sum('repeater' in v for v in st.values())
    return st, reps


def jog_columns(starts, targets, o, c0):
    """non-crossing jog columns from the source side (see module doc): returns {net: column x}"""
    down = sorted([n for n in starts if targets[n] < starts[n][2]], key=lambda n: starts[n][2])
    up = sorted([n for n in starts if targets[n] > starts[n][2]], key=lambda n: -starts[n][2])
    flat = [n for n in starts if targets[n] == starts[n][2]]
    cols = {}
    for grp in (down, up):
        for i, n in enumerate(grp): cols[n] = c0 + o * 2 * i
    for n in flat: cols[n] = c0
    return cols


def lint(B, own, allow):
    from rsroute.world import World
    W = World(); W.blocks = dict(B)
    bad = []
    for a in B:
        for q, h in W.edges_from(a):
            if q not in B or h.endswith('?'): continue
            oa, oq = own[a], own[q]
            if oa == oq or (a, q) in allow: continue
            if oq in ('hL', 'hH') and oa in GATE + FLAGS: continue        # crossbar rung repeater into its hub pin
            if h in ('weak',) and B.get(q) == PIN and not any(hh in ('rear', 'torch', 'lamp') for _, hh in W.edges_from(q)):
                continue
            bad.append((a, oa, q, oq, h))
    return bad


def build(log=print):
    cells, where, ents = build_cells()
    ctrl, kc = cells['ctrl'], cells['k']
    # --- fixed offsets (see module doc): controller west (local +z -> east, k=3), flags east (local +z -> west, k=1)
    LMAX, NG, NF = int(os.environ.get('T2_LMAX', 9)), len(GATE), len(FLAGS)
    xe_w, xe_e = -11, 23                          # last dust before the entry repeaters (entries at -9 / 21)
    Xc = xe_w - (LMAX - ENTRY_Y) - 2 * NG - (LMAX - 3) - 2
    Xk = xe_e + (LMAX - ENTRY_Y) + 2 * NF + (LMAX - 3) + 2
    cpos = (Xc - max(q[2] for q in ctrl.blocks), -10, 3)
    kpos = (Xk + max(q[2] for q in kc.blocks), -23, 1)
    # hmm: stub ends are the cells' max-z blocks; check
    ends = {g: ctrl.world_pos(ctrl.ports[g].pos, *cpos) for g in GATE}
    ends.update({f: kc.world_pos(kc.ports[f].pos, *kpos) for f in FLAGS})
    assert all(ends[g][0] == Xc for g in GATE), {g: ends[g] for g in GATE}
    assert all(ends[f][0] == Xk for f in FLAGS), {f: ends[f] for f in FLAGS}
    # --- entry rows in the stub order
    gw = sorted(GATE, key=lambda g: ends[g][2]); fe = sorted(FLAGS, key=lambda f: ends[f][2])
    taps = {g: ('w', r) for g, r in zip(gw, WEST_ROWS)}
    taps.update({f: ('e', r) for f, r in zip(fe, EAST_ROWS)})
    XB.TAPS = taps
    xcell, xents, xown, xrep = XB.build()
    bad = XB.lint(xcell, xown)
    if bad: return None, dict(error='crossbar lint', bad=[str(b) for b in bad[:5]], taps=taps)
    B, own = dict(xcell.blocks), dict(xown)
    for q, st in place_cell(ctrl, *cpos).items():
        if q in B: return None, dict(error='ctrl overlaps', at=q)
        B[q] = st; own[q] = 'ctrl'
    for q, st in place_cell(kc, *kpos).items():
        if q in B: return None, dict(error='k overlaps', at=q)
        B[q] = st; own[q] = 'k'
    entries = {n: xcell.ports[n].pos for n in GATE + FLAGS}
    best = None
    ALLOW = set()
    for side, nets, o, xe, X0 in (('w', GATE, 1, xe_w, Xc), ('e', FLAGS, -1, xe_e, Xk)):
        starts = {n: ends[n] for n in nets}
        targets = {n: entries[n][2] for n in nets}
        c0 = X0 + o * ((LMAX - 3) + 2)
        cols = jog_columns(starts, targets, o, c0)
        done = None
        for Ls in itertools.product(tuple(range(7, LMAX + 1, 2)), repeat=len(nets)):
            BB, oo, allow, info = dict(B), dict(own), set(ALLOW), {}
            ok = True
            for n, L in zip(nets, Ls):
                p = wire(starts[n], o, L, cols[n], targets[n], xe, starts[n][1])
                if p is None: ok = False; break
                rep_at = (xe + o, ENTRY_Y, targets[n])
                st, reps = lay(p, rep_at, o)
                if st is None or any(q in BB for q in st): ok = False; break
                for q, v in st.items(): BB[q] = v; oo[q] = n
                allow.add((starts[n], p[0])); allow.add((rep_at, entries[n]))
                info[n] = dict(level=L, length=len(p), repeaters=reps)
            if not ok:
                if os.environ.get('T2_DEBUG'): log('combo', Ls, 'fail at', n, 'path' if p is None else ('lay' if st is None else 'overlap ' + str([(q, oo.get(q)) for q in st if q in BB][:3])))
                continue
            bad = lint(BB, oo, allow)
            if bad:
                if os.environ.get('T2_DEBUG'): log('combo', Ls, 'lint', bad[:3])
                continue
            done = (BB, oo, info); ALLOW |= allow; break
        if done is None: return None, dict(error='no wiring on side ' + side, taps=taps)
        B, own = done[0], done[1]
        best = {**(best or {}), **done[2]}
    # --- freeze as one cell: every external port of the members
    ports = {}
    for nm, p in xcell.ports.items():
        if nm in GATE + FLAGS: continue
        ports['xb.' + nm] = Port('xb.' + nm, p.pos, p.role, p.kind)
    for m, c, pos in (('ctrl', ctrl, cpos), ('k', kc, kpos)):
        for nm, p in c.ports.items():
            if (m == 'ctrl' and nm in GATE) or (m == 'k' and nm in FLAGS): continue
            P = Port(f'{m}.{nm}', c.world_pos(p.pos, *pos), p.role, p.kind)
            if getattr(p, 'strong', False): P.strong = True
            ports[P.name] = P
    probes = dict(xcell.probes)
    for m, c, pos in (('ctrl', ctrl, cpos), ('k', kc, kpos)):
        for k_, v in c.probes.items(): probes[k_] = c.world_pos(v, *pos)
    cents = dict(xents)
    for m, c, pos in (('ctrl', ctrl, cpos), ('k', kc, kpos)):
        for q, v in ents.get(m, {}).items(): cents[c.world_pos(q, *pos)] = v
    cell = CellSpec('core', B, ports, probes)
    rep = dict(taps=taps, wires=best, ctrl_pos=cpos, k_pos=kpos, box=cell.box, blocks=len(B),
               entries=entries, stub_ends=ends)
    return (cell, cents, own), rep


if __name__ == '__main__':
    res, rep = build()
    print(json.dumps(rep, default=str), flush=True)
    if res is not None:
        cell, cents, own = res
        pickle.dump(dict(cell=cell, ents=cents, own=own, report=rep), open(os.path.join(OUT, 'template2.pkl'), 'wb'))
        json.dump(rep, open(os.path.join(OUT, 'template2.json'), 'w'), indent=1, default=str)

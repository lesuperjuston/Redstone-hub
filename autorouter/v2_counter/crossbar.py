"""Hand-laid hub-input template (V2, J's choice 12-22: fixed template; hub input face redesigned).

Layout (template frame = hL's hub2 frame, hubface.py):
  * hL: the redesigned hub (header of 8 pins at y5, z = -14, x = -2, 0, ... 12, north side).
  * hH: the same cell mirrored in z, so its header faces hL's across a gap (pins at z = ZH).
  * 8 rungs: straight dust at y5 from a repeater into each hL pin (z = -15) to a repeater into the
    matching hH pin (z = ZH + 1). Both hubs get the same control signal.
  * Each rung is fed once, in its middle, by a fixed side stair: entry PIN (strong sink, y7) -> flat dust
    at y7 over the rungs in between (each support sits right on the crossed rung, so no diagonal links)
    -> repeater -> dust -> one step down -> the rung. Rungs 0-3 are fed from the west, 4-7 from the east,
    one z row per rung pair. The router only has to reach 8 separate entry pins on two sides.

  python3 -I autorouter/v2_counter/crossbar.py   -> out/crossbar.pkl (CellSpec 'xb' + entities), out/crossbar.json
"""
import json
import os
import pickle
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from cells import PIN, load_type  # noqa: E402
from rsroute.place import CellSpec, Port  # noqa: E402

OUT = os.path.join(HERE, 'out')
W_ = 'minecraft:redstone_wire'
SUP = PIN
REP = 'minecraft:repeater[delay=1,facing=%s]'     # MC 'facing' names the input side
ORDER = ('FA', 'nhalf', 'nadd', 'nsub', 'FD', 'ndbl', 'nw', 'ZC')
ROWS = (-18, -20, -22, -24)          # tap rows (z) for rung pairs (0,4), (1,5), (2,6), (3,7)
# which side feeds each rung, and in which row. Default: rungs 0-3 west, 4-7 east.
# XB_GATE_WEST=1: the 5 controller gate wires all enter on the west (one bundle), the 3 flags on the east.
if os.environ.get('XB_GATE_WEST') == '1':
    TAPS = {'nhalf': ('w', -18), 'nadd': ('w', -20), 'nsub': ('w', -22), 'ndbl': ('w', -24), 'nw': ('w', -26),
            'FA': ('w', -16), 'FD': ('e', -18), 'ZC': ('e', -20)}
else:
    TAPS = {nm: ('w' if i < 4 else 'e', ROWS[i % 4]) for i, nm in enumerate(('FA', 'nhalf', 'nadd', 'nsub', 'FD', 'ndbl', 'nw', 'ZC'))}
ZH = -29                             # hH header z (hL header is at -14)
Y = 5                                # rung level
YT = 7                               # tap level
X_W, X_E = -9, 21                    # entry pins


def mirror_state(st):
    """mirror in z: north <-> south in facing values and in north/south property keys"""
    if '[' not in st: return st
    name, props = st[:-1].split('[', 1)
    out = []
    for kv in props.split(','):
        k, v = kv.split('=')
        if k == 'facing': v = {'north': 'south', 'south': 'north'}.get(v, v)
        k = {'north': 'south', 'south': 'north'}.get(k, k)
        out.append(f'{k}={v}')
    return name + '[' + ','.join(sorted(out)) + ']'


def mz(q, c):
    """mirror point q in z about the plane z = c / 2"""
    return (q[0], q[1], c - q[2])


C_MIRROR = ZH - 14                   # hL z -> hH z: z' = C_MIRROR - z (header -14 -> ZH)


def build():
    d = pickle.load(open(os.path.join(OUT, 'hubface.pkl'), 'rb'))
    hub = d['cell']
    _, _, ents = load_type('hub')
    xs = {nm: hub.ports[nm].pos[0] for nm in ORDER}
    assert [xs[nm] for nm in ORDER] == sorted(xs.values()) and all(hub.ports[nm].pos[1] == Y and hub.ports[nm].pos[2] == -14 for nm in ORDER)
    B, own = {}, {}

    def put(q, st, who):
        if q in B and B[q] != st: raise ValueError(('clash', q, B[q], st, who, own[q]))
        B[q] = st; own[q] = who

    for q, st in hub.blocks.items(): put(q, st, 'hL')
    for q, st in hub.blocks.items(): put(mz(q, C_MIRROR), mirror_state(st), 'hH')
    entities = {q: e for q, e in ents.items()}
    entities.update({mz(q, C_MIRROR): e for q, e in ents.items()})
    # rungs
    for nm in ORDER:
        x = xs[nm]
        put((x, Y, -15), REP % 'north', nm); put((x, Y - 1, -15), SUP, nm)          # -> hL pin (south of it)
        put((x, Y, ZH + 1), REP % 'south', nm); put((x, Y - 1, ZH + 1), SUP, nm)    # -> hH pin
        for z in range(ZH + 2, -15):
            put((x, Y, z), W_, nm); put((x, Y - 1, z), SUP, nm)
    # taps
    entries, tap_rt = {}, {}
    for i, nm in enumerate(ORDER):
        side, row = TAPS[nm]
        x = xs[nm]
        s = -1 if side == 'w' else 1                   # stair goes out to the west (-1) or east (+1)
        put((x + s, Y + 1, row), W_, nm); put((x + s, Y, row), SUP, nm)              # step down onto the rung
        put((x + 2 * s, YT, row), W_, nm); put((x + 2 * s, YT - 1, row), SUP, nm)
        put((x + 3 * s, YT, row), REP % ('west' if s < 0 else 'east'), nm); put((x + 3 * s, YT - 1, row), SUP, nm)
        xe = X_W if s < 0 else X_E
        for xx in range(x + 4 * s, xe, s):
            # signal flows from the entry toward the rung: refresh every 14 blocks of dust
            far = abs(xe - xx)
            st_ = (REP % ('west' if s < 0 else 'east')) if far % 14 == 0 and abs(xx - (x + 3 * s)) > 1 else W_
            put((xx, YT, row), st_, nm); put((xx, YT - 1, row), SUP, nm)
        put((xe, YT, row), PIN, nm)
        entries[nm] = (xe, YT, row)
        tap_rt[nm] = 2                                  # stair repeater + rung end repeater
    ports = {}
    for nm in ORDER:
        ports[nm] = Port(nm, entries[nm], 'in', 'dig'); ports[nm].strong = True
    for h, f in (('hL', lambda q: q), ('hH', lambda q: mz(q, C_MIRROR))):
        for nm in ('a', 'd', 'h', 's', 'Q'):
            p = hub.ports[nm]
            ports[f'{h}.{nm}'] = Port(f'{h}.{nm}', f(p.pos), p.role, p.kind)
    probes = {}
    for k, v in hub.probes.items():
        probes[k] = v; probes['hH.' + k.split('.', 1)[1]] = mz(v, C_MIRROR)
    cell = CellSpec('xb', B, ports, probes)
    rep = dict(entries=entries, taps=TAPS, zh=ZH, box=cell.box, blocks=len(B), feed_rt_extra=tap_rt)
    return cell, entities, own, rep


def lint(cell, own):
    """world-model check: every electrical edge between blocks of different owners must be a hub pin feed"""
    from rsroute.world import World
    W = World(); W.blocks = dict(cell.blocks)
    bad = []
    for a in cell.blocks:
        for q, h in W.edges_from(a):
            if q not in cell.blocks or h.endswith('?'): continue
            oa, oq = own[a], own[q]
            if oa == oq: continue
            if oa in ORDER and oq in ('hL', 'hH'): continue        # rung repeater into the hub pin
            if h in ('weak', 'weak?') and cell.blocks.get(q) == PIN: continue
            bad.append((a, oa, q, oq, h))
    return bad


if __name__ == '__main__':
    cell, ents, own, rep = build()
    bad = lint(cell, own)
    rep['lint'] = [str(b) for b in bad]
    print(json.dumps(rep, default=str), flush=True)
    nm = os.environ.get('XB_NAME', 'crossbar')
    pickle.dump(dict(cell=cell, ents=ents, own=own, report=rep), open(os.path.join(OUT, nm + '.pkl'), 'wb'))
    json.dump(rep, open(os.path.join(OUT, nm + '.json'), 'w'), indent=1, default=str)

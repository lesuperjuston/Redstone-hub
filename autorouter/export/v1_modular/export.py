"""Modular export of the frozen V1 hex counter (J authorised 2026-12-20).

Every functional cell of V1 is rebuilt from its own tested bench script (the same exec that V1's
assembler used), at local coordinates, with test sources removed and its inputs left as routing
endpoints. Each instance is then checked block for block against the frozen V1 machine (v1.pkl), so
the exported cells are exactly what V1 runs. Interconnect (routed wires, stairs, retiming repeaters)
is left out and described in a machine-readable netlist instead.

  python3 -I autorouter/export/v1_modular/export.py          # writes out/ (cells, netlist, assembly)

Runs in a scratch copy of the frozen tree (V1 scripts write next to themselves): nothing under
builds/hex_counter is touched. Needs /tmp/lra (or the vendored HEX004, staged by freeze.scratch()).
"""
import json
import os
import pickle
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(HERE, 'out')
sys.path.insert(0, os.path.join(ROOT, 'autorouter', 'bench', 'v1'))
import freeze  # noqa: E402

# V1 final build parameters (benchmark rebuild command, LAYOUT=1)
CX, CZ = 24, -40
ENV = {'A_DELAY': '1', 'SETTLE_N': '62', 'SETTLE_SET': '1', 'SETTLE_E': '13'}
DB = (30, 30)

# instance tag -> (cell, origin, title)
INSTANCES = {
    'hL.': ('hub', (0, 0), 'Low-digit hub (clamp, op gates, max merge, hex latch)'),
    'hH.': ('hub', (60, 0), 'High-digit hub (same cell as hL)'),
    'a.': ('addl', (-34, 30), 'Low ADD candidate + carry'),
    's.': ('subl', (-6, 30), 'Low SUB candidate + borrow'),
    'd.': ('dbll', DB, 'Low DOUBLE candidate + cD'),
    'g.': ('highc', (56, 30), 'High-digit ADD/SUB/DOUBLE candidates'),
    'f.': ('halfc', (-8, 62), 'HALF candidates (both digits)'),
    'c.': ('carry', (92, 30), 'Carry/borrow flags cA, NcA, bS, NB'),
    'k.': ('flags2', (112, 30), 'Static clamp flags FA, FD, ZC'),
    'ctl.': ('ctrl', (CX, CZ), 'Controller: edge detect, op latches, reject, write pulse, BUSY'),
    'st.': ('settle', (CX + 10, CZ + 12), 'Settle hold (BUSY extender)'),
}

# V1 net map (asm/dp.py + asm/final.py)
HEX_OUTS = {'a.out': 'hL.a', 's.out': 'hL.s', 'd.out': 'hL.d', 'f.outL': 'hL.h',
            'g.add': 'hH.a', 'g.sub': 'hH.s', 'g.dbl': 'hH.d', 'f.outH': 'hH.h'}
DIG_SRC = {'cA': 'c.cA', 'NcA': 'c.NcA', 'bS': 'c.bS', 'NB': 'c.NB', 'FA': 'k.FA', 'FD': 'k.FD', 'ZC': 'k.ZC',
           'cD': 'd.cD', 'NcD': 'd.NcD'}
DIG_ALIAS = {'ncA': 'NcA', 'cDin': 'cD'}
OPEN_GATES = {'a.nadd', 's.nsub', 'd.ndbl', 'f.nhalf', 'f.nhalf2'}   # in-cell gates left open in V1
CTRL_NETS = {'nadd': (CX + 2, CZ + 11), 'nsub': (CX + 6, CZ + 11), 'ndbl': (CX + 18, CZ + 11),
             'nhalf': (CX + 22, CZ + 11), 'nw': (CX + 11, CZ + 15)}


def glue(a):
    """Fixed hand wiring that V1's final.py placed around the controller (not routed): output source
    blocks, BUSY/SETTLING lamps, BLK-row feeds and the RESET-priority lines on y1."""
    for lane in (2, 6, 18, 22): a.blk(CX + lane, CZ + 11)
    a.blk(CX + 11, CZ + 15)
    a.lamp(CX + 15, CZ + 16, name='SETTLING')
    a.rep(CX + 10, CZ + 2, 'n'); a.lamp(CX + 10, CZ + 1, name='BUSY')
    a.rep(CX + 10, CZ - 1, 's')
    a.rep(CX + 10, CZ - 3, 'n')
    for x in range(10, 27): (a.rep(CX + x, CZ - 4, 'e') if x == 18 else a.dust(CX + x, CZ - 4))
    a.dust(CX + 26, CZ - 3); a.dust(CX + 26, CZ - 2); a.rep(CX + 26, CZ - 1, 's')
    for lane in (2, 6, 18, 22): a.rep(CX + lane + 1, CZ + 11, 'w')
    a.dust(CX + 25, CZ + 10); a.dust(CX + 24, CZ + 10); a.dust(CX + 24, CZ + 11)
    a.rep(CX + 24, CZ + 12, 's'); a.blk(CX + 24, CZ + 13)
    a.rep(CX + 23, CZ + 13, 'w')
    for c in ((22, 13), (21, 13), (20, 13), (20, 12), (20, 11)): a.dust(CX + c[0], CZ + c[1])


def nroot(a, x, z):
    """N input stage (asm/dp.py nroot): wool -> comparator -> y1 root, stair to a y3 root."""
    a.put(x - 1, 1, z, 'white_wool'); a.probe('n', x - 1, 1, z); a.cmp(x, z, 'e', mode='compare'); a.blk(x + 1, z)
    a.dust(x + 1, z, y=2); a.cmp(x + 2, z, 'e', mode='compare', y=2); a.blk(x + 3, z, y=2)
    a.dust(x + 3, z, y=3); a.cmp(x + 4, z, 'e', mode='compare', y=3); a.blk(x + 5, z, y=3)
    a.blk(x + 4, z, y=2)
    return (x + 1, z), (x + 5, z)


def cell_doc(m):
    L = ['# V1 cell `%s`: %s' % (m['cell'], m['title']), '',
         'Size %d x %d x %d (x, y, z) including input spots, %d blocks. Local coordinates are the .schem frame (min corner of '
         'the cell blocks = 0,0,0); the cell layer is y=%d. Input spots can lie just outside the schematic box.'
         % (*m['size'], m['blocks'], m['cell_layer_y']), '',
         'Instances in V1: ' + ', '.join('`%s` at %s' % (i['tag'], tuple(i['v1_origin'])) for i in m['instances']), '',
         '## Files', '',
         '- `%s.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).' % m['cell'],
         '- `interface.json`: the same table, machine-readable.']
    if m['cell'] not in ('nroot',):
        L.append('- `bench_%s.*`: the tested bench (schematic with test sources, probes, the script that built it, '
                 'and its sim test `bench_run_%s.mjs`).' % (m['cell'], m['cell']))
    L += ['', '## Ports', '', '| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |', '|---|---|---|---|---|---|']
    for p in m['ports']:
        L.append('| %s | %s | %s | %s | %s | %s |' % (p['name'], p['dir'], p['type'], tuple(p['pos']),
                                                    ''.join(p.get('open_faces', [])) or '-', p.get('v1', p['role'])))
    L += ['', '## Timing', '']
    for k, v in m.get('timing', {}).items(): L.append('- %s: %s' % (k, v))
    L += ['', '## Electrical rules', '',
          '- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator '
          'output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.',
          '- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.',
          '- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs '
          'with a comparator; never put dust next to a hex output block unless it is the intended wire.',
          '- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.']
    if m['special_states']:
        L += ['', '## Initial states to keep', '']
        for k, v in m['special_states'].items(): L.append('- (%s): `%s`' % (k, v.replace('minecraft:', '')))
    return '\n'.join(L) + '\n'


def collect(builder_fn, Asm):
    a = Asm('x'); builder_fn(a)
    return a


def main():
    os.environ.update(ENV)
    t = freeze.scratch()
    asm = os.path.join(t, 'builds/hex_counter/asm')
    sys.path[:0] = [asm, os.path.dirname(asm), os.path.join(t, 'baseline/rs_v1')]
    os.environ.pop('HUB_TESTQ', None)
    from cells import Asm, place  # noqa: E402
    from schem import Schematic, parse_state  # noqa: E402
    v1, r, fail = pickle.load(open(os.path.join(asm, 'v1.pkl'), 'rb'))
    V = v1.s.blocks
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, 'cells'))

    built = {}
    for tag, (cell, (ox, oz), title) in INSTANCES.items():
        def fn(a, cell=cell, tag=tag, ox=ox, oz=oz):
            place(a, cell, tag if tag != 'ctl.' else '', ox, oz)
            if cell == 'dbll':      # NcD source added in dp.py: torch -> repeater -> block
                a.rep(DB[0] + 6, DB[1] + 12, 's'); a.blk(DB[0] + 6, DB[1] + 13)
                a.probe('d.NcD', DB[0] + 6, 1, DB[1] + 13)
            if cell == 'ctrl': glue(a)
        built[tag] = collect(fn, Asm)
    nr = Asm('x'); n1, n3 = nroot(nr, -56, 46); built['n.'] = nr
    INSTANCES['n.'] = ('nroot', (-56, 46), 'N input stage (hex wire in, y1 + y3 roots)')

    # ---- check every instance against V1
    report = {}
    union = {}
    for tag, a in built.items():
        diff = []
        for k, st in a.s.blocks.items():
            if V.get(k) != st: diff.append((k, st, V.get(k)))
            union[k] = st
        report[tag] = {'blocks': len(a.s.blocks), 'mismatch': len(diff), 'examples': [list(map(str, d)) for d in diff[:5]]}
    seen, clash = {}, []
    for tag, a in built.items():
        for k in a.s.blocks:
            if k in seen: clash.append((seen[k], tag, list(k), a.s.blocks[k]))
            seen[k] = tag

    # ---- cell types: local coordinates relative to the instance origin (first instance of the type)
    def kind_of(tag, name):
        base = name[len(tag):] if name.startswith(tag) else name
        return base

    types = {}
    for tag, (cell, (ox, oz), title) in INSTANCES.items():
        a = built[tag]
        pts = list(a.s.blocks) + [(x, 1, z) for x, z in list(a.hex.values()) + list(a.dig.values())]
        xs = [k[0] for k in pts]; ys = [k[1] for k in pts]; zs = [k[2] for k in pts]
        box = (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))
        bx = [k for k in a.s.blocks]
        org = (min(k[0] for k in bx), min(k[1] for k in bx), min(k[2] for k in bx))   # = the .schem frame
        loc = lambda p, org=org: [p[0] - org[0], p[1] - org[1], p[2] - org[2]]
        ports = []
        occupied = {(k[0], k[2]) for k in a.s.blocks if k[1] == 1}
        def faces(x, z):
            return [d for d, (dx, dz) in {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}.items()
                    if (x + dx, z + dz) not in occupied]
        if cell == 'nroot':
            ports.append({'name': 'n_in', 'dir': 'in', 'type': 'hex', 'pos': loc((-57, 1, 46)),
                          'role': 'external N input (test wool in V1)'})
            ports.append({'name': 'n1', 'dir': 'out', 'type': 'hex', 'pos': loc((n1[0], 1, n1[1])), 'role': 'y1 root'})
            ports.append({'name': 'n3', 'dir': 'out', 'type': 'hex', 'pos': loc((n3[0], 3, n3[1])), 'role': 'y3 root'})
        for nm, (x, z) in sorted(a.hex.items()):
            b = kind_of(tag, nm)
            ports.append({'name': b, 'dir': 'in', 'type': 'hex', 'pos': loc((x, 1, z)), 'open_faces': faces(x, z),
                          'role': 'empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it'})
        for nm, (x, z) in sorted(a.dig.items()):
            b = kind_of(tag if tag != 'ctl.' else '', nm)
            full = (tag if tag != 'ctl.' else '') + b
            p = {'name': b, 'dir': 'in', 'type': 'digital', 'pos': loc((x, 1, z)), 'open_faces': faces(x, z),
                 'role': 'empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on'}
            if full in OPEN_GATES: p['v1'] = 'unused in V1 (gate held open, gating happens in the hubs)'
            ports.append(p)
        outs = [k for k in list(HEX_OUTS) if k.startswith(tag)] + \
               [v for v in DIG_SRC.values() if v.startswith(tag)] + (['hL.Q'] if tag == 'hL.' else []) + \
               (['hH.Q'] if tag == 'hH.' else [])
        for k in outs:
            x, y, z = a.probes[k]
            ports.append({'name': k[len(tag):], 'dir': 'out', 'type': 'hex' if k in HEX_OUTS or k.endswith('Q') else 'digital',
                          'pos': loc((x, y, z)), 'role': 'strongly powered output block'})
        if cell == 'ctrl':
            for g, (x, z) in CTRL_NETS.items():
                ports.append({'name': g, 'dir': 'out', 'type': 'digital', 'pos': loc((x, 1, z)),
                              'role': '15 = gate closed / write idle (active low)'})
            for op in ('add', 'sub', 'dbl', 'half', 'rst'):
                x, y, z = a.probes['in_' + op]
                ports.append({'name': 'in_' + op, 'dir': 'in', 'type': 'user', 'pos': loc((x, y, z)),
                              'role': 'press input (wall lever / button), rising edge'})
            for lamp in ('BUSY', 'SETTLING'):
                ports.append({'name': lamp, 'dir': 'out', 'type': 'lamp', 'pos': loc(a.probes[lamp]), 'role': 'status lamp'})
            ports.append({'name': 'blk_in', 'dir': 'in', 'type': 'digital', 'pos': loc((CX + 10, 1, CZ - 2)),
                          'role': 'BLK-row feed point (settle net sink)'})
            ports.append({'name': 'rx', 'dir': 'out', 'type': 'digital', 'pos': loc((CX + 24, 1, CZ + 13)),
                          'role': 'RESET-priority source S2 (routed to the add/sub NA lanes)'})
            for x in (4, 8):
                ports.append({'name': 'rx_in%d' % x, 'dir': 'in', 'type': 'digital', 'pos': loc((CX + x, 1, CZ + 11)),
                              'role': 'RESET-priority sink next to an NA lane source'})
        if cell == 'settle':
            ports.append({'name': 'S', 'dir': 'in', 'type': 'digital', 'pos': loc(a.probes['st.S']),
                          'role': 'the controller nw source block itself (shared block: settle sits on the controller)'})
            ports.append({'name': 'OUT', 'dir': 'out', 'type': 'digital', 'pos': loc(a.probes['st.OUT']),
                          'role': 'OUTB: high while holding (routed to the controller BLK row in V1)'})
        init = {', '.join(map(str, loc(k))): st for k, st in a.s.blocks.items()
                if any(s in st for s in ('lit=', 'powered=true', 'locked=true', 'barrel'))}
        probes = {kind_of(tag if tag != 'ctl.' else '', k): loc(v) for k, v in a.probes.items()}
        inst = {'tag': tag, 'v1_origin': list(org), 'title': title}
        if cell in types:
            # second hub instance: must be the same blocks after the shift
            ref = types[cell]
            shifted = {tuple(loc(k)): st for k, st in a.s.blocks.items()}
            assert shifted == ref['_blocks'], 'instances of %s differ' % cell
            ref['instances'].append(inst); continue
        types[cell] = {'cell': cell, 'title': title, 'size': [box[3] - box[0] + 1, box[4] - box[1] + 1, box[5] - box[2] + 1],
                       'frame': 'local = V1 position - v1_origin (the .schem frame: min corner of the cell blocks). '
                                'Input spots can lie just outside the schematic box (negative or larger coordinates).',
                       'cell_layer_y': 1 - org[1],
                       'ports': ports, 'probes': probes, 'special_states': init, 'instances': [inst],
                       '_blocks': {tuple(loc(k)): st for k, st in a.s.blocks.items()}, '_ents': {}}
        for k, e in a.s.entities.items(): types[cell]['_ents'][tuple(loc(k))] = e

    # ---- timing: measured on the tested bench schematics (measure.mjs), plus V1 figures for the rest
    bench = os.path.join(t, 'builds/hex_counter/bench')
    import subprocess
    MEAS = {'addl': 'out,cA', 'subl': 'out', 'dbll': 'out', 'highc': 'add,sub,dbl', 'halfc': 'outH,outL',
            'carry': 'cA,NcA,bS,NB', 'flags2': 'FA,FD,ZC'}
    for cell, outs in MEAS.items():
        res = subprocess.run(['node', os.path.join(HERE, 'measure.mjs'), bench, cell, outs], capture_output=True,
                             text=True, env=dict(os.environ, V1_ROOT=t), check=True)
        m = json.loads(res.stdout.strip().splitlines()[-1])
        types[cell]['timing'] = {'worst_input_to_output_rt': {k: v / 2 for k, v in m['worst_gt'].items()},
                                 'method': 'sim, 400 random simultaneous input changes on the bench schematic'}
    types['hub']['timing'] = {'gate_open_to_db_rt': 3, 'write': 'nw low for 2 rt; D must hold >= 1 rt after nw rises',
                              'latch_to_Q_rt': 'about 2', 'source': 'run_hub.mjs (gate->db worst 6 gt) + V1 report'}
    types['ctrl']['timing'] = {'press_to_NA_rt': 7, 'press_to_NWL_low_rt': 11, 'write_pulse_rt': 2,
                               'source': 'V1 benchmark timings (asm/t5.mjs); the controller adds no clocked delay'}
    types['settle']['timing'] = {'hold_rt': '4 x SETTLE_N (V1: SETTLE_N=62, BLK held 25-262 rt after press)',
                                 'source': 'V1 benchmark; bench schematic uses the bench defaults (OUT 11-241 rt)'}
    types['nroot']['timing'] = {'n1_rt': 1, 'n3_rt': 3}

    # ---- write cells
    for cell, T in types.items():
        d = os.path.join(OUT, 'cells', cell); os.makedirs(d)
        s = Schematic(); s.name, s.author = 'v1_' + cell, 'Claude'
        s.blocks = {k: v for k, v in T['_blocks'].items()}
        s.entities = dict(T['_ents'])
        s.save(os.path.join(d, cell + '.schem'))
        for ext in ('.py', '.schem', '.json'):
            src = os.path.join(bench, cell + ext)
            if os.path.exists(src): shutil.copy(src, os.path.join(d, 'bench_' + cell + ext))
        if os.path.exists(os.path.join(bench, 'run_' + cell + '.mjs')):
            shutil.copy(os.path.join(bench, 'run_' + cell + '.mjs'), os.path.join(d, 'bench_run_' + cell + '.mjs'))
        meta = {k: v for k, v in T.items() if not k.startswith('_')}
        meta['blocks'] = len(T['_blocks'])
        json.dump(meta, open(os.path.join(d, 'interface.json'), 'w'), indent=1)
        open(os.path.join(d, 'README.md'), 'w').write(cell_doc(meta))

    # ---- netlist
    def where(name):
        """instance tag + port name -> absolute V1 position"""
        for tag, a in built.items():
            if name.startswith(tag) and name in a.probes: return list(a.probes[name])
        raise KeyError(name)
    nets = []
    for o, tgt in HEX_OUTS.items():
        nets.append({'net': o, 'type': 'hex', 'driver': o, 'loads': [tgt], 'critical': 'press->D (candidate->hub)'})
    loads = {}
    for tag, a in built.items():
        for nm in a.hex:
            if tag in ('hL.', 'hH.'): continue
            b = nm[len(tag):]
            net = 'H' if b.startswith('H') else b.rstrip('0123456789')
            loads.setdefault(net, []).append(nm)
    for net, ls in sorted(loads.items()):
        drv = {'L': 'hL.Q', 'H': 'hH.Q', 'n': 'n.n1|n.n3'}[net]
        nets.append({'net': net, 'type': 'hex', 'driver': drv, 'loads': sorted(ls),
                     'critical': 'feedback Q->candidates (settle path)' if net in 'LH' else 'N input (setup)'})
    dl = {}
    for tag, a in built.items():
        for nm in a.dig:
            if nm in OPEN_GATES: continue
            if tag == 'ctl.': continue
            b = nm[len(tag):]; b = DIG_ALIAS.get(b, b)
            dl.setdefault(b, []).append(nm)
    for g, ls in sorted(dl.items()):
        if g in DIG_SRC:
            nets.append({'net': g, 'type': 'digital', 'driver': DIG_SRC[g], 'loads': sorted(ls),
                         'critical': 'static (ready before press)' if g in ('FA', 'FD', 'ZC') else 'feedback flags'})
        else:
            nets.append({'net': g, 'type': 'digital', 'driver': 'ctl.' + g, 'loads': sorted(ls),
                         'critical': 'press->gate open' if g != 'nw' else 'write pulse, 2 rt active low; V1 adds 13 rt retiming'})
    nets.append({'net': 'settle', 'type': 'digital', 'driver': 'st.OUT', 'loads': ['ctl.blk_in'], 'critical': 'BUSY hold'})
    nets.append({'net': 'rx', 'type': 'digital', 'driver': 'ctl.rx', 'loads': ['ctl.rx_in4', 'ctl.rx_in8'], 'critical': 'RESET priority'})

    # absolute positions per endpoint
    ep = {}
    for tag, a in built.items():
        tg = tag if tag != 'ctl.' else ''
        for nm, (x, z) in a.hex.items(): ep[nm] = [x, 1, z]
        for nm, (x, z) in a.dig.items(): ep[('ctl.' + nm) if tag == 'ctl.' else nm] = [x, 1, z]
    for k in list(HEX_OUTS) + list(DIG_SRC.values()) + ['hL.Q', 'hH.Q']: ep[k] = where(k)
    for g, (x, z) in CTRL_NETS.items(): ep['ctl.' + g] = [x, 1, z]
    ep.update({'n.n1': [n1[0], 1, n1[1]], 'n.n3': [n3[0], 3, n3[1]], 'st.OUT': [CX + 15, 1, CZ + 15],
               'ctl.blk_in': [CX + 10, 1, CZ - 2], 'ctl.rx': [CX + 24, 1, CZ + 13],
               'ctl.rx_in4': [CX + 4, 1, CZ + 11], 'ctl.rx_in8': [CX + 8, 1, CZ + 11]})

    # consistency with V1's router: every load spot must be next to (or on) a routed cell of its net
    rnet = {}
    for (x, z), (nm, kind) in r.net.items(): rnet.setdefault((x, z), set()).add(nm)
    for L in ('n5', 'n7'):
        for (x, z), (nm, kind) in getattr(r, L).items(): rnet.setdefault((x, z), set()).add(nm)
    def touched(pos, names):
        x, _, z = pos
        for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            if rnet.get((x + dx, z + dz), set()) & names: return True
        return False
    # the router's record is 2-D (a later layer overwrites a lower one), so a load that is not next to a
    # same-net record must at least have interconnect (a V1 block that no cell owns) touching it
    def wired(pos):
        x, y, z = pos
        for d in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0)):
            k = (x + d[0], y + d[1], z + d[2])
            if k in V and k not in union: return True
        return False
    unrouted, name_hidden = [], []
    for n in nets:
        names = {n['net'], 'D' + n['net'], n['driver']}
        if n['net'] == 'n': names |= {'n1', 'n'}
        for l in n['loads']:
            if touched(ep[l], names): continue
            (name_hidden if wired(ep[l]) else unrouted).append((n['net'], l))
    for n in nets:
        n['driver_pos'] = [ep[d] for d in n['driver'].split('|')]
        n['load_pos'] = [ep[l] for l in n['loads']]
    netlist = {'source': 'frozen V1 hex counter, commit b2e9015 (asm/dp.py LAYOUT=1 + asm/final.py)',
               'coords': 'absolute V1 world coordinates (x, y, z); y=1 is the cell layer',
               'instances': {tag: {'cell': c, 'v1_origin': types[c]['instances'][[i['tag'] for i in types[c]['instances']].index(tag)]['v1_origin'],
                                   'title': ti} for tag, (c, o, ti) in INSTANCES.items()},
               'nets': nets,
               'check': {'loads_with_no_v1_interconnect': unrouted,
                         'loads_wired_but_net_name_overwritten_in_router_record': name_hidden}}
    json.dump(netlist, open(os.path.join(OUT, 'netlist.json'), 'w'), indent=1)

    # ---- unwired assembly at V1 positions
    s = Schematic(); s.name, s.author = 'v1_modular_unwired', 'Claude'
    s.blocks = dict(union)
    for a in built.values(): s.entities.update(a.s.entities)
    s.save(os.path.join(OUT, 'assembly_unwired.schem'))
    xs = [k[0] for k in union]; ys = [k[1] for k in union]; zs = [k[2] for k in union]
    summary = {'cells': report, 'instance_overlap': clash, 'cell_blocks': len(union), 'v1_blocks': len(V),
               'interconnect_blocks': len(V) - len(union),
               'assembly_box': [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)],
               'netlist_unrouted': unrouted, 'netlist_name_hidden': name_hidden, 'scratch': t}
    json.dump(summary, open(os.path.join(OUT, 'export_check.json'), 'w'), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != 'cells'}, indent=1))
    for tag, rep in report.items(): print(tag, rep['blocks'], 'mismatch', rep['mismatch'], rep['examples'][:2])


if __name__ == '__main__':
    main()

"""Run the lever versions in MCHPRS ($MCHPRS, default /tmp/mchprs; pin in autorouter/mchprs/PIN).
Checks every hand in hands.mjs on the three engines, then writes explicit dust shapes into the schematics."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools'))
from schem import Schematic
from typed import load_typed
import finish
MC = os.environ.get('MCHPRS', '/tmp/mchprs')
AR = os.path.join(HERE, '..', '..', 'autorouter', 'mchprs')


def spec(name, path):
    s = Schematic.load(os.path.join(HERE, name + '.schem'))
    meta = json.load(open(os.path.join(HERE, name + '.json')))
    L = ['size %d %d %d' % tuple(meta['size'])]
    # signs carry no redstone; MCHPRS places them separately, so leave them out
    L += ['block %d %d %d %s' % (*p, st) for p, st in sorted(s.blocks.items()) if 'sign' not in st]
    pr = meta['probes']
    for n in [k + str(c) for k in 'RS' for c in range(1, 6)]:
        L.append(f'net {n} hex 0')
        L += ['lever %d %d %d %d' % (v, *pr[f'{n}_{v}']) for v in range(1, 15) if f'{n}_{v}' in pr]
    L += ['net LAMPS dig 0'] + ['sink %d %d %d' % tuple(pr[f'H{k}']) for k in range(1, 11)]
    for i, (p, st) in enumerate(sorted(q for q in s.blocks.items() if 'barrel' in q[1])):
        k = 1 + 14 * len(s.entities[p]['Items']) // 27
        L += [f'net K{i} hex {k}', 'barrel %d %d %d' % p]
    open(path, 'w').write('\n'.join(L) + '\n')
    return s


def cargo(test, env):
    r = subprocess.run(['cargo', 'test', '--release', '--test', 'poker', '--', '--nocapture', '--exact', test],
                       cwd=MC, env=dict(os.environ, **env), capture_output=True, text=True)
    out = [l for l in r.stdout.splitlines() if l.startswith(('POKER', 'BAD'))]
    if r.returncode: raise SystemExit(r.stdout[-3000:] + r.stderr[-3000:])
    return out


open(MC + '/tests/poker.rs', 'w').write(open(os.path.join(AR, 'rsqual.rs')).read() + open(os.path.join(HERE, 'poker_mchprs.rs')).read())
hands = subprocess.run(['node', os.path.join(HERE, 'hands.mjs')], capture_output=True, text=True, check=True).stdout
open('/tmp/poker_cases.txt', 'w').write(hands)
log = []
for pitch in (5, 6):
    base = f'poker_hand_{pitch}'; sp, dust = f'/tmp/{base}.spec', f'/tmp/{base}.dust'
    spec(base + '_levers', sp)
    res = [f'{base}: {l}' for l in cargo('poker', {'POKER_SPEC': sp, 'POKER_CASES': '/tmp/poker_cases.txt', 'RSQ_DUMP': dust})]
    print('\n'.join(res)); log += res
    # shapes: the two versions share the core, so map by position relative to the origin
    shape = {}
    o = json.load(open(f'{HERE}/{base}_levers.json'))['origin']
    for l in open(dust):
        x, y, z, st = l.split(); shape[(int(x) + o[0], int(y) + o[1], int(z) + o[2])] = st
    for name in (base + '_levers', base):
        s = load_typed(f'{HERE}/{name}.schem', name); q = json.load(open(f'{HERE}/{name}.json'))['origin']; n = 0
        for p, st in list(s.blocks.items()):
            if 'redstone_wire' in st: s.blocks[p] = shape[(p[0] + q[0], p[1] + q[1], p[2] + q[2])]; n += 1
        s.save(f'{HERE}/{name}.schem'); print(name, n, 'dust shapes written')
finish.OUT = HERE                                     # start state: settled, no cards in
for pitch in (5, 6):
    for v in ('', '_levers'): finish.bake(f'poker_hand_{pitch}{v}')
open(os.path.join(HERE, 'mchprs_results.txt'), 'w').write('\n'.join(log) + '\n')   # all_orders.mjs runs are added by hand

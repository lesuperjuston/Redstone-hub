"""Run risk_battle_levers.schem in MCHPRS ($MCHPRS, default /tmp/mchprs; pin in autorouter/mchprs/PIN).
Checks all 16807 dice settings on the three engines, then writes explicit dust shapes into the schematics."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools'))
from schem import Schematic
from typed import load_typed
MC = os.environ.get('MCHPRS', '/tmp/mchprs')
AR = os.path.join(HERE, '..', '..', 'autorouter', 'mchprs')


def spec(name, path):
    s = Schematic.load(os.path.join(HERE, name + '.schem'))
    meta = json.load(open(os.path.join(HERE, name + '.json')))
    L = ['size %d %d %d' % tuple(meta['size'])]
    # signs carry no redstone; MCHPRS places them separately, so leave them out
    L += ['block %d %d %d %s' % (*p, st) for p, st in sorted(s.blocks.items()) if 'sign' not in st]
    pr = meta['probes']
    for n in ('A1', 'A2', 'A3', 'D1', 'D2'):
        L.append(f'net {n} hex 0')
        L += ['lever %d %d %d %d' % (v, *pr[f'{n}_{v}']) for v in range(1, 7) if f'{n}_{v}' in pr]
    for n in ('ATT1', 'DEF1', 'ATT2', 'DEF2'):
        L += [f'net {n} dig 0', 'sink %d %d %d' % tuple(pr[n])]
    for i, (p, st) in enumerate(sorted(q for q in s.blocks.items() if 'barrel' in q[1])):
        L += [f'net K{i} hex 9', 'barrel %d %d %d' % p]
    open(path, 'w').write('\n'.join(L) + '\n')
    return s


def cargo(test, env):
    r = subprocess.run(['cargo', 'test', '--release', '--test', 'risk', '--', '--nocapture', '--exact', test],
                       cwd=MC, env=dict(os.environ, **env), capture_output=True, text=True)
    out = [l for l in r.stdout.splitlines() if l.startswith(('RISK', 'BAD'))]
    if r.returncode: raise SystemExit(r.stdout[-3000:] + r.stderr[-3000:])
    return out


open(MC + '/tests/risk.rs', 'w').write(open(os.path.join(AR, 'rsqual.rs')).read() + open(os.path.join(HERE, 'risk_mchprs.rs')).read())
sp = '/tmp/risk_spec.txt'
spec('risk_battle_levers', sp)
res = cargo('risk', {'RISK_SPEC': sp, 'RSQ_DUMP': '/tmp/risk_dust.txt'})
print('\n'.join(res)); open(os.path.join(HERE, 'mchprs_results.txt'), 'w').write('\n'.join(res) + '\n')

# shapes: the two versions share the core, so map by position relative to the origin
shape = {}
o = json.load(open(HERE + '/risk_battle_levers.json'))['origin']
for l in open('/tmp/risk_dust.txt'):
    x, y, z, st = l.split(); shape[(int(x) + o[0], int(y) + o[1], int(z) + o[2])] = st
for name in ('risk_battle_levers', 'risk_battle'):
    s = load_typed(f'{HERE}/{name}.schem', name); q = json.load(open(f'{HERE}/{name}.json'))['origin']; n = 0
    for p, st in list(s.blocks.items()):
        if 'redstone_wire' in st: s.blocks[p] = shape[(p[0] + q[0], p[1] + q[1], p[2] + q[2])]; n += 1
    s.save(f'{HERE}/{name}.schem'); print(name, n, 'dust shapes written')

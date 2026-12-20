"""Qualify routed benches and fixtures in MCHPRS (base redstone engine, redpiler, redpiler optimized).

  python3 -I autorouter/mchprs/qualify_mchprs.py [names...]      # default: every qualify bench + fixture

Needs an MCHPRS checkout at $MCHPRS (default /tmp/mchprs; pinned commit in PIN). The harness
autorouter/mchprs/rsqual.rs is copied into its tests/ folder. Each schematic gets a lever-DAC variant
(qualify/mc_variant.py), every hex net runs all 256 value transitions, digital nets get 2 rt pulses.
Pass = 0 errors on all three engines and measured latency == predicted (router arrival + 2 rt for hex:
source and probe comparators; + 1 rt for digital: probe repeater).
Writes autorouter/mchprs/results.json and the variants (with explicit dust shapes, pasteable in game)
to autorouter/mchprs/out/.
"""
import glob
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(AR, 'qualify'))
import mc_variant  # noqa: E402

MCHPRS = os.environ.get('MCHPRS', '/tmp/mchprs')
PIN = open(os.path.join(HERE, 'PIN')).read().split()[0]
OUT = os.path.join(HERE, 'out')


def ensure_mchprs():
    if not os.path.isdir(MCHPRS):
        subprocess.run(['git', 'clone', '-q', 'https://github.com/MCHPR/MCHPRS.git', MCHPRS], check=True)
    head = subprocess.run(['git', '-C', MCHPRS, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    if head != PIN:
        subprocess.run(['git', '-C', MCHPRS, 'fetch', '-q', '--depth', '1', 'origin', PIN], check=True)
        subprocess.run(['git', '-C', MCHPRS, 'checkout', '-q', PIN], check=True)
    shutil.copy(os.path.join(HERE, 'rsqual.rs'), os.path.join(MCHPRS, 'tests', 'rsqual.rs'))


def harness(spec, dump=None):
    env = dict(os.environ, RSQ_SPEC=spec, RSQ_ALLPAIRS='1')
    if dump: env['RSQ_DUMP'] = dump
    p = subprocess.run(['cargo', 'test', '--release', '--test', 'rsqual', '--', '--nocapture'],
                       cwd=MCHPRS, env=env, capture_output=True, text=True)
    rows = [json.loads(l[4:]) for l in p.stdout.splitlines() if l.startswith('RSQ ')]
    if not rows: raise RuntimeError(p.stdout[-2000:] + p.stderr[-2000:])
    return rows


def explicit_shapes(schem, dump):
    """Write the dust shapes MCHPRS computed into the variant so a plain paste in game is correct."""
    s = mc_variant.Schematic.load(schem)
    for line in open(dump):
        x, y, z, st = line.split()
        s.blocks[(int(x), int(y), int(z))] = st
    s.save(schem)


def main(names):
    ensure_mchprs()
    os.makedirs(OUT, exist_ok=True)
    srcs = sorted(glob.glob(os.path.join(AR, 'qualify', 'out', 'q_*.schem')) +
                  glob.glob(os.path.join(AR, 'fixtures', 'out', '*.schem')))
    srcs = [s for s in srcs if not names or os.path.basename(s)[:-6] in names]
    res_path = os.path.join(HERE, 'results.json')
    results = json.load(open(res_path))['results'] if os.path.exists(res_path) and names else {}
    for src in srcs:
        name = os.path.basename(src)[:-6]
        dst = os.path.join(OUT, name + '.schem')
        try:
            info = mc_variant.make(src, dst)
        except SystemExit as e:
            results[name] = {'status': 'no-variant', 'detail': str(e)}
            print(f'{name:24s} no variant: {e}'); continue
        dump = dst.replace('.schem', '.dust')
        rows = harness(dst.replace('.schem', '.mc.txt'), dump)
        explicit_shapes(dst, dump); os.remove(dump)
        want = {}
        for n, i in info['nets'].items():
            for k, sk in enumerate(i['sinks']):
                a = (i['pred_rt'] or [None])[k] if i['pred_rt'] and k < len(i['pred_rt']) else None
                if a is not None: want[f"{n}@{','.join(map(str, sk['read']))}"] = a + (2 if i['kind'] == 'hex' else 1)
        eng = {}
        ok = True
        for r in rows:
            mism = {}
            for key, v in r['latency_rt'].items():
                base = key.rsplit(':', 1)[0]
                if base in want and v != want[base]: mism[key] = {'measured': v, 'predicted': want[base]}
            lost = [k for k, v in r['pulse'].items() if v != 'ok']
            good = r['errors'] == 0 and not mism and not lost and not r['unknown_blocks']
            ok &= good
            eng[r['engine']] = {'pass': good, 'errors': r['errors'], 'first_errors': r['first_errors'][:3],
                                'transitions': r['transitions'], 'latency_rt': r['latency_rt'],
                                'latency_mismatch': mism, 'pulse': r['pulse'], 'unknown_blocks': r['unknown_blocks']}
        results[name] = {'status': 'PASS' if ok else 'FAIL', 'predicted_rt': want, 'engines': eng}
        lat = sorted(set(v for r in rows for v in r['latency_rt'].values()))
        print(f"{name:24s} {'PASS' if ok else 'FAIL'}  errors {[r['errors'] for r in rows]}  latency rt {lat}"
              f"  predicted {sorted(set(want.values()))}")
    json.dump({'mchprs_commit': PIN, 'results': results}, open(res_path, 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])

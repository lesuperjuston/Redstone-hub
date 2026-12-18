"""Frozen V1 hex-counter benchmark: hash manifest, integrity check and reproduction.

V1 (commit f1f9769, branch claude/project-thread-uvenyz) is frozen. Nothing under builds/hex_counter/,
src/sim.js or baseline/rs_v1/schem.py may change; this script proves it and rebuilds V1 in a scratch
copy so the frozen tree is never written to.

  python3 -I autorouter/bench/v1/freeze.py write     # (re)create MANIFEST.json  (only when freezing)
  python3 -I autorouter/bench/v1/freeze.py check     # every frozen file still matches its hash
  python3 -I autorouter/bench/v1/freeze.py rebuild   # final.py from dpA.pkl in /tmp -> block-identical to v1
  python3 -I autorouter/bench/v1/freeze.py datapath  # dp.py LAYOUT=1 seed 4 in /tmp -> compare with dpA (known gap)
"""
import hashlib, json, os, pickle, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MANIFEST = os.path.join(HERE, 'MANIFEST.json')
VENDOR_HEX004 = os.path.join(HERE, 'vendor', 'lra', 'HEX004', 'HEX004_hex_divide_by_2.schem')

FROZEN_DIRS = ['builds/hex_counter']
FROZEN_FILES = ['src/sim.js', 'src/formats.js', 'src/nbt.js', 'src/blockmap.js',
                'baseline/rs_v1/schem.py']
SKIP = ('__pycache__', '.pyc')


def frozen_paths():
    out = []
    for d in FROZEN_DIRS:
        for base, dirs, files in os.walk(os.path.join(ROOT, d)):
            dirs[:] = sorted(x for x in dirs if x != '__pycache__')
            for f in sorted(files):
                if f.endswith(SKIP): continue
                out.append(os.path.relpath(os.path.join(base, f), ROOT))
    return out + FROZEN_FILES + [os.path.relpath(VENDOR_HEX004, ROOT)]


def sha(path):
    return hashlib.sha256(open(os.path.join(ROOT, path), 'rb').read()).hexdigest()


def write():
    m = {'frozen_commit': 'f1f9769', 'frozen_branch': 'claude/project-thread-uvenyz',
         'note': 'V1 hex counter benchmark. Do not edit any listed file; add new work elsewhere.',
         'external': {'HEX004': {'source': 'https://github.com/mattbatwings/Logical-Redstone-Archive',
                                 'commit': '8938b32dfed1032021277cf2d9aff88f8e4a6f84',
                                 'path': 'Archive/HEX_hex-gadgets/HEX004_*/attachments/HEX004_hex_divide_by_2.schem',
                                 'why': 'builds/hex_counter/parts.py halver() loads it from /tmp/lra'}},
         'files': {p: sha(p) for p in frozen_paths()}}
    json.dump(m, open(MANIFEST, 'w'), indent=1, sort_keys=True)
    print('wrote', len(m['files']), 'hashes')


def check():
    m = json.load(open(MANIFEST))
    bad = [p for p, h in m['files'].items() if not os.path.exists(os.path.join(ROOT, p)) or sha(p) != h]
    extra = sorted(set(frozen_paths()) - set(m['files']))
    for p in bad: print('CHANGED/MISSING', p)
    for p in extra: print('NEW FILE IN FROZEN TREE', p)
    print('frozen check', 'FAIL' if bad or extra else 'OK', len(m['files']), 'files')
    return not bad and not extra


def scratch():
    """Copy the frozen tree to a temp dir (V1 scripts write next to themselves) and stage HEX004."""
    t = tempfile.mkdtemp(prefix='v1frozen_')
    for d in FROZEN_DIRS: shutil.copytree(os.path.join(ROOT, d), os.path.join(t, d))
    for f in FROZEN_FILES:
        os.makedirs(os.path.dirname(os.path.join(t, f)), exist_ok=True); shutil.copy(os.path.join(ROOT, f), os.path.join(t, f))
    lra = '/tmp/lra/Archive/HEX_hex-gadgets/HEX004_hex_divide_by_2/attachments'
    if not any(os.path.isdir(x) for x in ['/tmp/lra/Archive/HEX_hex-gadgets']):
        os.makedirs(lra, exist_ok=True); shutil.copy(VENDOR_HEX004, lra)
    return t


def blocks(pkl):
    sys.path[:0] = [os.path.dirname(os.path.dirname(pkl)), os.path.dirname(pkl)]
    return pickle.load(open(pkl, 'rb'))[0].s.blocks


def run(t, script, env):
    asm = os.path.join(t, 'builds/hex_counter/asm')
    e = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', **env)
    r = subprocess.run([sys.executable, script], cwd=asm, env=e, capture_output=True, text=True)
    print(r.stdout[-600:], r.stderr[-600:])
    return asm


def rebuild():
    t = scratch()
    asm = run(t, 'final.py', dict(SRC='dpA', CX='24', CZ='-40', SETTLE_E='13', SETTLE_N='62', S0='0', S1='12', OUT='repro'))
    a, b = blocks(os.path.join(asm, 'repro.pkl')), blocks(os.path.join(ROOT, 'builds/hex_counter/asm/v1.pkl'))
    ok = a == b
    print('v1 rebuild from dpA.pkl:', 'BLOCK-IDENTICAL' if ok else 'DIFFERS', len(a), 'blocks', '(scratch', t + ')')
    return ok


def datapath():
    t = scratch()
    asm = run(t, 'dp.py', dict(LAYOUT='1', S0='4', S1='5', OUT='repro_dp'))
    a, b = blocks(os.path.join(asm, 'repro_dp.pkl')), blocks(os.path.join(ROOT, 'builds/hex_counter/asm/dpA.pkl'))
    same = len(set(a.items()) & set(b.items()))
    print('dpA rebuild from source:', 'IDENTICAL' if a == b else f'DIFFERS ({same} of {len(b)} blocks match)')
    return a == b


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'check'
    ok = {'write': lambda: write() or True, 'check': check, 'rebuild': rebuild, 'datapath': datapath}[cmd]()
    sys.exit(0 if ok else 1)

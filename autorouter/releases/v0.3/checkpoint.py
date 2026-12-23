"""Autorouter V0.3 checkpoint: hash manifest of the router, its fixtures, benches and benchmark results.

  python3 -I autorouter/releases/v0.3/checkpoint.py write    # (re)create MANIFEST.json (only when checkpointing)
  python3 -I autorouter/releases/v0.3/checkpoint.py check    # every checkpointed file still matches its hash
  python3 -I autorouter/releases/v0.3/checkpoint.py export   # copy the V0.3 tree to /tmp/autorouter_v0.3 (to run it
                                                             # unchanged after later versions edit autorouter/)

The live autorouter/ tree keeps evolving; this manifest records exactly what V0.3 was. `check` reports which
files changed since the checkpoint (expected later on); the git commit named in CHECKPOINT.md is the way to
get V0.3 back exactly.
"""
import hashlib, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AR = os.path.abspath(os.path.join(HERE, '..', '..'))
ROOT = os.path.dirname(AR)
MANIFEST = os.path.join(HERE, 'MANIFEST.json')
SKIP_DIRS = {'__pycache__', 'releases'}


def paths():
    """git-tracked files under autorouter/ (scratch outputs such as route caches stay out) + this checkpoint's results"""
    import subprocess
    out = subprocess.run(['git', 'ls-files', 'autorouter'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    out = [p for p in out if '/releases/' not in p and not p.endswith('.pyc')]
    for base, dirs, files in os.walk(os.path.join(HERE, 'results')):
        for f in sorted(files):
            out.append(os.path.relpath(os.path.join(base, f), ROOT))
    return sorted(set(out))


def sha(p):
    return hashlib.sha256(open(os.path.join(ROOT, p), 'rb').read()).hexdigest()


def main(cmd):
    if cmd == 'write':
        m = {p: sha(p) for p in paths()}
        json.dump({'version': '0.3', 'files': m}, open(MANIFEST, 'w'), indent=1, sort_keys=True)
        print(f'wrote {len(m)} files')
    elif cmd == 'check':
        m = json.load(open(MANIFEST))['files']
        bad = [p for p, h in m.items() if not os.path.exists(os.path.join(ROOT, p)) or sha(p) != h]
        print(f'V0.3 check: {len(m) - len(bad)}/{len(m)} unchanged')
        for p in bad: print('  changed since V0.3:', p)
        return 1 if bad else 0
    elif cmd == 'export':
        dst = '/tmp/autorouter_v0.3'
        shutil.rmtree(dst, ignore_errors=True)
        for p in json.load(open(MANIFEST))['files']:
            os.makedirs(os.path.dirname(os.path.join(dst, p)), exist_ok=True)
            shutil.copy2(os.path.join(ROOT, p), os.path.join(dst, p))
        print('exported to', dst)
    else:
        print(__doc__); return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ''))

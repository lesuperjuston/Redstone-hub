"""Sim check of the routed V2 proposal with V1's own full-machine test (asm/run_counter.mjs).

  python3 -I autorouter/v2_counter/verify.py [RN]

Rewrites the proposal's probes to V1's names (in_add.., n, hL.Q, hH.Q, lock, blk), runs run_counter.mjs
from a scratch copy of frozen V1 (RN random ops after J's boundary cases) and stores the result.
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'autorouter', 'bench', 'v1'))
import freeze  # noqa: E402

OUT = os.path.join(HERE, 'out')


def main(rn='60', name='v2_proposal'):
    pr = json.load(open(os.path.join(OUT, name + '.json')))['probes']
    v1 = {}
    for k, v in pr.items():
        if k.startswith('ctrl.'): v1[k[5:]] = v
        elif k == 'n.n': v1['n'] = v
        else: v1[k] = v
    t = freeze.scratch()
    # power-up (scratch copy only): the V2 hub latches start uninitialised and oscillate until the first write,
    # so press RESET once before the test's first settle, as a player would after pasting the build
    hp = os.path.join(t, 'builds/hex_counter/harness.mjs'); hs = open(hp).read()
    hs = hs.replace('  settle();\n  return {', "  if (process.env.POWERUP_RESET && meta.probes.in_rst) { const r = P('in_rst'); sim.runUntilStable(1000); "
                    "sim.press(r); sim.tick(6); sim.press(r); }\n  settle();\n  return {")
    open(hp, 'w').write(hs)
    d = os.path.join(t, 'v2'); os.makedirs(d)
    shutil.copy(os.path.join(OUT, name + '.schem'), os.path.join(d, 'm.schem'))
    json.dump({'probes': v1}, open(os.path.join(d, 'm.json'), 'w'))
    res = subprocess.run(['node', os.path.join(t, 'builds/hex_counter/asm/run_counter.mjs'), os.path.join(d, 'm.schem')],
                         capture_output=True, text=True, env=dict(os.environ, RN=str(rn), POWERUP_RESET='1'))
    out = res.stdout + res.stderr
    print(out)
    json.dump({'rn': rn, 'output': out, 'scratch': t}, open(os.path.join(OUT, name + '.counter.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(*sys.argv[1:])

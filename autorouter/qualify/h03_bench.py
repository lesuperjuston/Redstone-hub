"""H03 analog repeater wire qualification benches (sim + MCHPRS use the same files).

  python3 -I autorouter/qualify/h03_bench.py      # writes qualify/out/q_h03_*.schem/.json

q_h03_rotL / q_h03_rotR : 2-segment trunk in all 4 run directions, drifting left / right
q_h03_long              : 5-segment trunk (70 blocks along)
q_h03_one               : single segment
Each net: white wool (sim test source) -> comparator -> trunk -> comparator (probe).
Predicted latency = segments + 2 rt (written as router arrival = segments, as for other benches).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from rsroute.h03 import SUPPORT, with_adapters  # noqa: E402
from rsroute.blocks import add  # noqa: E402

sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic  # noqa: E402

DIRS = [(1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1)]


def left(U): return (U[2], 0, -U[0])


def right(U): return (-U[2], 0, U[0])


def bench(name, nets):
    s = Schematic(); s.name, s.author = name, 'rsroute'
    probes, meta = {}, {}
    for net, spec in nets.items():
        a0, U, V, nseg = spec[:4]; var = spec[4] if len(spec) > 4 else 'A'
        B, cin, cout = with_adapters(a0, U, V, nseg, var)
        wool = add(cin, (-U[0], 0, -U[2]))
        B[wool] = 'minecraft:white_wool'
        for p, st in B.items():
            if p in s.blocks: raise SystemExit(f'{name}: overlap at {p}')
            s.set(*p, st)
        probes[f'src:{net}'] = wool
        probes[f'snk:{net}:0'] = cout
        from rsroute.h03 import VARIANTS
        meta[net] = {'kind': 'hex', 'sinks': 1, 'arrival': [VARIANTS[var][2] * nseg - (1 if var == 'C' else 0)],
                     'variant': var}
    lo, hi = s.bounds()
    out = os.path.join(HERE, 'out', name + '.schem')
    s.save(out)
    json.dump({'probes': {k: [v[i] - lo[i] for i in range(3)] for k, v in probes.items()},
               'size': [b - a + 1 for a, b in zip(lo, hi)], 'origin': list(lo), 'nets': meta},
              open(out.replace('.schem', '.json'), 'w'), indent=1)
    print(out, len(s.blocks), 'blocks')


def rot(side, var='A', nseg=2):
    # nets spaced 80 apart on a ring so trunks and the test levers behind each source stay clear
    nets = {}
    for k, U in enumerate(DIRS):
        a0 = (100 * k, 1, 0)
        nets[f'r{k}'] = (a0, U, side(U), nseg, var)
    return nets


if __name__ == '__main__':
    bench('q_h03_rotL', rot(left))
    bench('q_h03_rotR', rot(right))
    bench('q_h03_long', {'L': ((0, 1, 0), (1, 0, 0), (0, 0, 1), 5)})
    bench('q_h03_one', {'o': ((0, 1, 0), (1, 0, 0), (0, 0, 1), 1)})
    import sys as _s
    if 'C' in _s.argv[1:] or len(_s.argv) == 1:
        bench('q_h03c_rotL', rot(left, 'C', 3))
        bench('q_h03c_rotR', rot(right, 'C', 3))
        bench('q_h03c_long', {'L': ((0, 1, 0), (1, 0, 0), (0, 0, 1), 5, 'C')})
    if 'par' in _s.argv[1:] or len(_s.argv) == 1:
        # clearance: two parallel trunks, g empty blocks between their outer lanes (sources staggered so
        # the test levers fit). A drifts, so its pair runs the same drift side by side.
        for var, n, gaps in (('A', 2, (2, 3)), ('C', 3, (0, 1))):
            for g in gaps:
                bench(f'q_h03{var.lower()}_par{g}', {'p': ((0, 1, 0), (1, 0, 0), (0, 0, 1), n, var),
                                                      'q': ((0, 1, 3 + g), (1, 0, 0), (0, 0, 1), n, var)})

#!/usr/bin/env python3
"""Record M2 parity traces from the ORIGINAL Python simulator (baseline/rs_v1/sim.py).

For each scenario: load a .schem with schem.py, replay an action script with sim.py, and
record a digest of the full simulator state after every action. test/sim.parity.test.mjs
replays the same scripts with src/sim.js in 'python-v1' mode and must match every digest.

Usage: python3 tools/record_sim_traces.py   (writes test/parity/sim/*.json and helper .schem files)
"""
import hashlib, json, os, random, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'baseline', 'rs_v1'))
from schem import Schematic  # noqa: E402
from sim import Sim  # noqa: E402

PAR = os.path.join(ROOT, 'test', 'parity')
OUT = os.path.join(PAR, 'sim')
os.makedirs(OUT, exist_ok=True)
DYN = ('torch', 'repeater', 'comparator', 'lever', 'button', 'bulb', 'redstone_lamp')
KEYS = ('lit', 'powered', 'locked', '_out')


def state_string(sim):
    parts = [f't={sim.t}']
    parts.append('D:' + ';'.join(f'{x},{y},{z}={v}' for (x, y, z), v in sorted(sim.dust.items()) if v))
    comp = []
    for p in sorted(sim.b):
        if sim.kind(p) in DYN:
            pr = sim.props(p)
            comp.append(f'{p[0]},{p[1]},{p[2]}:' + ','.join(f'{k}={pr[k]}' for k in KEYS if k in pr))
    parts.append('C:' + ';'.join(comp))
    parts.append('P:' + ';'.join(f'{x},{y},{z}@{d}={v}' for (x, y, z), (d, v) in sorted(sim.pending.items())))
    parts.append('B:' + ';'.join(f'{x},{y},{z}@{d}' for (x, y, z), d in sorted(sim.button_release.items())))
    return '|'.join(parts)


def digest(sim):
    return hashlib.sha256(state_string(sim).encode()).hexdigest()[:16]


def record(name, schem_file, actions, note):
    """actions: ['press', [x,y,z]] | ['tick', n] | ['stable', max] | ['new'] (fresh Sim from the file)."""
    sch = Schematic.load(os.path.join(PAR, schem_file))
    sim = Sim(sch)
    trace = [digest(sim)]
    for a in actions:
        if a[0] == 'new':
            sim = Sim(Schematic.load(os.path.join(PAR, schem_file)))
        elif a[0] == 'press':
            sim.press(tuple(a[1]))
        elif a[0] == 'tick':
            sim.tick(a[1])
        elif a[0] == 'stable':
            sim.run_until_stable(a[1])
        else:
            raise ValueError(a)
        trace.append(digest(sim))
    with open(os.path.join(OUT, name + '.json'), 'w') as f:
        json.dump({'schem': schem_file, 'note': note, 'actions': actions, 'digests': trace,
                   'finalState': state_string(sim)}, f)
    print(name, len(actions), 'actions')


def find(sch_file, pred):
    sim = Sim(Schematic.load(os.path.join(PAR, sch_file)))
    return [list(p) for p in sim.b if pred(sim, p)]


def scenarios():
    # 1. copper bulb counter (test.py)
    btn = find('copper_bulb_counter_4bit.schem', lambda s, p: s.kind(p) == 'button')[0]
    record('copper_bulb_counter', 'copper_bulb_counter_4bit.schem',
           [['stable', 400]] + [a for _ in range(18) for a in (['press', btn], ['stable', 400])], 'test.py counter')

    # 2. hex memory cell (test.py)
    f = 'hex_memory_cell.schem'
    bs = find(f, lambda s, p: s.kind(p) == 'button')
    sim = Sim(Schematic.load(os.path.join(PAR, f)))
    write = [p for p in bs if sim.props(tuple(p))['face'] == 'floor'][0]
    reset = [p for p in bs if sim.props(tuple(p))['face'] == 'wall'][0]
    record('hex_memory_cell', f, [['press', write], ['stable', 400], ['tick', 200], ['press', reset], ['stable', 400],
                                  ['press', write], ['stable', 400]], 'test.py hex memory')

    # 3. hex counter file: full sweeps, reset, 300 random (export_hc.py / test_hc2.py)
    f = 'hex_counter_255_v1.schem'
    sim = Sim(Schematic.load(os.path.join(PAR, f)))
    btns = [p for p in sim.b if sim.kind(p) == 'button']
    # identify by wool colour under/behind? use the counter-source build to map instead
    sys.path.insert(0, os.path.join(ROOT, 'baseline', 'rs_v1'))
    from build_hexcounter import build
    s, lo, hi, btn = build()
    (x0, y0, z0), _ = s.bounds()
    sh = lambda p: [p[0] - x0, p[1] - y0, p[2] - z0]
    B = {k: sh(v) for k, v in btn.items()}
    assert all(tuple(v) in sim.b for v in B.values())
    acts = [['stable', 300]]
    for _ in range(258): acts += [['press', B['plus']], ['stable', 400]]
    for _ in range(260): acts += [['press', B['minus']], ['stable', 400]]
    acts += [['press', B['reset']], ['stable', 400]]
    rnd = random.Random(3)
    for _ in range(300):
        r = rnd.random()
        op = 'plus' if r < .45 else 'minus' if r < .9 else 'reset'
        acts += [['press', B[op]], ['stable', 400]]
    record('hex_counter_255', f, acts, 'full up/down sweeps, reset, 300 random presses (seed 3)')
    json.dump({'buttons': B, 'lo': sh(lo['x']), 'hi': sh(hi['x'])}, open(os.path.join(OUT, 'hex_counter_255.ports.json'), 'w'))

    # 4. x3 multiplier: all 16 inputs from fresh sims (test_3n.py, toggling levers by press)
    f = 'times_three_4bit.schem'
    levers = sorted(find(f, lambda s, p: s.kind(p) == 'lever'), key=lambda p: p[2])
    acts = []
    for n in range(16):
        acts.append(['new'])
        for i, p in enumerate(levers):
            if n >> i & 1: acts.append(['press', p])
        acts.append(['stable', 600])
    record('times_three', f, acts, 'all 16 inputs')

    # 5. glass staircases (test_glass.py) saved as small schematics
    W = 'redstone_wire[east=side,north=none,south=none,west=side,power=0]'
    for blk in ('stone', 'glass', 'lime_stained_glass'):
        for end in ('low', 'high'):
            s = Schematic()
            for x in range(3):
                for y in range(x + 1): s.set(x, y, 0, blk)
                s.set(x, x + 1, 0, W)
            lever = (-1, 1, 0) if end == 'low' else (3, 3, 0)
            s.set(lever[0], lever[1] - 1, 0, 'stone')
            s.set(*lever, 'lever[face=floor,facing=east,powered=true]')
            fn = f'glass_{blk}_{end}.schem'
            s.save(os.path.join(OUT, fn))
            record(f'glass_{blk}_{end}', os.path.join('sim', fn), [['stable', 400]], 'test_glass.py staircase')

    # 6. 16-state hex cell (test_cell.py) saved as a schematic
    from hexcell import cell
    s = Schematic()
    io = cell(lambda p, st: s.set(*p, st), lambda p, d: s.entities.__setitem__(p, d))
    for x in range(-5, 7):
        for z in range(-5, 6):
            if (x, 0, z) not in s.blocks: s.set(x, 0, z, 'smooth_stone')
    L = {'inc': (5, 1, 1), 'dec': (-4, 1, 0), 'reset': (0, 4, -3), 'set': (1, 4, 4)}
    for p in L.values(): s.set(*p, 'lever[face=floor,facing=east,powered=false]')
    s.set(*io['reset_top'], 'redstone_wire'); s.set(*io['set_top'], 'redstone_wire')
    s.set(0, 3, -3, 'smooth_stone'); s.set(1, 3, 4, 'smooth_stone')
    s.set(*io['carry'], 'redstone_wire'); s.set(*io['borrow'], 'redstone_wire')
    (x0, y0, z0), _ = s.bounds()
    sh = lambda p: [p[0] - x0, p[1] - y0, p[2] - z0]
    s.save(os.path.join(OUT, 'hexcell.schem'))
    acts = [['stable', 200]]
    seq = ['inc'] * 17 + ['dec'] * 17 + ['inc'] * 5 + ['set', 'reset']
    for k in seq:
        acts += [['press', sh(L[k])], ['tick', 4], ['press', sh(L[k])], ['stable', 60]]
    record('hexcell', os.path.join('sim', 'hexcell.schem'), acts, 'test_cell.py sequence')
    json.dump({'levers': {k: sh(v) for k, v in L.items()}, 'x': sh(io['x']), 'carry': sh(io['carry']),
               'borrow': sh(io['borrow']), 'hex_out': sh(io['hex_out'])}, open(os.path.join(OUT, 'hexcell.ports.json'), 'w'))


if __name__ == '__main__':
    scenarios()

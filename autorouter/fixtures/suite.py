"""Router regression fixtures (synthetic versions of the V1 problem cases, J's plan section 6).

  python3 -I autorouter/fixtures/suite.py [names...]      route, lint, save to fixtures/out/, print table
then  node autorouter/qualify/route_check.mjs autorouter/fixtures/out/<name>.schem   (simulator check)
or    python3 -I autorouter/fixtures/run_all.py            (both, writes scorecard.json)
"""
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from rsroute.blocks import DUST, E, N, S, W, add  # noqa: E402
from rsroute.fixture import Fixture  # noqa: E402
from rsroute.router import DIG_PROFILE, HEX_PROFILE_H03, Net, Router  # noqa: E402

OUT = os.path.join(HERE, 'out')
FIX = {}


def fixture(fn):
    FIX[fn.__name__] = fn
    return fn


@fixture
def t01_straight():
    """Single hex link, 30 blocks: the 4-block pitch should win (expect ~8 rt)."""
    f = Fixture('t01_straight', (-3, 0, -4, 34, 5, 4))
    f.nets.append(Net('A', 'hex', f.hex_source('A', (0, 1, 0), E), [f.hex_sink('A', (30, 1, 0), E, 0)]))
    return f


@fixture
def t02_turns():
    """Hex link around a wall: turns + pitch."""
    f = Fixture('t02_turns', (-3, 0, -12, 30, 5, 12))
    f.wall(10, 1, -12, 11, 4, 8)
    f.nets.append(Net('A', 'hex', f.hex_source('A', (0, 1, 0), E), [f.hex_sink('A', (24, 1, 0), E, 0)]))
    return f


@fixture
def x01_crossing():
    """Two hex nets that must cross on one floor: needs a level change (H02b/H02c + H01)."""
    f = Fixture('x01_crossing', (-3, 0, -16, 34, 7, 16))
    f.nets.append(Net('A', 'hex', f.hex_source('A', (0, 1, 0), E), [f.hex_sink('A', (30, 1, 0), E, 0)]))
    f.nets.append(Net('B', 'hex', f.hex_source('B', (15, 1, -14), S), [f.hex_sink('B', (15, 1, 14), S, 0)]))
    return f


@fixture
def f01_interleaved():
    """V1 log 1: six sink pins on one cell edge alternate between two hex nets (L, n)."""
    f = Fixture('f01_interleaved', (-24, 0, -20, 34, 8, 14))
    f.wall(0, 1, 3, 11, 3, 6)             # the cell body; its pins sit on the north edge (z=0)
    L, n = [], []
    for i, x in enumerate(range(0, 12, 2)):
        net = 'L' if i % 2 == 0 else 'n'
        (L if net == 'L' else n).append(f.hex_sink(net, (x, 1, 0), S, len(L if net == 'L' else n)))
    f.nets.append(Net('L', 'hex', f.hex_source('L', (-18, 1, -8), E), L))
    f.nets.append(Net('n', 'hex', f.hex_source('n', (28, 1, -8), W), n))
    return f


@fixture
def f05_fanout():
    """V1 log 11: one hex value read in 13 places (Q fan-out). Reports worst delay and skew."""
    f = Fixture('f05_fanout', (-4, 0, -30, 50, 6, 30))
    rng = random.Random(5)
    sinks, used = [], set()
    while len(sinks) < 13:
        x, z = rng.randrange(8, 44, 3), rng.randrange(-26, 27, 3)
        if (x, z) in used or any(abs(x - a) < 3 and abs(z - b) < 3 for a, b in used): continue
        used.add((x, z)); sinks.append(f.hex_sink('Q', (x, 1, z), E, len(sinks)))
    f.nets.append(Net('Q', 'hex', f.hex_source('Q', (0, 1, 0), E), sinks))
    return f


@fixture
def f08_latch_neighbour():
    """V1 log 4: the sink pin sits right next to a latch's dust loop; nothing may power that dust."""
    f = Fixture('f08_latch_neighbour', (-14, 0, -10, 14, 6, 10))
    latch = {(1, 1, 0): DUST, (1, 0, 0): 'minecraft:gray_concrete', (1, 1, 1): DUST, (1, 0, 1): 'minecraft:gray_concrete',
             (1, 1, -1): DUST, (1, 0, -1): 'minecraft:gray_concrete'}
    f._cell(latch)
    f.nets.append(Net('w', 'dig', f.dig_source('w', (-10, 1, 0)), [f.dig_sink('w', (0, 1, -3), N, 0)]))
    f.nets.append(Net('A', 'hex', f.hex_source('A', (-10, 1, 6), E), [f.hex_sink('A', (3, 1, 0), E, 0)]))
    return f


@fixture
def f07_f11_digital_maze():
    """V1 log 8 + 15: a long digital path through a serpentine (repeaters must fit on straights) that
    carries a 2 rt LOW pulse and a 2 rt HIGH pulse intact."""
    f = Fixture('f07_f11_digital_maze', (-4, 0, -2, 40, 5, 30))
    for i, z in enumerate(range(4, 28, 6)):     # walls fill the whole routing height: no hopping over
        if i % 2 == 0: f.wall(-4, 0, z, 32, 5, z)
        else: f.wall(4, 0, z, 40, 5, z)
    f.nets.append(Net('w', 'dig', f.dig_source('w', (0, 1, 0)), [f.dig_sink('w', (2, 1, 29), W, 0)], min_pulse_rt=2))
    return f


@fixture
def c01_channel():
    """Congestion: 6 hex nets and 2 digital nets squeeze through a 9-wide, 4-high gap in a wall
    (negotiated rip-up must sort out who goes where)."""
    f = Fixture('c01_channel', (-4, 0, -14, 44, 6, 14))
    f.wall(18, 1, -14, 22, 5, -5); f.wall(18, 1, 5, 22, 5, 14)
    for i in range(6):
        z = -12 + 4 * i + (1 if i > 2 else 0)
        f.nets.append(Net(f'h{i}', 'hex', f.hex_source(f'h{i}', (0, 1, z), E), [f.hex_sink(f'h{i}', (38, 1, 12 - 4 * i), E, 0)]))
    f.nets.append(Net('d0', 'dig', f.dig_source('d0', (2, 1, -13)), [f.dig_sink('d0', (40, 1, 13), E, 0)]))
    f.nets.append(Net('d1', 'dig', f.dig_source('d1', (2, 1, 13)), [f.dig_sink('d1', (40, 1, -13), E, 0)]))
    return f


@fixture
def t03_long_h03():
    """Long hex link, 90 blocks with a 6-block side offset, H03 enabled: trunks should carry the run
    (H02 alone would need ~23 rt)."""
    f = Fixture('t03_long_h03', (-3, 0, -6, 96, 4, 12))
    f.profile = HEX_PROFILE_H03 + DIG_PROFILE
    f.nets.append(Net('A', 'hex', f.hex_source('A', (0, 1, 0), E), [f.hex_sink('A', (90, 1, 6), E, 0)]))
    return f


@fixture
def t04_h03_pair():
    """Two parallel long hex links 6 apart, H03 enabled (trunks are 3 wide and drift 2 per segment)."""
    f = Fixture('t04_h03_pair', (-3, 0, -6, 70, 4, 16))
    f.profile = HEX_PROFILE_H03 + DIG_PROFILE
    for i, z in enumerate((0, 8)):
        f.nets.append(Net(f'P{i}', 'hex', f.hex_source(f'P{i}', (0, 1, z), E), [f.hex_sink(f'P{i}', (64, 1, z + 4), E, 0)]))
    return f


@fixture
def t05_h03_corridor():
    """Long hex link through a straight corridor 5 wide (walls both sides): A's sideways drift cannot fit,
    so the router has to pick the alternating H03-C trunk (or slow H02)."""
    f = Fixture('t05_h03_corridor', (-3, 0, -5, 80, 4, 5))
    f.profile = HEX_PROFILE_H03 + DIG_PROFILE
    f.wall(4, 0, -5, 72, 3, -3); f.wall(4, 0, 3, 72, 3, 5)
    f.nets.append(Net('A', 'hex', f.hex_source('A', (0, 1, 0), E), [f.hex_sink('A', (76, 1, 0), E, 0)]))
    return f


@fixture
def t06_h03_narrow():
    """Same as t05 but the corridor is exactly 3 wide: only an in-line trunk (H03-C) or slow pieces fit."""
    f = Fixture('t06_h03_narrow', (-3, 0, -4, 80, 4, 4))
    f.profile = HEX_PROFILE_H03 + DIG_PROFILE
    f.wall(4, 0, -4, 72, 3, -2); f.wall(4, 0, 2, 72, 3, 4)
    f.nets.append(Net('A', 'hex', f.hex_source('A', (0, 1, 0), E), [f.hex_sink('A', (76, 1, 0), E, 0)]))
    return f


@fixture
def a01_align_bus():
    """Timing alignment: 3 hex lanes with different lengths into one receiver column, plus a short
    digital strobe; all four must arrive together (the strobe's 2 rt pulse rule limits its repeaters)."""
    f = Fixture('a01_align_bus', (-3, 0, -4, 40, 4, 20))
    for i, (x0, z) in enumerate(((0, 0), (12, 6), (22, 12))):
        f.nets.append(Net(f'B{i}', 'hex', f.hex_source(f'B{i}', (x0, 1, z), E), [f.hex_sink(f'B{i}', (34, 1, z), E, 0)]))
    f.nets.append(Net('s', 'dig', f.dig_source('s', (26, 1, 17)), [f.dig_sink('s', (34, 1, 17), E, 0)], min_pulse_rt=2))
    f.align = [[('B0', (34, 1, 0)), ('B1', (34, 1, 6)), ('B2', (34, 1, 12)), ('s', (34, 1, 17))]]
    return f


def build(name, save=True):
    f = FIX[name]()
    t = time.time()
    r = Router(f.w, f.nets, profile=getattr(f, 'profile', None), log=lambda *a: print(*a, flush=True))
    failed = r.run()
    secs = time.time() - t
    align = r.align(f.align) if getattr(f, 'align', None) and not failed else None
    nets = {n.name: ([n.source], n.sinks) for n in f.nets if n.routed}
    lint = f.w.lint(nets)
    res = dict(fixture=name, routed=len(f.nets) - len(failed), nets=len(f.nets), failed=[n.name for n in failed],
               lint=len(lint), lint_first=[str(x) for x in lint[:5]], seconds=round(secs, 2), stats=r.stats,
               report=r.report(), manual_interventions=0, align=align)
    if save:
        os.makedirs(OUT, exist_ok=True)
        lo, hi = f.save(os.path.join(OUT, name + '.schem'))
        res['size'] = [b - a + 1 for a, b in zip(lo, hi)]
        res['blocks'] = len(f.w.blocks)
    return res


if __name__ == '__main__':
    names = sys.argv[1:] or list(FIX)
    for nm in names:
        res = build(nm)
        print(f"{nm:24s} routed {res['routed']}/{res['nets']}  lint {res['lint']}  {res['seconds']}s  "
              + '  '.join(f"{r['net']}:{r['max_rt']}rt" for r in res['report']))
        if res['lint']: print('   lint:', res['lint_first'])
        for g in res.get('align') or []:
            print(f"   align: target {g['target_rt']} rt, skew {g['skew_before']} -> {g['skew_after']} rt, rerouted {g['rerouted']} failed {g['failed']}")
        json.dump(res, open(os.path.join(OUT, nm + '.route.json'), 'w'), indent=1)

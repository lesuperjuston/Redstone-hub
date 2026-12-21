"""Bundle routing fixtures (rsroute/bundle.py): groups of parallel digital wires with clustered drivers
and clustered loads, the V2 counter's controller -> hub pattern that one-at-a-time routing could not do.

  python3 -I autorouter/fixtures/bundle_suite.py [names...]     route, lint, save to fixtures/out/
then  node autorouter/qualify/route_check.mjs autorouter/fixtures/out/<name>.schem   (simulator check)
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault('RS_TURN_T', '1')       # bundle loads are entered from the side
from rsroute.blocks import N, S  # noqa: E402
from rsroute.bundle import route_bundle  # noqa: E402
from rsroute.fixture import Fixture  # noqa: E402
from rsroute.router import DIG_PROFILE, Net, Router  # noqa: E402

OUT = os.path.join(HERE, 'out')
FIX = {}


def fixture(fn):
    FIX[fn.__name__] = fn
    return fn


def _bundle_fixture(name, bounds, k, src_xz, rows, walls=(), y=3):
    """k drivers in a row (pitch 2), each load row = (x0, z, pitch, read side) holding one load per wire."""
    f = Fixture(name, bounds)
    names = ['b%d' % i for i in range(k)]
    srcs = [f.dig_source(n, (src_xz[0] + 2 * i, y, src_xz[1])) for i, n in enumerate(names)]
    clusters = []
    for x0, z, pitch, side in rows:
        clusters.append({n: f.dig_sink(n, (x0 + pitch * i, y, z), side, len(clusters)) for i, n in enumerate(names)})
    for wl in walls: f.wall(*wl)
    t = time.time()
    b = route_bundle(f.w, names, srcs, clusters, y0=y + 2)
    if b is None: raise RuntimeError('no bundle')
    t_bundle = time.time() - t
    for i, n in enumerate(names):
        net = Net(n, 'dig', srcs[i], [b.entry[n]] + [cl[n] for cl in clusters], criticality=2)
        net.taps, net.tap_entry = b.exit_taps[n], b.entry[n]
        f.nets.append(net)
    R = Router(f.w, f.nets, profile=DIG_PROFILE, max_expand=40000, log=print)
    failed = R.run(order=names, restarts=2)
    return f, R, failed, b, t_bundle


@fixture
def b01_two_clusters():
    """5 wires from one driver row to two load rows, around a wall (V2: controller -> both hubs)."""
    return _bundle_fixture('b01_two_clusters', (-10, 0, -10, 70, 16, 50), 5, (0, 0),
                           [(40, 30, 3, S), (10, 40, 3, S)], walls=[(-5, 1, 15, 34, 3, 15)])


@fixture
def b02_three_wires_turns():
    """3 wires, loads on two sides of the drivers (the ribbon has to turn twice)."""
    return _bundle_fixture('b02_three_wires_turns', (-30, 0, -30, 40, 12, 40), 3, (0, 0),
                           [(20, 25, 4, S), (-20, 20, 3, N)])


def build(nm):
    t = time.time()
    f, R, failed, b, t_bundle = FIX[nm]()
    lint = R._lint_nets()
    os.makedirs(OUT, exist_ok=True)
    f.save(os.path.join(OUT, nm + '.schem'))
    rep = [dict(net=n.name, routed=n.routed, arrival={str(k): v for k, v in n.arrival.items()}) for n in f.nets]
    return dict(name=nm, nets=len(f.nets), routed=sum(n.routed for n in f.nets), failed=[n.name for n in failed],
                bundle_columns=len(b.path), bundle_rt=b.delay, bundle_s=round(t_bundle, 2),
                seconds=round(time.time() - t, 1), expansions=R.stats['expansions'], lint=len(lint), report=rep)


if __name__ == '__main__':
    for nm in sys.argv[1:] or list(FIX):
        res = build(nm)
        json.dump(res, open(os.path.join(OUT, nm + '.route.json'), 'w'), indent=1)
        print(f"{nm:24s} routed {res['routed']}/{res['nets']} lint {res['lint']} {res['seconds']}s "
              f"ribbon {res['bundle_columns']} cols {res['bundle_s']}s exp {res['expansions']}")
        for r in res['report']: print('   ', r['net'], sorted(r['arrival'].values()))

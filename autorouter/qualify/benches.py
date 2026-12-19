"""Macro qualification benches: each transmission macro is laid by hand (through the same World checks
the router uses) in every rotation, turns, level changes, branch load and adjacent lanes, then checked
in the simulator with all 256 directed transitions.

  python3 -I autorouter/qualify/benches.py            build benches into qualify/out/
  python3 -I autorouter/qualify/qualify.py            build + simulate + write qualify/results.json
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from rsroute.blocks import DOWN, E, HORIZ, N, S, UP, W, add, left, right  # noqa: E402
from rsroute.fixture import Fixture  # noqa: E402
from rsroute.macros import Node, dig_moves, dig_starts, hex_moves, terminal_moves  # noqa: E402
from rsroute.router import Net  # noqa: E402

OUT = os.path.join(HERE, 'out')
ALL = ('H01', 'H01c', 'H02a', 'H02b', 'H02c', 'D01', 'D01r')


def lay(f, net, node, plan, kind='hex'):
    """plan: list of (macro, pad_offset) where pad_offset is the new node position minus the old one.
    Places each move with full checks. Returns (final node, total macro delay, counts)."""
    w = f.w; delay = 0; used = {}
    for item in plan:
        macro, off = item[0], item[1]; need = item[2] if len(item) > 2 else None
        cands = (hex_moves(w, node, ALL) if kind == 'hex' else
                 dig_starts(w, node.pos, ALL) if node.kind == 'src' else dig_moves(w, node, ALL))
        mv = [m for m in cands if m.macro == macro and tuple(m.node.pos[i] - node.pos[i] for i in range(3)) == off
              and (need != 'pad' or any('concrete' in st for st in m.cells.values()))]
        if not mv: raise ValueError(f'{net.name}: no {macro} move to offset {off} from {node}')
        ok = None
        for m in mv:
            conf, intended, _ = w.check(m.cells, net.name, node.pos)
            if not conf and all(e in intended and e in w.last_true for e in m.required): ok = m; break
        if ok is None: raise ValueError(f'{net.name}: {macro} to {off} from {node} rejected: {conf[:2]} / required link missing')
        mv = ok
        w.place(mv.cells, net.name, node.pos)
        net.cells += list(mv.cells); net.moves.append((macro, mv.cells, node.pos))
        delay += mv.delay; used[macro] = used.get(macro, 0) + 1
        node = mv.node
    return node, delay, used


def finish(f, net, node, macro='H01t'):
    """Terminal piece into the sink pad that sits two blocks ahead."""
    for mv in terminal_moves(f.w, node, net.kind, set(net.sinks)):
        if mv.macro != macro: continue
        conf, intended, hits = f.w.check(mv.cells, net.name, node.pos)
        if not conf and hits:
            f.w.place(mv.cells, net.name, node.pos); net.cells += list(mv.cells)
            return mv.delay
    raise ValueError(f'{net.name}: no terminal into sink from {node}')


def v(d, k=1):
    return (d[0] * k, d[1] * k, d[2] * k)


def bench_rotations(name, unit, reps=4):
    """unit(d) -> plan for one repeat heading d. One net per heading, laid out on a big cross."""
    f = Fixture(name, None)
    meta = {}
    for i, d in enumerate(HORIZ):
        start = (80 * i, 1, 0)               # one arm per heading, far apart
        src = f.hex_source(d and f'r{i}', start, d)
        net = Net(f'r{i}', 'hex', src, []); f.nets.append(net)
        node, delay, used = lay(f, net, Node('S', src, None, d), unit(d) * reps)
        sink = add(node.pos, d, 2)
        f.hex_sink(net.name, sink, d, 0); net.sinks = [sink]
        f.w.sinks.setdefault(sink, set()).add(net.name)
        delay += finish(f, net, node)
        net.arrival = {sink: delay}; net.routed = True
        meta[net.name] = dict(heading=d, macro_delay=delay, used=used)
    return f, meta


def h01(d): return [('H01', v(d, 2))]
def h01c(d): return [('H01c', v(d, 3))]
def h02(d): return [('H02a', v(d, 2)), ('H01', v(d, 2))]
def h02_turnL(d): return [('H02a', add(d, left(d))), ('H01', v(left(d), 2)), ('H02a', add(left(d), d)), ('H01', v(d, 2))]
def h02_turnR(d): return [('H02a', add(d, right(d))), ('H01', v(right(d), 2)), ('H02a', add(right(d), d)), ('H01', v(d, 2))]
def h02_updown(d): return [('H02b', add(UP, d)), ('H01', v(d, 2)), ('H02c', add(d, DOWN)), ('H01', v(d, 2))]


def bench_adjacent(gap):
    """Two parallel H02 lanes `gap` blocks apart (centre to centre), both directions. Fails to build if
    the checker rejects the pitch."""
    f = Fixture(f'q_adjacent_gap{gap}', None)
    meta = {}
    for i, (z, d) in enumerate(((0, E), (gap, E), (2 * gap, W))):
        x0 = 0 if d == E else 40
        src = f.hex_source(f'a{i}', (x0, 1, z), d)
        net = Net(f'a{i}', 'hex', src, []); f.nets.append(net)
        node, delay, used = lay(f, net, Node('S', src, None, d), h02(d) * 4 + h01(d))
        sink = add(node.pos, d, 2); f.hex_sink(net.name, sink, d, 0); net.sinks = [sink]
        f.w.sinks.setdefault(sink, set()).add(net.name)
        delay += finish(f, net, node); net.arrival = {sink: delay}; net.routed = True
        meta[net.name] = dict(macro_delay=delay, used=used)
    return f, meta


def bench_branch():
    """One S pad feeding three branches (H01 ahead, H02a left and right): exact under branch load."""
    f = Fixture('q_branch', None)
    src = f.hex_source('b', (0, 1, 0), E)
    net = Net('b', 'hex', src, []); f.nets.append(net)
    hub, d0, _ = lay(f, net, Node('S', src, None, E), h02(E))
    arms = [(h01(E) * 3, E), ([('H02a', add(N, N))] + h01(N) * 3, N), ([('H02a', add(S, S))] + h01(S) * 3, S)]
    delays = []
    for i, (plan, d) in enumerate(arms):
        node, dl, _ = lay(f, net, hub, plan)
        sink = add(node.pos, d, 2); f.hex_sink('b', sink, d, i); net.sinks.append(sink)
        f.w.sinks.setdefault(sink, set()).add('b')
        delays.append(d0 + dl + finish(f, net, node))
    net.arrival = dict(zip(net.sinks, delays)); net.routed = True
    return f, {'b': dict(macro_delay=delays)}


def bench_digital():
    """D01 dust with repeaters, a staircase up and down, carrying 2 rt pulses."""
    f = Fixture('q_digital', None)
    src = f.dig_source('d', (0, 1, 0))
    net = Net('d', 'dig', src, [], min_pulse_rt=2); f.nets.append(net)
    plan = [('D01', (1, 0, 0))] + [('D01', (1, 0, 0))] * 12 + [('D01r', (2, 0, 0))] + [('D01', (1, 1, 0))] * 3 \
        + [('D01', (1, 0, 0), 'pad')] * 4 + [('D01', (1, -1, 0), 'pad')] * 2 + [('D01', (1, -1, 0))] + [('D01', (1, 0, 0))] * 2 + [('D01r', (2, 0, 0))]
    node, delay, used = lay(f, net, Node('src', src, 15, None), plan, kind='dig')
    sink = add(node.pos, E); f.dig_sink('d', sink, E, 0); net.sinks = [sink]
    f.w.sinks.setdefault(sink, set()).add('d')
    conf, intended, hits = f.w.check({}, 'd')
    net.arrival = {sink: delay}; net.routed = True
    return f, {'d': dict(macro_delay=delay, used=used)}


BENCHES = {
    'q_h01_rot': lambda: bench_rotations('q_h01_rot', h01, 6),
    'q_h01c_rot': lambda: bench_rotations('q_h01c_rot', h01c, 4),
    'q_h02_rot': lambda: bench_rotations('q_h02_rot', h02, 5),
    'q_h02_turnL': lambda: bench_rotations('q_h02_turnL', h02_turnL, 2),
    'q_h02_turnR': lambda: bench_rotations('q_h02_turnR', h02_turnR, 2),
    'q_h02_updown': lambda: bench_rotations('q_h02_updown', h02_updown, 2),
    'q_branch': bench_branch,
    'q_digital': bench_digital,
}
for g in (1, 2, 3):
    BENCHES[f'q_adjacent_gap{g}'] = (lambda g=g: bench_adjacent(g))


def build(name):
    f, meta = BENCHES[name]()
    os.makedirs(OUT, exist_ok=True)
    lint = f.w.lint({n.name: ([n.source], n.sinks) for n in f.nets})
    f.save(os.path.join(OUT, name + '.schem'))
    return f, meta, lint


if __name__ == '__main__':
    for nm in sys.argv[1:] or BENCHES:
        try:
            f, meta, lint = build(nm)
            print(nm, 'built', len(f.w.blocks), 'blocks, lint', len(lint), lint[:3])
        except ValueError as e:
            print(nm, 'REJECTED by checker:', str(e)[:200])

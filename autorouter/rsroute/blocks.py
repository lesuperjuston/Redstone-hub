"""Block-state helpers and the classification the simulator (src/sim.js) uses.

Coordinates are (x, y, z) tuples. Directions are unit vectors. A diode's `facing` names its INPUT side
(Minecraft convention, same as sim.js): comparator[facing=north] reads from north and outputs south.
"""

N, S, E, W, UP, DOWN = (0, 0, -1), (0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)
HORIZ = (N, S, E, W)
ALL6 = (N, S, E, W, UP, DOWN)
DIRNAME = {N: 'north', S: 'south', E: 'east', W: 'west', UP: 'up', DOWN: 'down'}
NAMEDIR = {v: k for k, v in DIRNAME.items()}

TRANSPARENT_WORDS = ('glass', '_slab', '_stairs', 'leaves', 'ice', '_carpet', '_sign', 'banner', 'cauldron',
                     'hopper', 'lectern', 'cake', 'composter', 'chest')
NONSOLID = {'air', 'redstone_wire', 'redstone_torch', 'redstone_wall_torch', 'repeater', 'comparator', 'lever',
            'redstone_block'}
CONTAINERS = {'barrel', 'composter', 'chest', 'hopper', 'cauldron', 'water_cauldron', 'cake', 'dropper',
              'dispenser', 'furnace'}


def add(p, d, k=1):
    return (p[0] + k * d[0], p[1] + k * d[1], p[2] + k * d[2])


def neg(d):
    return (-d[0], -d[1], -d[2])


def left(d):
    """90 degree turn (horizontal)."""
    return (d[2], 0, -d[0])


def right(d):
    return (-d[2], 0, d[0])


_PARSED = {}


def parse(st):
    """'minecraft:comparator[facing=north,mode=compare]' -> ('comparator', {'facing': 'north', ...})
    (cached; treat the returned dict as read-only)"""
    if st is None: return None, {}
    r = _PARSED.get(st)
    if r is not None: return r
    r = _PARSED[st] = _parse(st)
    return r


def _parse(st):
    name, props = st, {}
    if '[' in st:
        name, rest = st.split('[', 1)
        props = dict(kv.split('=', 1) for kv in rest.rstrip(']').split(',') if kv)
    return name.split(':')[-1], props


def fmt(name, props=None):
    name = name if ':' in name else 'minecraft:' + name
    if not props: return name
    return name + '[' + ','.join(f'{k}={v}' for k, v in sorted(props.items())) + ']'


def kind(name):
    if name in ('redstone_torch', 'redstone_wall_torch'): return 'torch'
    if name.endswith('_button'): return 'button'
    if name.endswith('copper_bulb'): return 'bulb'
    return name


_SOLID = {}


def solid(name):
    """Conductive full block (can be powered). Glass and other transparent blocks are not."""
    if name is None: return False
    r = _SOLID.get(name)
    if r is None: r = _SOLID[name] = _solid(name)
    return r


def _solid(name):
    if any(w in name for w in TRANSPARENT_WORDS): return False
    if name in NONSOLID or name.endswith('_button') or name.endswith('copper_bulb'): return False
    return True


def transparent(name):
    return name is not None and (any(w in name for w in TRANSPARENT_WORDS) or name == 'glowstone')


def diode_in(props):
    """Direction from the diode to its rear input."""
    return NAMEDIR[props['facing']]


def diode_out(props):
    return neg(NAMEDIR[props['facing']])


def comparator(out_dir, mode='compare'):
    return fmt('comparator', {'facing': DIRNAME[neg(out_dir)], 'mode': mode})


def repeater(out_dir, delay=1):
    return fmt('repeater', {'facing': DIRNAME[neg(out_dir)], 'delay': str(delay)})


DUST = 'minecraft:redstone_wire'

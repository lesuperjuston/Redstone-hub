"""After finish.py: put the six-colour owner row (../selector_panel, embed version) into the number tile.
Writes country_tile_owner.schem. The row is mirrored left to right, which
centres the colours better and keeps its memory away from the number's wiring. OX, OZ: where its low corner lands."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools')); sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from typed import load_typed  # noqa: E402
from schem import format_state, parse_state  # noqa: E402
OX, OZ = int(os.environ.get('OX', 5)), int(os.environ.get('OZ', 0)); TOP = 19          # TOP: the floor layer inside country_tile.schem
SEL = os.path.join(HERE, '..', 'selector_panel', 'selector_tile_6_embed')
WIRE = ('redstone_wire', 'repeater', 'comparator', 'torch', 'observer')
wire = lambda b: b and any(w in b for w in WIRE)


def row_blocks(sel=None):
    """The tileable selector's own slices, lamps one block down. Its stained glass becomes GLASS; tinted glass hides
    the colour, so the floor block beyond each key shows it instead."""
    r = load_typed((sel or SEL) + '.schem', 'row'); r.blocks = {q: b for q, b in r.blocks.items() if 'minecraft:air' not in b}
    g = os.environ.get('GLASS', 'tinted_glass')
    if g != 'stained_glass':
        for (x, y, z), b in list(r.blocks.items()):
            if '_stained_glass' in b: r.blocks[x, y, z] = 'minecraft:' + g; r.blocks[x, y, z + 2] = b.replace('_stained_glass', '_concrete')
    return r


def flip(b):
    """mirror a block state left to right"""
    n, q = parse_state(b)
    if 'east' in q: q['east'], q['west'] = q['west'], q['east']
    if q.get('facing') in ('east', 'west'): q['facing'] = 'west' if q['facing'] == 'east' else 'east'
    return format_state(n, q)


def contacts(a, b):
    """wiring of one part next to any block of the other, or dust one step up or down from the other's dust"""
    out = []
    for m, n in ((a, b), (b, a)):                    # blocks powered strongly by one part, beside dust of the other
        for (x, y, z), s in m.items():
            if 'torch' in s: q = (x, y + 1, z)
            elif 'repeater' in s or 'comparator' in s:
                f = parse_state(s)[1]['facing']; d = {'north': (0, 1), 'south': (0, -1), 'east': (-1, 0), 'west': (1, 0)}[f]; q = (x + d[0], y, z + d[1])
            else: continue
            if 'concrete' in m.get(q, ''):
                for i, j, k in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0)):
                    t = n.get((q[0] + i, q[1] + j, q[2] + k), '')
                    if wire(t): out.append((q, 'powered ' + m[q], (q[0] + i, q[1] + j, q[2] + k), t))
    for (x, y, z), s in a.items():
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0)):
            t = b.get((x + dx, y + dy, z + dz))
            if t and (wire(s) or wire(t)) and 'concrete' not in t + s: out.append(((x, y, z), s, (x + dx, y + dy, z + dz), t))
            if dy == 0:
                for v in (-1, 1):
                    t = b.get((x + dx, y + v, z + dz))
                    if t and 'redstone_wire' in s and 'redstone_wire' in t: out.append(((x, y, z), s, (x + dx, y + v, z + dz), t))
    return out


def main():
    s = load_typed(f'{HERE}/country_tile.schem', 'country_tile_owner'); m = json.load(open(f'{HERE}/country_tile.json'))
    global TOP
    TOP = -m['origin'][1]
    r = row_blocks(); rm = json.load(open(SEL + '.json'))
    mv = lambda q: (15 - q[0] + OX, q[1] + TOP - 7, q[2] + OZ)
    row = {mv(q): flip(b) for q, b in r.blocks.items()}
    taken = [(q, row[q], s.blocks[q]) for q in row if q in s.blocks and q[1] < TOP]
    if taken: raise SystemExit(f'{len(taken)} cells taken: {taken[:4]}')
    under = {q: b for q, b in s.blocks.items() if q[1] < TOP}
    for c in contacts(row, under): print('touches', *c)
    s.blocks.update(row); s.entities.update({mv(q): e for q, e in r.entities.items()})
    for k, q in rm['probes'].items(): m['probes']['own_' + k] = mv(q)
    s.save(f'{HERE}/country_tile_owner.schem'); json.dump(m, open(f'{HERE}/country_tile_owner.json', 'w'))
    print('bounds', s.bounds(), 'row at x', OX)


if __name__ == '__main__': main()

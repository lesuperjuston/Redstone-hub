"""After finish.py: put the six-colour owner row (../selector_panel, embed version) into the number tile.
Writes country_tile_owner.schem. OX is where the row's x=0 lands."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'risk_tools')); sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from typed import load_typed  # noqa: E402
OX = int(os.environ.get('OX', 1)); TOP = 18          # TOP: the floor layer inside country_tile.schem
SEL = os.path.join(HERE, '..', 'selector_panel', 'selector_tile_6_embed')
WIRE = ('redstone_wire', 'repeater', 'comparator', 'torch', 'observer')
wire = lambda b: b and any(w in b for w in WIRE)


def contacts(a, b):
    """wiring of one part next to any block of the other, or dust one step up or down from the other's dust"""
    out = []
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
    r = load_typed(SEL + '.schem', 'row'); rm = json.load(open(SEL + '.json'))
    mv = lambda q: (q[0] + OX, q[1] + TOP - 7, q[2])
    row = {mv(q): b for q, b in r.blocks.items() if 'minecraft:air' not in b}
    for q in row: assert q not in s.blocks or q[1] == TOP, f'{q} is taken by {s.blocks[q]}'
    under = {q: b for q, b in s.blocks.items() if q[1] < TOP}
    for c in contacts(row, under): print('touches', *c)
    s.blocks.update(row); s.entities.update({mv(q): e for q, e in r.entities.items()})
    for k, q in rm['probes'].items(): m['probes']['own_' + k] = mv(q)
    s.save(f'{HERE}/country_tile_owner.schem'); json.dump(m, open(f'{HERE}/country_tile_owner.json', 'w'))
    print('bounds', s.bounds(), 'row at x', OX)


if __name__ == '__main__': main()

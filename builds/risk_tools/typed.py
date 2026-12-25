"""Load a .schem so that saving it again keeps block entities intact (schem.py must be on sys.path)."""
from schem import Schematic, Tag, parse_state


def load_typed(path, name):
    """Schematic.load drops block-entity ids and byte types, and saving that loses barrel contents: put them back."""
    s = Schematic.load(path); s.name, s.author = name, 'Claude'
    for p, e in s.entities.items():
        kind = parse_state(s.blocks[p])[0].split(':')[1]
        if kind == 'barrel':
            e = {'id': 'minecraft:barrel', 'Items': [dict(i, Slot=Tag(1, i['Slot'])) for i in e['Items']]}
        elif kind == 'comparator':
            e = {'id': 'minecraft:comparator', 'OutputSignal': Tag(3, e['OutputSignal'])}
        elif kind in ('oak_sign', 'oak_wall_sign'):
            side = lambda t: dict(t, has_glowing_text=Tag(1, t['has_glowing_text']))
            e = {'id': 'minecraft:sign', 'is_waxed': Tag(1, 0), 'front_text': side(e['front_text']), 'back_text': side(e['back_text'])}
        else: raise ValueError(kind)
        s.entities[p] = e
    return s

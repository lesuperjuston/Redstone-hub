"""card_display_v3 tile: decoder + back-to-back ROM + front routing + 9x9 face.
Coordinates are the ROM's (rom_b2b): wires leave the ROM through a repeater at z=0 heading -z.
Front routing, every channel the same three moves, all in its own colour of stained glass:
  1. rise: a zig-zag glass ladder in the wire's own column (z -1/-2) up to its entry height
     (no wire in a column crosses another: L1 tops out below L2, L2 below L3),
  2. shift: one sideways run along x at z=-5 (LL at -3, TL at -6) to the entry's column,
  3. straight in to the face entry, with a repeater at z=-6 for the L1/L2 channels.
Face: lamps at z=-13, entry plane z=-8 (face z 5)."""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rom  # noqa: E402
import face  # noqa: E402
import rom_b2b  # noqa: E402
from glyphs import COLOR, CH, LAMPS  # noqa: E402
from schem import BYTE, Tag  # noqa: E402

FACE_Z = -13
YT = 24
ZA = -2
# ch: (rom x, wire h, entry h, entry x, shift z, 2nd repeater (True = z -6, or its z), last z built)
ROUTES = {
    'UR': (0, 10, 10, 0, None, -8, -8),
    'UL': (8, 10, 10, 10, -5, -8, -8),
    'LR': (2, 10, 12, 1, -5, True, -6),
    'CV': (4, 10, 12, 5, -5, True, -6),
    'LL': (6, 10, 12, 9, -3, True, -6),
    'MR': (0, 15, 20, 3, -5, True, -8),
    'BR': (2, 15, 16, 3, -5, True, -8),
    'DD': (4, 15, 18, 3, -5, True, -8),
    'ML': (6, 15, 20, 7, -5, True, -8),
    'BL': (8, 15, 16, 7, -5, True, -8),
    'DU': (4, 22, 22, 3, -5, False, -8),
    'TR': (6, 22, 25, 3, -5, False, -9),
    'TL': (8, 22, 24, 7, -6, False, -8),
}


def route(b, ch, spec):
    xw, hw, hr, xr, zl, rep2, zend = spec
    glass, conc = f'{COLOR[ch]}_stained_glass', f'{COLOR[ch]}_concrete'
    d = lambda x, y, z: b.dust(x, y, z, glass)
    r = hr - hw
    z = -1
    if r:
        # zig-zag in place between z=-2 and z=-1 (odd rise lands at -2);
        # an even rise takes its last step diagonally forward to z=-3
        d(xw, hw, -1)                                      # ladder foot
        zz = -1
        for i in range(1, r + 1):
            zz = -2 if i % 2 else -1
            if i == r and r % 2 == 0:
                zz = -3
            d(xw, hw + i, zz)
        z = zz - 1
    x = xw
    zl = zl if zl is not None else -5
    for zz in range(z, zl - 1, -1):                        # forward at entry height
        d(x, hr, zz)
    step = 1 if xr > x else -1
    while x != xr:                                         # sideways to the entry column
        x += step
        d(x, hr, zl)
    for zz in range(zl - 1, zend - 1, -1):                 # straight in
        if rep2 and zz == (-6 if rep2 is True else rep2):
            b.rep(x, hr, zz, 'south', conc)
        else:
            d(x, hr, zz)


def sign(b, x, y, z, lines, rot=0, sup=True):
    if sup:
        b.put(x, y - 1, z, 'gray_concrete')
    b.put(x, y, z, f'oak_sign[rotation={rot}]')            # 0: text faces +z (behind), 4: faces +x
    msgs = ['{"text":"%s"}' % t for t in (lines + [''] * 4)[:4]]
    side = lambda m: {'messages': m, 'color': 'black', 'has_glowing_text': Tag(BYTE, 0)}
    b.s.entities[(x, y, z)] = {'id': 'minecraft:sign', 'is_waxed': Tag(BYTE, 0),
                               'front_text': side(msgs), 'back_text': side(['{"text":""}'] * 4)}


NAMES = {1: 'A', 10: '10', 11: 'J', 12: 'Q', 13: 'K', 14: 'blank', 15: 'blank'}


def lever_panel(b):
    """Test input: a dust line runs back from the HEX IN comparator; the lever d blocks along it
    gives 15 - d, so each lever is one value and the on lever nearest the tile wins."""
    x, y, z0 = 8, 2, 19
    b.put(x, y, z0, 'redstone_wire', over=True)            # replaces the test wool
    b.put(x, y - 1, z0, 'gray_concrete')
    b.probes.pop('in', None)
    for d in range(15):
        z, v = z0 + d, 15 - d
        if d:
            b.dust(x, y, z)
        b.put(x - 2, y, z, 'red_concrete')
        b.put(x - 1, y, z, 'lever[face=wall,facing=east,powered=false]')
        b.probe(f'lever{v}', x - 1, y, z)
        sign(b, x - 2, y + 1, z, [f'{v} = {NAMES.get(v, str(v))}'], rot=4, sup=False)
    b.put(x - 2, y, z0 + 15, 'red_concrete')
    sign(b, x - 2, y + 1, z0 + 15, ['HEX IN levers', 'one on at a time', 'all off = blank', 'nearest on wins'], rot=4, sup=False)


def build(name='card_display_v3_tile', levers=False):
    rom.FRONT_REP = True
    b = rom_b2b.build(name)
    face.YT, face.ZOFF = YT, FACE_Z
    face.build_face(b, entries_low=YT - 12, side_low=YT - 10)
    for ch, spec in ROUTES.items():
        route(b, ch, spec)
    # labels, read from behind (the input side)
    if levers:
        lever_panel(b)
    else:
        sign(b, 9, 2, 19, ['HEX IN', 'replace wool', 'with 0-15 line'])
    sign(b, 1, 2, 17, ['SCREEN ON', 'power the black', 'block (lever)'])
    for c in CH:
        for (xf, yf) in LAMPS[c]:
            b.probe(f'L{xf}_{yf}', *face.W(xf, yf, 0))
    return b


def build_row(n=2, pitch=12, name='card_display_v3_row'):
    """n tiles side by side, 1-block gap. Probes of tile k > 0 get the suffix _k."""
    t = build()
    from lib import B
    b = B(name)
    for k in range(n):
        dx = k * pitch
        for (x, y, z), st in t.s.blocks.items():
            b.put(x + dx, y, z, st)
        for (x, y, z), e in t.s.entities.items():
            b.s.entities[(x + dx, y, z)] = e
        for p, (x, y, z) in t.probes.items():
            b.probe(p + (f'_{k}' if k else ''), x + dx, y, z)
    return b


if __name__ == '__main__':
    b = build()
    print(b.save(os.path.join(HERE, 'card_display_v3_tile.schem')), len(b.s.blocks))
    r = build_row()
    print(r.save(os.path.join(HERE, 'card_display_v3_row.schem')), len(r.s.blocks))
    lv = build('card_display_v3_levers', levers=True)
    print(lv.save(os.path.join(HERE, 'card_display_v3_levers.schem')), len(lv.s.blocks))

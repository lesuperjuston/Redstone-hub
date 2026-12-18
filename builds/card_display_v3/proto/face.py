"""v3 face: 9x9 segment face (43 lamps, 13 channels) with inverting torch drivers.
Face coords (xf, yf): xf 0..8 left->right as seen from the front, yf 0..8 top->bottom.
World: x = 9 - xf (frame at x=0 and x=10), y = YT - yf, lamps at z = 0, drivers behind (z > 0).
Signal convention: channel ON = segment OFF (the face inverts), as in v2.
Each channel ends at an ENTRY: a cell where its signal comes in from behind/below."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bench'))
from glyphs import CH, LAMPS, COLOR  # noqa: E402
from lib import B  # noqa: E402

YT = 20
ZOFF = 0                            # world z of the lamp plane


def W(xf, yf, z):
    return (9 - xf, YT - yf, z + ZOFF)


class Face:
    def __init__(self, b):
        self.b = b
        self.entries = {}

    def put(self, xf, yf, z, st):
        self.b.put(*W(xf, yf, z), st)

    def mat(self, ch, kind='concrete'):
        return f'{COLOR[ch]}_{kind}'

    def torch_back(self, ch, xf, yf):
        """Wall torch at z=1 on an attachment block at z=2 (both behind the lamp)."""
        self.put(xf, yf, 1, 'redstone_wall_torch[facing=north,lit=true]')
        self.put(xf, yf, 2, self.mat(ch))

    def rep(self, xf, yf, z, ch, sup=None):
        """Repeater pointing toward the face (input from z+1), support one below."""
        self.put(xf, yf, z, 'repeater[facing=south,delay=1]')
        self.put(xf, yf + 1, z, sup or self.mat(ch, 'stained_glass'))

    def dust(self, xf, yf, z, ch, sup='glass'):
        self.put(xf, yf, z, 'redstone_wire')
        if sup:
            self.put(xf, yf + 1, z, self.mat(ch, 'stained_glass') if sup == 'glass' else sup)

    def ladder(self, ch, xf, z0, y_top, y_bot, taps):
        """Zig-zag glass ladder in column xf between z0 and z0+1 from face row y_bot (low, larger yf)
        up to y_top. Dust sits at z0 on rows with the parity of `taps`' rows."""
        par = taps[0] % 2
        for yf in range(y_bot, y_top - 1, -1):
            z = z0 if yf % 2 == par else z0 + 1
            self.put(xf, yf, z, 'redstone_wire')
            self.put(xf, yf + 1, z, self.mat(ch, 'stained_glass'))
        for t in taps:
            assert t % 2 == par


def build_face(b, entries_low=11, side_low=None):
    """entries_low: lowest face row (yf) the vertical ladders run down to (entry at its bottom)."""
    f = Face(b)
    # lamps and frame
    seg = {p: c for c in CH for p in LAMPS[c]}
    for yf in range(9):
        for xf in range(9):
            f.put(xf, yf, 0, 'redstone_lamp' if (xf, yf) in seg else 'black_concrete')
    for yf in range(-1, 10):
        b.put(0, YT - yf, ZOFF, 'black_concrete'); b.put(10, YT - yf, ZOFF, 'black_concrete')
    for xf in range(9):
        f.put(xf, -1, 0, 'black_concrete'); f.put(xf, 9, 0, 'black_concrete')

    # ---- horizontal bars --------------------------------------------------------------------
    # top-right bar (4 lamps, to the centre): attachments powered by dust laid on top (row above)
    for xf in (4, 5, 6, 7):
        f.torch_back('TR', xf, 0)
        f.put(xf, -1, 2, 'redstone_wire')
    f.rep(6, -1, 3, 'TR')
    f.entries['TR'] = W(6, -1, 4)
    # top-left bar: repeater per lamp (supports on row 1), so its feed can't touch TR's top dust
    for xf in (1, 2, 3):
        f.torch_back('TL', xf, 0)
        f.rep(xf, 0, 3, 'TL')
        f.dust(xf, 0, 4, 'TL')
    f.entries['TL'] = W(2, 0, 5)
    # middle and bottom bars: repeater per lamp at z=3, fed by a dust row at z=4
    for ch, xs, yf in (('ML', (1, 2, 3), 4), ('MR', (5, 6, 7), 4), ('BL', (1, 2, 3), 8), ('BR', (5, 6, 7), 8)):
        for xf in xs:
            f.torch_back(ch, xf, yf)
            f.rep(xf, yf, 3, ch)
            f.dust(xf, yf, 4, ch)
        f.entries[ch] = W(xs[1], yf, 5)

    # ---- vertical strokes: torch at bottom + top lamp, the middle lamp lit by the block above
    #      the bottom torch. Standard: attachments z=2, repeaters z=3 and z=4, ladder z=5/6.
    def vertical_std(ch, xf, rows_list, y_bot):
        for (top, mid, bot) in rows_list:
            for yf in (top, bot):
                f.torch_back(ch, xf, yf)
                f.rep(xf, yf, 3, ch)
                f.rep(xf, yf, 4, ch)
            f.put(xf, mid, 1, f.mat(ch))                # lit by the torch below it
        taps = [r for t in rows_list for r in (t[0], t[2])]
        top = min(t[0] for t in rows_list)
        f.ladder(ch, xf, 5, top, y_bot, taps)
        f.entries[ch] = W(xf, y_bot, 5 if y_bot % 2 == taps[0] % 2 else 6)

    vertical_std('CV', 4, [(1, 2, 3), (5, 6, 7)], entries_low)
    vertical_std('LR', 8, [(5, 6, 7)], entries_low)
    vertical_std('LL', 0, [(5, 6, 7)], entries_low)

    # upper outer strokes: torches attach sideways to the column just outside the face
    def vertical_side(ch, xf, out_xf, y_bot):
        face_dir = 'east' if out_xf > xf else 'west'      # out_xf > xf = world x smaller
        for yf in (1, 3):
            f.put(xf, yf, 1, f'redstone_wall_torch[facing={face_dir},lit=true]')
            f.put(out_xf, yf, 1, f.mat(ch))
            f.rep(out_xf, yf, 2, ch)
        f.put(xf, 2, 1, f.mat(ch))
        f.ladder(ch, out_xf, 3, 1, y_bot, [1, 3])
        f.entries[ch] = W(out_xf, y_bot, 3 if y_bot % 2 == 1 else 4)

    vertical_side('UR', 8, 9, side_low or entries_low)
    vertical_side('UL', 0, -1, side_low or entries_low)

    # ---- diagonals
    # DU (7,1),(6,2) share attachment (7,2) at z=1: (7,1) stands on it, (6,2) is a wall torch on it
    f.put(7, 1, 1, 'redstone_torch[lit=true]')
    f.put(6, 2, 1, 'redstone_wall_torch[facing=east,lit=true]')   # attached at xf=7 (world west)
    f.put(7, 2, 1, f.mat('DU'))
    f.rep(7, 2, 2, 'DU')
    # DU (5,3): attachment behind at z=2, powered by dust on top at (5,2,2), fed by a repeater
    f.torch_back('DU', 5, 3)
    f.put(5, 2, 2, 'redstone_wire')
    f.rep(5, 2, 3, 'DU')
    # DU feed row at z=4 (xf 5..7, row 2), plus dust at (7,2,3) into the z=2 repeater
    f.dust(7, 2, 3, 'DU')
    for xf in (5, 6, 7):
        f.dust(xf, 2, 4, 'DU')
    f.entries['DU'] = W(6, 2, 5)
    # DD (5,5) stands on (5,6); (6,6) is a wall torch on (5,6)
    f.put(5, 5, 1, 'redstone_torch[lit=true]')
    f.put(6, 6, 1, 'redstone_wall_torch[facing=west,lit=true]')   # attached at xf=5 (world east)
    f.put(5, 6, 1, f.mat('DD'))
    f.rep(5, 6, 2, 'DD')
    # DD (7,7): attachment behind, dust on top at (7,6,2), fed by a repeater
    f.torch_back('DD', 7, 7)
    f.put(7, 6, 2, 'redstone_wire')
    f.rep(7, 6, 3, 'DD')
    f.dust(5, 6, 3, 'DD')
    for xf in (5, 6, 7):
        f.dust(xf, 6, 4, 'DD')
    f.entries['DD'] = W(6, 6, 5)
    return f


def face_test():
    """Face only, with a test lever at every channel entry (lever ON = segment OFF)."""
    b = B('v3_face_test')
    f = build_face(b)
    for ch, (x, y, z) in f.entries.items():
        if (x, y, z) in b.s.blocks:      # entry is the ladder's bottom dust: lever beside it
            for dx in (1, -1):
                if (x + dx, y, z) not in b.s.blocks and (x + dx, y - 1, z) not in b.s.blocks:
                    x += dx
                    break
            else:
                raise ValueError(f'entry {ch} occupied: {b.s.blocks[(x, y, z)]}')
        if (x, y - 1, z) in b.s.blocks:
            raise ValueError(f'lever support for {ch} occupied: {b.s.blocks[(x, y - 1, z)]}')
        b.put(x, y, z, 'lever[face=floor,facing=north,powered=false]')
        b.put(x, y - 1, z, 'gray_concrete')
        b.probe('lv_' + ch, x, y, z)
    for c in CH:
        for (xf, yf) in LAMPS[c]:
            b.probe(f'L{xf}_{yf}', *W(xf, yf, 0))
    return b


if __name__ == '__main__':
    b = face_test()
    print(b.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'v3_face_test.schem')))

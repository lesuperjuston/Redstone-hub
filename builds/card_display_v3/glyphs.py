"""Appendix A/C of handoff v3: 13 channels on a 9x9 face (TR extended to the centre cell (4,0), J 2026-12-18: 43 lamps). Face coords x 0..8 left->right, y 0..8 top->bottom."""
CH = ['TL', 'TR', 'UR', 'LR', 'BR', 'BL', 'LL', 'UL', 'ML', 'MR', 'CV', 'DU', 'DD']
LAMPS = {
    'TL': [(1, 0), (2, 0), (3, 0)], 'TR': [(4, 0), (5, 0), (6, 0), (7, 0)],
    'UR': [(8, 1), (8, 2), (8, 3)], 'LR': [(8, 5), (8, 6), (8, 7)],
    'BR': [(5, 8), (6, 8), (7, 8)], 'BL': [(1, 8), (2, 8), (3, 8)],
    'LL': [(0, 5), (0, 6), (0, 7)], 'UL': [(0, 1), (0, 2), (0, 3)],
    'ML': [(1, 4), (2, 4), (3, 4)], 'MR': [(5, 4), (6, 4), (7, 4)],
    'CV': [(4, 1), (4, 2), (4, 3), (4, 5), (4, 6), (4, 7)],
    'DU': [(7, 1), (6, 2), (5, 3)], 'DD': [(5, 5), (6, 6), (7, 7)],
}
MASK = {0: 0, 1: 0x03CF, 2: 0x0377, 3: 0x033F, 4: 0x038C, 5: 0x03BB, 6: 0x03FB, 7: 0x000F, 8: 0x03FF,
        9: 0x03BF, 10: 0x04DE, 11: 0x007C, 12: 0x10FF, 13: 0x19C0, 14: 0, 15: 0}
NAME = {0: 'blank', 1: 'A', 10: '10', 11: 'J', 12: 'Q', 13: 'K', 14: 'blank', 15: 'blank'}
# colour code per channel (stained glass / concrete / wool share the dye name)
COLOR = {'TL': 'yellow', 'TR': 'yellow', 'ML': 'lime', 'MR': 'lime', 'BL': 'green', 'BR': 'green',
         'UL': 'light_blue', 'UR': 'light_blue', 'LL': 'purple', 'LR': 'purple', 'CV': 'magenta',
         'DU': 'brown', 'DD': 'brown'}


def lit(v):
    on = set()
    for i, c in enumerate(CH):
        if MASK[v] >> i & 1:
            on |= set(LAMPS[c])
    return on


if __name__ == '__main__':
    assert len({p for c in CH for p in LAMPS[c]}) == 43
    for v in range(16):
        print(v, NAME.get(v, v))
        print('\n'.join(''.join('#' if (x, y) in lit(v) else '.' for x in range(9)) for y in range(9)))

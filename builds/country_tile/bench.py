"""Bench of the two new display parts. python3 bench.py, then node bench.mjs [sim.js with observers]
gauge: value S on a block -> three 5-lamp bars in the floor (S, S-5, S-10), each lamp over its own block
cross: note-block key with four owner lamps under glass around it"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'hex_counter'))
from parts import P

p = P('gauge')
p.wool(0, 0, name='S')
for k in range(3):
    z = 6 * k
    if k:                                                   # carry S down x=0 past the earlier bar, exact strength
        for q in (z - 6,): p.cmp(0, q + 1, 's', 'compare'); p.blk(0, q + 2); p.dust(0, q + 3); p.blk(0, q + 4); p.cmp(0, q + 5, 's', 'compare'); p.blk(0, z)
    p.cmp(1, z, 'e', 'subtract' if k else 'compare')
    if k: p.cmp(1, z + 1, 'n', 'compare'); p.barrel(1, z + 2, 5 * k)
    for i in range(5):
        p.dust(2 + i, z); p.rep(2 + i, z + 1, 's'); p.blk(2 + i, z + 2); p.lamp(2 + i, z + 2, y=2, name=f'L{5 * k + i + 1}')
p.save(HERE + '/bench_gauge.schem')

p = P('cross')
p.put(0, 4, 0, 'note_block'); p.pr('key', 0, 0, 4)
p.put(0, 3, 0, 'observer[facing=up,powered=false]'); p.blk(0, 0, y=2); p.dust(0, 0, y=1); p.pr('pulse', 0, 0, 1)
for n, (x, z) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
    p.put(x, 4, z, 'red_stained_glass'); p.lamp(x, z, y=3, name=f'A{n}'); p.blk(x, z, y=2)
    # drive each arm's block from outside
    p.rep(2 * x, 2 * z, {(1, 0): 'w', (-1, 0): 'e', (0, 1): 'n', (0, -1): 's'}[x, z], y=2)
    p.blk(3 * x, 3 * z, y=2); p.lever(3 * x, 3 * z, f'O{n}', y=3)
p.save(HERE + '/bench_cross.schem')

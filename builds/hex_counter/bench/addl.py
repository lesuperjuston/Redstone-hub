"""Low-digit ADD candidate: addL = (L+n) mod 16, gated by ADD; cA = carry."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('addl', y=1, ox=2, oz=3)
def src(x, z, out, name):          # test producer: compare comparator reading a fill wool behind it
    back = {'s': (0, -1), 'n': (0, 1), 'e': (-1, 0), 'w': (1, 0)}[out]
    p.wool(x + back[0], z + back[1], name=name); p.cmp(x, z, out, mode='compare')
def k15(x, z):                      # constant 15 block powered by a torch underneath
    p.blk(x, z); p.torch(x, z, y=0); p.blk(x, z, y=-1)
# row 0: Cc1 -> BC -> tc -> inv
k15(0, 0); p.cmp(1, 0, 'e'); src(1, -1, 's', 'L1')
p.blk(2, 0)
p.cmp(3, 0, 'e'); src(3, -1, 's', 'n1')
p.cmp(4, 0, 's'); k15(4, -1)
# cA repeater into inv east side, fed by uc (n - C) far east
p.rep(5, 0, 'w'); p.pr('cA', 5, 0)
p.cmp(6, 0, 'w'); p.wool(7, 0, name='n3')
p.cmp(6, -1, 's'); p.rblock(6, -2); src(7, -1, 'w', 'L3')
# MA block; uc' = (n-1) - C into MA from west
p.blk(4, 1)
p.cmp(3, 1, 'e'); p.blk(2, 1)
p.dust(2, 1, y=2); p.dust(1, 1, y=2); p.blk(1, 1); src(0, 1, 'e', 'n2')
p.cmp(3, 2, 'n'); p.rblock(3, 3); src(2, 2, 'e', 'L2')
# gate gA: MA - NADD -> OUT
p.cmp(4, 2, 's'); p.blk(4, 3); p.pr('out', 4, 3)
p.rep(5, 2, 'w'); p.blk(6, 2); p.lever(6, 2, 'nadd', y=2)
p.save(os.path.join(os.path.dirname(__file__), 'addl.schem'))

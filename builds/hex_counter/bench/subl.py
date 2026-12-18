"""Low-digit SUB candidate: subL = (L-n) mod 16, gated by SUB; NB = no borrow (L >= n)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('subl', y=1, ox=2, oz=3)
def src(x, z, out, name):
    back = {'s': (0, -1), 'n': (0, 1), 'e': (-1, 0), 'w': (1, 0)}[out]
    p.wool(x + back[0], z + back[1], name=name); p.cmp(x, z, out, mode='compare')
def k15(x, z):
    p.blk(x, z); p.torch(x, z, y=0); p.blk(x, z, y=-1)
# w = (n-1) - L  -> term1 west side
src(0, 0, 'e', 'n1'); p.blk(1, 0); p.dust(1, 0, y=2); p.blk(2, 0); p.dust(2, 0, y=2)
p.cmp(3, 0, 'e'); src(3, -1, 's', 'L1')
# term1 = 15 - max(w, NB)
p.cmp(4, 0, 's'); k15(4, -1)
p.cmp(5, 0, 'w'); k15(6, 0); p.pr('NB', 5, 0)
p.rep(5, -1, 's'); p.pr('bS', 5, -1)
p.cmp(5, -2, 's'); p.wool(5, -3, name='n2'); src(6, -2, 'w', 'L2')
# MS, term2 = L - n
p.blk(4, 1)
p.cmp(3, 1, 'e'); p.wool(2, 1, name='L3'); src(3, 2, 'n', 'n3')
# gate
p.cmp(4, 2, 's'); p.blk(4, 3); p.pr('out', 4, 3)
p.rep(5, 2, 'w'); p.blk(6, 2); p.lever(6, 2, 'nsub', y=2)
p.save(os.path.join(os.path.dirname(__file__), 'subl.schem'))

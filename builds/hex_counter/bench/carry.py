"""Carry/borrow flags for the high digit: cA = L+n >= 16 (n - (15-L) > 0), bS = n > L (n - L > 0); NcA, NB inverted."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('carry', y=1, ox=2, oz=3)
def k15(x, z):
    p.blk(x, z); p.torch(x, z, y=0); p.blk(x, z, y=-1)
# cA
k15(0, 0); p.cmp(1, 0, 'e'); p.src(1, -1, 's', 'L1')          # C = 15 - L -> U side
p.src(2, -1, 's', 'n1'); p.cmp(2, 0, 's')                       # U = n - C
p.rep(2, 1, 's'); p.blk(2, 2); p.pr('cA', 2, 2)
p.torch(2, 3, wall='s'); p.rep(2, 4, 's'); p.blk(2, 5); p.pr('NcA', 2, 5)
# bS
p.src(7, 0, 'e', 'L2'); p.src(8, -1, 's', 'n2'); p.cmp(8, 0, 's')   # U' = n - L
p.rep(8, 1, 's'); p.blk(8, 2); p.pr('bS', 8, 2)
p.torch(8, 3, wall='s'); p.rep(8, 4, 's'); p.blk(8, 5); p.pr('NB', 8, 5)
p.save(os.path.join(os.path.dirname(__file__), 'carry.schem'))

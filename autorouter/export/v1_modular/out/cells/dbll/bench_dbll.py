"""Low-digit DOUBLE candidate: dblL = 2L mod 16, gated by DBL; cD = L >= 8, NcD = not cD.
A = 15-L, E = A-L, F = 15-E, G = F - cD (low branch, 2L for L<8); B = L - A, H = B-1 (2L-16 for L>=8)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('dbll', y=1, ox=2, oz=3)
def k15(x, z):
    p.blk(x, z); p.torch(x, z, y=0); p.blk(x, z, y=-1)
k15(0, 0); p.cmp(1, 0, 'e'); p.src(1, -1, 's', 'L1'); p.blk(2, 0)          # A1
p.cmp(3, 0, 'e'); p.src(3, -1, 's', 'L2')                                   # E = A - L -> F side
p.cmp(4, 0, 's'); k15(4, -1); p.blk(4, 1)                                    # F = 15 - E
p.cmp(4, 2, 's'); p.ctl(3, 2, 'e', 'cDin'); p.blk(4, 3)                      # G = F - cD
k15(3, 3); p.cmp(3, 4, 's'); p.src(2, 4, 'e', 'L4')                          # A2 = 15 - L
p.src(2, 5, 'e', 'L3'); p.cmp(3, 5, 'e'); p.blk(4, 5)                        # B = L - A2
p.cmp(5, 5, 'e'); p.cmp(5, 6, 'n'); p.barrel(5, 7, 1); p.blk(6, 5)           # H = B - 1
p.cmp(6, 4, 'n'); p.cmp(5, 3, 'e'); p.blk(6, 3)                              # M = max(H, G)
p.cmp(7, 3, 'e'); p.ctl(7, 2, 's', 'ndbl'); p.blk(8, 3); p.pr('out', 8, 3)  # gate
p.rep(4, 6, 's'); p.blk(4, 7); p.torch(4, 8, wall='s'); p.pr('NcD', 4, 8)   # cD -> NcD
p.dust(3, 7); p.pr('cD', 3, 7)
p.save(os.path.join(os.path.dirname(__file__), 'dbll.schem'))

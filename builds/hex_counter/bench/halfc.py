"""HALF candidates: halfH = H/2, halfL = L/2 + 8*odd(H), both gated by HALF."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('halfc', y=1, ox=27, oz=1)
def k15(x, z):
    p.blk(x, z); p.torch(x, z, y=0); p.blk(x, z, y=-1)
p.halver(0, 0); p.wool(17, 2, name='H1')
p.halver(-9, 0, mirror_x=True); p.wool(-26, 2, name='L1')
# halfH gate reads the H halver's output dust
p.cmp(0, 4, 's'); p.blk(0, 5); p.pr('outH', 0, 5)
p.rep(1, 4, 'w'); p.blk(2, 4); p.lever(2, 4, 'nhalf', y=2)
# odd(H) = (H - hH) - hH, hH shared through dust D
p.cmp(-1, 3, 'w', mode='compare'); p.dust(-2, 3)
p.cmp(-2, 2, 'w'); p.blk(-1, 2); p.cmp(-1, 1, 's', mode='compare'); p.wool(-1, 0, name='H2')
p.blk(-3, 2); p.cmp(-3, 3, 's')
p.rep(-3, 4, 's'); p.pr('odd', -3, 4)
for x, z in [(-3, 5), (-4, 5), (-5, 5), (-5, 4)]: p.dust(x, z)
p.rep(-6, 4, 'w')
# E8 = ODD - 7, into B's side
p.cmp(-7, 4, 'w'); p.cmp(-7, 3, 's', mode='compare'); p.barrel(-7, 2, 7)
# A = 15 - hL, B = A - E8, C = 15 - B
p.cmp(-8, 3, 's'); k15(-8, 2)
p.cmp(-8, 4, 's')
p.cmp(-8, 5, 'w'); k15(-7, 5)
p.cmp(-9, 5, 'w'); p.blk(-10, 5); p.pr('outL', -10, 5)
p.rep(-9, 6, 'n'); p.blk(-9, 7); p.lever(-9, 7, 'nhalf2', y=2)
p.save(os.path.join(os.path.dirname(__file__), 'halfc.schem'))

"""Static clamp flags (from Q and N, ready before any press; the hub's op gate picks them up):
  FA = H=15 & cA   (ADD would pass 255 -> force both digits to 15)
  FD = H>=8        (DOUBLE would pass 255)
  ZC = H=0 & bS    (SUB would go below 0 -> force the sub candidates to 0)
Outputs are strongly powered blocks FA (6,0), FD (4,4), ZC (5,10)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('flags2', y=1, ox=2, oz=3)
# FA = (H - 14) - NcA
p.src(0, 0, 'e', 'H1'); p.cmp(1, 0, 'e'); p.cmp(1, -1, 's'); p.barrel(1, -2, 14); p.blk(2, 0)
p.cmp(3, 0, 'e'); p.ctl(3, 1, 'n', 'ncA')
p.blk(4, 0); p.rep(5, 0, 'e'); p.blk(6, 0); p.pr('FA', 6, 0)
# FD = H - 7 (> 0 when H >= 8)
p.src(0, 4, 'e', 'H2'); p.cmp(1, 4, 'e'); p.cmp(1, 3, 's'); p.barrel(1, 2, 7); p.blk(2, 4)
p.rep(3, 4, 'e'); p.blk(4, 4); p.pr('FD', 4, 4)
# ZC = bS - Hnz
p.ctl(1, 10, 'e', 'bS')
p.src(2, 8, 's', 'H3'); p.rep(2, 9, 's')
p.cmp(2, 10, 'e'); p.blk(3, 10); p.rep(4, 10, 'e'); p.blk(5, 10); p.pr('ZC', 5, 10)
p.save(os.path.join(os.path.dirname(__file__), 'flags2.schem'))

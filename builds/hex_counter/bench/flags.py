"""Clamp flags: FILL = (H=15 & ADD & cA) | (H>=8 & DBL);  ZERO = (H=0 & SUB & bS) | RST.  Outputs are strong blocks FB, ZB."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('flags', y=1, ox=2, oz=3)
# F1 = (H - 14) - max(NADD, NCA)
p.src(0, 0, 'e', 'H1'); p.cmp(1, 0, 'e'); p.cmp(1, -1, 's'); p.barrel(1, -2, 14); p.blk(2, 0)
p.cmp(3, 0, 'e'); p.ctl(3, -1, 's', 'nadd'); p.ctl(3, 1, 'n', 'ncA')
p.blk(4, 0); p.rep(5, 0, 'e'); p.blk(6, 0); p.rep(6, 1, 's')
# F2 = (H - 7) - NDBL
p.src(0, 4, 'e', 'H2'); p.cmp(1, 4, 'e'); p.cmp(1, 3, 's'); p.barrel(1, 2, 7); p.blk(2, 4)
p.cmp(3, 4, 'e'); p.ctl(3, 5, 'n', 'ndbl')
p.blk(4, 4); p.rep(5, 4, 'e'); p.blk(6, 4); p.rep(6, 3, 'n')
p.blk(6, 2); p.pr('FILL', 6, 2)
# Z1 = bS - max(Hnz, NSUB); ZB = Z1 | RST
p.wool(1, 10, name='bS')          # becomes the routed bS block
p.src(2, 8, 's', 'H3'); p.rep(2, 9, 's')
p.cmp(2, 10, 'e'); p.ctl(2, 11, 'n', 'nsub')
p.blk(3, 10); p.rep(4, 10, 'e'); p.blk(5, 10); p.ctl(5, 11, 'n', 'rst'); p.pr('ZERO', 5, 10)
p.save(os.path.join(os.path.dirname(__file__), 'flags.schem'))

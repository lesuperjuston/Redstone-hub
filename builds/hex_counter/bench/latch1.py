"""LFF003-style hex D latch, write via lever (test)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('latch1', y=1, ox=0, oz=0)
p.blk(0, 0); p.lever(0, 0, 'w', y=2)
p.torch(0, 1, wall='s')
p.dust(0, 2); p.cmp(1, 2, 's')
p.cmp(0, 3, 's'); p.cmp(1, 3, 'w'); p.rblock(2, 3)
p.blk(0, 4); p.dust(1, 4)
p.wool(1, 1, name='d')
p.pr('q', 0, 3)
p.save(os.path.join(os.path.dirname(__file__), 'latch1.schem'))

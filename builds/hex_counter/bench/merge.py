"""One digit's op gates + merge + single hex latch."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('merge', y=1, ox=5, oz=5)
p.blk(0, 0)                                              # B1
p.cmp(-1, 0, 'e'); p.cmp(-2, 0, 'e', mode='compare'); p.wool(-3, 0, name='a')     # gA <- RA <- a
p.cmp(0, -1, 's'); p.cmp(0, -2, 's', mode='compare'); p.wool(0, -3, name='d')     # gD <- RD <- d
p.cmp(1, 0, 'w'); p.cmp(2, 0, 'w', mode='compare'); p.wool(3, 0, name='s')        # gS <- RS <- s
p.cmp(0, 1, 's', mode='compare'); p.blk(0, 2); p.pr('db', 0, 2)                    # R1 -> DB
p.ctl(-1, -1, 's', 'nadd')                               # NW corner -> gA
p.ctl(1, -1, 'w', 'ndbl')                                # NE corner -> gD
p.rep(1, 1, 'n'); p.blk(1, 2); p.dust(1, 2, y=2); p.blk(2, 2); p.dust(2, 2, y=2)
p.blk(3, 2); p.lever(3, 2, 'nsub', y=2)                  # SE corner -> gS, fed weakly from above
p.cmp(-1, 2, 'e', mode='compare'); p.wool(-2, 2, name='h')                         # half relay -> DB
# latch (LFF003 mirrored, repeater write gate)
p.cmp(0, 3, 's'); p.dust(1, 3); p.blk(1, 3, y=2); p.rep(2, 3, 'w'); p.blk(3, 3); p.lever(3, 3, 'nw', y=2)
p.cmp(1, 4, 's'); p.cmp(0, 4, 'e'); p.b15(-1, 4)
p.blk(1, 5); p.dust(0, 5); p.pr('q', 1, 5)
p.save(os.path.join(os.path.dirname(__file__), 'merge.schem'))

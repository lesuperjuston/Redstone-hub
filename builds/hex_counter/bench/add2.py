"""Hex digit full adder, spacious bench version. r = (a+b+cin) mod 16, CO = carry."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from parts import P
b = P('hex adder digit', y=1, ox=1, oz=2)
# ---- chain P: C = 15-a, t = C-b, T1 = t-C1, relay, Rnc = 15-T1, Rn2 = Rnc - (CO|NARITH)
b.rblock(2, 0)
b.cmp(2, 1, 's'); b.cmp(3, 1, 'w', 'compare'); b.wool(4, 1, name='a1')        # Cc, side a
b.cmp(2, 2, 's'); b.cmp(3, 2, 'w', 'compare'); b.wool(4, 2, name='b1')        # Tc, side b
b.blk(2, 3); b.rep(3, 3, 'e')                                                  # TN node, TD
b.cmp(2, 4, 's'); b.cmp(1, 4, 'e'); b.composter(0, 4, 1)                       # T1c, C1c = ONE - NCIN
for z in (1, 2, 3): b.rep(1, z, 's')                                           # NCIN column
b.lever(1, -1, 'ncin'); b.rep(1, 0, 's')
b.cmp(2, 5, 's', 'compare')                                                    # relay
b.cmp(2, 6, 'e'); b.rblock(1, 6)                                               # Rnc = 15 - T1
b.cmp(3, 6, 'e'); b.rep(3, 7, 'n')                                              # Rn2c, gate = CO
b.dust(4, 6); b.pr('rn', 4, 6)
# ---- chain Q: D = 15-b, u = a-D, UN node, Rc = u - (NC1|NARITH)
b.rblock(7, 0)
b.cmp(7, 1, 's'); b.cmp(6, 1, 'e', 'compare'); b.wool(5, 1, name='b2')         # Dc
b.cmp(7, 2, 'e'); b.cmp(6, 2, 'e', 'compare'); b.wool(5, 2, name='a2')         # Uc = a - D
b.blk(8, 2); b.rep(8, 3, 's'); b.dust(8, 4)                                    # UN, UD -> CO node (8,4)
b.cmp(9, 2, 'e'); b.cmp(9, 1, 's'); b.composter(9, 0, 1)                        # Rc, NC1c = ONE - CIN
b.rep(10, 1, 'w'); b.lever(11, 1, 'cin')                                        # CIN into NC1c side
b.dust(10, 2); b.pr('rc', 10, 2)
# TD route to CINt side
for x, z in [(4, 3), (4, 4), (5, 4), (6, 4), (6, 5)]: b.dust(x, z)
b.rep(7, 5, 'e'); b.cmp(8, 5, 'n'); b.rep(8, 6, 'n'); b.lever(8, 7, 'cin2')      # CINt = CIN - TD -> CO node
b.rep(9, 4, 'e'); b.dust(10, 4); b.pr('co', 10, 4)                              # CO out
# CO back to Rn2c side (3,7) via row 9
for z in range(5, 10): b.dust(10, z)
b.rep(9, 9, 'w')
for x in range(3, 9): b.dust(x, 9)
b.dust(3, 8)
b.save(os.path.join(os.path.dirname(__file__), 'add2.schem'))

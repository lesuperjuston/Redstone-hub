"""BUSY extender ("settling" hold): keeps the controller's BLK row high after a write until the datapath
has settled, so a fresh press is only accepted once every candidate is valid again.

S (local -3,0): block strongly powered when idle, unpowered during the write (the NWL source).
W+ = wall torch on S (lit only during the write).
  SET line  (z 2): W+ delayed by NSET repeaters (delay 4) so SET lands while END is still high.
  RESET line(z-2): W+ through NRST repeaters (delay 4) -> into Q0 from the north.
  Torch RS latch at the east end; TA lit = holding.  OUT line (z 0) back west into block OUTB (1,0)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
NRST = int(os.environ.get('SETTLE_N', 32))      # reset delay = 4 * NRST rt
NSET = int(os.environ.get('SETTLE_SET', 4))
p = P('settle', y=1, ox=4, oz=3)
E = int(os.environ.get('SETTLE_E', 30))
p.blk(-3, 0); p.pr('S', -3, 0)
if not hasattr(p, 'hex'): p.lever(-3, 0, 'nwl', y=2)
p.torch(-2, 0, wall='e'); p.pr('wp', -2, 0)
# SET line: (-2,1),(-2,2) dust, repeaters east along z2 up to E-1
p.dust(-2, 1); p.dust(-2, 2)
for i, x in enumerate(range(-1, E)):
    if i < NSET: p.rep(x, 2, 'e', delay=4)
    elif (x - (-1 + NSET)) % 12 == 0 or x == E - 1: p.rep(x, 2, 'e')
    else: p.dust(x, 2)
# RESET line (z 4, south of everything): branch down the SET feed column, repeaters east, then around the
# latch's east side and into Q0 from the north
p.dust(-2, 3); p.dust(-2, 4); p.dust(-2, 5); p.dust(-2, 6)
xs = list(range(-1, E + 5))
for i, x in enumerate(xs):
    if i < NRST: p.rep(x, 6, 'e', delay=4)
    elif (i - NRST) % 10 == 0: p.rep(x, 6, 'e')
    else: p.dust(x, 6)
p.dust(E + 5, 6); p.dust(E + 5, 5); p.dust(E + 5, 4); p.rep(E + 5, 3, 'n'); p.dust(E + 5, 2); p.dust(E + 5, 1); p.dust(E + 5, 0); p.dust(E + 5, -1); p.dust(E + 5, -2)
for x in (E + 4, E + 3, E + 2, E + 1): p.dust(x, -2)
p.rep(E + 1, -1, 's')
# latch: Q1 (E,2) set from west; TB wall torch south of Q1 -> dust east and up into Q0 (E+1,0) from the east
p.blk(E, 2); p.blk(E + 1, 0)
p.torch(E, 3, wall='s'); p.pr('TB', E, 3)
for c in [(E + 1, 3), (E + 2, 3), (E + 3, 3), (E + 3, 2), (E + 3, 1), (E + 3, 0), (E + 2, 0)]: p.dust(*c)
p.torch(E, 0, wall='w'); p.pr('TA', E, 0)                   # TA on Q0 (west face)
p.dust(E, 1)                                                 # TA -> Q1 from the north
# OUT: TA -> dust (E-1,0) -> repeaters west along z0 -> OUTB (1,0)
p.dust(E - 1, 0)
for x in range(E - 2, 1, -1):
    if (E - 2 - x) % 12 == 0 or x == 2: p.rep(x, 0, 'w')
    else: p.dust(x, 0)
p.blk(1, 0); p.pr('OUT', 1, 0)
p.save(os.path.join(os.path.dirname(__file__), 'settle.schem'))

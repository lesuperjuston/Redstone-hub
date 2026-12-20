"""One digit's hub: pre-gate clamp adjust (FA / FD force 15, ZC forces 0), 4 op gates, max merge, hex latch.

Candidates arrive ungated at targets a (add), d (dbl), s (sub), h (half). The clamp signals are static
(computed from Q and N before the press), so only the op gates sit on the press -> latch path:
  NA -> gate (1 rt) -> B1 -> R1 (1 rt) -> DB -> latch.
RESET = every gate closed -> DB = 0.
Write: nw low for 2 rt.  Q root: block R (1,7) read from the latch output q (1,5).
HUB_TESTQ=1 replaces q with a fill wool (open loop, for combinational tests of the full datapath)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('hub', y=1, ox=7, oz=6)


def tgt(x, z, name, out):
    """hex input block that also takes a clamp repeater: routed target in the assembly, src-fed block on the bench"""
    if hasattr(p, 'hex'): p.wool(x, z, name=name); return
    b = {'e': (-1, 0), 's': (0, -1)}[out]
    p.blk(x, z); p.src(x + b[0], z + b[1], out, name)


p.blk(0, 0)                                                          # B1 = max of gates
# add arm (west): A0 <- candidate, FA; RA, RA2 relay; gA gate
p.cmp(-1, 0, 'e'); p.cmp(-2, 0, 'e', mode='compare'); p.cmp(-3, 0, 'e', mode='compare')
tgt(-4, 0, 'a', 'e'); p.ctl(-4, -1, 's', 'FA')
p.ctl(-1, -1, 's', 'nadd')
# dbl arm (north)
p.cmp(0, -1, 's'); p.cmp(0, -2, 's', mode='compare'); p.cmp(0, -3, 's', mode='compare')
tgt(0, -4, 'd', 's'); p.ctl(1, -4, 'w', 'FD')
p.ctl(1, -1, 'w', 'ndbl')
# sub arm (east): S0 -> Zs (ZC subtract) -> relays -> gS
p.cmp(1, 0, 'w'); p.cmp(2, 0, 'w', mode='compare'); p.cmp(3, 0, 'w', mode='compare'); p.cmp(4, 0, 'w', mode='compare')
p.cmp(5, 0, 'w'); p.ctl(5, -1, 's', 'ZC'); p.wool(6, 0, name='s')
p.rep(1, 1, 'n'); p.blk(1, 2)                                         # gS side: block weakly powered from above
if hasattr(p, 'hex'): p.lever(1, 2, 'nsub', y=2)                      # assembly: dig3 endpoint
else: p.dust(1, 2, y=2); p.blk(1, 2, y=3); p.lever(1, 2, 'nsub', y=4)
# R1 -> DB; half arm (west, z2): h -> gH -> relay -> DB
p.cmp(0, 1, 's', mode='compare'); p.blk(0, 2); p.pr('db', 0, 2)
p.cmp(-1, 2, 'e', mode='compare'); p.cmp(-2, 2, 'e'); p.wool(-3, 2, name='h'); p.ctl(-2, 3, 'n', 'nhalf')
# latch (LFF003 mirrored, repeater write gate)
p.cmp(0, 3, 's'); p.dust(1, 3); p.blk(1, 3, y=2); p.rep(2, 3, 'w'); p.ctl(3, 3, 'w', 'nw')
p.cmp(1, 4, 's'); p.cmp(0, 4, 'e'); p.b15(-1, 4)
if os.environ.get('HUB_TESTQ'):
    p.wool(1, 5, name='q')
else:
    p.blk(1, 5); p.pr('q', 1, 5)
p.dust(0, 5)
p.cmp(1, 6, 's', mode='compare'); p.blk(1, 7); p.pr('Q', 1, 7)
p.save(os.path.join(os.path.dirname(__file__), 'hub.schem'))

"""Controller bench: 5 op input columns (edge detect + locked-repeater op latch), timing spacer, coincident-press reject (AMB).

Columns (pitch 4, lanes L M R G) flow south. Shared rows run along x at y2/y3 (dust humps over diodes):
  z1 BLK  (= END)      -> each column's P west side (tap dust at (L,2))
  z3 LOCK (= ANY-END)  -> each column's lock diode (R,3) via its back block (G,3)
  z5 ANY  (OR of AO)   <- each column's AO through dust (R,4)
Timing block (x 8..13) sits between columns 1 and 2.
Outputs per column: NA (L lane, 15 = op closed), A+ (M lane).  Global: NWL (15 idle, 0 = write).
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P

OPS = ['add', 'sub', 'dbl', 'half', 'rst']
X0 = [0, 4, 16, 20, 24]
p = P('ctrl', y=1)
IDEL = int(os.environ.get('IDEL', 4))
ADEL = int(os.environ.get('ADEL', 3))


def hump(x, z, top=3):
    """Block at y top-1 with dust on it (bus crossing over a diode)."""
    p.blk(x, z, y=top - 1); p.dust(x, z, y=top)


def flat(x, z):
    p.blk(x, z, y=1); p.dust(x, z, y=2)


def column(c, op):
    x0 = X0[c]; L, M, R, G = x0, x0 + 1, x0 + 2, x0 + 3
    # input + edge detector (Idel on the west lane)
    p.blk(M, 0); X, Y, Z = p.at(M, -1); p.put(X, Y, Z, 'lever[face=wall,facing=north,powered=false]'); p.probe('in_' + op, X, Y, Z)
    p.dust(L, 0); p.rep(L, 1, 's', delay=IDEL); p.dust(L, 2)          # Idel -> P west side
    p.rep(M, 1, 's'); p.cmp(M, 2, 's')                                 # I, P = I - max(Idel, BLK)
    # BLK row z0 (humps over Idel dust and IB) -> rep (R,1) -> dust (R,2) -> P east side and LC north side (15)
    hump(L, 0); hump(M, 0); flat(R, 0); flat(G, 0)
    p.rep(R, 1, 's'); p.dust(R, 2)
    # op latch: A repeater, locked by LC = LOCK - BLK (comparator facing west, rear block (G,3) under LOCK dust)
    p.rep(M, 3, 's', delay=ADEL); p.cmp(R, 3, 'w'); p.pr('lc_' + op, R, 3)
    hump(L, 3); hump(M, 3); hump(R, 3); flat(G, 3)
    # AO; NA torch on its east face; A+ repeater south; ANY dust on its west face
    p.blk(M, 4); p.pr('a_' + op, M, 4)
    p.torch(R, 4, wall='e'); p.rep(R, 5, 's'); p.pr('na_' + op, R, 5)
    if op == 'rst': p.rep(M, 5, 's'); p.pr('ap_' + op, M, 5)
    p.dust(L, 4)
    flat(L, 5); hump(M, 5); hump(R, 5); flat(G, 5)


for c, op in enumerate(OPS):
    column(c, op)

# ---------------------------------------------------------------- spacer x 8..15 (timing + AMB)
# ANY is split: W01 (add,sub) x 0..13 and W23R (dbl,half,rst) x 15..27, gap at x14.
# Each segment restores into the shared LOCK row with its own RA (13,4) / (15,4).
for x in range(8, 16):
    flat(x, 3)                                   # LOCK row
    flat(x, 0)                                   # BLK row
flat(8, 5); hump(9, 5); flat(10, 5); hump(11, 5); flat(12, 5); flat(13, 5)   # W01 extension (humps over side dust / BS)
flat(15, 5)                                      # W23R extension
p.rep(13, 4, 'n'); p.rep(15, 4, 'n')             # RA_W01, RA_W23R -> LOCK
p.pr('lock', 9, 3, 2); p.pr('blk', 9, 0, 2); p.pr('w01', 8, 5, 2); p.pr('w23', 15, 5, 2)
p.pr('any', 9, 3, 2)
# S = LOCK edge: rear (11,3) LOCK block, side = LOCK via dust (9,4) + rep (10,4) delay 2
p.dust(9, 4); p.rep(10, 4, 'e', delay=2); p.cmp(11, 4, 's'); p.pr('s', 11, 4)
p.blk(11, 5)                                     # BS
A_DELAY = int(os.environ.get('A_DELAY', 2))
p.rep(11, 6, 's', delay=A_DELAY); p.blk(11, 7)   # write delay -> BW
p.torch(11, 8, wall='s')                         # write torch (15 idle)
p.dust(11, 9); p.blk(11, 9, y=2); p.pr('j1', 11, 9)   # J1 (cap cuts the X lines off it)
p.rep(11, 10, 's'); p.dust(11, 11); p.pr('j2', 11, 11)   # J2: CROSS
p.rep(11, 12, 's'); p.pr('nwl', 11, 12); p.rep(11, 13, 's'); p.rep(11, 14, 's')
# END at y0: dust under BW -> reps east -> riser north at x14 -> BLK row
D = [int(v) for v in os.environ.get('END_D', '4,4,4,4,1').split(',')]
p.dust(11, 7, y=0); p.rep(12, 7, 'e', delay=D[0], y=0); p.rep(13, 7, 'e', delay=D[1], y=0); p.blk(14, 7, y=0)
p.rep(14, 6, 'n', delay=D[2], y=0); p.blk(14, 5, y=0); p.rep(14, 4, 'n', delay=D[3], y=0); p.blk(14, 3, y=0)
p.rep(14, 2, 'n', delay=D[4], y=0); p.blk(14, 1, y=0); p.dust(14, 1); p.pr('end', 14, 1)

# ---------------------------------------------------------------- AMB
# X01 = W01 - max(NA0, NA1): both add and sub latched.  Same for X23 (dbl, half).
def xunit(o):
    """o = x0 of the left column. NA lanes at o+2, o+6 -> strong blocks at z6 feed side dust o+3, o+5."""
    nl, nr, xc = o + 2, o + 6, o + 4
    p.blk(nl, 6); p.blk(nr, 6); p.dust(nl + 1, 6); p.dust(nr - 1, 6); p.blk(nl + 1, 6, y=2)
    p.cmp(xc, 6, 's'); p.pr('x' + str(o), xc, 6)
    for z in range(7, 11):
        p.rep(nl, z, 's'); p.rep(nr, z, 's')
xunit(0); xunit(16)
# X01 route -> J1 west: (4,7),(4,8) y1, (5,8) y2, hump (6,8) over NA1, (7,8),(7,9),(8,9) y2, hump (9,9) over NW01 dust, (10,9) y2
p.dust(4, 7); p.dust(4, 8); flat(5, 8); hump(6, 8); flat(7, 8); flat(7, 9); flat(8, 9); hump(9, 9); flat(10, 9); flat(10, 10); p.blk(9, 10, y=2); hump(11, 10)   # -> over NWL rep -> joins X23 line
# X23 route -> J1 east along z7: block+dust (20,7), (19,7), hump (18,7) over NA lane, (17,7),(16,7), hump (15,7) over NW23R dust,
# (14,7),(13,7),(12,7),(12,8) y2, then (12,9) y1
flat(20, 7); flat(19, 7); hump(18, 7); flat(17, 7); flat(16, 7); hump(15, 7)
for x in (14, 13, 12): flat(x, 7)
flat(12, 8); flat(12, 9); flat(12, 10); p.dust(12, 11)   # -> J2 east
# CROSS = W01 and W23R and not RST: NOR block XC (9,11) fed by NW01 (north), NW23R + AR (south); CROSS torch (10,11) -> J2
p.torch(8, 6, wall='s'); p.pr('nw01', 8, 6)
for z in range(6, 11): p.dust(9, z)
p.blk(9, 11); p.torch(10, 11, wall='e'); p.pr('cross', 10, 11)
p.torch(15, 6, wall='s'); p.pr('nw23', 15, 6)
for z in range(7, 14): p.dust(15, z)
p.dust(14, 13); p.dust(13, 13); flat(12, 13); hump(11, 13); flat(10, 13); p.dust(9, 13); p.dust(9, 12)
# AR: RST A+ (25,5) -> dust (25,6..9) -> y2 west along z9 (humps over NA lanes 22, 18) -> rep (16,9) w -> NW23R line
for z in range(6, 10): p.dust(25, z)
for x in (24, 23, 21, 20, 19, 17): flat(x, 9)
hump(22, 9); hump(18, 9); p.rep(16, 9, 'w'); p.pr('ar', 16, 9)

out = os.path.join(os.path.dirname(__file__), 'ctrl.schem')
print(p.save(out))

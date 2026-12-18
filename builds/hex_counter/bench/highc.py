"""High-digit candidates: ADDH = cA ? H+1 : H; SUBH = NB ? H : H-1; DBLH = cD ? 2H+1 : 2H (H>=8 -> 15)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from parts import P
p = P('highc', y=1, ox=4, oz=6)
# ---- ADDH at x 0..6
p.cmp(1, 0, 'e'); p.wool(0, 0, name='Ha'); p.ctl(1, -1, 's', 'cA')
p.blk(2, 0); p.pr('add', 2, 0)
p.cmp(2, 1, 'n'); p.b15(2, 2); p.ctl(1, 1, 'e', 'NcA')
p.dust(3, 1); p.dust(4, 1); p.cmp(5, 1, 'w'); p.b15(6, 1); p.src(5, 2, 'n', 'Hb')
# ---- SUBH at x 10..
p.cmp(11, 0, 'e'); p.wool(10, 0, name='Hc'); p.ctl(11, -1, 's', 'bS')
p.blk(12, 0); p.pr('sub', 12, 0)
p.cmp(12, 1, 'n'); p.dust(12, 2); p.dust(12, 3); p.src(12, 4, 'n', 'Hd'); p.ctl(11, 1, 'e', 'NB')
# ---- DBLH at x 18..
o = 19
p.cmp(o + 1, 0, 'e'); p.b15(o, 0)
p.cmp(o + 1, -1, 's'); p.cmp(o + 1, -2, 's'); p.b15(o + 1, -3)
p.src(o, -2, 'e', 'He'); p.src(o, -1, 'e', 'Hf')
p.ctl(o + 1, 1, 'n', 'cD')
p.blk(o + 2, 0); p.pr('dbl', o + 2, 0)
p.cmp(o + 3, 0, 'w'); p.b15(o + 4, 0); p.ctl(o + 3, -1, 's', 'NcD')
p.dust(o + 3, 1); p.dust(o + 3, 2); p.cmp(o + 3, 3, 'n'); p.cmp(o + 3, 4, 'n'); p.b15(o + 3, 5)
p.src(o + 4, 4, 'w', 'Hg'); p.src(o + 4, 3, 'w', 'Hh')
p.save(os.path.join(os.path.dirname(__file__), 'highc.schem'))

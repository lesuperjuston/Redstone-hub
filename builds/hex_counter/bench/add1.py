import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from parts import P
b = P('add stage1', y=1, ox=2, oz=3)
b.wool(3, -1, name='B'); b.cmp(3, 0, 's', 'compare'); b.dust(3, 1)
b.torch(4, -1); b.cmp(4, 0, 's')                      # Cc = 15 - a
b.wool(5, -2, name='A1'); b.cmp(5, -1, 's', 'compare'); b.dust(5, 0)
b.torch(2, 0); b.cmp(2, 1, 's')                       # Dc = 15 - b
b.cmp(2, 2, 'w')                                       # Uc = a - (15-b)
b.blk(3, 2); b.dust(3, 3); b.cmp(3, 4, 'n', 'compare'); b.wool(3, 5, name='A2')
b.cmp(4, 1, 's'); b.dust(4, 2); b.pr('t', 4, 2)       # Tc = C - b
b.dust(1, 2); b.pr('u', 1, 2)
b.save(os.path.join(os.path.dirname(__file__), 'add1.schem'))

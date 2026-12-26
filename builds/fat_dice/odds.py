"""Fat Dice winning chances for a perfect player: python3 odds.py. Lists hold 0..4 rerolls; "one-die" = one die per reroll, "any" = any number of dice."""
import itertools as I
from functools import lru_cache
from math import comb
from collections import Counter
S6=list(I.combinations_with_replacement(range(1,7),6))
def reach(d,allu):
    s={0}
    for x in d:
        s={a+b for a in s for b in ((x,-x) if allu else (x,-x,0))}
    return s
P6=Counter(tuple(sorted(r)) for r in I.product(range(1,7),repeat=6)); T6=6**6
def tgt(n):
    c=Counter({0:1})
    for _ in range(n):
        e=Counter()
        for a,b in c.items():
            for f in range(1,7): e[a+f]+=b
        c=e
    return {k:v/6**n for k,v in c.items()}
R={k:Counter(tuple(sorted(r)) for r in I.product(range(1,7),repeat=k)) for k in range(7)}
def solve(allu):
    RE={d:reach(d,allu) for d in S6}
    out={}
    subs={d:{tuple(k) for r in range(6) for k in I.combinations(d,r)} for d in S6}
    out0={};one={};anyn={}
    for t in range(1,37):
        W0={d:float(t in RE[d]) for d in S6}
        def ev(W): return sum(P6[d]*W[d] for d in S6)/T6
        W=W0; o=[ev(W)]
        for _ in range(4):
            W={d:max([W0[d]]+[sum(W[tuple(sorted(d[:i]+d[i+1:]+(f,)))] for f in range(1,7))/6 for i in range(6)]) for d in S6}
            o.append(ev(W))
        # any number of dice per reroll
        V=W0; a=[ev(V)]
        for _ in range(4):
            K={}
            for d in S6: K[d]=V[d]
            for r in range(5,-1,-1):
                for k in I.combinations_with_replacement(range(1,7),r):
                    K[k]=sum(K[tuple(sorted(k+(f,)))] for f in range(1,7))/6
            V={d:max([W0[d]]+[K[k] for k in subs[d]]) for d in S6}
            a.append(ev(V))
        out[t]=(o,a)
    return out
if __name__ == '__main__':
    for allu in (True,False):
        o=solve(allu); print("ALL SIX" if allu else "ANY SUBSET")
        for t in (1,3,7,10,14,18,21,24,28,30,33,36): print(t,[round(x,3) for x in o[t][0]],[round(x,3) for x in o[t][1]])
        for n in range(1,9):
            g=tgt(n); print("n",n,"one-die:",[round(sum(p*o[t][0][i] for t,p in g.items() if t<37),3) for i in range(5)],"any:",[round(sum(p*o[t][1][i] for t,p in g.items() if t<37),3) for i in range(5)])

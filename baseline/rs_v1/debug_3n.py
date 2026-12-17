import sys
from build_3n import make
from sim import Sim
L, order, lamps = make(); L.route_all(order, verbose=False); sch = L.build()
levers = sorted([p for p, s in sch.blocks.items() if "lever" in s], key=lambda p: p[2])
def expect(N):
    a=[bool(N>>i&1) for i in range(4)]+[False]; v={f"a{i}":a[i] for i in range(4)}
    SUB=lambda r,s: r and not s; XOR=lambda x,y: SUB(x,y) or SUB(y,x)
    c=False
    for k in range(1,5):
        x,y=a[k],a[k-1]; t=XOR(x,y); s=XOR(t,c)
        if k in(2,3): v[f"t{k}"]=t; v[f"nt{k}"]=not t
        if k==4: v["na3"]=not a[3]
        v[f"s{k}"]=s; c = SUB(x,t) or SUB(c, not t); v[f"c{k+1}"]=c
    v["s5"]=v.pop("c5"); return v
for N in map(int, sys.argv[1:]):
    sim=Sim(sch)
    for i,p in enumerate(levers): sim.props(p)["powered"]="true" if N>>i&1 else "false"
    sim.settle(0); sim.run_until_stable(600)
    ex=expect(N)
    for net in order:
        vals=[sim.dust.get((p[0],1,p[1]),0) for p,_ in L.nets[net]["sinks"]]
        drv=[sim.dust.get((p[0],1,p[1]),0) for p in L.nets[net]["drivers"]]
        want=ex.get(net)
        got=[v>0 for v in vals]
        flag = "" if all(g==want for g in got) else "  <-- MISMATCH"
        print(f"N={N} {net:4s} want={int(bool(want))} drivers={drv} sinks={vals}{flag}")

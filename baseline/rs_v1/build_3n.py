"""4-bit N -> 6-bit 3N.  3N = N + (N << 1).
Bit k (1..4) is a full adder with x = a[k], y = a[k-1], carry in c[k]:
    t = x XOR y,   s = t XOR c,   c_out = SUB(x, t) OR SUB(c, NOT t)
XOR(a, b) = SUB(a, b) OR SUB(b, a).  SUB = comparator in subtract mode (a AND NOT b).
Bit 1 has no carry in; bit 4 has no x. s0 = a0, s5 = carry out of bit 4.
"""
from router import Layout

def make(gx=12, gz=10):
    L = Layout()
    # colours: inputs lime, partial XOR t yellow, carries orange, sums light_blue, NOT t magenta, internal gates gray
    for k in range(4): L.net(f"a{k}", "lime")
    for k in range(6): L.net(f"s{k}", "light_blue")
    for k in range(2, 6): L.net(f"c{k}", "orange")
    for k in (2, 3): L.net(f"t{k}", "yellow"); L.net(f"nt{k}", "magenta")
    L.net("na3", "magenta")

    # inputs on the west edge, lamps on the east edge
    band = lambda k: 4 + 2 * gz * (k - 1)
    for k in range(4): L.SRC(0, band(k) if k else 0, f"a{k}")
    X = lambda col: 8 + col * gx

    lamps = {}
    # bit 0: lamp straight from a0
    # bit 1: s1 = a1 xor a0 ; c2 = SUB(a1, s1)
    z = band(1)
    L.SUB(X(0), z, "a1", "a0", "s1"); L.SUB(X(0), z + gz, "a0", "a1", "s1")
    L.SUB(X(1), z, "a1", "s1", "c2")
    # bits 2,3 full adders
    for k in (2, 3):
        z = band(k); x, y, c, t, nt, s, co = f"a{k}", f"a{k-1}", f"c{k}", f"t{k}", f"nt{k}", f"s{k}", f"c{k+1}"
        L.SUB(X(0), z, x, y, t);  L.SUB(X(0), z + gz, y, x, t)
        L.SUB(X(1), z, t, c, s);  L.SUB(X(1), z + gz, c, t, s)
        L.NOT(X(2), z + gz, t, nt)
        L.SUB(X(3), z, x, t, co); L.SUB(X(3), z + gz, c, nt, co)
    # bit 4: t = a3 ; s4 = a3 xor c4 ; c5 = SUB(c4, NOT a3)
    z = band(4)
    L.SUB(X(0), z, "a3", "c4", "s4"); L.SUB(X(0), z + gz, "c4", "a3", "s4")
    L.NOT(X(1), z + gz, "a3", "na3"); L.SUB(X(2), z + gz, "c4", "na3", "s5")
    lx = X(5)
    for k in range(6): lamps[k] = L.LAMP(lx, k * 6, "a0" if k == 0 else f"s{k}")
    order = ["a0", "a1", "a2", "a3", "t2", "t3", "nt2", "nt3", "na3", "c2", "c3", "c4", "c5", "s1", "s2", "s3", "s4", "s5", "s0"]
    order = [o for o in order if o in L.nets and (L.nets[o]["drivers"] or L.nets[o]["sinks"])]
    # s5 is driven directly by its SUB gate; c5 net unused
    order = [o for o in order if L.nets[o]["drivers"]]
    return L, order, lamps

if __name__ == "__main__":
    L, order, lamps = make()
    L.route_all(order)
    print("routed", len(order), "nets")

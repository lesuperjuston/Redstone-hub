"""One 16-state hex digit, stored on one wire as signal strength 0-15.

Memory: two comparators in subtract mode feed each other: x = R1 - y, y = R2 - x, with R1 = R2 = 15,
so x + y = 15 and x can hold all 16 values (0-15). x is the digit.
+1: for one 2-redstone-tick pulse, R2 drops to 14 (torch under R2 turns off, the comparator then reads
    the barrel behind R2, which is filled to strength 14). y drops by 1, so x rises by 1. At 15 it stays.
-1: same on R1. At 0 it stays.
Carry detect:  Ka = x - Rk, where Rk reads a second torch block that is 15, or 14 during +1.
               Ka = 1 only when x = 15 and +1 is pressed  -> repeater -> carry pulse.
Borrow detect: Kb = y - Rk' -> 1 only when x = 0 and -1 is pressed -> borrow pulse.
Reset (x->0): 15 into C1's free side.   Set (x->15): 15 into C2's free side.
All coordinates relative; main level is y=3, torches y=2, pulse inputs y=1, floor y=0.
"""
from schem import Tag, BYTE, INT

def barrel14():
    return {"id": "minecraft:barrel",
            "Items": [{"Slot": Tag(BYTE, i), "id": "minecraft:stone", "count": Tag(INT, 64)} for i in range(26)]}

def cell(put, ent, ox=0, oy=0, oz=0, colour="light_blue", glass="light_blue_stained_glass"):
    P = lambda x, y, z, st: put((x + ox, y + oy, z + oz), st)
    E = lambda x, y, z: ent((x + ox, y + oy, z + oz), barrel14())
    W = f"{colour}_wool"
    # memory loop
    P(-1, 3, 0, W); P(-2, 3, 0, "barrel[facing=up,open=false]"); E(-2, 3, 0)
    P(0, 3, 0, "comparator[facing=west,mode=subtract]")
    P(1, 3, 0, "redstone_wire")                                   # Xd: the digit, exact value
    P(1, 3, 1, "comparator[facing=east,mode=subtract,powered=true]")
    ent((1 + ox, 3 + oy, 1 + oz), {"id": "minecraft:comparator", "OutputSignal": Tag(INT, 15)})   # start at digit 0
    P(0, 3, 1, "redstone_wire")                                   # Yd: 15 - digit
    P(2, 3, 1, W); P(3, 3, 1, "barrel[facing=up,open=false]"); E(3, 3, 1)
    # torches under the rear blocks (lit = rear reads 15)
    P(-1, 2, 0, "redstone_torch[lit=true]"); P(-1, 1, 0, W)                 # -1 input block
    P(2, 2, 1, "redstone_torch[lit=true]"); P(2, 1, 1, W)                   # +1 input block
    # carry detect
    P(2, 3, -2, W); P(2, 3, -3, "barrel[facing=up,open=false]"); E(2, 3, -3)
    P(2, 2, -2, "redstone_torch[lit=true]"); P(2, 1, -2, W)                 # +1 input block (2nd)
    P(2, 3, -1, "comparator[facing=north,mode=compare,powered=true]")          # Rk: 15, or 14 during +1
    ent((2 + ox, 3 + oy, -1 + oz), {"id": "minecraft:comparator", "OutputSignal": Tag(INT, 15)})
    P(2, 3, 0, "comparator[facing=west,mode=subtract]")           # Ka
    P(3, 3, 0, "repeater[delay=1,facing=west]")                   # carry out -> (4,3,0)
    # borrow detect
    P(-1, 3, 3, W); P(-1, 3, 4, "barrel[facing=up,open=false]"); E(-1, 3, 4)
    P(-1, 2, 3, "redstone_torch[lit=true]"); P(-1, 1, 3, W)                 # -1 input block (2nd)
    P(-1, 3, 2, "comparator[facing=south,mode=compare,powered=true]")          # Rk'
    ent((-1 + ox, 3 + oy, 2 + oz), {"id": "minecraft:comparator", "OutputSignal": Tag(INT, 15)})
    P(-1, 3, 1, "comparator[facing=east,mode=subtract]")          # Kb
    P(-2, 3, 1, "repeater[delay=1,facing=east]")                  # borrow out -> (-3,3,1)
    # reset / set inputs (dust on top of these blocks)
    P(0, 3, -1, "repeater[delay=1,facing=north]"); P(0, 3, -2, W)
    P(1, 3, 2, "repeater[delay=1,facing=south]"); P(1, 3, 3, W)
    # display copy of the digit -> hex output wire starts at (1,3,-3)
    P(1, 3, -1, "comparator[facing=south,mode=compare]")
    P(1, 3, -2, "comparator[facing=south,mode=compare]")
    P(1, 3, -3, "redstone_wire")
    # pulse input feeds at y=1
    # memory feeds are 2 rt slower than detector feeds, so carry/borrow sample the value BEFORE the step
    P(3, 1, 1, "repeater[delay=2,facing=east]"); P(3, 1, -2, "repeater[delay=1,facing=east]")
    for z in (-2, -1, 0, 1): P(4, 1, z, "redstone_wire")          # +1 line
    P(-2, 1, 0, "repeater[delay=2,facing=west]"); P(-2, 1, 3, "repeater[delay=1,facing=west]")
    for z in (0, 1, 2, 3): P(-3, 1, z, "redstone_wire")           # -1 line
    # supports under level-3 parts
    for (x, z) in [(0, 0), (1, 0), (1, 1), (0, 1), (2, 0), (2, -1), (-1, 1), (-1, 2), (3, 0), (-2, 1),
                   (0, -1), (1, 2), (1, -1), (1, -2), (1, -3)]:
        P(x, 2, z, glass if (x, z) in [(1, -3)] else W)
    return {
        "inc": (4 + ox, 1 + oy, 1 + oz), "dec": (-3 + ox, 1 + oy, 0 + oz),
        "reset_top": (0 + ox, 4 + oy, -2 + oz), "set_top": (1 + ox, 4 + oy, 3 + oz),
        "carry": (4 + ox, 3 + oy, 0 + oz), "borrow": (-3 + ox, 3 + oy, 1 + oz),
        "x": (1 + ox, 3 + oy, 0 + oz), "y": (0 + ox, 3 + oy, 1 + oz), "c2": (1 + ox, 3 + oy, 1 + oz),
        "hex_out": (1 + ox, 3 + oy, -3 + oz),
    }

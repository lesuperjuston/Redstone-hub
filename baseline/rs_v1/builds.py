"""Builds from the chat, as Schematic objects. x = east, y = up, z = south.
Repeater/comparator 'facing' points toward the INPUT (Java block state convention)."""
from schem import Schematic

def counter(bits=4):
    s = Schematic(); s.name = f"{bits}-bit copper bulb counter"
    n = 1 + 4 * (bits - 1) + 1          # button + cells
    for x in range(n): s.set(x, 0, 0, "stone")
    s.set(0, 1, 0, "stone_button[face=wall,facing=west,powered=false]")
    x = 1
    for b in range(bits):
        s.set(x, 1, 0, f"waxed_copper_bulb[lit=false,powered={'false' if b == 0 else 'true'}]")
        if b == bits - 1: break
        s.set(x + 1, 1, 0, "comparator[facing=west,mode=compare,powered=false]")
        s.set(x + 2, 1, 0, "stone")
        s.set(x + 3, 1, 0, "redstone_wall_torch[facing=east,lit=true]")
        x += 4
    return s

def hex_memory():
    s = Schematic(); s.name = "Hex memory cell (4-comparator ring)"
    Z = 2
    for x in range(-3, 4):
        for z in range(0, 10): s.set(x, 0, z, "stone")
    # write input: button on top of a stone, 2 dust -> strength 14 into the input comparator
    s.set(2, 1, 1, "stone"); s.set(2, 2, 1, "stone_button[face=floor,facing=north,powered=false]")
    s.set(2, 1, 0 + Z, "redstone_wire[east=none,north=side,south=side,west=none,power=0]")
    s.set(2, 1, 1 + Z, "redstone_wire[east=none,north=side,south=side,west=none,power=0]")
    s.set(2, 1, 2 + Z, "comparator[facing=north,mode=compare,powered=false]")
    # ring
    s.set(0, 1, 3 + Z, "stone")
    s.set(1, 1, 3 + Z, "comparator[facing=west,mode=compare,powered=false]")    # C1 -> east
    s.set(2, 1, 3 + Z, "stone")
    s.set(2, 1, 4 + Z, "comparator[facing=north,mode=compare,powered=false]")   # C2 -> south
    s.set(2, 1, 5 + Z, "stone")
    s.set(1, 1, 5 + Z, "comparator[facing=east,mode=compare,powered=false]")    # C3 -> west
    s.set(0, 1, 5 + Z, "stone")
    s.set(0, 1, 4 + Z, "comparator[facing=south,mode=subtract,powered=false]")  # C4 -> north, RESET target
    # reset: on the WEST side, away from the write line
    s.set(-1, 1, 4 + Z, "repeater[delay=1,facing=west,locked=false,powered=false]")
    s.set(-2, 1, 4 + Z, "stone")
    s.set(-3, 1, 4 + Z, "stone_button[face=wall,facing=west,powered=false]")
    # output
    s.set(2, 1, 6 + Z, "comparator[facing=north,mode=compare,powered=false]")
    s.set(2, 1, 7 + Z, "redstone_wire[east=none,north=side,south=side,west=none,power=0]")
    return s

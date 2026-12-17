from schem import Schematic
from sim import Sim
W="redstone_wire[east=side,north=none,south=none,west=side,power=0]"
def stair(block, powered_end):
    s=Schematic()
    # 3-step staircase going up to the east: dust at (x, x+1) standing on block at (x, x)
    for x in range(3):
        for y in range(x+1): s.set(x,y,0,block)
        s.set(x,x+1,0,W)
    s.set(0,0,0,block); 
    lever=( -1,1,0) if powered_end=="low" else (3,3,0)
    s.set(lever[0],lever[1]-1,0,"stone"); s.set(*lever,"lever[face=floor,facing=east,powered=true]")
    sim=Sim(s); sim.run_until_stable()
    return [sim.dust.get((x,x+1,0),0) for x in range(3)]
for blk in ("stone","glass","lime_stained_glass"):
    print(f"{blk:20s} up: {stair(blk,'low')}  down: {stair(blk,'high')}")

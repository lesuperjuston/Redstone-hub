import json
from schem import Schematic, format_state
from sim import Sim

def snap(sim, order):
    out=[]
    for p in order:
        n,pr=sim.b[p]; k=sim.kind(p)
        if k in("bulb","torch","redstone_lamp"): v=1 if pr.get("lit")=="true" else 0
        elif k=="redstone_wire": v=sim.dust.get(p,0)
        elif k=="comparator": v=int(pr.get("_out",0))
        elif k in("repeater","button","lever"): v=1 if pr.get("powered")=="true" else 0
        else: v=0
        out.append(v)
    return out

def build(fname, script):
    s=Schematic.load(fname); sim=Sim(s); order=sorted(sim.b)
    blocks=[[*p, n, {k:v for k,v in pr.items() if not k.startswith('_')}] for p,(n,pr) in ((p,sim.b[p]) for p in order)]
    frames=[["Start",snap(sim,order)]]
    script(sim,frames,lambda lbl: frames.append([lbl,snap(sim,order)]))
    return {"file":fname,"size":s.size,"blocks":blocks,"frames":frames}

def counter_script(sim,frames,rec):
    bulbs=sorted(p for p in sim.b if sim.kind(p)=="bulb"); btn=[p for p in sim.b if sim.kind(p)=="button"][0]
    for i in range(1,17):
        sim.press(btn); sim.run_until_stable()
        v=sum((sim.props(p)["lit"]=="true")<<j for j,p in enumerate(bulbs))
        rec(f"Press {i}: count {v} ({v:04b})")

def hex_script(sim,frames,rec):
    btns={p:sim.props(p)["face"] for p in sim.b if sim.kind(p)=="button"}
    w=[p for p,f in btns.items() if f=="floor"][0]; r=[p for p,f in btns.items() if f=="wall"][0]
    outc=max([p for p in sim.b if sim.kind(p)=="comparator"],key=lambda p:p[2])
    st=lambda:int(sim.props(outc).get("_out",0))
    sim.press(w); sim.tick(4); rec("Write pressed (signal entering ring)")
    sim.run_until_stable(); rec(f"Write released: stored {st()}")
    sim.press(r); sim.tick(4); rec("Reset pressed (ring draining)")
    sim.run_until_stable(); rec(f"Reset released: stored {st()}")
    sim.press(w); sim.run_until_stable(); rec(f"Write again: stored {st()}")

data=[build("copper_bulb_counter_4bit.schem",counter_script),build("hex_memory_cell.schem",hex_script)]
data[0]["title"]="4-bit copper bulb counter"; data[1]["title"]="Hex memory cell"
json.dump(data,open("viewer_data.json","w"),separators=(",",":"))
print(len(open("viewer_data.json").read()), [f[0] for f in data[1]["frames"]])

# ---- 3N circuit: one frame per input value ----
def times3_entry():
    s = Schematic.load("times_three_4bit.schem")
    s.blocks = {p: v for p, v in s.blocks.items() if "smooth_stone" not in v}   # floor drawn as a plane
    full = Schematic.load("times_three_4bit.schem")
    levers = sorted([p for p, v in full.blocks.items() if "lever" in v], key=lambda p: p[2])
    order = sorted(s.blocks)
    frames = []
    for N in range(16):
        sim = Sim(full)
        for i, p in enumerate(levers): sim.props(p)["powered"] = "true" if N >> i & 1 else "false"
        sim.settle(0); sim.run_until_stable(600)
        frames.append([f"N = {N} ({N:04b}) → 3N = {3*N} ({3*N:06b})", snap(sim, order)])
    blocks = [[*p, *(lambda n, pr: (n.split(':')[1], {k: v for k, v in pr.items() if k not in ('power',)}))(*__import__('schem').parse_state(s.blocks[p]))] for p in order]
    return {"title": "3N multiplier (4-bit → 6-bit)", "file": "times_three_4bit.schem", "size": full.size, "blocks": blocks, "frames": frames}

data = [times3_entry()] + data
json.dump(data, open("viewer_data.json", "w"), separators=(",", ":"))
print("viewer entries:", [d["title"] for d in data], "size", len(open("viewer_data.json").read()))

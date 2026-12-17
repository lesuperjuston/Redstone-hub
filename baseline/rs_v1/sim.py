"""Simplified 3D redstone simulator for Java Edition schematics.

Models (in game ticks, 1 redstone tick = 2 game ticks):
  dust (power 0-15, decay 1/block, connections incl. up/down steps), solid blocks
  (strong vs weak power), redstone torches + wall torches (2 gt), repeaters
  (delay 1-4 rt, locking), comparators (compare/subtract, side inputs, reading
  copper bulbs & containers' 'fill' tag), levers, stone/wood buttons, redstone
  blocks, redstone lamps, copper bulbs (toggle on rising edge).
NOT modelled: update order / tick priorities, quasi-connectivity, pistons,
  observers, torch burnout, pulse-shortening edge cases. Treat results as a
  logic check, not tick-perfect proof.
"""
from schem import parse_state, format_state

DIRS = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}
HORIZ = ["north", "south", "east", "west"]
TRANSPARENT_WORDS = ("glass", "_slab", "_stairs", "leaves", "ice", "_carpet", "_sign", "banner", "cauldron", "hopper", "lectern", "cake", "composter", "chest")
CONTAINER_SLOTS = {"barrel": 27, "chest": 27, "trapped_chest": 27, "hopper": 5, "dropper": 9, "dispenser": 9, "crafter": 9}
ONE_STACK = ("shovel", "sword", "pickaxe", "_axe", "hoe", "helmet", "chestplate", "leggings", "boots", "shears", "bow", "totem", "potion", "minecart", "boat", "saddle", "elytra", "trident", "music_disc", "shulker_box", "_bed", "writable_book", "written_book", "enchanted_book", "flint_and_steel", "fishing_rod", "spyglass", "mace", "brush", "bundle")
SIXTEEN_STACK = ("ender_pearl", "snowball", "egg", "_sign", "banner", "bucket", "honey_bottle", "armor_stand")
def max_stack(item):
    i = item.split(":")[-1]
    if i == "bucket": return 16
    if any(w in i for w in ONE_STACK) or (i.endswith("_bucket")): return 1
    if any(w in i for w in SIXTEEN_STACK): return 16
    return 64
NONSOLID = {"air", "redstone_wire", "redstone_torch", "redstone_wall_torch", "repeater", "comparator",
            "lever", "stone_button", "oak_button", "redstone_lamp_off_dummy", "glass"}
BUTTON_TICKS = {"stone_button": 20, "oak_button": 30}

def add(p, d): return (p[0] + d[0], p[1] + d[1], p[2] + d[2])

class Sim:
    def __init__(self, schem):
        self.entities = dict(getattr(schem, "entities", {}))
        self.b = {}
        for p, s in schem.blocks.items():
            n, props = parse_state(s); self.b[p] = [n.split(":")[1], dict(props)]
            ent = self.entities.get(p, {})
            if "OutputSignal" in ent:   # comparators keep their output in a block entity (Java)
                v = ent["OutputSignal"]; self.b[p][1]["_out"] = v.v if hasattr(v, "v") else v
        self.t = 0
        self.pending = {}     # pos -> (due_tick, value)
        self.button_release = {}
        self.dust = {}
        self.bulb_prev = {p: v[1].get("powered") == "true" for p, v in self.b.items() if self.kind(p) == "bulb"}
        self.settle(0)

    # ---------- classification ----------
    def name(self, p): return self.b.get(p, ["air", {}])[0]
    def props(self, p): return self.b.get(p, ["air", {}])[1]
    def kind(self, p):
        n = self.name(p)
        if n.endswith("copper_bulb"): return "bulb"
        if n in ("redstone_torch", "redstone_wall_torch"): return "torch"
        if n.endswith("_button"): return "button"
        return n
    def solid(self, p):
        n = self.name(p)
        if any(w in n for w in TRANSPARENT_WORDS): return False
        return n not in NONSOLID and not n.endswith("_button") and not n.endswith("copper_bulb") and n != "redstone_block"

    # ---------- geometry helpers ----------
    def torch_attached(self, p):
        if self.name(p) == "redstone_torch": return add(p, DIRS["down"])
        return add(p, DIRS[OPP[self.props(p)["facing"]]])
    def lever_attached(self, p):
        pr = self.props(p); f = pr.get("face", "wall")
        if f == "floor": return add(p, DIRS["down"])
        if f == "ceiling": return add(p, DIRS["up"])
        return add(p, DIRS[OPP[pr["facing"]]])
    def diode_out_dir(self, p): return OPP[self.props(p)["facing"]]   # facing points to input
    def diode_in_dir(self, p): return self.props(p)["facing"]

    # ---------- what a component emits toward neighbour direction d ----------
    def emit(self, p, d, strong=False):
        k, pr = self.kind(p), self.props(p)
        if k == "torch":
            if pr.get("lit") != "true": return 0
            if add(p, DIRS[d]) == self.torch_attached(p): return 0
            if strong: return 15 if d == "up" else 0
            return 15
        if k in ("lever", "button"):
            if pr.get("powered") != "true": return 0
            if strong: return 15 if add(p, DIRS[d]) == self.lever_attached(p) else 0
            return 15
        if k in ("repeater", "comparator"):
            if d != self.diode_out_dir(p): return 0
            if k == "repeater": return 15 if pr.get("powered") == "true" else 0
            return int(pr.get("_out", 0))
        if k == "redstone_block": return 0 if strong else 15
        return 0

    # ---------- solid block power ----------
    def block_strong(self, p):
        m = 0
        for d in DIRS:
            q = add(p, DIRS[OPP[d]])   # neighbour on side OPP[d] emitting toward d (into p)
            m = max(m, self.emit(q, d, strong=True))
        return m
    def block_weak(self, p):
        m = self.block_strong(p)
        for d in DIRS:
            q = add(p, DIRS[d])
            if self.kind(q) == "redstone_wire" and self.dust_points(q, OPP[d]):
                m = max(m, self.dust.get(q, 0))
        return m

    # ---------- dust ----------
    def connects(self, w, d):
        """Does dust at w connect horizontally toward d? Returns neighbour dust pos list or True for component."""
        q = add(w, DIRS[d]); k = self.kind(q)
        if k == "redstone_wire": return True
        if k in ("torch", "lever", "button", "redstone_block", "comparator", "target", "observer"): return True
        if k == "repeater": return d in (self.diode_in_dir(q), self.diode_out_dir(q)) and True
        if k == "air" or not self.solid(q):
            if self.kind(add(q, DIRS["down"])) == "redstone_wire": return True   # step down
        if not self.solid(add(w, DIRS["up"])) and self.kind(add(q, DIRS["up"])) == "redstone_wire": return True  # step up
        return False
    def dust_dirs(self, w):
        if not hasattr(self, "_dd"): self._dd = {}
        if w in self._dd: return self._dd[w]
        c = [d for d in HORIZ if self.connects(w, d)]
        if len(c) == 1: c.append(OPP[c[0]])
        if not c: c = HORIZ[:]
        self._dd[w] = c
        return c
    def dust_points(self, w, d):
        if d == "down": return True
        return d in self.dust_dirs(w)
    def dust_neighbours(self, w):
        if not hasattr(self, "_dn"): self._dn = {}
        if w in self._dn: return self._dn[w]
        out = []
        for d in HORIZ:
            q = add(w, DIRS[d])
            if self.kind(q) == "redstone_wire": out.append(q)
            if not self.solid(q) and self.kind(add(q, DIRS["down"])) == "redstone_wire": out.append(add(q, DIRS["down"]))
            if not self.solid(add(w, DIRS["up"])) and self.kind(add(q, DIRS["up"])) == "redstone_wire": out.append(add(q, DIRS["up"]))
        self._dn[w] = out
        return out
    def dust_source(self, w):
        m = 0
        for d in DIRS:
            q = add(w, DIRS[d]); k = self.kind(q)
            if k in ("torch", "lever", "button", "redstone_block", "repeater", "comparator"):
                m = max(m, self.emit(q, OPP[d]))
            elif self.solid(q):
                m = max(m, self.block_strong(q))
        return m
    def transparent(self, p):
        n = self.name(p)
        return any(w in n for w in TRANSPARENT_WORDS) or n in ("glowstone", "sea_lantern_dummy")
    def solve_dust(self):
        wires = [p for p in self.b if self.kind(p) == "redstone_wire"]
        lvl = {w: self.dust_source(w) for w in wires}
        changed = True
        while changed:
            changed = False
            for w in wires:
                # Java (MC-3311): dust sitting on a transparent block can't pass power DOWN to lower dust
                best = max([lvl[w]] + [lvl[n] - 1 for n in self.dust_neighbours(w) if n in lvl
                                       and not (n[1] > w[1] and self.transparent(add(n, DIRS["down"])))])
                if best > lvl[w]: lvl[w] = best; changed = True
        # recompute from scratch (no stale highs): sources + propagation
        self.dust = lvl

    # ---------- input to diodes / torches / bulbs ----------
    def power_from(self, q, toward):
        """Power arriving from neighbour q into a component, moving in direction `toward`."""
        k = self.kind(q)
        if k == "redstone_wire": return self.dust.get(q, 0) if self.dust_points(q, toward) or True else 0
        if k in ("torch", "lever", "button", "redstone_block", "repeater", "comparator"): return self.emit(q, toward)
        if self.solid(q): return self.block_weak(q)
        return 0
    def diode_rear(self, p):
        d = self.diode_in_dir(p); q = add(p, DIRS[d])
        if self.kind(p) == "comparator":
            if self.kind(q) == "bulb": return 15 if self.props(q).get("lit") == "true" else 0
            if "fill" in self.props(q): return int(self.props(q)["fill"])
            cs = self.container_signal(q)
            if cs is not None: return cs
            r = self.power_from(q, OPP[d])
            # Java: through a solid block, a container behind it replaces the block's power when that power < 15
            if r < 15 and self.solid(q):
                cs = self.container_signal(add(q, DIRS[d]))
                if cs is not None: return cs
            return r
        return self.power_from(q, OPP[d])
    def container_signal(self, q):
        n, pr = self.name(q), self.props(q)
        if n in CONTAINER_SLOTS:
            items = self.entities.get(q, {}).get("Items", [])
            if not items: return 0
            num = lambda v: v.v if hasattr(v, "v") else v
            full = sum(num(it.get("count", it.get("Count", 1))) / max_stack(it.get("id", "")) for it in items) / CONTAINER_SLOTS[n]
            return min(15, int(1 + full * 14))
        if n == "water_cauldron" or n == "powder_snow_cauldron": return int(pr.get("level", 0))
        if n == "cauldron": return 0
        if n == "composter": return int(pr.get("level", 0))
        if n == "cake": return 14 - 2 * int(pr.get("bites", 0))
        return None
    def diode_side(self, p, diodes_only=False):
        m = 0; ind = self.diode_in_dir(p)
        for d in HORIZ:
            if d in (ind, OPP[ind]): continue
            q = add(p, DIRS[d]); k = self.kind(q)
            if k in ("repeater", "comparator") or (not diodes_only and k in ("redstone_wire", "redstone_block")):
                m = max(m, self.power_from(q, OPP[d]))
        return m
    def powered_any(self, p, skip=None):
        for d in DIRS:
            q = add(p, DIRS[d])
            if q == skip: continue
            k = self.kind(q)
            if k == "redstone_wire":
                if self.dust_points(q, OPP[d]) and self.dust.get(q, 0) > 0: return True
            elif self.power_from(q, OPP[d]) > 0: return True
        return False

    # ---------- main loop ----------
    def settle(self, depth):
        for _ in range(20):
            self.solve_dust()
            changed = False
            for p in list(self.b):
                k, pr = self.kind(p), self.props(p)
                if k == "bulb":
                    pw = self.powered_any(p)
                    if pw and not self.bulb_prev.get(p, False):
                        pr["lit"] = "false" if pr.get("lit") == "true" else "true"; changed = True
                    self.bulb_prev[p] = pw; pr["powered"] = str(pw).lower()
                elif k == "redstone_lamp":
                    lit = str(self.powered_any(p)).lower()
                    if pr.get("lit") != lit: pr["lit"] = lit; changed = True
            if not changed: break
        self.schedule()

    def schedule(self):
        for p in list(self.b):
            k, pr = self.kind(p), self.props(p)
            if k == "torch":
                want = "false" if self.power_from(self.torch_attached(p), "x") > 0 or self.block_weak(self.torch_attached(p)) > 0 else "true"
                self._sched(p, 2, want, pr.get("lit"))
            elif k == "repeater":
                pr["locked"] = str(self.diode_side(p, diodes_only=True) > 0).lower()
                if pr["locked"] == "true": continue
                want = "true" if self.diode_rear(p) > 0 else "false"
                # Java: once a repeater has scheduled turning on, it turns on even if the input drops first
                if want == "false" and pr.get("powered") == "false" and self.pending.get(p, (0, ""))[1] == "true": continue
                self._sched(p, 2 * int(pr.get("delay", 1)), want, pr.get("powered"))
            elif k == "comparator":
                r, s = self.diode_rear(p), self.diode_side(p)
                out = max(r - s, 0) if pr.get("mode") == "subtract" else (r if r >= s else 0)
                self._sched(p, 2, out, int(pr.get("_out", 0)))

    def _sched(self, p, delay, want, cur):
        if want == cur:
            self.pending.pop(p, None); return
        if p in self.pending and self.pending[p][1] == want: return
        self.pending[p] = (self.t + delay, want)

    def press(self, p):
        k = self.kind(p); pr = self.props(p)
        if k == "button":
            pr["powered"] = "true"; self.button_release[p] = self.t + BUTTON_TICKS.get(self.name(p), 20)
        elif k == "lever":
            pr["powered"] = "false" if pr.get("powered") == "true" else "true"
        self.settle(0)

    def tick(self, n=1):
        for _ in range(n):
            self.t += 1
            for p, rt in list(self.button_release.items()):
                if rt <= self.t: self.props(p)["powered"] = "false"; del self.button_release[p]
            for p, (due, val) in list(self.pending.items()):
                if due <= self.t:
                    k, pr = self.kind(p), self.props(p)
                    if k == "torch": pr["lit"] = val
                    elif k == "repeater":
                        pr["powered"] = val
                        if val == "true" and self.diode_rear(p) == 0 and pr.get("locked") != "true":
                            self.pending[p] = (self.t + 2 * int(pr.get("delay", 1)), "false")   # short pulse -> stretched to the delay
                            continue
                    elif k == "comparator": pr["_out"] = val; pr["powered"] = str(val > 0).lower()
                    if self.pending.get(p, (None,))[0] == due: del self.pending[p]
            self.settle(0)

    def run_until_stable(self, max_ticks=400):
        for _ in range(max_ticks):
            if not self.pending and not self.button_release: return
            self.tick()

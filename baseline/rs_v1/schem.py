"""Pure-Python reader/writer for Sponge Schematic v3 (.schem), Java Edition.
No dependencies. NBT is big-endian, gzip-compressed.
Index order: x + z*Width + y*Width*Length. Data = varint byte array.
"""
import gzip, struct, io

# ---------------- NBT ----------------
END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTE_ARRAY, STRING, LIST, COMPOUND, INT_ARRAY, LONG_ARRAY = range(13)

class Tag:
    """Typed wrapper so ints get the right NBT type."""
    def __init__(self, t, v): self.t, self.v = t, v
    def __repr__(self): return f"Tag({self.t},{self.v!r})"

def _type_of(v):
    if isinstance(v, Tag): return v.t
    if isinstance(v, dict): return COMPOUND
    if isinstance(v, str): return STRING
    if isinstance(v, (bytes, bytearray)): return BYTE_ARRAY
    if isinstance(v, bool): return BYTE
    if isinstance(v, int): return INT
    if isinstance(v, float): return DOUBLE
    if isinstance(v, list): return LIST
    raise TypeError(type(v))

def _write_str(o, s):
    b = s.encode("utf-8"); o.write(struct.pack(">H", len(b))); o.write(b)

def _write_payload(o, t, v):
    if isinstance(v, Tag): v = v.v
    if t == BYTE: o.write(struct.pack(">b", v))
    elif t == SHORT: o.write(struct.pack(">h", v))
    elif t == INT: o.write(struct.pack(">i", v))
    elif t == LONG: o.write(struct.pack(">q", v))
    elif t == FLOAT: o.write(struct.pack(">f", v))
    elif t == DOUBLE: o.write(struct.pack(">d", v))
    elif t == BYTE_ARRAY: o.write(struct.pack(">i", len(v))); o.write(bytes(v))
    elif t == STRING: _write_str(o, v)
    elif t == LIST:
        et = _type_of(v[0]) if v else END
        o.write(struct.pack(">bi", et, len(v)))
        for e in v: _write_payload(o, et, e)
    elif t == COMPOUND:
        for k, e in v.items():
            et = _type_of(e); o.write(struct.pack(">b", et)); _write_str(o, k); _write_payload(o, et, e)
        o.write(b"\x00")
    elif t == INT_ARRAY: o.write(struct.pack(">i", len(v))); o.write(struct.pack(f">{len(v)}i", *v))
    elif t == LONG_ARRAY: o.write(struct.pack(">i", len(v))); o.write(struct.pack(f">{len(v)}q", *v))

def _read_str(i):
    n, = struct.unpack(">H", i.read(2)); return i.read(n).decode("utf-8")

def _read_payload(i, t):
    if t == BYTE: return struct.unpack(">b", i.read(1))[0]
    if t == SHORT: return struct.unpack(">h", i.read(2))[0]
    if t == INT: return struct.unpack(">i", i.read(4))[0]
    if t == LONG: return struct.unpack(">q", i.read(8))[0]
    if t == FLOAT: return struct.unpack(">f", i.read(4))[0]
    if t == DOUBLE: return struct.unpack(">d", i.read(8))[0]
    if t == BYTE_ARRAY: n, = struct.unpack(">i", i.read(4)); return i.read(n)
    if t == STRING: return _read_str(i)
    if t == LIST:
        et, n = struct.unpack(">bi", i.read(5)); return [_read_payload(i, et) for _ in range(n)]
    if t == COMPOUND:
        d = {}
        while True:
            et, = struct.unpack(">b", i.read(1))
            if et == END: return d
            k = _read_str(i); d[k] = _read_payload(i, et)
    if t == INT_ARRAY: n, = struct.unpack(">i", i.read(4)); return list(struct.unpack(f">{n}i", i.read(4*n)))
    if t == LONG_ARRAY: n, = struct.unpack(">i", i.read(4)); return list(struct.unpack(f">{n}q", i.read(8*n)))
    raise ValueError(t)

def nbt_dumps(root, name=""):
    o = io.BytesIO(); o.write(struct.pack(">b", COMPOUND)); _write_str(o, name); _write_payload(o, COMPOUND, root)
    return gzip.compress(o.getvalue())

def nbt_loads(data):
    if data[:2] == b"\x1f\x8b": data = gzip.decompress(data)
    i = io.BytesIO(data); t, = struct.unpack(">b", i.read(1)); _read_str(i); return _read_payload(i, t)

# ---------------- varint ----------------
def varint_encode(vals):
    out = bytearray()
    for v in vals:
        while True:
            b = v & 0x7F; v >>= 7
            if v: out.append(b | 0x80)
            else: out.append(b); break
    return bytes(out)

def varint_decode(data, count):
    vals, v, shift = [], 0, 0
    for b in data:
        v |= (b & 0x7F) << shift
        if b & 0x80: shift += 7
        else:
            vals.append(v); v, shift = 0, 0
            if len(vals) == count: break
    return vals

# ---------------- block state strings ----------------
def parse_state(s):
    """'minecraft:comparator[facing=west,mode=compare]' -> ('minecraft:comparator', {...})"""
    if "[" in s:
        name, rest = s.split("[", 1)
        props = dict(p.split("=") for p in rest.rstrip("]").split(",") if p)
    else:
        name, props = s, {}
    if ":" not in name: name = "minecraft:" + name
    return name, props

def format_state(name, props):
    if ":" not in name: name = "minecraft:" + name
    if not props: return name
    return name + "[" + ",".join(f"{k}={props[k]}" for k in sorted(props)) + "]"

# ---------------- Schematic ----------------
class Schematic:
    def __init__(self, data_version=4189):  # 4189 = Java 1.21.4; WorldEdit upgrades older versions on paste
        self.blocks = {}          # (x,y,z) -> state string
        self.data_version = data_version
        self.name, self.author = "", ""
        self.entities = {}        # (x,y,z) -> block entity data (container items etc.)

    def set(self, x, y, z, state):
        self.blocks[(x, y, z)] = format_state(*parse_state(state))

    def get(self, x, y, z):
        return self.blocks.get((x, y, z), "minecraft:air")

    def bounds(self):
        xs, ys, zs = zip(*self.blocks)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def save(self, path):
        (x0, y0, z0), (x1, y1, z1) = self.bounds()
        W, H, L = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
        palette = {"minecraft:air": 0}
        data = [0] * (W * H * L)
        for (x, y, z), s in self.blocks.items():
            idx = palette.setdefault(s, len(palette))
            data[(x - x0) + (z - z0) * W + (y - y0) * W * L] = idx
        meta = {"Name": self.name or "schematic", "Author": self.author or "Claude",
                "WEOffsetX": Tag(INT, 0), "WEOffsetY": Tag(INT, 0), "WEOffsetZ": Tag(INT, 0)}
        root = {"Schematic": {
            "Version": Tag(INT, 3),
            "DataVersion": Tag(INT, self.data_version),
            "Metadata": meta,
            "Width": Tag(SHORT, W), "Height": Tag(SHORT, H), "Length": Tag(SHORT, L),
            "Offset": Tag(INT_ARRAY, [0, 0, 0]),
            "Blocks": {
                "Palette": {k: Tag(INT, v) for k, v in palette.items()},
                "Data": Tag(BYTE_ARRAY, varint_encode(data)),
                "BlockEntities": Tag(LIST, [
                    {"Pos": Tag(INT_ARRAY, [x - x0, y - y0, z - z0]), "Id": d.get("id", "minecraft:unknown"),
                     "Data": {k: v for k, v in d.items() if k != "id"}}
                    for (x, y, z), d in sorted(self.entities.items())]),
            },
        }}
        with open(path, "wb") as f: f.write(nbt_dumps(root))
        return W, H, L

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f: root = nbt_loads(f.read())
        s = root.get("Schematic", root)  # v3 wraps in "Schematic"; v2 is flat
        ver = s.get("Version", 0)
        W, H, L = s["Width"] & 0xFFFF, s["Height"] & 0xFFFF, s["Length"] & 0xFFFF
        if ver >= 3:
            pal, raw = s["Blocks"]["Palette"], s["Blocks"]["Data"]
        else:
            pal, raw = s["Palette"], s["BlockData"]
        inv = {v: k for k, v in pal.items()}
        vals = varint_decode(raw, W * H * L)
        sch = cls(s.get("DataVersion", 0))
        bes = (s["Blocks"].get("BlockEntities", []) if ver >= 3 else s.get("BlockEntities", []))
        for e in bes or []:
            px, py, pz = e["Pos"]
            data = e.get("Data", {k: v for k, v in e.items() if k not in ("Pos", "Id")})
            sch.entities[(px, py, pz)] = data
        for i, v in enumerate(vals):
            st = inv[v]
            if st == "minecraft:air": continue
            x = i % W; z = (i // W) % L; y = i // (W * L)
            sch.blocks[(x, y, z)] = st
        sch.version, sch.size = ver, (W, H, L)
        return sch

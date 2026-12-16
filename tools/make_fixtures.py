#!/usr/bin/env python3
"""Generate M1 format fixtures and their expected block maps.

Files are written with independent Python implementations (nbtlib for raw NBT, litemapy
for .litematic / Sponge / structure export), never with the JS code under test. Expected
results come from the declarative models below; litemapy-written files are additionally
re-read with litemapy to confirm the model and the file agree.

Usage:  python3 tools/make_fixtures.py test/fixtures      (needs: pip install nbtlib litemapy)
"""
import json
import os
import random
import sys

import nbtlib
from nbtlib import Byte, Compound, Double, File, Int, IntArray, List, Long, Short, String, ByteArray
import litemapy
from litemapy import BlockState, Region, Schematic

OUT = sys.argv[1] if len(sys.argv) > 1 else 'test/fixtures'
os.makedirs(OUT, exist_ok=True)
AIR = 'minecraft:air'


def key(name, props=None):
    name = name if ':' in name else 'minecraft:' + name
    if not props:
        return name
    return name + '[' + ','.join(f'{k}={props[k]}' for k in sorted(props)) + ']'


def split_key(k):
    if '[' not in k:
        return k, {}
    name, body = k[:-1].split('[', 1)
    return name, dict(p.split('=', 1) for p in body.split(','))


def write_expected(name, size, origin, blocks, block_entities=(), warnings=(), meta=None):
    """blocks: dict (x,y,z)->key in local coords; air omitted."""
    rows = sorted([x, y, z, k] for (x, y, z), k in blocks.items() if k != AIR)
    data = {
        'size': list(size), 'origin': list(origin), 'blocks': rows,
        'blockEntities': sorted([list(p) + [i] for p, i in block_entities]),
        'warningsContain': list(warnings), 'meta': meta or {},
    }
    with open(os.path.join(OUT, name + '.expected.json'), 'w') as f:
        json.dump(data, f, indent=1)


# Redstone-flavoured demo model shared by the Sponge fixtures (5 wide, 3 high, 4 long).
REDSTONE = {
    (0, 0, 0): key('stone'), (1, 0, 0): key('stone'), (2, 0, 0): key('stone'), (3, 0, 0): key('stone'),
    (0, 1, 0): key('lever', {'face': 'floor', 'facing': 'east', 'powered': 'false'}),
    (1, 1, 0): key('redstone_wire', {'east': 'side', 'west': 'side', 'north': 'none', 'south': 'none', 'power': '0'}),
    (2, 1, 0): key('repeater', {'delay': '2', 'facing': 'west', 'locked': 'false', 'powered': 'false'}),
    (3, 1, 0): key('comparator', {'facing': 'west', 'mode': 'subtract', 'powered': 'false'}),
    (4, 1, 0): key('redstone_lamp', {'lit': 'false'}),
    (4, 0, 0): key('blue_wool'),
    (2, 2, 3): key('light_blue_stained_glass'),
    (0, 0, 3): key('barrel', {'facing': 'up', 'open': 'false'}),
}
SIZE = (5, 3, 4)
# 200 filler states force two-byte varints (palette ids >= 128).
FILLER = [key('note_block', {'instrument': ins, 'note': str(n), 'powered': p})
          for ins in ('harp', 'basedrum', 'snare', 'hat') for n in range(25) for p in ('false', 'true')]


def sponge_palette_and_data(model, size, shuffle_seed):
    W, H, L = size
    states = [AIR] + FILLER + sorted(set(model.values()))
    rnd = random.Random(shuffle_seed)
    ids = list(range(len(states)))
    rnd.shuffle(ids)  # palette ids deliberately not in first-seen order
    palette = {s: i for s, i in zip(states, ids)}
    data = bytearray()
    for y in range(H):
        for z in range(L):
            for x in range(W):
                v = palette[model.get((x, y, z), AIR)]
                while True:
                    b = v & 0x7F
                    v >>= 7
                    if v:
                        data.append(b | 0x80)
                    else:
                        data.append(b)
                        break
    return palette, data


def to_bytearray(data):
    return ByteArray([b - 256 if b > 127 else b for b in data])


def comparator_be(version):
    if version >= 3:
        return Compound({'Pos': IntArray([3, 1, 0]), 'Id': String('minecraft:comparator'),
                         'Data': Compound({'OutputSignal': Int(7)})})
    return Compound({'Pos': IntArray([3, 1, 0]), 'Id': String('minecraft:comparator'), 'OutputSignal': Int(7)})


def barrel_be(version):
    items = List[Compound]([Compound({'Slot': Byte(0), 'id': String('minecraft:redstone'), 'count': Int(64)})])
    if version >= 3:
        return Compound({'Pos': IntArray([0, 0, 3]), 'Id': String('minecraft:barrel'), 'Data': Compound({'Items': items})})
    return Compound({'Pos': IntArray([0, 0, 3]), 'Id': String('minecraft:barrel'), 'Items': items})


def make_sponge(version):
    palette, data = sponge_palette_and_data(REDSTONE, SIZE, 1000 + version)
    W, H, L = SIZE
    s = Compound({
        'Version': Int(version), 'DataVersion': Int(4189),
        'Width': Short(W), 'Height': Short(H), 'Length': Short(L),
        'Offset': IntArray([-2, 64, 7]),
        'Metadata': Compound({'Name': String('Prüfung ✓ demo'), 'Author': String('fixture'), 'WEOffsetX': Int(1)}),
    })
    pal = Compound({k: Int(v) for k, v in palette.items()})
    bes = List[Compound]([comparator_be(version), barrel_be(version)])
    if version >= 3:
        s['Blocks'] = Compound({'Palette': pal, 'Data': to_bytearray(data), 'BlockEntities': bes})
        f = File({'Schematic': s}, gzipped=True)
        f.root_name = ''
    else:
        s['PaletteMax'] = Int(len(palette))
        s['Palette'] = pal
        s['BlockData'] = to_bytearray(data)
        s['BlockEntities'] = bes
        f = File(s, gzipped=True)
        f.root_name = 'Schematic'
    name = f'sponge_v{version}_redstone'
    f.save(os.path.join(OUT, name + '.schem'))
    write_expected(name, SIZE, (-2, 64, 7), REDSTONE,
                   [((3, 1, 0), 'minecraft:comparator'), ((0, 0, 3), 'minecraft:barrel')],
                   meta={'format': 'sponge', 'version': version, 'dataVersion': 4189,
                         'name': 'Prüfung ✓ demo', 'author': 'fixture'})


def lm_state(k):
    name, props = split_key(k)
    return BlockState(name, **props)


def lm_key(bs):
    return key(bs.id, dict(bs.properties()) if hasattr(bs, 'properties') else dict(bs._BlockState__properties))


def check_litematic_roundtrip(path, abs_model):
    """Re-read with litemapy and compare against the absolute-coordinate model."""
    sch = Schematic.load(path)
    seen = {}
    for reg in sch.regions.values():
        for x in reg.range_x():
            for y in reg.range_y():
                for z in reg.range_z():
                    k = lm_key(reg[x, y, z])
                    if k != AIR:
                        seen[(reg.x + x, reg.y + y, reg.z + z)] = k
    want = {p: k for p, k in abs_model.items() if k != AIR}
    assert seen == want, f'litemapy readback mismatch for {path}'


def make_litematic(name, regions, abs_model, expect_warn=(), check=True):
    """regions: list of (rname, x, y, z, w, h, l, {abs_pos: key}) applied in order."""
    regs = {}
    for rname, x, y, z, w, h, l, blocks in regions:
        reg = Region(x, y, z, w, h, l)
        for (ax, ay, az), k in blocks.items():
            reg[ax - x, ay - y, az - z] = lm_state(k)
        regs[rname] = reg
    sch = Schematic(name=name, author='fixture', description='M1 fixture', regions=regs, mc_version=4189)
    path = os.path.join(OUT, name + '.litematic')
    sch.save(path)
    if check:
        check_litematic_roundtrip(path, abs_model)
    mins, maxs = [], []
    for _, x, y, z, w, h, l, _ in regions:
        lo = [p + s + 1 if s < 0 else p for p, s in ((x, w), (y, h), (z, l))]
        mins.append(lo)
        maxs.append([lo[i] + abs(s) - 1 for i, s in enumerate((w, h, l))])
    mn = [min(m[i] for m in mins) for i in range(3)]
    mx = [max(m[i] for m in maxs) for i in range(3)]
    size = [mx[i] - mn[i] + 1 for i in range(3)]
    local = {(p[0] - mn[0], p[1] - mn[1], p[2] - mn[2]): k for p, k in abs_model.items()}
    write_expected(name, size, mn, local, warnings=expect_warn,
                   meta={'format': 'litematic', 'dataVersion': 4189, 'name': name, 'author': 'fixture',
                         'regionCount': len(regions)})


def fill_random(rnd, x0, y0, z0, dims, palette, density=0.7):
    out = {}
    for x in range(dims[0]):
        for y in range(dims[1]):
            for z in range(dims[2]):
                if rnd.random() < density:
                    out[(x0 + x, y0 + y, z0 + z)] = rnd.choice(palette)
    return out


def make_litematics():
    rnd = random.Random(42)
    # Two regions, the second with negative size on every axis.
    a = fill_random(rnd, 0, 0, 0, (4, 3, 5), [key('stone'), key('red_wool'), key('redstone_block')])
    b_states = [key('repeater', {'delay': str(d), 'facing': f, 'locked': 'false', 'powered': 'false'})
                for d in '1234' for f in ('north', 'east')]
    # Region at (10,2,8) size (-3,-2,-4) covers x 8..10, y 1..2, z 5..8
    b = fill_random(rnd, 8, 1, 5, (3, 2, 4), b_states)
    make_litematic('litematic_two_regions_negative',
                   [('Main', 0, 0, 0, 4, 3, 5, a), ('Negative', 10, 2, 8, -3, -2, -4, b)], {**a, **b})

    # Bit widths 2, 2, 5, 6, 9, 10 (palette sizes include air in litemapy's palette).
    for n in (2, 3, 17, 33, 300, 700):
        pal = FILLER[:n] if n <= len(FILLER) else FILLER + [key('white_wool')] + [
            key('oak_sign', {'rotation': str(r % 16), 'waterlogged': w}) for r in range(16) for w in ('true', 'false')] + [
            key('chest', {'facing': f, 'type': t, 'waterlogged': w}) for f in ('north', 'south', 'east', 'west')
            for t in ('single', 'left', 'right') for w in ('true', 'false')] + [
            key('daylight_detector', {'inverted': i, 'power': str(p)}) for i in ('true', 'false') for p in range(16)] + [
            key('redstone_wire', {'power': str(p), 'north': n_, 'east': 'none', 'south': 'none', 'west': 'none'})
            for p in range(16) for n_ in ('up', 'side', 'none')] + [
            key('comparator', {'facing': f, 'mode': m, 'powered': p}) for f in ('north', 'south', 'east', 'west')
            for m in ('compare', 'subtract') for p in ('true', 'false')] + [
            key('lectern', {'facing': f, 'has_book': h, 'powered': p}) for f in ('north', 'south', 'east', 'west')
            for h in ('true', 'false') for p in ('true', 'false')] + [
            key('test_block', {'n': str(i)}) for i in range(400)]
        pal = pal[:n]
        dims = (16, 9, 13) if n < 300 else (31, 7, 29)
        m = fill_random(random.Random(n), 0, 0, 0, dims, pal, density=0.9)
        make_litematic(f'litematic_palette_{n}', [('R', 0, 0, 0, *dims, m)], m)

    # Overlap: B overlaps A; conflicting non-air -> later (B) wins; B's air must not erase A.
    a = {(x, 0, z): key('stone') for x in range(4) for z in range(4)}
    bb = {(x, 0, z): key('gold_block') for x in range(2, 6) for z in range(2, 4)}
    model = dict(a)
    model.update(bb)
    make_litematic('litematic_overlap', [('A', 0, 0, 0, 4, 1, 4, a), ('B', 2, 0, 0, 4, 1, 4, bb)], model,
                   expect_warn=['overlap with 4 conflicting'], check=False)


def make_structures():
    # Hand-written structure with an explicit air block, unlisted (void) cells, a block entity and an entity.
    pal = [key('stone'), key('air'), key('comparator', {'facing': 'south', 'mode': 'compare', 'powered': 'false'}),
           key('target', {'power': '0'})]
    blocks = [((0, 0, 0), 0), ((1, 0, 0), 0), ((0, 1, 0), 1), ((1, 1, 0), 2), ((2, 1, 1), 3)]

    def pal_entry(k):
        name, props = split_key(k)
        c = Compound({'Name': String(name)})
        if props:
            c['Properties'] = Compound({p: String(v) for p, v in props.items()})
        return c

    def block_entry(pos, st):
        c = Compound({'pos': List[Int]([Int(v) for v in pos]), 'state': Int(st)})
        if st == 2:
            c['nbt'] = Compound({'id': String('minecraft:comparator'), 'OutputSignal': Int(3)})
        return c

    root = Compound({
        'DataVersion': Int(4189), 'size': List[Int]([Int(3), Int(2), Int(2)]),
        'palette': List[Compound]([pal_entry(k) for k in pal]),
        'blocks': List[Compound]([block_entry(p, s) for p, s in blocks]),
        'entities': List[Compound]([Compound({'pos': List[Double]([Double(0.5), Double(1.0), Double(0.5)]),
                                              'blockPos': List[Int]([Int(0), Int(1), Int(0)]),
                                              'nbt': Compound({'id': String('minecraft:armor_stand')})})]),
    })
    f = File(root, gzipped=True)
    f.root_name = ''
    f.save(os.path.join(OUT, 'structure_basic.nbt'))
    model = {p: pal[s] for p, s in blocks}
    write_expected('structure_basic', (3, 2, 2), (0, 0, 0), model, [((1, 1, 0), 'minecraft:comparator')],
                   meta={'format': 'structure', 'dataVersion': 4189, 'structureVoidCells': 7})

    # palettes (variants) form, uncompressed
    root2 = Compound({
        'DataVersion': Int(4189), 'size': List[Int]([Int(2), Int(1), Int(1)]),
        'palettes': List[List[Compound]]([List[Compound]([pal_entry(key('oak_log', {'axis': 'x'}))]),
                                          List[Compound]([pal_entry(key('birch_log', {'axis': 'x'}))])]),
        'blocks': List[Compound]([block_entry((0, 0, 0), 0), block_entry((1, 0, 0), 0)]),
        'entities': List[Compound]([]),
    })
    f2 = File(root2, gzipped=False)
    f2.root_name = ''
    f2.save(os.path.join(OUT, 'structure_palettes.nbt'))
    write_expected('structure_palettes', (2, 1, 1), (0, 0, 0),
                   {(0, 0, 0): key('oak_log', {'axis': 'x'}), (1, 0, 0): key('oak_log', {'axis': 'x'})},
                   warnings=['2 palette variants'], meta={'format': 'structure'})


def make_litemapy_exports():
    """Sponge v2 and structure files written by litemapy (a third-party writer)."""
    rnd = random.Random(7)
    pal = [key('stone'), key('redstone_torch', {'lit': 'true'}),
           key('redstone_wall_torch', {'facing': 'north', 'lit': 'false'}), key('green_concrete')]
    m = fill_random(rnd, 0, 0, 0, (6, 4, 5), pal)
    reg = Region(0, 0, 0, 6, 4, 5)
    for (x, y, z), k in m.items():
        reg[x, y, z] = lm_state(k)
    sp = reg.to_sponge_nbt(mc_version=4189)
    sp.save(os.path.join(OUT, 'sponge_v2_litemapy.schem'))
    write_expected('sponge_v2_litemapy', (6, 4, 5), (0, 0, 0), m, meta={'format': 'sponge', 'version': 2})
    st = reg.to_structure_nbt(mc_version=4189)
    st.save(os.path.join(OUT, 'structure_litemapy.nbt'))
    write_expected('structure_litemapy', (6, 4, 5), (0, 0, 0), m, meta={'format': 'structure'})


if __name__ == '__main__':
    make_sponge(2)
    make_sponge(3)
    make_litematics()
    make_structures()
    make_litemapy_exports()
    print('fixtures written to', OUT, 'with nbtlib', nbtlib.__version__, 'litemapy', litemapy.__version__)

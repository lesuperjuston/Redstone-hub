#!/usr/bin/env python3
"""Synthetic resource fixtures for M4: a fake client jar and a Vanilla-Tweaks-style overlay pack.
All JSON and PNGs here are invented for testing; nothing is copied from Minecraft or Vanilla Tweaks."""
import io, json, os, struct, sys, zipfile, zlib

OUT = sys.argv[1] if len(sys.argv) > 1 else 'test/fixtures/packs'
os.makedirs(OUT, exist_ok=True)

def png(rgb, size=16):
    raw = b''.join(b'\x00' + bytes(rgb) * size for _ in range(size))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')

def write(path, files, compression=zipfile.ZIP_DEFLATED):
    with zipfile.ZipFile(path, 'w', compression) as z:
        for name, data in files.items():
            z.writestr(name, data if isinstance(data, bytes) else json.dumps(data))

A = 'assets/minecraft/'
jar = {
    'version.json': {'id': '9.99-test', 'name': '9.99-test', 'pack_version': {'resource': 99}},
    'net/minecraft/client/Main.class': b'\xca\xfe\xba\xbe',
    A + 'blockstates/stone.json': {'variants': {'': {'model': 'block/stone'}}},
    A + 'models/block/test_cube_all.json': {'elements': [{'from': [0, 0, 0], 'to': [16, 16, 16], 'faces': {f: {'texture': '#all', 'cullface': f} for f in ('north', 'south', 'east', 'west', 'up', 'down')}}]},
    A + 'models/block/stone.json': {'parent': 'block/test_cube_all', 'textures': {'all': 'block/stone'}},
    A + 'blockstates/repeater.json': {'variants': {'facing=north': {'model': 'block/test_repeater'}, 'facing=east': {'model': 'block/test_repeater', 'y': 90}, 'facing=south': {'model': 'block/test_repeater', 'y': 180}, 'facing=west': {'model': 'block/test_repeater', 'y': 270}}},
    A + 'models/block/test_repeater.json': {'textures': {'top': 'block/repeater', 'p': 'block/stone'}, 'elements': [
        {'from': [0, 0, 0], 'to': [16, 2, 16], 'faces': {'up': {'texture': '#top'}, 'down': {'texture': '#p', 'cullface': 'down'}}},
        {'from': [7, 2, 2], 'to': [9, 7, 4], 'faces': {'up': {'texture': '#p'}}}]},
    A + 'blockstates/broken.json': {'variants': {'': {'model': 'block/does_not_exist'}}},
    A + 'textures/block/stone.png': png((120, 120, 120)),
    A + 'textures/block/repeater.png': png((200, 200, 200)),
    A + 'textures/block/sea_lantern.png': png((200, 220, 220), 16),
    A + 'textures/block/sea_lantern.png.mcmeta': {'animation': {'frametime': 5}},
}
write(os.path.join(OUT, 'fake_client.jar'), jar)

# Overlay pack zipped inside a top-level folder, overriding one texture and one blockstate.
vt = {
    'VT_test/pack.mcmeta': {'pack': {'pack_format': 99, 'description': [{'text': 'Test '}, {'text': 'overlay'}]}},
    'VT_test/assets/minecraft/textures/block/redstone_dust_dot.png': png((255, 0, 255)),
    'VT_test/assets/minecraft/blockstates/stone.json': {'variants': {'': {'model': 'block/test_overlay_stone'}}},
    'VT_test/assets/minecraft/models/block/test_overlay_stone.json': {'parent': 'block/test_cube_all', 'textures': {'all': 'block/test_overlay_stone'}},
    'VT_test/assets/minecraft/textures/block/test_overlay_stone.png': png((10, 200, 10)),
    # Dust blockstate in the style of an overlay that reuses the game's dust part models and adds a
    # power-level label (structure only; all names and geometry here are invented for the test).
    'VT_test/assets/minecraft/blockstates/redstone_wire.json': {'multipart': [
        {'apply': {'model': 'block/redstone_dust_dot'}},
        {'when': {'north': 'side|up'}, 'apply': {'model': 'block/redstone_dust_side0'}},
        {'when': {'east': 'side|up'}, 'apply': {'model': 'block/redstone_dust_side_alt1', 'y': 270}},
        {'when': {'north': 'up'}, 'apply': {'model': 'block/not_in_any_pack'}},
    ] + [{'when': {'power': p}, 'apply': {'model': f'block/test_level_{p:02d}'}} for p in range(16)]},
    'VT_test/assets/minecraft/models/block/test_level_template.json': {'textures': {'level': '#level'}, 'elements': [
        {'from': [4, 0.3, 4], 'to': [12, 0.3, 12], 'faces': {'up': {'uv': [0, 0, 4, 4], 'texture': '#level'}}}]},
    **{f'VT_test/assets/minecraft/models/block/test_level_{p:02d}.json': {'parent': 'block/test_level_template', 'textures': {'level': f'block/test_level_{p:02d}'}} for p in range(16)},
    **{f'VT_test/assets/minecraft/textures/block/test_level_{p:02d}.png': png((p * 16, 0, 0)) for p in range(16)},
}
write(os.path.join(OUT, 'overlay_pack.zip'), vt)
write(os.path.join(OUT, 'stored_only.zip'), {'assets/minecraft/textures/block/a.png': png((1, 2, 3))}, zipfile.ZIP_STORED)
with open(os.path.join(OUT, 'not_minecraft.zip'), 'wb') as f:
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z: z.writestr('readme.txt', 'hello')
    f.write(b.getvalue())
print('pack fixtures written to', OUT)

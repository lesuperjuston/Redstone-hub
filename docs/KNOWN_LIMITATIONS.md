# Known limitations

## Simulator (`src/sim.js`)
Logic check only. Exact update order, quasi-connectivity and pistons are not modelled. Also missing:
actual hopper/dropper item transfer, exact Java tick priorities and lecterns.
Note blocks can be right-clicked and observers pulse (2 gt, after 2 gt), but observers don't react to pistons, containers or block placement.
Render support, block-state parsing and dynamic simulation support are different things. `Sim.warnings` always starts with the
logic-check warning, then names every unsupported block it found (pistons, lecterns, item-moving
containers, sensors and plates, unmodelled comparator-readable blocks).

Known inaccuracies, not yet fixed (they need real-game traces first):
- Crafter output uses the container fullness formula. In the game it outputs the number of filled or disabled slots.
- Double chests (54 slots), shulker boxes, furnaces, brewing stands, jukeboxes, lecterns and similar blocks are not readable by comparators.
- A comparator whose target keeps changing restarts its 2 gt delay, so a ramping input can stall its output.
- Redstone lamps turn off instantly; in the game they take 4 gt.
- Dust ignores its stored shape (dots toggled by a player).
- Double slabs are treated as non-conducting. Glowstone counts as a conductor.
- The whole world's dust is re-solved every tick. That is fine for baseline-sized builds and still untested at 128/256 canvases.
- The `_dd`/`_dn` connection caches assume blocks never move. They must be invalidated once pistons are modelled.

## Formats (M1)
- Python parity unproven: `schem.py` is unavailable.
- Litematic pending block/fluid ticks are counted and warned about, but not loaded into the simulator.
- Legacy MCEdit `.schematic` (pre-1.13 numeric ids) is not supported.
- Biomes in Sponge v3 are ignored (they don't matter to redstone).
- Only the first palette variant of a multi-palette structure `.nbt` is shown.
- The DataVersion → release-name table is deliberately small (1.21, 1.21.1, 1.21.4); other versions show the raw number.

## Coverage
- `accumulator_8bit_v1.schem` (LRA OTHERSEQ001 resave) has no recorded action script, so it is not in the M2 parity suite.
- The 193 LRA archive files are missing, so archive-wide coverage (reported 159/193) is not reproduced.

## Resources (M4)
- Pixel Perfection CE dates from Minecraft 1.16 (2021). Newer blocks (copper bulb, crafter, sculk sensors, etc.) show flat colours unless a jar or an overlay pack supplies textures.
- The textures look Minecraft-like but are not the vanilla art. Model shapes are our own simplified ones (stairs have no corner shapes; levers and buttons are approximate).
- Vanilla Tweaks tweaks that change models (not just textures) assume vanilla parent models. Without a jar, such a tweak falls back to our built-in model for that block.
- Weighted random variants always use the first variant, so the render is deterministic.
- The `uvlock` flag is ignored.

## Viewer page (M5)
- Animated textures show their first frame only. There is no smooth lighting, ambient occlusion or block light.
- The selection outline is still drawn when the selected block is outside the current slice.
- The library is the catalogue only (202 entries). Opening an archive schematic needs "Link folder" with a local copy, because the 193 LRA files are missing.
- Browser tests use headless Chromium with software WebGL. Safari, iOS and touch gestures on real devices are not yet checked (M6).
- The playback rate is capped by the device. "Settle" stops after 4,000 ticks or 2 s of compute, and says which limit stopped it.

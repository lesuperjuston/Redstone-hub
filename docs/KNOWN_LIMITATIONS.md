# Known limitations

## Simulator (from handoff §6; applies once M2 exists)
Logic check only. Exact update order, quasi-connectivity, observers and pistons are not modelled. Also missing:
actual hopper/dropper item transfer, exact Java tick priorities, note blocks and lecterns.
Render support, block-state parsing and dynamic simulation support are different things. A circuit that contains unsupported
components must show an explicit warning.

## Formats (M1)
- Python parity unproven: `schem.py` is unavailable.
- Litematic pending block/fluid ticks are counted and warned about, but not loaded into the simulator.
- Legacy MCEdit `.schematic` (pre-1.13 numeric ids) is not supported.
- Biomes in Sponge v3 are ignored (they don't matter to redstone).
- Only the first palette variant of a multi-palette structure `.nbt` is shown.
- The DataVersion → release-name table is deliberately small (1.21, 1.21.1, 1.21.4); other versions show the raw number.

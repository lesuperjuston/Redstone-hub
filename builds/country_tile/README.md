# Country tile: big number (21x21, set in the floor)

One territory of the Risk map, flat in the floor. A two-digit lamp number shows 0-15 armies. Four note blocks in the front
edge change it: -5, -1 (red inlays), +1, +5 (green inlays). Two inlays beside a key mean 5, one means 1. Six note blocks at
the back edge set the owner: the lamp behind the chosen colour is on. All redstone is under the floor, 18 blocks deep.

| File | What it is |
| --- | --- |
| `country_tile_owner.schem` | The complete tile. Use this one. In the project files it is called `country_tile.schem`. |
| `country_tile_front.schem` | Second version: all keys at the player's feet, see below. `country_tile_front_2x2.schem` is four of them. |
| `country_tile_2x2.schem` | Four complete tiles, spaced as they must be spaced. |
| `country_tile.schem` | Build step: the tile without the owner row. |
| `country_tile_buttons.schem` | Test version: stone buttons in place of note block and observer, no floor. MCHPRS cannot run observers. |

The first delivered version (keys at x 5, 8, 12, 15, no owner row) had a fault: +1 and -1 could act as 5. Do not use it.

## Using it

* Right-click a note block. The number stops at 0 and at 15. A new tile shows 0 and red.
* **Wait 2.5 seconds between presses of the number keys on one tile.** Presses about 1 to 2.3 s apart miscount in the simulator.
* The number takes up to 6.7 s to finish changing, the owner 2 s. You can press again before the number is finished.
* Leave one empty block between tiles on every side. Without it the wires at the edges touch the neighbour's.
* Keep the block above each note block empty, or it does not play and the key does nothing.
* Paste with air, so terrain does not stay inside the wiring. If the number is not 0 after pasting, press -5 until it is.
* The count is a signal strength 0-15 in the block at (18, -10, 8): x from the left, y from the floor, z from the back.

## Second version: `country_tile_front.schem`

Same machine, with the owner row and the number keys on the same edge, a step or two apart.
The number keys are a small pad in the left corner: -1 and +1 in front, -5 and +5 behind them. The owner row is next to it:
lamp nearest to you, colour, note block. The number is turned round to read from that edge, and starts 6 blocks away
instead of 3, so it looks flatter from there. The player stands on the north side (z=0) of the file; the other tile's
player stands on the south side. The same limits apply, and the same checks were run with the same results
(`mchprs_results_front.txt`). The count is in the block at (2, -10, 8), x from the west side.

## Checked

* Simulator, in three event orders (`sim`, `java` = Minecraft's tick priorities, `random`): every count with every key,
  with the owner changing in between and pressed together with the keys. 360 checks each, 0 wrong.
* Simulator: four tiles pressed together at random, 312 checks, 0 wrong.
* MCHPRS, three engines: the number part with buttons, every count with every key, 166 checks each, 0 wrong.
* Not tested in Minecraft.

## Rebuilding

`python3 tile.py`, `python3 finish.py` (needs `$MCHPRS`), `python3 owner.py` (adds `../selector_panel/selector_flush_6_embed`), `python3 neighbours.py`. Second version: `python3 tile_front.py`, `python3 finish.py front`, `python3 tile_front.py join`,
`python3 neighbours.py front`, and `FILE=country_tile_front` for the tests. Tests: `run_number.mjs`,
`run_tile.mjs [file] [part/parts]`, `run_owner.mjs [sim|java|random] [part/parts] [spacing]`, `run_neighbours.mjs [seed] [presses]`. `faces.py` and `bench.*` are the three look-only
layouts and their benches; layout C was chosen.

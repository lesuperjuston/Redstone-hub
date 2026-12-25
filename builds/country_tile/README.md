# Country tile: big number (21x21, flush with the floor)

One territory of the Risk map. A two-digit lamp number shows 0-15 armies. Four note blocks in the front edge change
it: -5, -1 (red inlays), +1, +5 (green inlays). Two inlays beside a key mean 5, one means 1. Everything else is under
the floor, 18 blocks deep. The owner row is not built yet; the empty strip behind the number is kept for it.

| File | What it is |
| --- | --- |
| `country_tile.schem` | The tile. Use this one. |
| `country_tile_buttons.schem` | Test version: stone buttons under the floor in place of note block and observer, no floor. MCHPRS cannot run observers. |
| `country_tile_2x2.schem` | Four tiles, spaced as they must be spaced. |

## Using it

* Right-click a note block. The number stops at 0 and at 15.
* **Wait 2 seconds between presses on one tile.** Presses 1.8 s apart or closer miscount in the simulator.
* The number takes up to 6.6 s to finish changing. You can press again before that.
* Leave one empty column between left and right neighbours. Without it their wires touch and both numbers go wrong.
  Front to back, tiles can touch.
* Keep the block above each note block empty, or it does not play and the key does nothing.
* Paste with air, so terrain does not stay inside the wiring. If the number is not 0 after pasting, press -5 until it is.
* The count is a signal strength 0-15 in the block at (18, -10, 8): x from the left, y from the floor, z from the back.

## Checked

* Simulator: every count with every key, lamp by lamp (132 checks), and press spacing from 0.8 s to 4 s.
* Simulator: four tiles pressed together at random (312 checks).
* MCHPRS, three engines: the button version, every count with every key (166 checks each), `mchprs_results.txt`.
* Not tested in Minecraft. The note block and observer keys have only run in our simulator.

## Rebuilding

`python3 tile.py`, `python3 finish.py` (needs `$MCHPRS`), `python3 neighbours.py`. Tests: `run_number.mjs`,
`run_tile.mjs [file] [part/parts]`, `run_neighbours.mjs [seed] [presses]`. `faces.py` and `bench.*` are the three look-only
layouts and their benches; layout C was chosen.

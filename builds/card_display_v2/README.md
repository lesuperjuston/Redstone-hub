# Card-rank display v2 (10x16 face, two-band ROM)

One tile shows a playing-card rank picked by a hex (0-15) signal:
0 blank, 1 A, 2-10, 11 J, 12 Q, 13 K, 14 A, 15 X. Glyphs come from J's font (`font.json`),
with a bold 2-wide "10".

- Tile: 11 wide x 33 tall x 93 deep. Tiles go **12 apart** (1-block gap between them).
- Face: 10 x 16 redstone lamps (7 rows of 1x2 pixels plus a dark border row top and bottom),
  black frame column on the right. The face is the z = 0 side of the schematic.
- No pistons, observers or droppers.

## Inputs (signs: HEX IN A / HEX IN B)

Each tile has **two red wool inputs**. Power both with the **same** 0-15 value.

| input | drives | position in `card_display_v2.schem` (x, y, z) | feed it from |
|---|---|---|---|
| HEX IN A | face rows 1-4 (bottom) | (8, 1, 46) | (8, 1, 47), straight in from behind |
| HEX IN B | face rows 5-7 (top) | (8, 1, 92), on the back face | (8, 1, 93), straight in from behind |

Bring the wire straight into the wool from behind. A wire running sideways past the wool can
reach the comparator next to it and corrupt the value. The space behind input A
(y 0-3, z 47-72) is empty, so a wire can come in from the side or from below.
A comparator or dust feeding the wool both work. The value must arrive at full strength
(dust decays 1 per block).

## Speed (sim, `src/sim.js`)

- All 16 values draw the right glyph. 3 tiles side by side work, each showing a different value.
- Worst redraw is 54 gt = **2.7 s**, including the test comparator that stands in for your wire.

## How it works

- **ROM:** each pixel pair has one "fat" wire running back from the face. Each word is a plane
  (1 block deep). Its chain of repeaters holds S blocks powered while the word is unselected.
  When the word is selected the chain drops, and torches (only where the pixel is off) power
  the wires. Wire on = lamp off (inverting face).
- **Two bands:** rows 1-4 have their 16 planes in band A; rows 5-7 pass over band A and have theirs
  in band B. The towers are shorter, which is where the speed comes from.
- **Decoder (per band):** two dust lines run past all words, lower = s at word 1 and upper = s-1.
  Under each tower: the lower line gives A (s >= k) and the upper line gives B (s >= k+1).
  X = (not A) or B, and the torch on X = selected, which powers the tower base. Word 0 gets its
  own line (on when s >= 1).

## Files

- `gen.py`: generator. `python3 gen.py` writes `card_display_v2.schem`, `card_display_v2_x3.schem`,
  plus the test builds (`test*.schem` with a fill comparator per input, `stageA.schem` with levers per word).
- `simD.mjs`: decoder test (`node simD.mjs [file] [tiles]`). `simA.mjs`: lever ROM test.
  `rowt.mjs`: per-row timing.

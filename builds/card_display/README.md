# Card-rank display (10x10, 1x2 pixels, image ROM)

`card_rank_display.schem` is one tile: **11 wide x 54 tall x 61 deep**, about 13,100 blocks, and MCHPRS-friendly (no pistons or observers).
`card_rank_display_x3.schem` is three tiles side by side.

## Input (plain version)
There is one hex wire per tile. Power the **red wool** at the bottom of the decoder (x=8, y=1, 2 blocks behind the ROM) with signal strength 0-15. Either dust or a comparator works. Reach it from the free side channel (x=0-7 at ground level runs to the back of the tile). A sign marks it.

| in | shows | in | shows |
|---|---|---|---|
| 0 | blank | 11 | J |
| 1 | A | 12 | Q |
| 2-10 | 2-10 | 13 | K |
| 14 | A (ace high) | 15 | X |

## Lever version
`card_rank_display_levers.schem` (and `_levers_x3`) replace the wool input with **15 levers** in a row at the back of the tile, at floor level on the open side (x=5, z = 2-16 blocks behind the ROM). Each lever has a sign with its value: the lever nearest the front is 15 (X), the one at the back is 1 (A). Turn on one lever at a time; all off = blank. If several are on, the one nearest the front wins.
How it works: the levers sit along one dust line that a comparator reads. A lever d blocks from the comparator gives strength 15 - d.

## How it works
- **Face:** each pixel is a wall torch on a block. The torch lights the lamp in front of it and hard-powers the block above it, which lights the upper lamp. Powering the block behind the torch turns the pixel off.
- **ROM:** there is one torch tower per pixel (rows 4 blocks apart in depth). The towers are NOR chains, and words inject into every second stage, so each tower ORs its glyph bits. A repeater beside a tower is a 1-bit. Word planes sit between tower rows and feed both sides: 8 stages x 2 sides = 16 slots, of which 15 are used (A appears twice).
- **Pixel lines:** these use a repeater / block / dust / block pattern, with even and odd columns phased so their dust never touches. That costs 1 tick per 4 blocks.
- **Decoder:** two dust staircases fade by 1 per step. Riser *i* taps ">= i+1" from one and ">= i+2" (on a 2-tick repeater, which keeps it glitch-free) from the other. That leaves exactly "== i+1", which then climbs to its bus on x=10.
- **Tiling:** plane ends are raised by one block, with a cut block above them, so the neighbouring tile's bus can't connect.

## Verified (src/sim.js, evidence level S1)
`node simcheck.mjs` runs 34 input changes on one tile, and `node simcheck.mjs card_rank_display_x3.schem 3` runs three tiles with different inputs. Results: all correct, every pixel's two lamps agree, worst redraw 90 gt = 4.5 s (typical 4.2-4.5 s). `sim_faces.png` shows the simulated face for every input.
Not yet checked in-game.

Regenerate with `python3 gen.py` (glyph art is in `glyphs.py`).

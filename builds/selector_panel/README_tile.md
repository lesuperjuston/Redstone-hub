# Tileable floor selector

One option = one slice, **1 block wide**, 4 deep, and 7 blocks below the floor. Slices sit side by side with no gaps.
On the floor each one is a coloured lamp and a note block, so six options take 6 x 2 blocks. Right-click a note block: its
lamp turns on and the rest turn off.

At the left end of the row sits one hidden memory block, 10 wide. It is the same for any row length from 2 to 10 options.

| File | What it is |
|---|---|
| `selector_tile_6.schem` | 6 options with a floor, option 1 on. 17 x 8 x 5, the 5th row being the number output |
| `selector_tile_4.schem` | the same with 4 options |
| `selector_add_one.schem` | one more option. Paste it against the right end of the row, then swap the glass colour |
| `selector_tile_6_embed.schem` | body only (16 x 8 x 4), no floor or number output, for building into something else |

`python3 gen_tile.py N [out] [--embed]` makes any row from 2 to 10. `node simcheck_tile.mjs file.schem [sim|java|random] [parts]` tests it.

## Flush-lamp version (`selector_flush_*`), the one to use

The version above has its lamps one block down, under stained glass. A player standing at the panel can barely see which
one is lit. The flush version puts three rows level with the floor: lamp, colour, note block (back to front). It works the
same way, but is **5 deep** and takes 2.0 s from click to lamp. Still 1 block wide per option and 7 below the floor.

| File | What it is |
|---|---|
| `selector_flush_6.schem`, `selector_flush_4.schem` | with floor and number output, option 1 on. 17 or 15 x 8 x 6 |
| `selector_flush_6_embed.schem` | body only, 16 x 8 x 5 |
| `selector_flush_add_one.schem` | one more option, for the right end of the row |

Build with `gen_tile.py N --flush`. To change a colour, swap the concrete block. The added row at the back (z = 0 in the
files) holds a lamp and two torches per option. Keep other redstone off the row directly behind it. The dust mentioned
under "Known limits" is one row further forward in this version.

Tested as below, all passing: rows of 2, 3, 4, 6, 10 and 5 + add-on. The other limits are the same.

## Why it can be tiled

A panel that stores on/off in every option needs each option to switch off all the others, and that wiring grows with the row.
This one stores a single number. A click puts full power on a shared dust line, and dust loses 1 strength per block, so
what reaches the memory says how far away the click was. The memory sends the number back along two more dust lines. A slice
is lit where the first line still has power and the second, one weaker, has just run out. Only one position can
match, so two lamps can't both stay on.

**Limit:** dust strength runs from 0 to 15, and the memory uses some of that range, so a row stops at 10 options.

**Number output:** the white wool under the floor at option 1, on the note-block side (sign SELECTED), gives the selected option as signal strength 1 to 10.

## Results (project simulator only, not yet tested in Minecraft)

- All changes work for rows of 2, 3, 4, 6 and 10, and for a 5-row extended with the add-on.
- Click to lamp 1.8 s. All lamps are dark for about 0.4 s of that.
- Clicks at every spacing from 0 to 2 s, three quick clicks in a row, held right-click and random use always end with exactly one lamp on.
- `eventsim.mjs` repeats the tests with events run one at a time, in Minecraft's priority order and in random order.

## Known limits

- When different buttons are clicked within about 0.8 s of each other, the one nearest the left can win instead of the last.
- There is no "none selected" button.
- Won't work on MCHPRS, whose observers do nothing.
- Dust runs along the back edge (z = 0) under the floor. Keep other dust and powered blocks off the row directly behind it.

The latch layout comes from LFF003 in the Logical Redstone Archive.

`--narrow` folds the hidden memory from 10 to 8 wide; the option slices do not change. `python3 gen_tile.py 6 --narrow [--embed]` made
`selector_narrow_6.schem` and `selector_narrow_6_embed.schem` (14 x 8 x 4), used by the country tile. Checked with
`simcheck_tile.mjs` parts 1, 2 and 4: 0 failures. Parts 3 and 5 were not run.

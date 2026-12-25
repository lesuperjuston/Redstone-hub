# Floor-flush selector panel (4 options)

Four note blocks and four lamps sit level with the floor. Right-click a note block to select it: its
lamp turns on and the other three turn off. Option 1 (red) is on when pasted.

- Size: 14 wide x 7 deep x 5 tall including the floor layer (4 blocks underground). 220 blocks. No pistons.
- Player stands on the note-block side. The colour tile behind each lamp names the option: red, blue, lime, yellow.
- Paste so the top layer replaces your floor. Keep the block above each note block empty if you want to hear the click.
- `python3 gen.py 2` or `3` makes a smaller panel. `node simcheck.mjs [file [parts]]` runs the checks.

## Outputs

Four coloured wool blocks under the front edge, 2 blocks below floor level, signed OUT 1 to OUT 4. Each is
strongly powered (15) while its option is on. Break the sign and run dust or a repeater from the wool.
In the schematic they are at x = 3, 6, 9, 12, y = 2, z = 1.

## How it works

1. Right-clicking a note block changes its note; the observer under it sends a 1 rt pulse (orange).
2. A 3-tick repeater stretches the pulse. It feeds the shared "someone clicked" line (purple) and,
   through a second 3-tick repeater, that option's memory.
3. Each memory is a locked repeater. The purple line unlocks all four (teal) for 3 rt. In that window the clicked
   option reads "on" and the others read "off". Then they lock again.

The lamp is lit by the powered block under it, not by a torch: a torch there would power the lamp block itself, which
would trigger the neighbouring note block and re-select the option.

## Results (project simulator only, not yet tested in Minecraft)

- All 16 changes work, including clicking the option that is already on (it stays on, no flicker).
- Click to lamp 0.8 s, click to output 0.9 s. In the simulator old and new lamps swap in the same tick;
  in the game the old lamp lingers 0.2 s longer.
- Holding right-click and steady clicking at any rate from 1 to 20 gt end on the right option, with at most 5 torch
  switch-offs per 3 s (Java burns a torch out at 8).
- Same results for one-at-a-time event order (repeater priorities, and random order).

## Known limits

- Two different buttons within 0.15 s of each other can both stay on. So can A, B, A inside about 0.6 s. Any later click
  fixes it. This mostly needs two players clicking at once.
- Needs vanilla-style note blocks and observers. It will not work on MCHPRS, whose observers do nothing.

Research: the archive's INTERFACE001 (modern) and INTERFACE002 (classic) selector panels both use wall buttons, so
neither is flush. This is a new layout, not a copy of either.

# Redstone knowledge notes (Java Edition)
Study session 2026-12-15. Built for designing circuits and for the schematic viewer/simulator.

## Sources studied
- **mattbatwings/Logical-Redstone-Archive** (cloned): 202 entries in 44 categories (adders, ALUs, counters, decoders, ROM/RWM, registers, displays, shift registers, hex gadgets, latches/flip-flops, crosswires...). Each entry has README (input / output / speed / notes), data.json (code, tags, endorsers), images, attachments. Tags: 200 "Tested & Functional", 108 "Recommended", 2 "Broken". Plus a 31-term dictionary.
  - Catalog extracted to `archive_catalog.json` (code, name, category, tags, speed, I/O, files, path).
- **Open Redstone Engineers archive (mc.openredstone.org)**: raw map files (Build, School, Survival archives) and all public schematics as one download. No tutorials on that page.
- **JoakimThorsen gist**: a link directory (Technical Minecraft Wiki, timing docs, playlists, tools, Discords). No mechanics itself.
- **boyninja1555/Minecraft-PCs** (cloned): a website skeleton (React/TSX). No schematics yet; README says the site is "coming soon".
- **RedstoneTools/redstone-library** (cloned): only a LICENSE file on main. Empty.

## Real-file test results (my reader + simulator vs the archive)
- Reader opened **193/193** .schem files (143 Sponge v3, 50 v2). Not yet read: 7 .litematic, 14 .mcstructure (Bedrock).
- DataVersions seen: 4189 (108 files), 4440, 3700, 2975, 4671, 4556, 4438, 4790 → builds span ~1.18 to newest releases. Reader must accept all.
- Size vs canvas presets (longest side): ≤16: 52, ≤32: 78, ≤64: 40, ≤128: 16, >128: 7. Median volume ~2,100 blocks; largest ~473k.
- Most-used blocks (files using): dust 192, lamp 171, repeater 164, comparator 146, lever 141, wall torch 128, **target 106**, **barrel 83**, torch 82, button 65, wool (colour-coding), signs, glass, slabs, redstone block 43.
- Block entities carry real data: barrels (17k) with item contents, comparators (49k, OutputSignal), hoppers, signs. Reader now keeps them.
- Simulator coverage: 49/193 files used only modelled parts → after adding target blocks, container reading (barrel/chest/hopper/dropper/dispenser fill level), cauldron/composter/cake levels, and non-conducting glass/slabs/stairs: **159/193**. Remaining blockers: observers, pistons, note blocks, lecterns, item transfer (hoppers/droppers moving items).

## Community conventions learned
- **Hex = signal strength.** 0–15 on one wire = one nibble. Hex circuits use comparator subtract (NIMPLY: rear AND NOT side) and comparator compare.
- **Barrel ROMs/constants:** barrels filled with non-stackables (e.g. wooden shovels) give exact strengths. Comparator from a container: `floor(1 + (Σ count/maxStack) / slots × 14)`, 0 if empty. Barrel/chest 27 slots, hopper 5, dropper/dispenser 9.
- **Target blocks** are used as dust endpoints: dust always points into them, so they redirect wires cleanly.
- **Colour-coded wool + glass** marks buses and signals; glass/slabs are used because they don't conduct (signal isolation, vertical transmission).
- **D-latch = locked repeater**; registers are rows of repeater locks with write and read wires. SR latch = two NORs (torch pair).
- **Hard power vs soft power:** hard (strong) power from repeater/comparator/torch/lever lets dust pick up the signal from the block; soft (weak) power from dust powers components but not other dust.
- **Speed vocabulary:** latency (input→output delay), throughput/pipelining ("2-tick pipelinable" = 5 Hz), sync vs desync.
- **MCHPRS-compatible** = no pistons, observers, droppers. Computational builds avoid them for speed. Good target for our simulator too.
- Encodings: binary, BCD (4 bits per decimal digit), two's complement, one-hot, serial transfer.

## Simulator gaps (priority order)
1. Observers (pulse on block change; 2 gt) — 9 archive files.
2. Pistons / sticky pistons incl. block dropping, QC — 7 files.
3. Item transfer (hoppers/droppers moving items, hopper locking) — needed for item-based clocks/memory.
4. Tick-order priorities (repeater -3/-2/-1, comparator -1 when facing a diode) for timing-sensitive circuits.
5. Note blocks, lecterns (page → signal), comparator reading through a solid block.

## Glass rules (Java) — for colour-coding safely
- Dust, repeaters and comparators can sit on glass and stained glass; glass can never be powered, so it isolates signals from blocks below.
- Glass does NOT cut diagonal dust (opaque blocks do), so glass placed above a dust step is safe.
- Glass staircase: signal goes UP, never DOWN (MC-3311). Same for glowstone, slabs, upside-down stairs. Simulator now models this (test_glass.py).
- Torches: only on TOP of glass, never on its side. Never use glass as the block a torch inverts, or a block that must carry hard power.
- Safe uses: under wires/buses for colour, between parallel lines as an isolator, upward staircases, decoration around a circuit.

## Owner's default design style
- MCHPRS-compatible (no pistons, observers or droppers in the logic) unless asked.
- Use hex (signal strength) where it saves space.
- Compact and readable together: colour-coded wool for buses and signals, coloured glass where it doesn't obstruct the circuit (follow the glass rules above).

## Working rules from the owner (2026-12-15)
- Search archive_catalog.json for an existing tested design BEFORE designing from scratch. Build custom only when nothing fits.
- Prefer small footprints; height is more forgiving than width (stack bits vertically, like mattbatwings' builds).
- Don't spend long on a design; reuse, then verify in the simulator.

## Archive designs verified in my simulator
- OTHERSEQ001 8-bit Manual Accumulator (mattbatwings): 11W x 18H x 9L. Input levers on west face, bottom = bit 0; Add button bottom-left; total lamps column z=4, input display z=7. Lever at (7,2,6) = carry-in (adds N+1). No clear: zero it by adding (256 - total). Verified N=0..85 x 3 presses = 3N. Re-saved zeroed as accumulator_8bit_v1.schem.

## Hex (signal-strength) techniques learned
- HEX001 (mattbatwings) digit: 2 subtract comparators in a loop, each reading a 14-strength barrel THROUGH a solid block (container read-through replaces block power when power < 15). Pulse raises a rear to 15. Holds 0-14 (x + y = 14).
- 16-state digit (mine): rears at 15 (torch under the rear block), drop to 14 for one 2-rt pulse (torch off -> barrel 14 read through block). x + y = 15 -> 0..15.
- Carry/borrow detect: a second torch block read by a comparator gives 15 / 14-during-pulse; SUB(x, that) = 1 only when x = 15 during +1. Amplify with a repeater.
- Race fix: memory feeds 1 rt slower than detector feeds so detection samples the pre-step value.
- Java repeater: a pulse shorter than the delay is STRETCHED to the delay (simulator now models this). Keep pulse feeds at delay <= pulse length.
- Comparator outputs are stored in block entities (OutputSignal); save them so loops don't start in a transient oscillation.
- hex_counter_255_v1.schem: 14x10x13, two stacked digits, +1 (lime), -1 (red), reset (white). Verified 0 failures: full up sweep with 255->0, full down sweep with 0->255, 300 random presses, reset.

# Hex counter: wiring difficulties log

Running log for J's routing research. Each entry: what blocked, why, what fixed it. "Layer" = y level (y1 = cell level).

## 1. Interleaved hex inputs inside a cell (recurring)
- Where: addl (inputs L1, n1, n3, L3, n2, L2 alternate around a 8x5 cell), subl the same.
- Why: two different hex nets (L and n) must each reach 3 pins that alternate around the edge. On one plane one net always walls the other in.
- Fix: put net n on its own layer (y3) and drop to each pin (block at y3, dust y2, pin block y1 weakly powered). Keep L on y1.
- Lesson: when a cell takes two hex nets with alternating pins, give one net a second layer from the start.

## 2. Crossing a hex wire with another hex wire
- Pattern used: "bridge" = dust on the last block before the crossing, a compare comparator at y2 on top of the foreign wire's block, landing block with dust on top. Costs 1 comparator (1 rt).
- Rule: no other redstone at y2 around the three bridge cells; bridges cannot stack next to each other.
- Router bug found: a bridge right after a straight run was counted twice and looked like the wire crossing itself, so long routes failed. Fixed.

## 3. Digital source boxed in by its own cell (carry cell, recurring)
- Where: carry outputs cA / NcA / bS / NB sit inside the cell between comparators and torches.
- Why: the only free faces are taken first by other nets passing by.
- Fix: route the carry outputs first ("exit corridor" priority), then the rest.

## 4. Digital line next to a latch
- Where: hub nsub input sits right next to the latch loop dust.
- Why: a strongly powered block next to dust powers it; the latch would be corrupted.
- Fix: feed that input weakly from above (block y3 -> dust y2 -> block y1), never with a comparator/repeater pointing into it.

## 5. Dust endpoints too close together
- Two control endpoints 1 cell apart: their dust joins and the signals mix.
- Fix: keep endpoints at least 2 apart, or feed one through an extra repeater stub.

## 6. Upper-layer congestion for control wires
- Single control layer (y3) saturates when ~30 control endpoints are spread far apart.
- Fixes in order: static control signals routed as comparator chains on y1 (exact 15, delay irrelevant because they settle before the press); press-path signals kept short by putting the op gates in the hub; remaining ones on y3.

## 7. Speed: the op gate placement
- First version gated each candidate inside its cell; the press signal then had to travel the whole machine (3.1 s).
- Fix (hub): candidates are always computed, the gates sit next to the latch. Press path is now 3 rt inside the hub plus the control wire.

## 8. Zig-zag dust runs out of strength (router bug, fixed)
- A dust path that turns every block ("staircase in plan view") never has a straight cell where a repeater can sit, so the signal hit 0 before the next repeater.
- Fix: small turn penalty in the search (prefers long straights) + a dry run that rejects a path if no repeater fits before 14 dust.

## 9. Control lines into a crowded hub (the hardest part, recurring)
- 10 control inputs (5 per hub) land inside ~10x10 hubs whose y1 is full of comparators and whose y2/y3 is used by bridges and static lines.
- One top layer (y5) saturated: dust trunks need an empty cell on every side, so 5 trunks converging into one hub wall each other off.
- Fix: two top layers (y5 and y7). Each input is reached by a short descending dust staircase (y5 -> y4 -> y3 -> dust on the input block at y2, which powers it weakly, so the latch dust next to it is safe). Staircases may turn at each step, which is what makes them fit.
- Pattern worth a library piece: "staircase drop" (3 or 5 steps) + "most constrained endpoint first" ordering.
- Bug seen: the last trunk cell became a repeater, which outputs sideways into air instead of down the staircase. Rule: the cell feeding a drop must be dust.

## 10. Speed: comparator chains for digital lines are slow
- Routing static on/off lines as comparator chains always works (they pass 15 exactly) but costs 1 rt per 2 blocks. Long chains (carry flags crossing the whole machine) made the machine take 20+ s to settle after each write.
- Fix: dust first (1 rt per ~12 blocks), comparator chain only as a fallback; place the carry and clamp cells next to the cells that read them.

## 11. Hex transport length dominates settle time
- Every hex wire is a comparator chain (1 rt per 2 blocks). Long fan-outs of L and H (13 targets each) set how long the machine needs between presses.
- Lesson: place cells so the value roots (hub outputs) are within ~20 blocks of every reader, or use a faster hex wire type (see J's research: analog repeater wire).

## 12. Two nets merged at the top layer (router bookkeeping bug, fixed)
- Where: the settle-hold output stair and the write (nw) stair, 4 blocks apart.
- Why: the controller stairs were placed by hand AFTER the settle trunk was routed, without checking neighbours, so the nw stair's y4/y5 dust touched the settle trunk diagonally. The BLK row then sat at 14 when idle and every press was ignored.
- Fix: place every fixed stair first, then route. Rule for the autorouter: hand-placed pieces must go through the same occupancy check as routed ones.

## 13. Torch RS latch starting in the "both lit" state
- Where: settle-hold latch (TA/TB).
- Why: the schematic stored both torches lit (no explicit lit state), so the latch started symmetric and oscillated forever. Delay asymmetry does not help: two edges just keep chasing each other round the loop.
- Fix: store the idle state explicitly (TA lit=false, TB lit=true). In game, a pasted schematic keeps these states.

## 14. Control-wire skew: the write arrived before the slowest gate (important for V2)
- Where: low hub. The DOUBLE gate wire to the low hub is 186 blocks long (about 14 repeaters), the write wire 85.
- Symptom: DOUBLE and HALF gave wrong low digits, and HALF could leave the latch flickering between two values for ever (the hex latch is a 2 rt loop; if D changes inside the write window it stores two values that keep circulating).
- Fix: measured, per hub, when each gate's D is valid (add 18 rt, sub 19/32 rt, dbl 29 rt, half 23 rt after the press) and when the gates close again (43 rt or later). Delayed the write by 13 rt on both branches, so the write window sits at 34-37 rt.
- Rule: every press-path wire into one latch needs a timing budget. The router should report per-endpoint delay and pad the fast ones, or the write should be generated at the hub.

## 15. Long-delay repeaters swallow short OFF pulses
- First retime attempt set trunk repeaters to delay 4. The write is a 2 rt LOW pulse; a delay-4 repeater re-checks its input after 4 rt, sees it high again, and never turns off. Nothing was ever written.
- Fix: add more delay-1 repeaters on straight trunk cells instead (13 extra per branch).
- Rule: only use delay > pulse length on signals whose pulses are longer than the delay.

## 16. A trunk crossed another net's drop column and was left with a gap (router bug, fixed)
- Where: high hub, HALF wire crossed directly above the write wire's target block.
- Why: the top-layer bookkeeping stores trunk cells and drop columns in one map. The HALF search saw the cell as free on its own layer, then the placement step skipped it because it was "already in the map". The HALF wire ended dead, so the high HALF gate stayed open and RESET kept half the high digit.
- Fix: a trunk may only step onto its own trunk cells; every drop column is off limits.
- Check added to testing: read every control endpoint at idle (all must be powered), before any behaviour test.

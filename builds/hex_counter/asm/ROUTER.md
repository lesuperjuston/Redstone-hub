# Hex counter v1 autorouter (frozen benchmark)

This is the router that wired the v1 counter, kept exactly as used, so V2 and the standalone autorouter
project can be measured against it. Files (all in this folder):

| file | role |
|---|---|
| `route.py` | the router: placement checks + every routing primitive below |
| `cells.py` | drops a tested bench cell (`../bench/*.py`) into the assembly at an offset |
| `dp.py` | datapath assembly: places hubs + cells, routes hex nets, then digital nets (writes `dpA.*`) |
| `final.py` | final machine: closes the latches, places controller + settle hold, routes the 10 control wires, retimes the write |
| `run_dp.mjs` | exhaustive datapath test (20,480 cases, open loop) |
| `run_counter.mjs` | full-machine behaviour and timing test |

Rebuild v1 exactly: `SRC=dpA CX=24 CZ=-40 SETTLE_E=13 SETTLE_N=62 S0=0 S1=12 OUT=v1 python3 final.py`
(datapath `dpA` itself: `dp.py` with LAYOUT 1, seed 4).

## Coordinates and layers
Design coordinates; y1 = cell level (blocks/comparators), y0 = floor/supports. In the saved schematic
everything is shifted by (+57, +1, +42).

| layer | used for |
|---|---|
| y1 | cells, hex comparator chains, bridges' landing blocks |
| y2 | bridge comparators (hex over hex), dust on top of drop targets |
| y3 | first digital layer (`dig3`) and layer-3 hex (`hex(..., layer=3)`) |
| y5 | top control layer (`dig5`, L=5) |
| y7 | second top control layer (`dig5`, L=7) |

## Routing primitives

1. **Hex chain** (`hex`, Dijkstra on y1). Compare-mode comparators in a line carry the exact value 0-15.
   Turns and branches use a block between two comparators. Cost: 1 rt per comparator, so about 1 rt per
   2 blocks when comparators and blocks alternate. `maxrun` limits straight comparator runs.
2. **Bridge** (hex over hex): dust on the last block before the crossing is not used; a compare comparator
   at y2 sits on the foreign wire's block and lands on a block with the route continuing. Costs 1 rt.
   No other redstone at y2 around the three bridge cells; bridges can't sit next to each other.
3. **Layer-3 hex with drop** (`hex(..., layer=3, drop=True)`): same chain on y3, dropped onto the pin.
4. **Dust on y1** (`dig`): digital, repeater every <= 13 dust.
5. **dig3**: digital dust on y3 over y2 supports, approach repeater, then block(y3) / dust(y2) /
   target block(y1). The target is powered weakly from above, so latch dust next to it stays clean.
6. **Stairs** (`stairs`): climbs from a strongly powered y1 source block straight up to y5 and y7
   (dust y2..y7 in one direction), repeater on y7. Registers y5 start (strength 4) and y7 start.
7. **dig5 trunk + staircase drop** (`dig5`, L=5 or 7): dust trunk on the top layer with repeaters,
   ending in a descending dust staircase (L-2 steps, may turn at every step) onto dust on the target
   block at y2. Most-constrained target first (fewest drop spots). Turn penalty 0.05 keeps straights
   long so repeaters fit. Dry-run repeater planning tries spacing 12, 9, 6, 4; rejects runs > 14 dust
   and run + drop steps > 15.
8. **Write retime** (in `final.py`): extra delay-1 repeaters on straight cells of every nw trunk path
   so each hub's write arrives after its slowest gate wire (see timing report).

## Placement rules the checks enforce
- comparator: no side neighbour that is dust, a redstone block, or a diode pointing into it
- strongly powered block: no neighbour dust, no foreign diode reading it or pointing into it, no torch on it
- dust: all four neighbours empty except its own path; nothing redstone in the columns around it
- a route never takes another route's pending endpoint cell (below y5)
- top layers: never step onto a cell another net (or any drop column) already owns

## Known limitations
- **Sequential, greedy.** Nets are routed one at a time in a fixed order; nothing is ripped up and
  rerouted. Order matters a lot (carry outputs first, most constrained endpoints first). No negotiated
  congestion: that is the main thing the standalone router should add.
- **No timing model.** The router minimises length, not delay skew. The v1 write had to be retimed by
  hand afterwards because one gate wire was 186 blocks and the write wire 85 (log entry 14).
- **Hex transport is slow.** Only comparator chains (2 blocks per rt). Settle time is dominated by hex
  wire length (233 rt worst). J's analog repeater wire would be the first upgrade.
- **Pulse-shape blind.** It does not know that delay>1 repeaters swallow short off pulses (entry 15).
- **Hand-placed pieces bypass the checks.** Stairs added directly in `final.py` caused a net merge
  (entry 12). Everything should go through the router's occupancy bookkeeping.
- **Per-layer dicts** (`n5`, `n7`) mix trunk cells and drop columns; the v1 gap bug came from that (entry 16).
- **Bounding box + layer count are fixed**; no automatic "add a layer" or "move a cell" step.
- No crossing primitive for digital-over-digital except changing layer.

## Problematic layouts (good benchmark cases)
- Hub control inputs: 5 inputs + latch inside a ~10x10 hub, y1 full, y2/y3 partly used (entry 9).
- Carry cell outputs boxed in between torches and comparators (entry 3).
- Alternating hex pins of two nets around one cell edge (entry 1).
- Two drops whose staircases cross each other's columns (entry 16).
- Long fan-out of Q (13 readers per digit) across the machine (entry 11).

The numbered entries refer to `wiring_difficulties_log.md` next to the schematic.

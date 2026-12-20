# V1 hex counter: modular export

J authorised this export on 2026-12-20, together with V0.2 as the production baseline. The V1
benchmark (commit b2e9015, `builds/hex_counter/`) stays frozen. This folder only reads a scratch
copy of it.

```
python3 -I autorouter/export/v1_modular/export.py     # rebuilds out/ (about 30 s, needs node)
python3 -I autorouter/bench/v1/freeze.py check        # frozen V1 still untouched
```

## What is in `out/`

| File | What it is |
|---|---|
| `cells/<cell>/<cell>.schem` | The cell exactly as V1 runs it. Test sources are removed and the inputs are left open for wiring. |
| `cells/<cell>/interface.json` | Ports (name, direction, hex/digital, local position, open faces), size, timing, initial states, V1 instances. |
| `cells/<cell>/README.md` | The same information in readable form, plus the electrical rules for wiring the cell. |
| `cells/<cell>/bench_*` | The tested bench for the cell: the schematic with its test sources, the probes, the build script and the sim test (`bench_run_<cell>.mjs`). |
| `netlist.json` | Every V1 connection: 27 nets (driver to loads, 70 loads), with port names and absolute V1 positions, plus a criticality label for each net. |
| `assembly_unwired.schem` | All 12 cell instances at their V1 positions, with no interconnect. |
| `export_check.json` | The verification results described below. |

## Cells

| Cell | Size x,y,z | Blocks | In | Out | V1 instances | Timing (rt, sim) |
|---|---|---|---|---|---|---|
| hub | 11x3x12 | 64 | 12 | 1 | hL., hH. | gate open to D: 3. Write: nw low for 2 rt, and D must hold ≥1 rt after |
| addl | 10x4x6 | 45 | 7 | 1 | a. | out 6, cA 4 |
| subl | 9x4x7 | 36 | 7 | 1 | s. | out 6 |
| dbll | 9x3x13 | 60 | 6 | 3 | d. | out 7 |
| highc | 25x2x9 | 67 | 14 | 3 | g. | add 3, sub 2, dbl 4 |
| halfc | 44x4x8 | 223 | 5 | 2 | f. | outH 5, outL 13 |
| carry | 9x3x8 | 31 | 4 | 4 | c. | cA 4, NcA 6, bS 3, NB 5 |
| flags2 | 8x2x13 | 39 | 5 | 3 | k. | FA 4, FD 3, ZC 4 |
| ctrl | 28x5x21 | 592 | 8 | 8 | ctl. | press to NA 7, press to write 11, write pulse 2 |
| settle | 25x2x13 | 263 | 1 | 1 | st. | hold 4 × SETTLE_N (V1: BLK held 25-262 rt after a press) |
| nroot | 7x4x1 | 12 | 1 | 2 | n. | n1 1, n3 3 |

The data-cell timings are the worst input-to-output delay over 400 random simultaneous input
changes on each tested bench (`measure.mjs`). The hub, ctrl and settle timings come from their
bench tests and the V1 benchmark report.

Notes:

- **ctrl** includes the fixed hand wiring that V1's `final.py` placed around the controller: the
  output source blocks, the BUSY and SETTLING lamps, both feeds into the BLK row, and the y1
  RESET-priority lines. These are part of how the controller works. The routed control wires and
  the stairs are not included; they are interconnect.
- **settle** sits on the controller. Its input S is the controller's `nw` source block (one shared
  block), so the two must be placed together.
- **dbll** includes the NcD adapter (repeater and block) that `dp.py` added next to the cell.
- The in-cell op gates `a.nadd`, `s.nsub`, `d.ndbl`, `f.nhalf` and `f.nhalf2` are left open in V1.
  Gating happens in the hubs. These ports are marked "unused in V1".
- Hex inputs are empty spots. The wiring places a block there, powered to the exact value, and a
  cell comparator reads it. Several ports often carry the same signal, for example L1-L4. Each
  copy is a separate load in the netlist.
- The settle bench schematic was built with the bench defaults. The exported `settle.schem` uses
  V1's parameters (SETTLE_N=62, SETTLE_E=13).

## How it was verified (2026-12-20)

- **Identical to V1:** each of the 12 instances was rebuilt with its own bench script, the same way
  V1's assembler does it, and compared block for block with the frozen machine (`v1.pkl`). All
  1,495 cell blocks match, with 0 mismatches. The rest of V1 is interconnect: 6,003 of its 7,498
  blocks, or 80%.
- **Matches the tested benches:** each exported data cell equals its bench schematic minus the
  test sources (wools, levers and source comparators), with nothing added. The only additions are
  the ctrl glue (82 blocks) and the dbll NcD adapter (3 blocks).
- **Bench tests rerun, all passing:** run in a scratch copy. hub, addl, subl, dbll, highc, halfc,
  carry, flags2 and ctrl all print OK. settle gives the expected hold window.
- **Netlist checked against V1's wiring:** the netlist is built from the same rules `dp.py` and
  `final.py` used to route V1. Every one of the 70 loads has V1 interconnect touching it. 66 of
  them also sit next to a router record carrying the same net name. For the other 4, a wire on a
  higher layer overwrote that record in the router's 2-D map.
- **One shared block:** the only position two instances share is the controller's `nw` block,
  which is also settle's S input.
- These are sim results only. V1 has not been tested in vanilla Minecraft. MCHPRS qualification of
  the cells belongs to the V2 work.

# V1 cell `hub`: Low-digit hub (clamp, op gates, max merge, hex latch)

Size 11 x 3 x 12 (x, y, z) including input spots, 64 blocks. Local coordinates are the .schem frame (min corner of the cell blocks = 0,0,0); the cell layer is y=1. Input spots can lie just outside the schematic box.

Instances in V1: `hL.` at (3, 0, 2), `hH.` at (63, 0, 2)

## Files

- `hub.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_hub.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_hub.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| a | in | hex | (0, 1, 4) | sw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| d | in | hex | (4, 1, 0) | nw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| h | in | hex | (1, 1, 6) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| s | in | hex | (10, 1, 4) | nse | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| FA | in | digital | (0, 1, 2) | new | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| FD | in | digital | (6, 1, 0) | nse | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| ZC | in | digital | (9, 1, 2) | new | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| nadd | in | digital | (3, 1, 2) | nw | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| ndbl | in | digital | (6, 1, 3) | ne | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| nhalf | in | digital | (2, 1, 8) | sw | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| nsub | in | digital | (5, 1, 6) | e | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| nw | in | digital | (8, 1, 7) | nse | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| Q | out | hex | (5, 1, 11) | - | strongly powered output block |

## Timing

- gate_open_to_db_rt: 3
- write: nw low for 2 rt; D must hold >= 1 rt after nw rises
- latch_to_Q_rt: about 2
- source: run_hub.mjs (gate->db worst 6 gt) + V1 report

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

## Initial states to keep

- (3, 1, 8): `barrel[facing=up,open=false]`

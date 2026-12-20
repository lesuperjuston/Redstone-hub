# V1 cell `dbll`: Low DOUBLE candidate + cD

Size 9 x 3 x 13 (x, y, z) including input spots, 60 blocks. Local coordinates are the .schem frame (min corner of the cell blocks = 0,0,0); the cell layer is y=2. Input spots can lie just outside the schematic box.

Instances in V1: `d.` at (32, -1, 32)

## Files

- `dbll.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_dbll.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_dbll.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| L1 | in | hex | (1, 2, -1) | new | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| L2 | in | hex | (3, 2, -1) | new | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| L3 | in | hex | (1, 2, 6) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| L4 | in | hex | (1, 2, 5) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| cDin | in | digital | (2, 2, 3) | nsw | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| ndbl | in | digital | (7, 2, 2) | new | unused in V1 (gate held open, gating happens in the hubs) |
| out | out | hex | (8, 2, 4) | - | strongly powered output block |
| cD | out | digital | (3, 2, 8) | - | strongly powered output block |
| NcD | out | digital | (4, 2, 11) | - | strongly powered output block |

## Timing

- worst_input_to_output_rt: {'out': 7.0}
- method: sim, 400 random simultaneous input changes on the bench schematic

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

## Initial states to keep

- (5, 2, 8): `barrel[facing=up,open=false]`

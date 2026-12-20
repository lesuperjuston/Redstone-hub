# V1 cell `addl`: Low ADD candidate + carry

Size 10 x 4 x 6 (x, y, z) including input spots, 45 blocks. Local coordinates are the .schem frame (min corner of the cell blocks = 0,0,0); the cell layer is y=2. Input spots can lie just outside the schematic box.

Instances in V1: `a.` at (-32, -1, 31)

## Files

- `addl.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_addl.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_addl.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| L1 | in | hex | (1, 2, 0) | new | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| L2 | in | hex | (1, 2, 4) | sw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| L3 | in | hex | (8, 2, 1) | nse | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| n1 | in | hex | (3, 2, 0) | new | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| n2 | in | hex | (-1, 2, 3) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| n3 | in | hex | (7, 2, 2) | se | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| nadd | in | digital | (6, 2, 4) | nse | unused in V1 (gate held open, gating happens in the hubs) |
| out | out | hex | (4, 2, 5) | - | strongly powered output block |

## Timing

- worst_input_to_output_rt: {'out': 6.0, 'cA': 4.0}
- method: sim, 400 random simultaneous input changes on the bench schematic

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

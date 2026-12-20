# V1 cell `flags2`: Static clamp flags FA, FD, ZC

Size 8 x 2 x 13 (x, y, z) including input spots, 39 blocks. Local coordinates are the .schem frame (min corner of the cell blocks = 0,0,0); the cell layer is y=1. Input spots can lie just outside the schematic box.

Instances in V1: `k.` at (114, 0, 31)

## Files

- `flags2.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_flags2.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_flags2.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| H1 | in | hex | (-1, 1, 2) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| H2 | in | hex | (-1, 1, 6) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| H3 | in | hex | (2, 1, 9) | new | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| bS | in | digital | (0, 1, 12) | nsw | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| ncA | in | digital | (3, 1, 4) | sew | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| FA | out | digital | (6, 1, 2) | - | strongly powered output block |
| FD | out | digital | (4, 1, 6) | - | strongly powered output block |
| ZC | out | digital | (5, 1, 12) | - | strongly powered output block |

## Timing

- worst_input_to_output_rt: {'FA': 4.0, 'FD': 3.0, 'ZC': 4.0}
- method: sim, 400 random simultaneous input changes on the bench schematic

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

## Initial states to keep

- (1, 1, 0): `barrel[facing=up,open=false]`
- (1, 1, 4): `barrel[facing=up,open=false]`

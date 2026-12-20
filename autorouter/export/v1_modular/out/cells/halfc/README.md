# V1 cell `halfc`: HALF candidates (both digits)

Size 44 x 4 x 8 (x, y, z) including input spots, 223 blocks. Local coordinates are the .schem frame (min corner of the cell blocks = 0,0,0); the cell layer is y=2. Input spots can lie just outside the schematic box.

Instances in V1: `f.` at (-7, -1, 63)

## Files

- `halfc.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_halfc.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_halfc.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| H1 | in | hex | (43, 2, 2) | nse | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| H2 | in | hex | (25, 2, 0) | nw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| L1 | in | hex | (0, 2, 2) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| nhalf | in | digital | (28, 2, 4) | se | unused in V1 (gate held open, gating happens in the hubs) |
| nhalf2 | in | digital | (17, 2, 7) | sew | unused in V1 (gate held open, gating happens in the hubs) |
| outL | out | hex | (16, 2, 5) | - | strongly powered output block |
| outH | out | hex | (26, 2, 5) | - | strongly powered output block |

## Timing

- worst_input_to_output_rt: {'outH': 5.0, 'outL': 13.0}
- method: sim, 400 random simultaneous input changes on the bench schematic

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

## Initial states to keep

- (26, 2, 0): `barrel[facing=up,open=false]`
- (42, 2, 1): `barrel[facing=up,open=false]`
- (28, 2, 2): `barrel[facing=up,open=false]`
- (32, 2, 2): `barrel[facing=up,open=false]`
- (34, 2, 2): `barrel[facing=up,open=false]`
- (36, 2, 2): `barrel[facing=up,open=false]`
- (38, 2, 2): `barrel[facing=up,open=false]`
- (40, 2, 2): `barrel[facing=up,open=false]`
- (17, 2, 0): `barrel[facing=up,open=false]`
- (1, 2, 1): `barrel[facing=up,open=false]`
- (15, 2, 2): `barrel[facing=up,open=false]`
- (11, 2, 2): `barrel[facing=up,open=false]`
- (9, 2, 2): `barrel[facing=up,open=false]`
- (7, 2, 2): `barrel[facing=up,open=false]`
- (5, 2, 2): `barrel[facing=up,open=false]`
- (3, 2, 2): `barrel[facing=up,open=false]`
- (19, 2, 2): `barrel[facing=up,open=false]`

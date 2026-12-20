# V1 cell `highc`: High-digit ADD/SUB/DOUBLE candidates

Size 25 x 2 x 9 (x, y, z), 67 blocks. Local x/z origin = min corner (including input spots); y is V1's (cell layer y=1, supports at y=0, under-floor torches lower).

Instances in V1: `g.` at (60, 0, 33)

## Files

- `highc.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_highc.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_highc.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| Ha | in | hex | (0, 1, 3) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| Hb | in | hex | (5, 1, 6) | sew | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| Hc | in | hex | (10, 1, 3) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| Hd | in | hex | (12, 1, 8) | sew | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| He | in | hex | (18, 1, 1) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| Hf | in | hex | (18, 1, 2) | nsw | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| Hg | in | hex | (24, 1, 7) | nse | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| Hh | in | hex | (24, 1, 6) | nse | empty spot: the wiring places a block here powered to the exact value; a cell comparator reads it |
| NB | in | digital | (10, 1, 4) | nsw | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| NcA | in | digital | (0, 1, 4) | nsw | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| NcD | in | digital | (22, 1, 1) | new | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| bS | in | digital | (11, 1, 1) | new | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| cA | in | digital | (1, 1, 1) | new | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| cD | in | digital | (20, 1, 5) | sew | empty spot behind an input repeater (or under a weak-power block): dust/powered block here = on |
| add | out | hex | (2, 1, 3) | - | strongly powered output block |
| sub | out | hex | (12, 1, 3) | - | strongly powered output block |
| dbl | out | hex | (21, 1, 3) | - | strongly powered output block |

## Timing

- worst_input_to_output_rt: {'add': 3.0, 'sub': 2.0, 'dbl': 4.0}
- method: sim, 400 random simultaneous input changes on the bench schematic

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

## Initial states to keep

- (2, 1, 5): `barrel[facing=up,open=false]`
- (6, 1, 4): `barrel[facing=up,open=false]`
- (19, 1, 3): `barrel[facing=up,open=false]`
- (20, 1, 0): `barrel[facing=up,open=false]`
- (23, 1, 3): `barrel[facing=up,open=false]`
- (22, 1, 8): `barrel[facing=up,open=false]`

# V1 cell `nroot`: N input stage (hex wire in, y1 + y3 roots)

Size 7 x 4 x 1 (x, y, z) including input spots, 12 blocks. Local coordinates are the .schem frame (min corner of the cell blocks = 0,0,0); the cell layer is y=1. Input spots can lie just outside the schematic box.

Instances in V1: `n.` at (-57, 0, 46)

## Files

- `nroot.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| n_in | in | hex | (0, 1, 0) | - | external N input (test wool in V1) |
| n1 | out | hex | (2, 1, 0) | - | y1 root |
| n3 | out | hex | (6, 3, 0) | - | y3 root |

## Timing

- n1_rt: 1
- n3_rt: 3

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

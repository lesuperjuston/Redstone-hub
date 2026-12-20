# V1 cell `settle`: Settle hold (BUSY extender)

Size 25 x 2 x 13 (x, y, z) including input spots, 263 blocks. Local coordinates are the .schem frame (min corner of the cell blocks = 0,0,0); the cell layer is y=1. Input spots can lie just outside the schematic box.

Instances in V1: `st.` at (35, 0, -27)

## Files

- `settle.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_settle.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_settle.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| S | in | digital | (0, 1, 2) | - | the controller nw source block itself (shared block: settle sits on the controller) |
| OUT | out | digital | (4, 1, 2) | - | OUTB: high while holding (routed to the controller BLK row in V1) |

## Timing

- hold_rt: 4 x SETTLE_N (V1: SETTLE_N=62, BLK held 25-262 rt after press)
- source: V1 benchmark; bench schematic uses the bench defaults (OUT 11-241 rt)

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

## Initial states to keep

- (16, 1, 5): `redstone_wall_torch[facing=south,lit=true]`
- (16, 1, 2): `redstone_wall_torch[facing=west,lit=false]`

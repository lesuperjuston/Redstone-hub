# V1 cell `ctrl`: Controller: edge detect, op latches, reject, write pulse, BUSY

Size 28 x 5 x 21 (x, y, z), 592 blocks. Local x/z origin = min corner (including input spots); y is V1's (cell layer y=1, supports at y=0, under-floor torches lower).

Instances in V1: `ctl.` at (24, 0, -44)

## Files

- `ctrl.schem`: the cell exactly as V1 runs it (test sources removed, inputs left open for wiring).
- `interface.json`: the same table, machine-readable.
- `bench_ctrl.*`: the tested bench (schematic with test sources, probes, the script that built it, and its sim test `bench_run_ctrl.mjs`).

## Ports

| Port | Dir | Type | Local pos (x,y,z) | Open faces | Notes |
|---|---|---|---|---|---|
| nadd | out | digital | (2, 1, 15) | - | 15 = gate closed / write idle (active low) |
| nsub | out | digital | (6, 1, 15) | - | 15 = gate closed / write idle (active low) |
| ndbl | out | digital | (18, 1, 15) | - | 15 = gate closed / write idle (active low) |
| nhalf | out | digital | (22, 1, 15) | - | 15 = gate closed / write idle (active low) |
| nw | out | digital | (11, 1, 19) | - | 15 = gate closed / write idle (active low) |
| in_add | in | user | (1, 1, 3) | - | press input (wall lever / button), rising edge |
| in_sub | in | user | (5, 1, 3) | - | press input (wall lever / button), rising edge |
| in_dbl | in | user | (17, 1, 3) | - | press input (wall lever / button), rising edge |
| in_half | in | user | (21, 1, 3) | - | press input (wall lever / button), rising edge |
| in_rst | in | user | (25, 1, 3) | - | press input (wall lever / button), rising edge |
| BUSY | out | lamp | (10, 1, 5) | - | status lamp |
| SETTLING | out | lamp | (15, 1, 20) | - | status lamp |
| blk_in | in | digital | (10, 1, 2) | - | BLK-row feed point (settle net sink) |
| rx | out | digital | (24, 1, 17) | - | RESET-priority source S2 (routed to the add/sub NA lanes) |
| rx_in4 | in | digital | (4, 1, 15) | - | RESET-priority sink next to an NA lane source |
| rx_in8 | in | digital | (8, 1, 15) | - | RESET-priority sink next to an NA lane source |

## Timing

- press_to_NA_rt: 7
- press_to_NWL_low_rt: 11
- write_pulse_rt: 2
- source: V1 benchmark timings (asm/t5.mjs); the controller adds no clocked delay

## Electrical rules

- Hex inputs are empty spots: the wiring puts a block there and powers it to the exact value (comparator output or dust ending on it); a cell comparator reads it. Foreign dust beside a cell comparator is a side input.
- Digital inputs are the empty spot behind an input repeater: dust or a powered block there turns it on.
- Outputs are blocks strongly powered by a comparator (hex) or a repeater/torch (digital). Read hex outputs with a comparator; never put dust next to a hex output block unless it is the intended wire.
- Keep 1 block of air (or glass) between foreign wiring and any cell dust/diode.

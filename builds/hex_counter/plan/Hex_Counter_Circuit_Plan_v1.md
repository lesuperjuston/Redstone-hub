# Hex Counter V1 | Saturating 8-bit accumulator
**Design plan and coordinator handoff · 2026-12-17**

## 1. Approved specification

Build a reusable Minecraft redstone counter that holds one integer from 0 through 255 (0x00–0xFF). It receives a single hexadecimal operand N, supporting all 16 redstone signal strengths from 0 through 15. The circuit stores its updated value after each accepted operation.

| Operation | Required mathematical behavior |
|---|---|
| ADD N | X' = min(255, X + N) |
| SUBTRACT N | X' = max(0, X − N) |
| DOUBLE | X' = min(255, 2X) |
| HALF | X' = floor(X/2) |
| RESET | X' = 0 |

The range of N, saturation at both limits, and rounding down are approved user decisions. N is irrelevant to DOUBLE, HALF and RESET. An input of N=0 is valid and does not spontaneously execute an operation.

Priorities: MCHPRS compatibility by default; reliable state and exact arithmetic; speed and sustainable update rate; compact roughly cuboid construction; tileability; reuse known working subcircuits where advantageous. Incorporate the existing colored-glass wiring standard. A visually separate standalone test rig is acceptable, but the finished counter should be a modular circuit.

Do not create a continuously running arithmetic feedback loop. No automatic increments, wraparound, negative values, floating-point state, multiplier or general divider. A single accepted operation causes exactly one update.

## 2. External interface

Keep the circuit useful independently of the card-game display. Hex outputs carry signal strengths, not card rank codes.

| Port | Direction | Encoding / behavior |
|---|---|---|
| N | Input | One analog redstone strength 0–15, representing operand 0–F |
| ADD | Input | Digital rising-edge request |
| SUB | Input | Digital rising-edge request |
| DOUBLE | Input | Digital rising-edge request |
| HALF | Input | Digital rising-edge request |
| RESET | Input | Digital reset request |
| OUT_HIGH | Output | Analog 0–15, representing bits 7:4 of the stored byte |
| OUT_LOW | Output | Analog 0–15, representing bits 3:0 |
| BUSY | Output | Proposed digital handshake: high while an accepted request is executing or outputs are settling |
| DONE | Output, optional | One pulse when the update has completed and both hex outputs are stable |
| SAT_HIGH / SAT_LOW | Optional debug outputs | Assert for a genuine clamping event (not merely a result equal to a boundary) |

Binary ports should use a documented 0/15 boundary convention. Internal logic may use validated lower positive strengths if appropriate. Analog interfaces must retain their full, exact value.

Hex port interpretation: X = 16 × OUT_HIGH + OUT_LOW. For example, X=171 yields OUT_HIGH=A (10), OUT_LOW=B (11).

The card-rank display previously designed is specialized for A, 2–9, 10, J, Q and K; it is not a generic hexadecimal digit display. This counter does not inherit that rank-specific glyph decoder. A standard 0–F display, or optional decimal conversion/display, can be added as a separate module later.

## 3. Architecture

Store X internally as 8 binary bits, logically grouped into two 4-bit nibbles:

    X = 16H + L
    H = X[7:4]
    L = X[3:0]

Although the external interface is analog hex, binary state makes the fixed multiply/divide-by-two operations little more than bit routing. It also makes saturation straightforward. Do not require a full binary multiplier/divider or an analog register for each nibble.

### Block diagram

```text
      N (one hex wire)              ADD / SUB / DOUBLE / HALF / RESET
             |                                |
      HEX -> 4-bit binary              request controller
             |                         busy / op / timing
       operand capture                         |
             |                                 |
             +---------+                       |
                       v                       v
        +------------ STATE REGISTER (H, L) -------------+
        |                      |                         |
        |              stable current X                  |
        |                      |                         |
        |             +--------+---------+               |
        |             |        |         |               |
        |       ADD / SUB    << 1      >> 1              |
        |          |        (double)   (half)            |
        |          +---------+---------+                 |
        |                    |                           |
        |             operation selector                 |
        |                    |                           |
        |             saturation / reset                 |
        |                    |                           |
        |            result staging latch                |
        |                    |                           |
        +------- single controlled write <---------------+
                             |
                   committed state only
                   /                    \
          high 4 bits                 low 4 bits
             |                            |
        BIN -> HEX                  BIN -> HEX
             |                            |
          OUT_HIGH                      OUT_LOW
```

The result staging latch is the safe V1 reference. A faster edge-triggered state register may remove it only if tests show no feedback race, repeated execution or incorrect capture. Uncommitted ALU outputs must not directly drive the external hex outputs.

## 4. Two arithmetic candidates

### Candidate A: specialized 4-bit add/subtract plus upper update (first prototype)

Because N is limited to 0–15, an addition can change H by at most +1, and a subtraction by at most −1. The upper nibble never requires a general addition against another arbitrary nibble.

This architecture exploits the approved N range. It contains:
- one 4-bit shared add/subtract circuit for L;
- carry/borrow detection;
- a 4-bit conditional increment/decrement circuit for H;
- saturation detection at the upper or lower limits;
- a common result selector/write-back path.

#### 4.1 Lower nibble arithmetic

Use two's-complement selection to share a single 4-bit adder. Let S be 0 for ADD, 1 for SUB. Let XOR mean bitwise exclusive OR.

    B = N XOR (0xF if S else 0x0)
    T = L + B + S           # 5-bit calculation
    L_raw = T & 0xF
    C = T >> 4             # unsigned carry out: 0 or 1

For ADD, C=1 means the lower digit overflowed and H must increment.

For SUB, C=1 means no borrow; C=0 means H must decrement. This convention is essential. Do not confuse carry-out with borrow-out during subtraction.

| Selected operation | C=0 | C=1 |
|---|---|---|
| ADD | H unchanged | H increments |
| SUB | H decrements | H unchanged |

Control flags, active only when their operation is selected:

    INC = ADD_selected AND C
    DEC = SUB_selected AND NOT C

Both cannot be true at the same time. ADD/SUB share the low-nibble XOR/select and carry-in; the upper update is driven by the respective carry/borrow flag.

#### 4.2 Upper nibble conditional increment/decrement

Prototype either a precomputed H+1 / H−1 selector or a parallel conditional toggle network. The latter is attractive for a four-bit upper nibble.

Let h0 be the least significant bit of H, h3 the most significant (overall bit 7). Let toggle_i mean flip the corresponding H bit only when a carry/borrow propagates to that position.

    toggle_0 = INC OR DEC
    toggle_1 = (INC AND h0) OR (DEC AND NOT h0)
    toggle_2 = (INC AND h0 AND h1)
               OR (DEC AND NOT h0 AND NOT h1)
    toggle_3 = (INC AND h0 AND h1 AND h2)
               OR (DEC AND NOT h0 AND NOT h1 AND NOT h2)

    H_raw[i] = h[i] XOR toggle_i

Using parallel prefix tests for whether all preceding high-nibble bits are 1 or 0 avoids an unnecessary second general-purpose adder. Precompute the prefixes from the stable register while low nibble arithmetic is running. For compact implementation, compare this approach against a simple reversible four-bit increment/decrement layout.

#### 4.3 Saturating ADD and SUB

High-limit detection:

    H_full = (H == 15)
    H_empty = (H == 0)

    ADD_CLAMP_HIGH = INC AND H_full
    SUB_CLAMP_LOW  = DEC AND H_empty

On ADD overflow, override both raw nibbles to F (0xFF). On SUB underflow, override both to zero (0x00). Never merely clamp H and let L wrap.

| Current X | N | Operation | Raw modular byte | Correct clamped result |
|---|---|---|---|---|
| 0F | 1 | ADD | 10 | 10 |
| 37 | F | ADD | 46 | 46 |
| F8 | F | ADD | 07 | FF |
| FF | 0 | ADD | FF | FF |
| FF | 1 | ADD | 00 | FF |
| 10 | 1 | SUB | 0F | 0F |
| 23 | 7 | SUB | 1C | 1C |
| 05 | F | SUB | F6 | 00 |
| 00 | 1 | SUB | FF | 00 |
| 0F | F | SUB | 00 | 00 |

All table values are hexadecimal. Clamping is an override after arithmetic, not an arithmetic error.

### Candidate B: conventional shared 8-bit adder/subtractor (comparison baseline)

Zero-extend N to eight bits: B = 0000nnnn. For subtraction, complement all eight bits (including the four upper zeros) and set carry-in to 1. Use a single fast 8-bit adder with explicit carry-in and carry-out.

    T = X + (N XOR (0xFF if SUB else 0)) + SUB
    RAW = T & 0xFF
    C8 = T >> 8
    ADD_CLAMP_HIGH = ADD_selected AND C8
    SUB_CLAMP_LOW  = SUB_selected AND NOT C8

The C8 convention differs from the C of Candidate A: it is the full-byte carry/borrow, so no separate H limit test is required.

Candidate B is potentially more regular or faster depending on the available adder. Candidate A is more specialized and may consume fewer blocks but could have a longer low-to-high carry path. Compare total active circuit footprint and end-to-end latency, not just advertised adder speed. Adopt Candidate A if it wins on the project's priorities; use Candidate B if it is simpler/faster overall.

A complete eight-bit adder is not inherently unnecessary. The optimization here is a candidate derived specifically from N being one nibble, and must be benchmarked.

## 5. Fixed shift paths

Implement fixed one-place bit routing from the stable state register. No barrel shifter is required.

### DOUBLE

    RAW_DOUBLE = (X << 1) & 0xFF
    DOUBLE_CLAMP_HIGH = X[7] AND DOUBLE_selected

Output bit 0 is zero. For i = 1..7, output bit i receives input bit i−1. If original bit 7 was set, the mathematical double exceeds 255 and the final result must be FF.

| Before | Raw shift | Correct result |
|---|---|---|
| 01 | 02 | 02 |
| 40 | 80 | 80 |
| 7F | FE | FE |
| 80 | 00 | FF |
| FF | FE | FF |

### HALF

    RAW_HALF = X >> 1

Output bit 7 is zero. For i = 0..6, output bit i receives input bit i+1. Discard input bit 0. This produces floor(X/2), including every odd input.

| Before | Result |
|---|---|
| 01 | 00 |
| 03 | 01 |
| 10 | 08 |
| 81 | 40 |
| FF | 7F |

Both shift paths can bypass the low arithmetic circuit, but still use the same safe result selector and commit path.

### Cross-nibble routes

Preserve the carry-through bit in each shift. Doubling moves L bit 3 into H bit 0; halving moves H bit 0 into L bit 3. Do not independently shift the two nibbles without those connections.

    DOUBLE: H' = ((H << 1) & 15) | (L >> 3)
            L' = (L << 1) & 15
    HALF:   H' = H >> 1
            L' = (L >> 1) | ((H & 1) << 3)

These formulas are raw shifts before DOUBLE saturation.

## 6. Result multiplexer and clamp

There are only three data sources:
1. shared ADD/SUB arithmetic result;
2. raw DOUBLE shift;
3. raw HALF shift.

RESET does not need a fourth data bus. It can force the shared result to zero. Likewise, the saturation logic can create FF/00 without separate 8-bit constant buses.

Using operation selectors latched for the duration of a command:

    FILL_ONES = ADD_CLAMP_HIGH OR DOUBLE_CLAMP_HIGH
    FORCE_ZERO = SUB_CLAMP_LOW OR RESET_selected

    selected_raw[i] =
       (ARITH_selected AND arith_raw[i])
       OR (DOUBLE_selected AND double_raw[i])
       OR (HALF_selected AND half_raw[i])

    result[i] = (selected_raw[i] OR FILL_ONES)
                  AND NOT FORCE_ZERO

FORCE_ZERO has priority defensively. Under legal mutually exclusive commands it never conflicts with FILL_ONES. Clear/ignore stale operation flags after each transaction.

This avoids needing a separate comparator against 255 or 0 downstream of each full result. For SUB, guard the borrow flag with SUB selection. For DOUBLE, guard high-bit detection with DOUBLE selection. Otherwise an inactive arithmetic operation could incorrectly clamp a shift result.

Create a common clamp-high and clamp-low control trunk. Distribute it to each result lane with matched timing and sufficient power. A compact final NOR/AND arrangement may be preferable to replicating full multiplexer cells for constants.

## 7. Command and register timing

### Proposed external behavior

- Each of the five operation inputs is a rising-edge request. Holding a button or lever active does not repeatedly execute.
- A command is accepted only when BUSY is low and the request has been presented according to the measured input/setup timing.
- The four normal commands are mutually exclusive. If more than one arrives together, reject the ambiguous request without modifying X. RESET takes priority over coincident normal requests when idle.
- V1 baseline ignores new commands while BUSY. The caller must wait until BUSY deasserts, and release/rearm held requests. Do not queue normal commands.
- Whether an emergency RESET should override a busy transaction is not yet specified. The simple baseline accepts RESET while idle; if asynchronous/high-priority reset during BUSY is required, design and test an explicit abort or pending-reset path. Never allow an old result to overwrite an accepted reset.
- The operand must be stable for the converter's measured setup interval before an ADD/SUB request. Latch the four decoded binary bits when the command is accepted and hold them throughout calculation. Measure the actual setup and hold requirement; do not promise correct sampling of a simultaneously changing operand.
- DOUBLE/HALF/RESET ignore N; the operand converter must not prevent those commands from executing if it is changing.

### Transaction phases

| Phase | Action | Safety requirement |
|---|---|---|
| Idle | State holds; both hex outputs stable | BUSY=0; command edges armed |
| A: accept | Latch operation and, for ADD/SUB, decoded N; assert BUSY | One accepted request only |
| B: calculate | Read the old state, run selected raw operation, settle clamp controls/mux | State register remains closed |
| C: stage | Capture the final result into an isolated result latch/register | Wait for worst-case combinational path and setup |
| D: commit | Write staged result to state register exactly once | Hold staging value through the entire state write window |
| E: settle | Close state write; wait for hex outputs to update and settle | Keep BUSY high throughout; do not expose transient output as valid |
| F: ready | Pulse optional DONE, deassert BUSY, rearm released command lines | Accept next operation |

This staging architecture is intentionally conservative so a level-sensitive latch cannot chase combinational feedback. A proven edge-triggered register plus safe control may reduce storage/timing burden. Benchmark both.

No fixed end-to-end tick target is guaranteed at this stage. Derive phase delays in the actual prototype from converter, register read, arithmetic, upper-nibble propagation, mux/clamp, staging, state write and output converter timing. Separate rising and falling delays, and report worst-case path, sustainable transaction interval, and whether timings differ between ADD/SUB and shifts.

For throughput, consider an always-running operand converter, precomputed upper nibble prefix conditions and state output converters. Then an already-settled N does not add its entire conversion latency to each command. If the network is externally updated with N immediately before each command, obey the measured setup/hold protocol.

Do not while-loop arithmetic through the stored state, use an unguarded clock, or rely on a button pulse being short enough to prevent repeat writes.

## 8. Reference circuits to evaluate

Specific published designs are starting points, not verified MCHPRS installations. Read the schematic's dependencies, tested game version, polarity and exact tick units before adapting it.

| Module | Reference | Archive-reported characteristics | Use in our project |
|---|---|---|---|
| HEX → BIN | [LiBRoK HEXTOBIN003](https://mattbatwings.github.io/lra/archives/HEXTOBIN003-stackable-vertical-hex-to-binary/) | Vertical 6×9×5 design, 6t | Compact candidate for N input. Confirm actual container/crafter dependencies and target-version support. Archive metadata mentions 1.18.2 despite a crafter reference, so do not assume compatibility. |
| BIN → HEX | [LiBRoK BINTOHEX003](https://mattbatwings.github.io/lra/archives/BINTOHEX003-5t-vertical-binary-to-hex/) | Vertical 4×9×5 design, 5t | Two compact converters, one per output nibble |
| Faster BIN → HEX | [mattbatwings BINTOHEX002](https://mattbatwings.github.io/lra/archives/BINTOHEX002-Fast-Binary-to-Hex-2-versions/) | 2t reference, includes two variants | Compare footprint/throughput with compact version |
| Full-byte baseline adder | [ITSYABOI119 ADD015](https://mattbatwings.github.io/lra/archives/ADD015-8-bit-Carry-Cancel-Adder/) | 10×23×13, 3 ticks; carry in/out | Candidate B; verify physical dependency and timing |
| Alternate full-byte adder | [Mixel/zPippo ADD014](https://mattbatwings.github.io/lra/archives/ADD014-3-Tick-Carry-Look-Everywhere-Adder/) | 21×19×8, 3 ticks; carry in/out | Benchmark if easier to route than ADD015 |
| Register | [LiBRoK REGISTER004](https://mattbatwings.github.io/lra/archives/REGISTER004-8-bit-register-with-dual-read/) | 7×19×14; 2t write, 3t read | Reference for one stored byte with separate arithmetic and monitoring readout. May be larger than needed; use a simpler one-read register if fanout is safe. |
| Redcoder alternative | [Joel Tsuchitori vertical redcoder discussion](https://tsuchijo.github.io/blog/designing-the-smallest-computer-in-minecraft/) | Analog strength to one-hot tap architecture | If the direct HEX-to-BIN converter is incompatible, use exact strength decoder plus a 15-row-to-four-bit encoder; zero maps to all-off. |
| Target-block decoder | [MistRazor's compact target-block tutorial](https://www.youtube.com/watch?v=iKvJecsO6x0) | Redcoder demonstration | Candidate for the previous alternative; do not assume a target block itself preserves analog strength. |

Archive timing figures are as published (some entries use explicit tick labels, others shorthand t). Check whether the reference specifies game ticks or redstone ticks and normalize measurements. At default clock speed 1 redstone tick = 2 game ticks; measure both in the final project.

A four-bit adder/subtractor with carry-in/out can be built from a validated modular full-adder design. Explore a straightforward four-bit ripple circuit first if it is compact; choose a known carry-cancel/lookahead design if measured latency is materially improved. Do not assume an eight-bit CCA can be truncated arbitrarily without checking its carry network.

### Hex-to-binary fallback truth table

If using a strength redcoder, each exact-match row energizes the set bits of this encoder. No row is required for N=0.

| N | Binary N[3:0] | Set weights |
|---|---|---|
| 0 | 0000 | None |
| 1 | 0001 | 1 |
| 2 | 0010 | 2 |
| 3 | 0011 | 2,1 |
| 4 | 0100 | 4 |
| 5 | 0101 | 4,1 |
| 6 | 0110 | 4,2 |
| 7 | 0111 | 4,2,1 |
| 8 | 1000 | 8 |
| 9 | 1001 | 8,1 |
| A | 1010 | 8,2 |
| B | 1011 | 8,2,1 |
| C | 1100 | 8,4 |
| D | 1101 | 8,4,1 |
| E | 1110 | 8,4,2 |
| F | 1111 | 8,4,2,1 |

Test all values in isolation; ensure a redcoder row is exact-match, and never combine strength-coded lines using a bare dust OR if numeric addition is intended.

## 9. Physical layout and wiring conventions

Candidate conceptual arrangement, not a block-placement schematic:

```text
              INPUT SIDE / SERVICE ACCESS
      +-------------------------------------+
      | HEX->BIN, N latch, command control  |
      +-------------------------------------+
      |         LOW 4     |      HIGH 4     |
      |         ADD/SUB   |      INC/DEC    |
      |         carry ----+----> update     |
      +-------------------+-----------------+
      |        fixed SHIFT LEFT/RIGHT       |
      |        RESULT SELECT + CLAMP        |
      +-------------------------------------+
      |          RESULT STAGING              |
      |          STATE REGISTER              |
      +-------------------------------------+
      | BIN->HEX LOW      | BIN->HEX HIGH   |
      +-------------------+-----------------+
                 OUTPUT SIDE
```

Evaluate placing the two nibble groups side-by-side and vertically stacked. The groups need only two arithmetic carry/borrow controls and two crossed shift bits, plus shared control trunks, in addition to their individual result/state lanes; keep these connections short. Compare actual footprint and routing before committing.

- Favor a repeatable cuboid, compatible orientation and clear test-access points.
- Preserve project signal colors, labeling each bus and lane. Use matching stained glass for compact upward digital ladders, while preserving conductive logic nodes. Adopt the prior Colored Glass Wiring Standard Addendum V1 rather than inventing conflicting conventions.
- Ordinary glass dust ladders attenuate signal strength. Route the one HEX IN and two HEX OUT ports through verified analog transmission where necessary; use comparators or other validated full-range analog routing. Do not use a plain repeater to regenerate a hex value.
- Use directional isolation and keep feedback, operand, readout and command buses separate. Avoid cross-talk, unintended repeater locking and comparator side power.
- Add identifiable probe points: decoded N bits, old H/L, low carry, INC/DEC, raw candidate result, FILL_ONES/FORCE_ZERO, staged result, register output, BUSY/WRITE/DONE and both hex endpoints.
- Keep the raw internal binary state available as test pins if it helps future integration; external contractual output remains two hex strengths.

## 10. Verification

The specialized nibble arithmetic, fixed shifts, clamp flags and reset were exhaustively checked against the mathematical specification in a separate software model over all 256 values × 16 operands × 5 operations = 20,480 combinations. This checked the conditional high-bit toggle network and both carry/borrow conventions as used in Candidate A. It is not a block-level Minecraft or MCHPRS simulation.

### Model pseudocode for the coordinator

```python
def expected(x, n, op):
    raw = {"ADD": x+n, "SUB": x-n, "DOUBLE": 2*x,
           "HALF": x//2, "RESET": 0}[op]
    return max(0, min(255, raw))


def candidate_a(x, n, op):
    h, l = x >> 4, x & 15
    sub = int(op == "SUB")
    t = l + (n ^ (15 if sub else 0)) + sub
    c, low = t >> 4, t & 15
    inc = op == "ADD" and c == 1
    dec = op == "SUB" and c == 0
    high = 0
    for i in range(4):
        prefix = (1 << i) - 1
        toggle = ((inc and h & prefix == prefix)
                  or (dec and h & prefix == 0))
        high |= (((h >> i) & 1) ^ int(toggle)) << i
    if op in ("ADD", "SUB"):
        raw = (high << 4) | low
        clamp_high = inc and h == 15
        clamp_low = dec and h == 0
    elif op == "DOUBLE":
        raw, clamp_high, clamp_low = (x << 1) & 255, bool(x & 128), False
    elif op == "HALF":
        raw, clamp_high, clamp_low = x >> 1, False, False
    else:
        raw, clamp_high, clamp_low = 0, False, False
    return 255 if clamp_high else 0 if clamp_low else raw


for x in range(256):
    for n in range(16):
        for op in ("ADD", "SUB", "DOUBLE", "HALF", "RESET"):
            assert candidate_a(x, n, op) == expected(x, n, op)
```

### In-world bench tests

| Cell | Required test |
|---|---|
| T1: input converter | Every N=0..15, both increasing/decreasing, exact decoded bits and settling time |
| T2: low arithmetic | Every L=0..15, N=0..15, ADD/SUB (512 cases). Verify raw output and C for each. |
| T3: upper update | Every H=0..15 and mutually exclusive INC/DEC/no change. Verify prefix/toggle logic. |
| T4: clamp and shift | Boundary values 0,1,15,16,127,128,240,255; upper/lower saturation; cross-nibble movement; all odd halves |
| T5: state write | Register holds when idle; one staged write changes value once; no transparent feedback |
| T6: outputs | All 256 byte values map to correct high/low strengths. Ensure outputs are stable before BUSY clears. |
| T7: command logic | Holding inputs, quick pulses, ambiguous requests, reset priority when idle, commands during busy and rearm after release |
| T8: integrated arithmetic | All five operations, representative sequences, boundary and overflow events; exhaustive automated test if practical |
| T9: timing & load | Measure setup/hold, accepted request to output validity, worst-case operation interval, under actual analog output load |
| T10: tileability | Two counters side-by-side; separate inputs, outputs, enables, reset, no cross-talk |

Representative full sequence (starting at reset):
- RESET -> 00
- ADD F -> 0F
- ADD 1 -> 10
- HALF -> 08
- SUB F -> 00 (underflow clamps)
- ADD F -> 0F
- DOUBLE -> 1E
- DOUBLE -> 3C
- DOUBLE -> 78
- DOUBLE -> F0
- DOUBLE -> FF (overflow clamps)
- ADD 1 -> FF (remains at limit)
- HALF -> 7F (round down)
- RESET -> 00

Check boundary-specific cases including 7F doubled (FE, no saturation), 80 doubled (FF, saturation), F0+F (FF, no saturation), F1+F (FF, saturation), 00−0 (00, no saturation), 00−1 (00, saturation), FF+0 (FF, no saturation). If debug flags are exported, update them only for accepted operations and document when they clear.

Run tests using the installed MCHPRS version and, where applicable, ordinary simulation and Redpiler compilation. Use known calibrated comparator sources to inject strengths 0–15. The [MCHPRS documentation](https://github.com/MCHPR/MCHPRS) describes calibrated containers and tick advancement; verify commands in the actual server version. Record mode, game/rt timing and any unsupported components; do not claim compatible until tested.

## 11. Development gates and deliverables

**Gate 1: plan approval.** Return a logical schematic and three block-aligned views of Candidate A, with approximate dimensions, component list, control timing, sample routing and a comparison with Candidate B. Confirm command/busy policy, state-register approach and whether N input/output conversion is integrated or modular. No full schematic build commitment yet.

**Gate 2: isolated working cells.** Build and test conversion, a low-nibble adder/subtractor with carry, upper conditional increment/decrement, shift/clamp, register and write controller. Include all known strengths and signal directions. Verify any selected archive circuit actually works with the project's MCHPRS runtime before adopting it.

**Gate 3: integration.** Assemble a single counter; demonstrate all five operations and the full boundary sequence. Measure BUSY/DONE, hex output stability, loop latency, and throughput. Fix race conditions and maintain color continuity.

**Gate 4: final performance and tileability.** Compare specialized and conventional arithmetic versions if both are practical; choose the better total circuit. Test adjacent modules. Record final dimensions including components/transport, component counts, latency per op, maximum sustainable request rate, converter latency, and compatibility limitations.

**Gate 5: handback.** Deliver a distinct Minecraft schematic version, input/output diagram with exact coordinates and orientation, source circuit attribution, wiring color legend, relevant test results, operation timing table, and any remaining limitations. No claim of physical circuit verification until the tests actually pass.

### Decisions left open

The accepted mathematical behavior is fixed. The following are implementation proposals pending approval or prototype measurement:
- separate edge-triggered operation lines, BUSY, and optional DONE/diagnostic clamp flags;
- explicit handling of simultaneous or busy-time requests and whether RESET must override in-flight arithmetic;
- state/result latch topology and exact timing;
- choice of specialized or standard arithmetic path, chosen converters, and physical orientation;
- actual dimensions, component count, and supported throughput.

**Status:** logic verified exhaustively; physical circuit and MCHPRS behavior not yet built or tested. This is a plan, not a working schematic.

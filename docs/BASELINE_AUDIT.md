# Baseline audit

## 2026-12-17: baseline recovered (`rs_v1.zip` + `sim.py` from the owner)

The zip holds 31 files: the Python tools, docs, `archive_catalog.json` (202 entries), the v1 viewer and the **5 project
circuits**. The uploaded `sim.py` is byte-identical to the one in the zip. The code is preserved in `baseline/rs_v1/`;
the four project-owned circuits are in `test/parity/`.
An older `redstone_toolkit.zip` nested in the zip contains an earlier, smaller `sim.py` (11.4 KB vs 15.1 KB); it is not used.

**Missing:** the 193 Logical Redstone Archive `.schem` files. The catalogue lists them, but the files themselves were never
in the folder. `corpus.py` therefore cannot run, and the reported "193/193 read" and "159/193 simulator coverage" figures stay unreproduced.

### Baseline tests, run 2026-12-17 (Python 3.13, unmodified code, in a scratch copy)

| Script | Result | Time |
|---|---|---|
| `test.py` | Round-trip OK for copper bulb counter and hex memory. Counter 0→15→0→2 ✓. Hex memory: start 0, write **14**, hold 14 after 200 gt, reset 0, write 14 | 0.1 s |
| `test_glass.py` | Stone ladder passes both ways; glass and lime glass pass up only (down: 0, 0, 15) ✓ matches the glass rule | <0.1 s |
| `test_cell.py` | 16-state cell: +1 ×17 gives 1…15 then carry; −1 ×17 gives 14…0 then borrow; set 15; reset 0 ✓ | 0.3 s |
| `test_hc2.py` | Hex counter, 300 random presses: 0 failures ✓ | 15 s |
| `test_hexcounter.py` (extra) | Up 260, down 270, random 300: 0 failures ✓ | 38 s |
| `test_3n.py` (extra) | ×3 multiplier, all 16 inputs correct ✓ | 26 s |
| Shipped `hex_counter_255_v1.schem` file itself (scratch script replaying `export_hc.py`'s checks) | Up sweep with 255→0, down sweep with 0→255: 0 failures; reset→0; 300 random: 0 failures ✓ | 37 s |

All of these are S1 (project simulation only). None of them is V3.

### Discrepancies vs the handoff
1. **The tests are print scripts, not assertions.** Only the "failures N" counts and `test_3n` "ok" lines are self-checking; the rest has to be read by eye.
2. **`test_hc2.py` / `test_hexcounter.py` test the in-memory build, not the saved file.** The saved `.schem` differs in 110 block states (export adds dust shape and power, diode defaults). The file was verified separately above and passes.
3. **`hex_memory_cell` stores 14 on write, not 15.** This matches the knowledge note that the HEX001-style ring holds 0–14. The handoff only says "write, hold, reset, write".
4. **`schem.py` loses block-entity ids on load.** `load()` keeps only the `Data` compound; a later `save()` writes `Id: minecraft:unknown`. The shipped files are fine (comparator ×18, barrel ×8 in the hex counter), but any Python load→save cycle corrupts the ids. This does not affect the JS reader.
5. **`accumulator_8bit_v1.schem` has no test script.** It is a resave of LRA OTHERSEQ001, a third-party design, so it is kept out of the repo fixtures.
6. `test.py` rewrites two of the shipped `.schem` files. The bytes change (gzip timestamp) but the content is identical.
7. Every file is tagged DataVersion 4189 (1.21.4). The game version is still unconfirmed.

### M1 parity with `schem.py`
The JS reader matches `schem.py` on all 5 baseline circuits and the 3 Sponge fixtures: size, every block state (after sorting property order), block-entity positions and comparator `OutputSignal`. 4 of these are in `test/parity.test.mjs`.

## 2026-12-16: first audit
`/home/claude/rs` was missing (earlier temporary workspace). M1 was built against independent fixtures until the owner supplied the zip.

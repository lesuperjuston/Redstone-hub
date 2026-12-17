# Milestones

Status key: ✅ done · 🟡 in progress · ⬜ not started · ⛔ blocked

## Baseline (handoff §6, §10)

| Item | Status | Notes |
|---|---|---|
| Copy `/home/claude/rs` into the new session | ✅ | Recovered from the owner's `rs_v1.zip` on 2026-12-17 and kept in `baseline/rs_v1/`. The 193 LRA `.schem` files are still missing. |
| Run `test.py`, `test_glass.py`, `test_cell.py`, `test_hc2.py` | ✅ | All match the reported results; see the audit for 7 discrepancies |
| Confirm Minecraft Java version | ⛔ owner | The schematics are tagged 1.21.4 / DataVersion 4189. Not confirmed. |
| First vanilla test, `hex_counter_255_v1.schem` | ⛔ owner | Needs the schematic and the game version. |

## Core (M1–M6)

| Stage | Status | Acceptance (handoff §8) | Evidence |
|---|---|---|---|
| **M1 Formats** | ✅ | JS block maps match Python for .schem v2/v3; .litematic with two regions, negative size, 64-bit unpacking; .nbt; overlap; malformed files | `npm test`: 37/37 pass. The fixtures were written by nbtlib 2.0.4 and litemapy 0.11.0b0, and the litemapy files were cross-read by litemapy. Parity with `schem.py` on the 4 project circuits: 41/41 tests pass. |
| M2 Simulator parity | 🟡 next | `sim.js` port; Python action scripts replay in Node; all baseline fixtures, including full hex sweeps | Port `baseline/rs_v1/sim.py` (293 lines) |
| M3 Timeline | ⬜ | Play/pause/step 1 gt, 0.25–20 TPS, run-until-stable with cap, 4,000-tick buffer, rewind to tick 37 replays identical states incl. scheduled events/inputs | |
| M4 Resources | ⬜ | Fake jar resolves models; fallback covers demo blocks; IndexedDB cache; compact-pack export/import | |
| M5 Page | ⬜ | render.js, ui.js, cache.js, index.html, library browser; syntax checks; real browser interactions; responsive | |
| M6 Owner checklist | ⬜ owner | Jar on desktop, cache hit on reload, pack to phone, slice, inspect, press, rewind; record device results | |

## Staged additions (after M6; order is proposed, not mandated)

R1 Debugging/oscilloscope · R2 Comparison · R3 Library expansion · R4 Guided learning · R5 Fidelity. All ⬜.

## Changelog

- **2026-12-16 M1:** `nbt.js`, `blockmap.js`, `formats.js`; 14 fixtures; malformed-input suite; 256³ litematic decodes in about 0.44 s in Node on the build container.
- **2026-12-17 Baseline:** rs_v1 recovered; baseline tests reproduced; parity suite added (41 tests).

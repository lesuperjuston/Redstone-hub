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
| **M2 Simulator parity** | ✅ | `sim.js` port; Python action scripts replay in Node; all baseline fixtures, including full hex sweeps | 11 recorded sim.py scripts (1,917 actions: counter, hex memory, hex counter sweeps + 300 random, ×3 all 16 inputs, glass ×6, hex cell) match the state digest after **every** action in `python-v1` mode. The default `fixed` mode corrects 5 confirmed sim.py bugs and still matches on all 11. Circuit contracts are now assertions. Unsupported parts warn. `accumulator_8bit_v1` has no Python script, so it is not covered. |
| **M3 Timeline** | ✅ | Play/pause/step 1 gt, 0.25–20 TPS, run-until-stable with cap, 4,000-tick buffer, rewind to tick 37 replays identical states incl. scheduled events/inputs | `src/timeline.js`, 9 tests on the hex counter. Rewinding to tick 37 and replaying matches the complete state string (block states, dust, scheduled ticks, button timers) on every tick to 120, including random seeks. Presses mid-propagation and two presses in one tick are covered. The buffer holds 4,000–4,020 ticks. Tick cap and time cap both tested. Speed is tested with a fake clock at 20 and 0.25 TPS. |
| **M4 Resources** | ✅ (scope changed, see note) | Fake jar resolves models; fallback covers demo blocks; IndexedDB cache; compact-pack export/import | `zip.js`, `resources.js`, `fallbackpack.js`, `materials.js`, `cache.js`; 14 tests. A fake jar's blockstates/parent models/textures resolve. A broken jar model falls back. A Vanilla-Tweaks-style overlay in a nested folder overrides in the right order. With only the bundled base pack, every block in the baseline circuits renders, except the waxed copper bulb, which shows a flat colour. The compact pack exports from a jar and bakes identically after re-import (≈3 KB for the test jar). The pack library uses an IndexedDB/memory store, and re-adding a pack is a cache hit. **Note (owner, 2026-12-17):** the default textures are the bundled Pixel Perfection CE (CC BY-SA 4.0), Vanilla Tweaks packs are imported locally, and the jar is optional. |
| M5 Page | ✅ | render.js, ui.js, cache.js, index.html, library browser; syntax checks; real browser interactions; responsive | 7 browser tests (`npm run e2e`) in headless Chromium: render, mouse press drives the counter, rewind, slicing, all examples, pack import, phone and tablet-portrait layout. Checked by hand with the owner's Classic + Vanilla Tweaks packs at 1440×900, iPad Pro 11 (both orientations) and iPhone 14. Real-device check is M6. |
| M6 Owner checklist | ⬜ owner | Jar on desktop, cache hit on reload, pack to phone, slice, inspect, press, rewind; record device results | |

## Staged additions (after M6; order is proposed, not mandated)

R1 Debugging/oscilloscope · R2 Comparison · R3 Library expansion · R4 Guided learning · R5 Fidelity. All ⬜.

## Changelog

- **2026-12-17 M5:** viewer page. three.js r187 vendored (MIT). Chunked meshes with a texture atlas; slicing rebuilds chunks so the cut faces draw; tap to press, drag to orbit; Inspect/Materials/Library/Packs/Info panels; bottom-sheet layout on phones and portrait tablets; `npm run build` makes `assets/base-pack.zip` and a self-contained `dist/`. 102 unit + 7 browser tests.
- **2026-12-16 M1:** `nbt.js`, `blockmap.js`, `formats.js`; 14 fixtures; malformed-input suite; 256³ litematic decodes in about 0.44 s in Node on the build container.
- **2026-12-17 M4:** layered resources with our own redstone models, bundled CC BY-SA base textures, local overlay import, compact pack, material list, dimensions, canvas preset. 100 tests.
- **2026-12-17 M3:** `timeline.js` (keyframes every 20 gt plus an input log; branch-on-input after rewind; change events list changed blocks for chunk rebuilds). 86 tests.
- **2026-12-17 M2:** `sim.js` port with `python-v1` and `fixed` modes; trace recorder; 66 tests total. The JS sim runs the hex-counter script about 10× faster than Python (~4 s vs ~40 s).
- **2026-12-17 Baseline:** rs_v1 recovered; baseline tests reproduced; parity suite added (41 tests).

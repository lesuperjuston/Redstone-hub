# Project brief: Redstone schematic viewer v2

## Owner intentions (from interview, 2026-12-15)
- Purpose: checking my own redstone designs before building; designing circuits with Claude (Claude designs + simulates, viewer shows).
- Audience: just the owner. Private artifact; no public sharing needed.
- Look: real vanilla textures. The owner loads their own Minecraft client .jar in the viewer; nothing of Mojang's is bundled.
- Formats to open: .schem (Sponge v2/v3, WorldEdit), .litematic (Litematica), .nbt (structure block files).
- Simulation: BOTH — playback of Claude's pre-run frames AND live clicking of buttons/levers in 3D, tick by tick.
- Must-have tools: layer slicing, block inspector (state + signal strength), tick controls (pause / step one tick / speed / rewind), material list (block counts).
- Devices: desktop next to Minecraft AND phone/tablet, equally.
- Game version: latest Java release (confirm exact version + DataVersion before tagging files; current files use 4189 = 1.21.4).

## What already exists (in /home/claude/rs)
- schem.py — dependency-free NBT + Sponge v3 reader/writer (reads v2 too). Round-trip verified.
- sim.py — simplified 3D redstone simulator (Python). Models dust (incl. step up/down), strong/weak power, torches, repeaters (delay, locking), comparators (compare/subtract, side inputs, reads copper bulbs), buttons, levers, lamps, copper bulbs. NOT modelled: update order/tick priorities, quasi-connectivity, observers, pistons, torch burnout.
- builds.py — 4-bit copper bulb counter; hex memory cell (4-comparator ring, reset on the west side).
- test.py — verifies counter 0→15 wrap and memory write/hold/reset/write.
- export.py — exports block lists + simulated frames to JSON.
- redstone_viewer.html — v1 viewer, published as artifact slug 5b5190cc-cb69-4c51-bc37-3febc27e40ff (three.js r128, stylized boxes, frame playback, layer slider, tap inspector).

## Research findings
- deepslate (misode, MIT, on unpkg): NBT read/write + StructureRenderer with real block models from a resource pack. Recommended render engine.
- EngineHub SchematicWebViewer (MIT): needs a full resource pack / client jar; default jar fetch needs a CORS proxy — not usable inside an artifact.
- schematic-renderer (three.js + Rust/WASM): handles .schem/.litematic; heavier.
- Texture mirrors (InventivetalentDev/minecraft-assets, misode/mcmeta) are Mojang IP — do not bundle; use the owner's own jar.

## Hard constraints (artifact hosting)
- Scripts only from cdnjs, cdn.jsdelivr.net/npm, unpkg (pin exact versions ≥2 weeks old).
- No fetch/XHR to other hosts; remote images blocked. File inputs and drag-drop work; blob: URLs work; Web Workers from blob work.
- Storage (localStorage/IndexedDB) is per-browser, may be missing; use try/catch.
- Client jar is ~25–30 MB; must be unzipped in-browser (JSZip on cdnjs). Only blockstates/models/textures needed.
- Live sim needs the Python simulator ported to JavaScript and kept in parity with sim.py (shared test cases).

## Known risks / open questions
1. Phones: getting the client .jar onto a phone is awkward. Options: cache extracted textures in IndexedDB after one load per device; or a stylized fallback when no jar is present.
2. Latest-release block/model changes vs deepslate's supported versions.
3. .litematic multi-region files; .nbt palette differences.
4. Sim accuracy: tick-order differences can make fast circuits pass in sim but fail in-game. Must be labelled in UI.
5. Performance on phones for large schematics.

## Coordinator plan summary (2026-12-15)
- Multi-file ES-module artifact in /home/claude/rs/v2/: nbt.js, formats.js, sim.js, timeline.js, resources.js, fallbackpack.js, materials.js, render.js (only deepslate code), cache.js, ui.js, index.html.
- Libraries: deepslate 0.27.3 (unpkg UMD, bundles gl-matrix + pako), JSZip 3.10.1 (cdnjs). Untested in sandbox (CDNs blocked).
- Jar: file input -> keep version.json + blockstates/models/textures -> cache in IndexedDB; desktop can export a "compact pack" zip for the phone.
- Fallback: built-in solid-colour pack for the same deepslate renderer.
- Sim: line-by-line JS port of sim.py with parity fixtures (gen_fixtures.py -> fixtures/*.json -> test/sim.test.mjs).
- Timeline: play/pause/step/speed, rewind via 4000-tick snapshot ring buffer; rsv/2 frame playback format.
- Milestones: M1 formats, M2 sim parity, M3 timeline, M4 resources, M5 page + publish, M6 owner in-browser checklist.
- Open owner questions: editing blocks in viewer (assumed no)? largest typical build size (assumed <= 64x64x64)?

## Owner answers (round 2, 2026-12-15)
- Viewing only: no placing/removing blocks.
- Canvas presets 16, 32, 64, 128, auto-picked to fit the schematic. Archive test: 52 / 78 / 40 / 16 builds fit each preset; 7 of 193 exceed 128 (needs a decision).
- Reader now keeps block entities (barrels, comparators, signs). Sim now models target blocks, container fill reading, cauldron/composter/cake, non-conducting glass/slabs/stairs. See REDSTONE_KNOWLEDGE.md and archive_catalog.json.

## Owner answers (round 3, 2026-12-15)
- Over-128 builds: add a 256 preset (presets 16/32/64/128/256, auto-fit).
- Simulator next: observers, pistons, item transfer, exact tick order (all four).
- Built-in library browser for mattbatwings' archive (private copy only; repo has no license file). Use archive_catalog.json (202 entries) as the index.
- Default design style: MCHPRS-compatible, hex where useful, compact + readable, wool colour-coding, coloured glass where safe (see REDSTONE_KNOWLEDGE.md glass rules).

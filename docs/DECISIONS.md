# Implementation decisions

Each entry records the decision, why it was made, and whether the owner has approved it.

1. **One normalized `BlockMap`** (`src/blockmap.js`). Sponge index order `x + W·(z + L·y)`; palette id 0 is always air;
   block states are canonicalised with sorted properties. Block entities are keyed by cell index, and their NBT is kept intact
   (e.g. comparator `OutputSignal`). *Spec-mandated (§8).*
2. **No-dependency NBT reader.** Gunzip uses the platform `DecompressionStream`, available in modern browsers and Node 18+,
   so pako is not needed. *Engineering choice.*
3. **Long arrays as 32-bit halves** (`LongArray`). Litematic unpacking runs on Uint32 words (about 0.4 s for 256³). An exact
   BigInt reference is kept, and the tests check every bit width from 1 to 32 against it. *Engineering choice; it meets the
   "BigInt bit unpacking" acceptance by matching the BigInt reference.*
4. **Litematic negative sizes.** A region's min corner is `Position + Size + 1` on negative axes, matching Litematica and
   litemapy. The map's `origin` is the enclosing min corner, and per-region offsets are kept in `meta.regions`.
5. **Litematic overlap policy.** A later region's non-air block replaces an earlier one; air never erases. Each
   conflicting pair of regions is reported as a warning with a count. *Proposed; please confirm or change.*
6. **Structure `.nbt` voids.** Unlisted cells are structure void. They are stored as air and counted in `meta.extra.structureVoidCells`.
   When there are several `palettes`, the first is shown, with a warning.
7. **Errors and warnings.** Structural corruption throws `FormatError` (MALFORMED / UNSUPPORTED / UNKNOWN_FORMAT / TOO_LARGE).
   Recoverable issues go to `map.warnings`. Nothing is truncated or dropped silently. *Spec-mandated (§8).*
8. **Volume limit of 32 Mi cells** (2× a full 256³ canvas). Larger files are refused before allocation, with a clear message.
9. **Format detection by content**, not by extension. Legacy MCEdit `.schematic` files are recognised and refused with advice.
10. **Dependencies vendored from npm.** unpkg is blocked from the build environment, but the npm registry is reachable.
    The plan is to vendor three.js / deepslate / JSZip into the repo for privacy and offline use. *Proposed (§8 lists this as
    a proposed improvement); licences will be checked at M4/M5.*
11. **Fixtures from independent writers.** nbtlib and litemapy write the test files; the expected maps come from declarative
    Python models. This tests against a third party, not against our own writer. It does not replace parity with `schem.py`.
12. **Two simulator modes.** `python-v1` reproduces sim.py exactly, bugs included, so the port can be proved faithful by digest
    after every action. `fixed` (the default, and what the viewer uses) corrects the confirmed bugs. Each fix has a test that
    shows the two modes differ on a small circuit, and the fixed mode is also checked to be identical to sim.py on every baseline script.
    *Engineering choice, following the coordinator's sim.py review (`/mnt/project-files/baseline-rs-v1/SIM_REVIEW.md`).*
13. **Fixes in `fixed` mode** (all confirmed by reproduction; behaviour per the Minecraft Wiki, not yet V3):
    (1) only conductive (solid) blocks can be weakly powered, so a torch on glass or a hopper no longer turns off when a repeater
    points into it; (2) a locked repeater ignores a change it scheduled before being locked; (3) all wooden buttons stay pressed 30 gt,
    stone and polished blackstone 20 gt; (4) cave_air and void_air are air; (5) item stack sizes match whole names
    (bowl 64, spawn eggs 64).
14. **Unreviewed inaccuracies stay as they are** (review items 6–12: crafter reading, double chests and other comparator-readable blocks,
    comparator rescheduling, lamp turn-off delay, dust shape, double slabs, glowstone). These change timing or behaviour and need
    real-game traces first (handoff R5). They are listed in KNOWN_LIMITATIONS.md.
15. **Packed integer positions** (`packPos`) for simulator maps, with coordinates within ±2047. Insertion order follows the block map's
    index order, which is also sim.py's order, so the iteration-order-sensitive parts (pending ticks) match.
16. **Timeline = keyframes + input log.** A full snapshot every 20 gt plus each press with its tick. Rewind restores the nearest keyframe
    and replays, so memory grows with the number of dynamic components, not with every tick. Only the last 4,000 ticks are kept.
    "State at tick t" means after tick t's scheduled updates and after every press made at tick t.
17. **Pressing while rewound starts a new branch** and discards the old future, like undo in an editor. *Proposed; the alternative is to
    forbid input until you return to the live end.*
18. **Playback catch-up is capped** at about one second of ticks after a stall (a background tab, say), so the page never freezes trying to catch up.
19. **Change events** carry the list of blocks whose visible state changed (null after a seek), so M5 can rebuild only the affected render chunks.
20. **Textures (owner decision, 2026-12-17).** The owner has no jar workflow and asked for online textures plus Vanilla Tweaks redstone tweaks.
    Mojang textures can't be bundled, and Vanilla Tweaks' terms forbid redistributing unmodified tweaks. So the default look is
    **Pixel Perfection CE** (CC BY-SA 4.0, credited in `assets/base-pack/CREDITS.md`). Vanilla Tweaks zips are downloaded by the owner and
    imported in the viewer, stored only in the browser (IndexedDB), and never committed. A client jar can still be loaded locally for the exact vanilla look.
21. **Our own block models.** No jar means no vanilla model JSON, so `fallbackpack.js` defines dust, repeaters, comparators, torches, levers,
    buttons, hoppers and daylight detectors in the standard model format. Ordinary blocks get automatic textured cubes, slabs, stairs, carpets and panes
    from texture names. Pistons, observers, barrels, droppers, dispensers and targets have explicit face layouts. Anything left falls back to a flat
    colour and is listed in `Resources.missing`. Stairs are simplified: they show no corner shapes.
22. **Layer order** is Minecraft's own: built-in, then base, then jar, then overlays in the order the owner chooses. The highest layer wins per file. A
    blockstate that fails to resolve in a higher layer falls through to lower ones and never breaks the render.
23. **Own zip reader** (`zip.js`, which uses the platform `DecompressionStream`), so JSZip isn't needed. CRC is verified on every read.
24. **Stand-ins for vanilla parent models** (`VANILLA_SHIMS`). Without a jar, overlay models whose parents live in the game
    (cube_all, slabs, stairs, the dust part models) resolve to project-written equivalents, so Vanilla Tweaks' Redstone Power Levels labels
    render. A jar, if loaded, always wins. In a multipart blockstate, an unresolvable part is skipped and noted; it doesn't break the block.
25. **Property defaults** for built-in variants, so generated schematics that omit properties (e.g. a comparator without `powered`) still match.
26. **The owner's packs (2026-12-17):** the "Classic Texture Pack" (truyty) and a Vanilla Tweaks 26.4 selection. They are kept in the project's private files
    (`local-packs/`), imported into the viewer locally, and never committed. With base → classic → Vanilla Tweaks, every block in the baseline circuits resolves,
    with no missing textures.
27. **three.js r187 vendored** (`vendor/three/`, MIT, unmodified) and loaded through an import map. The CDN is not used, so the page works offline
    and from a private host. Only `render.js` imports it.
28. **Slicing rebuilds chunks** instead of using GPU clipping planes. With clipping planes, the top faces of the layer below were drawn at the cut and
    faces hidden by a neighbour outside the slice left holes. Cells outside the slice now count as air for face culling. Rebuilds are debounced (16 ms).
29. **Unlit, Minecraft-style face shading** (top 1.0, N/S 0.8, E/W 0.6, bottom 0.5) on `MeshBasicMaterial`. It is cheap on phones and reads like the game.
    No smooth lighting or ambient occlusion.
30. **Taps versus drags.** A pointer that moves 6 px or less and lifts within 450 ms is a tap. In Operate mode, a tap on a lever or button presses it,
    and the press goes through the timeline, so rewind and branching keep working. Inspect mode only selects.
31. **Phone and portrait-tablet layout.** Below 760 px wide, or in portrait up to 900 px, the panel becomes a bottom sheet that shares the screen
    with the 3D view instead of covering it. The panel toggle stays pinned at the right edge of the scrolling toolbar.
32. **Build step.** `npm run build` writes `assets/base-pack.zip` (one request instead of about 1,000) and `dist/`, a 27-file static copy for private
    hosting. Both are gitignored. Without the zip, the page falls back to fetching textures one by one from `assets/base-pack/`.
33. **Browser tests stay out of `npm test`.** They need Chromium and Playwright, so they run with `npm run e2e`. The unit suite stays dependency-free.
34. **Private hosting as a Claude artifact.** The artifact host serves no `.zip` or `.schem` files, so `npm run build` also writes `dist/bundle.json`
    (the binary files, base64-encoded). The page reads from it when it exists and fetches the files otherwise. Where the host blocks IndexedDB, the
    page keeps imported packs in memory and says so in the Packs tab. Downloads ("Export compact pack") are blocked in the artifact; use a local copy for that.
35. **Owner's packs built into the private copy (J, 2026-12-18).** J asked for Classic + Vanilla Tweaks to load by default, since the viewer is private.
    `npm run build -- --pack "Name=path.zip" ...` puts them into `dist/bundle.json` (bottom to top: Classic, then Vanilla Tweaks), above Pixel Perfection CE
    and below anything imported. Each can be switched off in the Packs tab. They go into `dist/` only and are still never committed. If the
    private copy is ever shared, these packs would go with it.

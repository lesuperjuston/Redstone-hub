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

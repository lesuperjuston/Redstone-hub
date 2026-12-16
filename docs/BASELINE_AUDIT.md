# Baseline audit — 2026-12-16

## What the handoff reports
The handoff (§6) puts the original code at `/home/claude/rs`: `schem.py`, `sim.py`, `router.py`, `hexcell.py`,
`build_hexcounter.py`, `export.py`, `add_hc_viewer.py`, `redstone_viewer.html` (v1), `archive_catalog.json`
(202 entries), 193 LRA `.schem` files, `REDSTONE_KNOWLEDGE.md`, `PROJECT_BRIEF.md` and five example circuits.

## What actually exists
None of it. `/home/claude/rs` belonged to an earlier, temporary workspace. These places were searched and none holds a copy:
the current workspace, the project's shared files (which hold only the two handoff PDFs), the owner's
GitHub repositories (code search for `redstone` / `archive_catalog`), and the folder names in the owner's
Downloads, Documents, OneDrive, Desktop and AppData folders.

Consequently **no baseline test was run**, and every figure in §6 (159/193 simulator coverage, the five circuit
results, the 193 files read without failure) remains *reported, not reproduced*.

## Discrepancies between the documents
- The original handoff says "four verified circuits" and "everything passes its tests". It lists five circuits, and none was
  tested in Minecraft. Rev 2.0 corrects this.
- The original handoff says "Game: Java Edition, latest release". The files are tagged 1.21.4 / DataVersion 4189. The owner's PC
  has PrismLauncher client jars for 1.21.1 and 26.2 only, both in modpack instances. The version is unconfirmed.
- The original handoff says "height is more forgiving than width; stack vertically". Rev 2.0 replaces this with speed-first,
  near-cubic packing.
- Dimension convention: the original uses W×H×L; Rev 2.0 uses W×L×H plus axis X×Y×Z and the installed envelope.

## What can be reused
Nothing, until the folder is recovered. If it is recovered: `schem.py` serves as the M1 parity oracle; `sim.py` plus its
action scripts become the M2 port source and oracle; `archive_catalog.json` and the `.schem` files feed the library
browser; the v1 viewer's layer slider and tap inspector inform M5. If it is not recovered, the LRA can be re-fetched privately from its
public repository, but `sim.py` would have to be rebuilt from the mechanics list in §6 and REDSTONE_KNOWLEDGE (also lost).

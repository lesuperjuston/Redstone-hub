"""Zip the vanilla block models, block textures and default player skin out of an extracted client asset tree.

usage: python3 -I tools/vanilla_pack.py <tree holding assets/minecraft> <out.zip>

The result is Mojang's property: keep it outside this repository.
"""
import sys, zipfile
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
repo = Path(__file__).resolve().parent.parent
if out.resolve().is_relative_to(repo):
    sys.exit("refusing to write Mojang assets inside the repository")
want = ["blockstates", "models/block", "textures/block", "textures/entity/player/wide"]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    n = 0
    for w in want:
        for p in sorted((root / "assets/minecraft" / w).rglob("*")):
            if p.is_file() and not p.is_symlink():
                z.write(p, p.relative_to(root).as_posix())
                n += 1
print(f"{out}: {n} files")

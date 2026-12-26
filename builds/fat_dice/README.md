# Fat Dice (plan stage)

Ten rounds, 1-8 target dice. Roll them, then match their sum with six dice, each plus or minus, with 4 single-die rerolls. No redstone yet.

| File | Use |
| --- | --- |
| `odds.py` | exact winning chances per number of target dice, with and without the "all six dice count" rule |
| `rounds.py` | winning chances for ten-round difficulty curves |
| `logic.py` | checks the two-total arithmetic (target + minus dice = plus dice) on every case |
| `board.py`, `board.schem` | look-only mockup of the player's side, 25 x 10 floor, 17-high wall |
| `shots/` | pictures made with `tools/scene.mjs` |

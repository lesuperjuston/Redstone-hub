# Risk dice battle comparator (v1)

Compares 1-3 attacker dice with 1-2 defender dice: highest against highest, second-highest against
second-highest, ties go to the defender. It does not roll dice; it takes their values from another machine.

| File | Use |
| --- | --- |
| `risk_battle.schem` | 22 x 5 x 16. Replace the wool under each sign with a 1-6 signal line. |
| `risk_battle_levers.schem` | 38 x 5 x 16. Six levers per die, for testing by hand. |

## Ports

| Sign | Format | Notes |
| --- | --- | --- |
| ATTACK 1, 2, 3 (red, west) | signal strength 1-6, 0 = die not used | any slot may be empty, any order |
| DEFEND 1, 2 (blue, east) | same | |
| DEFENDER LOSES (2 lamps) | lit lamps = armies lost | north lamp = highest pair, south lamp = second pair |
| ATTACKER LOSES (2 lamps) | same | |

Results follow the inputs live, there is no "go" button. Lamps can flicker until the result settles.

## Logic

* **Sort cell** (three of them): `hi = max(a, b)` by joining lines, `lo = a - (a - b)` with two comparators.
  A1 and A2 are sorted, then A3 against the higher one. Second-highest = max of the two `lo` outputs.
* **Judge cell** (one per pair): `defender loses = a - d* > 0`, `attacker loses = d >= a*`.
  `x*` is x, or 13 when x is 0 (a torch), so a pair with a missing die never counts.

Block colours: red attacker, blue defender, orange highest, purple second-highest, light gray judges.

## Tests

* `python3 gen.py` builds both files. `node run.mjs [part parts]` runs our simulator on the wool version.
* `python3 mchprs.py` runs the lever version in MCHPRS (base, redpiler, redpiler optimised) and then writes
  the dust shapes into both files; run it after every `gen.py`.
* Both cover all 7^5 = 16,807 settings (each die empty or 1-6) in shuffled order: 0 errors.
* Worst time from input change to final lamps: 13 rt (simulator, wool version), 16 rt (MCHPRS, levers).
* Not tested in Minecraft itself.

## Lessons

* A dust side input next to the strongly powered `lo` block fed `lo` back into the cell and latched old
  values. A comparator there (one-way) fixed it, at 1 rt.
* A lit lamp also lights a lamp next to it, so the scoreboard lamps need a gap.

2026-12-25 fix: the first export lost its block-entity ids, so the constant barrels (lever version) and signs would
have pasted empty. Both files are re-exported with them; logic and test results are unchanged.

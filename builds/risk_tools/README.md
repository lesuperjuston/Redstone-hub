# Risk game machines (v1)

Three machines for a Risk game, next to the dice battle comparator (`builds/risk_battle`) and the floor selector
panel. The player stands on the north side of all of them. Sizes are width x depth x height.

| File | What it does |
| --- | --- |
| `army_counter.schem` | One territory: a bar of 15 lamps shows 0-15 armies, ADD and REMOVE buttons change it. |
| `army_counter_x3.schem` | Three territories sharing one AMOUNT selector. Repeats every 20 blocks. |
| `turn_tracker_2p` ... `_6p.schem` | Whose turn it is and which phase: Reinforce, Attack, Fortify. One file per player count. |
| `card_tracker.schem` | What the next card set is worth: 4, 6, 8, 10, 12, 15. |

## Army counter

* AMOUNT is how many armies one press moves. The levers set it to 2, 3, 4, 5, 10 or 15; the highest one on wins, and
  all off means 1. It is a signal-strength line that runs through every tile (light blue, y=3 of the generator),
  so another machine can drive it: replace the levers and feed 1-15 into the first light blue block.
* The count stops at 15 and at 0. To empty a territory, set 15 and press REMOVE.
* Lamps fill from the left as you face them. The block under each lamp changes colour every 5.
* To press a button from another circuit, power the block under it with a repeater for at least 0.8 s.
* The count is available as a signal strength in the orange block at the left end of the bar.
* Leave the redstone under the front row (yellow) in place when you build it into a floor.

## Turn tracker

* NEXT PHASE steps Reinforce, Attack, Fortify. After Fortify it goes back to Reinforce and the next player's lamp comes on.
* SKIP PLAYER moves to the next player and leaves the phase alone. Use it for players who are out.
* Player order is red, blue, lime, yellow, purple, black, left to right.
* **Wait 2 seconds between presses.** NEXT PHASE pressed again after 1.4-1.6 s miscounts in the simulator.
* Each lamp is driven by a repeater, so a second repeater next to the lamp can carry the signal elsewhere.

## Card tracker

Starts at 4, moves one step per press and stays at 15. In Risk the value then rises by 5 each time; that part is
only written on the sign. There is no reset button yet: paste it again for a new game.

## How it works

All three use the same 0-15 memory (`core.py`): two signal-strength latches in a row. A press opens the first on
the new value, closes it, then copies it into the second, so holding the button cannot count twice.
Add is `15 - ((15 - count) - n)`, remove is `count - n`; both stop at the ends without extra parts.
The trackers count 0, 3, 6 ... and a decoder lights the one lamp whose step matches.

## Tests

| | Simulator | MCHPRS (3 engines) | Press to final lamps |
| --- | --- | --- | --- |
| Army counter | 449 checks | 771 checks | 1.8 s |
| Army counter x3 | not run | 401 checks | 1.8 s |
| Card tracker | 9 | 10 | 2.6 s |
| Turn tracker, 2-6 players | 102-126 each | 66-78 each | 2.6 s phase, 4.7 s when the player changes |

All pass. The army counter run covers every count with every AMOUNT and both buttons. Presses 1 s apart also pass for the
army counter (simulator only). **Nothing here has been tested in Minecraft itself.**

Rebuild: `python3 gen_army.py; python3 gen_tracker.py; python3 finish.py` (writes the start state and dust shapes, needs
MCHPRS at the commit in `autorouter/mchprs/PIN`), then `node run_army.mjs` and `node run_tracker.mjs`.

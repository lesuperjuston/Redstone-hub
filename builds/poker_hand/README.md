# Poker hand detector (v1)

Reads five cards and lights one of ten lamps, from high card to royal flush. It works live (no "go" button), takes
the cards in any order, and stays dark until all five ranks are in.

| File | Card inputs | Size (x, y, z) |
| --- | --- | --- |
| `poker_hand_5.schem` | every 5th block (4 free between them) | 38 x 13 x 50 |
| `poker_hand_6.schem` | 5 free blocks between them | 42 x 13 x 50 |
| `poker_hand_5_levers.schem`, `poker_hand_6_levers.schem` | same, with levers for testing by hand | 14 / 13 deeper |

## Ports (north side)

| Port | Format |
| --- | --- |
| CARD n RANK, coloured wool at y=2 | signal strength 2-14: J 11, Q 12, K 13, ace 14 (as on the card display); 0 = no card |
| CARD n SUIT, coloured wool at y=6 | signal strength 1-4, any fixed order of suits; 0 = never a flush |
| Lamps at y=12 | 1 high card, 2 pair, 3 two pair, 4 three of a kind, 5 straight, 6 flush, 7 full house, 8 four of a kind, 9 straight flush, 10 royal flush |
| `NUM` block (position in the .json) | the same result as signal strength 1-10, 0 = hand not complete |

Swap each wool block for your own signal line. Lever version: one rank lever (on the ground) and one suit lever (on the
deck above, so fly) per card.

## Logic

* **Pair grid**: each card is compared with every other card, 10 comparisons. The number of equal pairs names the
  hand by itself: 0 none, 1 pair, 2 two pair, 3 three of a kind, 4 full house, 6 four of a kind.
* **Straight**: no pairs and highest minus lowest at most 4. A-2-3-4-5: no pairs and no card from 6 to K.
* **Flush**: highest suit equals lowest suit. **Royal**: straight flush whose lowest card is at least 10.
* **Result**: every hand that applies puts its number on one line; the strongest number wins.

Colours: one per card (red, orange, yellow, lime, light blue); white pair counting, magenta highest, purple lowest,
cyan 6-to-K check, green straight, blue flush, pink royal, black missing card, brown result.

## Tests

* `python3 gen.py`, then `python3 mchprs.py` (needs MCHPRS, see autorouter/mchprs). Always run both: the second one also
  writes the dust shapes and the settled start state into the files.
* MCHPRS, three engines, both spacings: 9,462 hands (each of the 7,462 distinct poker hands once, 1,500 random deals,
  500 with cards missing), back to back without clearing: 0 errors.
* MCHPRS, fastest engine, both spacings: every order the five ranks can come in, 371,280 hands: 0 errors.
* Our simulator (`node run.mjs file part parts`), wool versions, final files: 474 of the 9,462 hands per spacing: 0 errors.
* Speed: 5.0 s on average, 6.3 s at worst. Lamps can flicker while it works.
* Not tested in Minecraft itself.

## Lessons

* A comparator reading a block with a barrel right behind it reads the barrel. Keep constants off that line.
* A strong output block next to compare dust can feed itself back when an input is 0; the match output now sits on the
  other card's side, where a 0 cannot loop.

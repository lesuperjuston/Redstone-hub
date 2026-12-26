"""Checks the Fat Dice arithmetic on paper, before any redstone: python3 logic.py

Two decimal totals. LEFT = target + every minus die, RIGHT = every plus die. The round is won when they are equal.
Both are chains of the same slice: add one die (0-6) to a running (tens, ones). Every value must fit in 0-15.
"""
from itertools import combinations_with_replacement, product


def sub(a, b):                      # comparator, subtract mode
    assert 0 <= a <= 15 and 0 <= b <= 15, (a, b)
    return max(0, a - b)


def slice_(tens, ones, d):
    s = sub(15, sub(sub(15, ones), d))          # ones + d
    assert s == ones + d                         # at most 9 + 6 = 15, so nothing is cut off
    carry = s >= 10
    return sub(15, sub(sub(15, tens), int(carry))), sub(s, 10) if carry else s


def chain(start, dice):
    t = start
    for d in dice: t = slice_(*t, d)
    return t


def main():
    for tens, ones, d in product(range(9), range(10), range(7)):
        a, b = slice_(tens, ones, d); assert 10 * a + b == 10 * tens + ones + d
    n = 0
    for k in range(1, 9):                        # target: k dice, the other lines at 0
        for dice in combinations_with_replacement(range(1, 7), k):
            a, b = chain((0, 0), dice + (0,) * (8 - k)); assert 10 * a + b == sum(dice); n += 1
    print('target chain:', n, 'sets of 1 to 8 dice, 0 wrong')
    n = wins = 0
    for dice in combinations_with_replacement(range(1, 7), 6):
        for signs in product((1, -1), repeat=6):
            right = chain((0, 0), [d if s > 0 else 0 for d, s in zip(dice, signs)])
            total = sum(d * s for d, s in zip(dice, signs))
            for t in range(1, 49):
                left = chain(divmod(t, 10), [d if s < 0 else 0 for d, s in zip(dice, signs)])
                assert (left == right) == (total == t); n += 1; wins += left == right
    print('match test:', n, 'cases,', wins, 'matches, 0 wrong')


if __name__ == '__main__': main()

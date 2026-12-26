"""Ten-round difficulty curve: python3 rounds.py. Perfect player, all six dice count, 4 single-die rerolls."""
from odds import solve, tgt

if __name__ == '__main__':
    o = solve(True)
    chance = {}
    for n in range(1, 11):
        g = tgt(n)
        first, last = (sum(p * o[t][0][i] for t, p in g.items() if t <= 36) for i in (0, 4))
        chance[n] = last
        print(f'{n} dice: average {3.5 * n}, first roll {first:.1%}, 4 rerolls {last:.1%}, target over 36 {sum(p for t, p in g.items() if t > 36):.2%}')
    for name, plan in (('one die more each round', range(1, 11)), ('up to 8', (1, 2, 3, 4, 5, 5, 6, 6, 7, 8))):
        p, e = 1, 0
        for n in plan: p *= chance[n]; e += chance[n]
        print(name, list(plan), f'all ten {p:.1%}, average won {e:.1f}')

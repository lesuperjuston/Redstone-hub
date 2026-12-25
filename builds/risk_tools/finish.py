"""After gen_*.py: write the settled start state into every schematic, replay the press scripts in MCHPRS
($MCHPRS, default /tmp/mchprs, commit in autorouter/mchprs/PIN) on its three engines, and write dust shapes."""
import json
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
sys.path.insert(0, HERE)
from schem import Tag, format_state, parse_state  # noqa: E402
from typed import load_typed  # noqa: E402
MC = os.environ.get('MCHPRS', '/tmp/mchprs')
AR = os.path.join(HERE, '..', '..', 'autorouter', 'mchprs')
TRACK = [f'turn_tracker_{n}p' for n in range(2, 7)]
OUT = HERE                                   # where the schematics are; other builds point this at their own folder
FILES = ['army_counter', 'army_counter_x3', 'card_tracker'] + TRACK


def paths(name):
    return f'{OUT}/{name}.schem', json.load(open(f'{OUT}/{name}.json'))


def bake(name):
    path, meta = paths(name)
    go = ['PL_BTN:PL_1', 'PH_BTN:PH_1'] if name in TRACK else []
    r = subprocess.run(['node', os.path.join(HERE, 'settle.mjs'), path] + go, capture_output=True, text=True, check=True)
    s = load_typed(f'{OUT}/{name}.schem', name); o = s.bounds()[0]
    for l in r.stdout.splitlines():
        x, y, z, kind, pr, out = l.split()
        p = (int(x) + o[0], int(y) + o[1], int(z) + o[2])
        n, q = parse_state(s.blocks[p]); q.update(json.loads(pr)); s.blocks[p] = format_state(n, q)
        if kind == 'comparator':
            s.entities[p] = {'id': 'minecraft:comparator', 'OutputSignal': Tag(3, max(0, int(out)))}
    s.save(path)


def script(name, pr):
    """Lines 'p x y z' (use the block, then run to rest) and 'e bits' (lamps in LAMPS order)."""
    rnd = random.Random(1); L = []
    use = lambda k: L.append('p %d %d %d' % tuple(pr[k]))
    if name.startswith('army'):
        tiles = sorted({k[:2] for k in pr if k.endswith('_S')}); v = dict.fromkeys(tiles, 0); cur = 1
        lamps = [f'{t}_L{i}' for t in tiles for i in range(1, 16)]
        exp = lambda: L.append('e ' + ''.join('1' if i <= v[t] else '0' for t in tiles for i in range(1, 16)))
        def amount(n):
            nonlocal cur
            if cur != n:
                if cur > 1: use(f'N{cur}')
                if n > 1: use(f'N{n}')
                cur = n
        exp()
        def go(t, op, n):
            amount(n); use(f'{t}_{op}'); v[t] = min(15, v[t] + n) if op == 'ADD' else max(0, v[t] - n); exp()
        if len(tiles) == 1:
            for s in range(16):                       # every value x amount x button
                for n in (1, 2, 3, 4, 5, 10, 15):
                    for op in ('ADD', 'SUB'):
                        go('T1', 'SUB', 15)
                        for k in (15, 10, 5, 4, 3, 2, 1):
                            if s - v['T1'] >= k: go('T1', 'ADD', k)
                        go('T1', op, n)
        else:
            for _ in range(400): go(rnd.choice(tiles), rnd.choice(('ADD', 'SUB')), rnd.choice((1, 1, 2, 3, 4, 5, 10, 15)))
        return lamps, L
    if name == 'card_tracker':
        lamps = [f'CD_{i}' for i in range(1, 7)]
        for i in range(10):
            L.append('e ' + ''.join('01'[j == min(i, 5)] for j in range(6))); use('CD_BTN')
        return lamps, L[:-1]
    n = int(name[-2]); lamps = [f'PH_{i}' for i in range(1, 4)] + [f'PL_{i}' for i in range(1, n + 1)]; ph = pl = 0
    for i in range(3 * n + 60):
        L.append('e ' + ''.join('01'[j == ph] for j in range(3)) + ''.join('01'[j == pl] for j in range(n)))
        if i < 3 * n + 2 or rnd.random() < .6:
            use('PH_BTN'); ph = (ph + 1) % 3; pl = (pl + (ph == 0)) % n
        else:
            use('PL_BTN'); pl = (pl + 1) % n
    return lamps, L[:-1]


def spec(name, d):
    path, meta = paths(name); s = load_typed(f'{OUT}/{name}.schem', name); o = s.bounds()[0]; rel = lambda p: tuple(a - b for a, b in zip(p, o))
    pr = meta['probes']; lamps, L = script(name, pr)
    B = ['size %d %d %d' % tuple(meta['size'])]
    B += ['block %d %d %d %s' % (*rel(p), st) for p, st in sorted(s.blocks.items()) if 'sign' not in st]
    B += ['net LAMPS dig 0'] + ['sink %d %d %d' % tuple(pr[k]) for k in lamps]
    C = []
    for i, (p, e) in enumerate(sorted(s.entities.items())):
        if e['id'].endswith('barrel'):
            B += [f'net K{i} hex {1 + 14 * len(e["Items"]) // 27}', 'barrel %d %d %d' % rel(p)]
        elif e['id'].endswith('comparator'):
            v = e['OutputSignal']; C.append('c %d %d %d %d' % (*rel(p), v.v))
    open(f'{d}/{name}.spec', 'w').write('\n'.join(B) + '\n'); open(f'{d}/{name}.script', 'w').write('\n'.join(C + L) + '\n')


def shapes(name, d):
    path, meta = paths(name); s = load_typed(f'{OUT}/{name}.schem', name); o = s.bounds()[0]; n = 0
    for l in open(f'{d}/{name}.dust'):
        x, y, z, st = l.split(); p = (int(x) + o[0], int(y) + o[1], int(z) + o[2])
        nm, q = parse_state(st); q['power'] = parse_state(s.blocks[p])[1]['power']; s.blocks[p] = format_state(nm, q); n += 1
    s.save(path)
    return n


def replay(files, results):
    d = '/tmp/risk_tools'; os.makedirs(d, exist_ok=True)
    for f in files: spec(f, d)
    # the shared harness starts comparators at 0; these machines have memory, so load the baked outputs first
    base = open(f'{AR}/rsqual.rs').read()
    mark = '        // settle the pasted state with the base implementation'
    assert base.count(mark) == 1 and base.count('barrels: &HashMap<BlockPos, u8>) -> Runner') == 1
    base = base.replace('barrels: &HashMap<BlockPos, u8>) -> Runner', 'barrels: &HashMap<BlockPos, u8>, script: &str) -> Runner')
    base = base.replace('Runner::new_with(sp, engine, &HashMap::new())', 'Runner::new_with(sp, engine, &HashMap::new(), "")')
    base = base.replace('Runner::new_with(sp, engine, &bar)', 'Runner::new_with(sp, engine, &bar, "")')
    base = base.replace(mark, '''        for l in script.lines().filter(|l| l.starts_with("c ")) {
            let v: Vec<i32> = l[2..].split(' ').map(|x| x.parse().unwrap()).collect();
            world.set_block_entity(BlockPos::new(v[0], v[1], v[2]),
                mchprs_blocks::block_entities::BlockEntity::Comparator { output_strength: v[3] as u8 });
        }
''' + mark)
    open(MC + '/tests/risk_tools.rs', 'w').write(base + open(f'{HERE}/risk_tools_mchprs.rs').read())
    r = subprocess.run(['cargo', 'test', '--release', '--test', 'risk_tools', '--', '--nocapture', '--exact', 'risk_tools'],
                       cwd=MC, env=dict(os.environ, RISK_DIR=d, RISK_FILES=','.join(files)), capture_output=True, text=True)
    out = [l for l in r.stdout.splitlines() if l.startswith(('RISK', 'BAD'))]; print('\n'.join(out))
    if r.returncode: raise SystemExit(r.stdout[-1500:] + r.stderr[-3000:])
    open(results, 'w').write('\n'.join(out) + '\n')
    for f in files: print(f, shapes(f, d), 'dust shapes written')


def main():
    with ThreadPoolExecutor(4) as ex: list(ex.map(bake, FILES))
    replay(FILES, f'{HERE}/mchprs_results.txt')


if __name__ == '__main__':
    main()

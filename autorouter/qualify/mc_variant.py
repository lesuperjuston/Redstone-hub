"""Make an MCHPRS / in-game test variant of a routed bench or fixture.

The project sim drives a hex source by setting a test property on the white wool block, which does not
exist in Minecraft. This script swaps every hex source for a 15-lever "lever DAC": a straight dust line
behind the source comparator with one lever beside each dust. Lever k (k = 0..14 from the comparator)
gives the comparator 15 - k; no lever gives 0. So value v is "lever 15 - v on, all others off".
Hex sink comparators get a dust after their output so the level can be read from the dust (MCHPRS's
redpiler updates dust power and powered flags in the world, not comparator block entities).

  python3 -I autorouter/qualify/mc_variant.py in.schem [out.schem]     # writes out.schem + out.mc.json

The variant is a normal schematic: paste it in a world, flip a lever, read the dust at the far end.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'baseline', 'rs_v1'))
from schem import Schematic, parse_state  # noqa: E402

H4 = [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)]
DUST_SUP = 'minecraft:white_stained_glass'
LEVER_SUP = 'minecraft:stone'
DUST = 'minecraft:redstone_wire[east=none,north=none,power=0,south=none,west=none]'
BARREL_OK = True     # fall back to a barrel source when the lever DAC does not fit
FACING = {(1, 0, 0): 'east', (-1, 0, 0): 'west', (0, 0, 1): 'south', (0, 0, -1): 'north'}


def add(a, b, k=1): return (a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2])


def comp_out(state):
    """Direction a comparator/repeater outputs toward (block state facing = toward its input)."""
    f = parse_state(state)[1]['facing']
    d = {v: k for k, v in FACING.items()}[f]
    return (-d[0], 0, -d[2])


def make(src, dst):
    s = Schematic.load(src)
    meta = json.load(open(src.replace('.schem', '.json')))
    B = s.blocks
    air = lambda p: p not in B
    out = {'from': os.path.basename(src), 'nets': {}}
    nets = {}
    for k, pos in meta['probes'].items():
        t, net = k.split(':')[:2]
        nets.setdefault(net, {'src': None, 'sinks': []})
        if t == 'src': nets[net]['src'] = tuple(pos)
        else: nets[net]['sinks'].append((int(k.split(':')[2]), tuple(pos)))
    for d in nets.values():      # sink i must line up with the router's arrival[i]
        d['sinks'] = [p for _, p in sorted(d['sinks'])]
    for net, d in sorted(nets.items()):
        kind = meta['nets'].get(net, {}).get('kind', 'hex')
        info = {'kind': kind, 'pred_rt': meta['nets'].get(net, {}).get('arrival'), 'sinks': []}
        sp = d['src']
        if kind == 'hex':
            comp = [add(sp, h) for h in H4 if 'comparator' in B.get(add(sp, h), '') and comp_out(B[add(sp, h)]) == h]
            assert len(comp) == 1, (net, comp)
            fwd = (comp[0][0] - sp[0], 0, comp[0][2] - sp[2])
            back = (-fwd[0], 0, -fwd[2])
            line = [add(sp, back, k) for k in range(15)]
            del B[sp]
            side = None
            for sd in [(fwd[2], 0, -fwd[0]), (-fwd[2], 0, fwd[0])]:
                need = []
                for p in line:
                    lp = add(p, sd)
                    # the lever powers every neighbour and strongly powers its stone: keep those clear too
                    need += [p, add(p, (0, -1, 0)), lp, add(lp, (0, -1, 0)), add(p, (0, 1, 0)),
                             add(p, (-sd[0], 0, -sd[2])), add(lp, sd), add(lp, add(sd, (0, -1, 0))),
                             add(lp, (0, 1, 0)), add(lp, (0, -2, 0))]
                need += [add(line[-1], back), add(line[-1], add(back, (0, -1, 0)))]
                if all(air(p) for p in need): side = sd; break
            if side is None:
                if not BARREL_OK:
                    raise SystemExit(f'{net}: no free space for the lever DAC behind {sp}')
                # packed layout: a barrel replaces the wool (MCHPRS sets its comparator override; in game,
                # fill it with items). Transitions are then exact on the base engine only.
                B[sp] = 'minecraft:barrel[facing=up,open=false]'
                info['barrel'] = list(sp)
                for snk in d['sinks']:
                    o = comp_out(B[snk]); rd = add(snk, o)
                    around = [add(rd, h) for h in H4 if add(rd, h) != snk] + [add(rd, (0, 1, 0))]
                    if air(rd) and air(add(rd, (0, -1, 0))) and all(air(q) for q in around):
                        B[rd] = DUST; B[add(rd, (0, -1, 0))] = DUST_SUP
                        info['sinks'].append({'probe': list(snk), 'read': list(rd), 'how': 'dust'})
                    else:
                        info['sinks'].append({'probe': list(snk), 'read': list(snk), 'how': 'comparator'})
                out['nets'][net] = info
                continue
            levers = [None] * 16
            for k, p in enumerate(line):
                B[p] = DUST; B[add(p, (0, -1, 0))] = DUST_SUP
                lp = add(p, side)
                B[lp] = f'minecraft:lever[face=floor,facing={FACING[fwd]},powered=false]'
                B[add(lp, (0, -1, 0))] = LEVER_SUP
                levers[15 - k] = list(lp)
            info['levers'] = levers
            for snk in d['sinks']:
                o = comp_out(B[snk])
                rd = add(snk, o)
                # the read dot must touch nothing but its probe, or it reads a neighbour too
                around = [add(rd, h) for h in H4 if add(rd, h) != snk] + [add(rd, (0, 1, 0))]
                if not (air(rd) and air(add(rd, (0, -1, 0))) and all(air(q) for q in around)):
                    # no clean spot: read the probe comparator itself (exact in the base engine; redpiler
                    # only exposes its on/off state)
                    info['sinks'].append({'probe': list(snk), 'read': list(snk), 'how': 'comparator'})
                    continue
                B[rd] = DUST; B[add(rd, (0, -1, 0))] = DUST_SUP
                info['sinks'].append({'probe': list(snk), 'read': list(rd), 'how': 'dust'})
        else:
            info['lever'] = list(sp)
            for snk in d['sinks']:
                info['sinks'].append({'probe': list(snk), 'read': list(snk), 'how': 'powered'})
        out['nets'][net] = info
    # re-base so every coordinate is >= 0 (the DAC may stick out of the old bounds)
    lo = [min(p[i] for p in B) for i in range(3)]
    shift = lambda p: [p[0] - lo[0], p[1] - lo[1], p[2] - lo[2]]
    s.blocks = {tuple(shift(p)): st for p, st in B.items()}
    for info in out['nets'].values():
        if 'levers' in info: info['levers'] = [shift(p) if p else None for p in info['levers']]
        if 'barrel' in info: info['barrel'] = shift(info['barrel'])
        if 'lever' in info: info['lever'] = shift(info['lever'])
        for sk in info['sinks']: sk['probe'], sk['read'] = shift(sk['probe']), shift(sk['read'])
    s.save(dst)
    hi = [max(p[i] for p in s.blocks) + 1 for i in range(3)]
    out['size'] = hi
    json.dump(out, open(dst.replace('.schem', '.mc.json'), 'w'), indent=1)
    write_spec(s, out, dst.replace('.schem', '.mc.txt'))
    return out


def write_spec(s, out, path):
    """Plain-text spec for the MCHPRS harness (autorouter/mchprs/rsqual.rs): blocks, then nets."""
    L = ['size %d %d %d' % tuple(out['size'])]
    L += ['block %d %d %d %s' % (*p, st) for p, st in sorted(s.blocks.items())]
    for net, i in out['nets'].items():
        pred = max(x for x in (i['pred_rt'] or [0]) if x is not None) if i['pred_rt'] else 0
        L.append(f"net {net} {i['kind']} {pred}")
        if i['kind'] == 'hex' and 'barrel' in i:
            L.append('barrel %d %d %d' % tuple(i['barrel']))
        elif i['kind'] == 'hex':
            L += ['lever %d %d %d %d' % (v, *i['levers'][v]) for v in range(1, 16)]
        else:
            L.append('lever 15 %d %d %d' % tuple(i['lever']))
        L += [('sinkc' if sk['how'] == 'comparator' else 'sink') + ' %d %d %d' % tuple(sk['read']) for sk in i['sinks']]
    open(path, 'w').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src.replace('.schem', '_mc.schem')
    o = make(src, dst)
    print(dst, {n: i['kind'] for n, i in o['nets'].items()})

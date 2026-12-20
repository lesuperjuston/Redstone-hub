"""Anticipated V2 timing from a placement (before routing): cell delays (export, sim-measured) plus
wire delays estimated from the placed spans (hex: H02 4 blocks/rt or H03 2 + d/14; digital: 1 rt per
15 blocks + 1 rt riser/terminal repeater). Paths follow V1's measured controller timing."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import propose  # noqa: E402


def main(seed):
    pl, cells, nets, ents, legal = propose.place(seed)
    est = {}
    for n in nets:
        for c, p in n.loads:
            a = pl.port_pos(*n.driver); b = pl.port_pos(c, p)
            d = abs(a[0] - b[0]) + abs(a[2] - b[2]) + abs(a[1] - b[1])
            t = min(d / 4.0, 2 + d / 14.0) if n.kind == 'hex' else 1 + d / 15.0
            est.setdefault(getattr(n, 'logical', n.name), {})[c + '.' + p] = round(t, 1)
    W = lambda net, load=None: max(est[net].values()) if load is None else est[net][load]
    # press -> valid: NA leaves ctrl at 7 rt, NWL at 11 rt (V1 controller); gate -> D 3 rt; latch -> Q ~3 rt
    out = {}
    for h in ('hL', 'hH'):
        na = max(W(g, f'{h}.{g}') for g in ('nadd', 'nsub', 'ndbl', 'nhalf'))
        nw = W('nw', f'{h}.nw')
        d_valid = 7 + na + 3
        write_end = max(11 + nw + 2, d_valid + 1)     # alignment delays nw if D would be late
        out[h] = dict(na=na, nw=nw, d_valid=d_valid, write_end=write_end, value=write_end + 3)
    t_q = max(out[h]['write_end'] for h in out) + 2
    cd = {'a': 6, 's': 6, 'd': 7, 'g': 4, 'f': 13, 'c': 6, 'k': 4}
    paths = {
        'L->addl->hub': W('L') + cd['a'] + W('a.out'),
        'L->subl->hub': W('L') + cd['s'] + W('s.out'),
        'L->dbll->hub': W('L') + cd['d'] + W('d.out'),
        'H->halfc(outL)->hub': W('H') + cd['f'] + W('f.outL'),
        'L->carry->highc->hub': W('L') + cd['c'] + max(W('cA'), W('NcA'), W('bS'), W('NB')) + cd['g'] + max(W('g.add'), W('g.sub')),
        'L->dbll(cD)->highc->hub': W('L') + cd['d'] + max(W('cD'), W('NcD')) + cd['g'] + W('g.dbl'),
        'L->carry->flags2->hub (clamp)': W('L') + cd['c'] + W('bS') + cd['k'] + max(W('ZC'), W('FA'), W('FD')),
    }
    worst = max(paths.values())
    res = dict(seed=seed, hubs=out, press_to_valid=max(o['value'] for o in out.values()),
               Q_change=t_q, settle_paths=paths, press_to_quiet=t_q + worst + 3,
               controller_lock_floor=31, n_ready=W('n') + 6 + 7 + 3)
    res['press_to_ready'] = max(31, res['press_to_quiet'] + 3)
    print(json.dumps(res, indent=1))
    json.dump(res, open(os.path.join(HERE, 'out', f'estimate_seed{seed}.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)

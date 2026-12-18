"""Build every macro bench, run the simulator check (all 16 values, all 256 directed transitions per
hex net, 2 rt pulses per digital net, isolation between nets while switching), compare measured
latency with the router's prediction, and write qualify/results.json.

Test-cell overhead included in measured latency: hex = source comparator + sink comparator (2 rt);
digital = sink repeater (1 rt).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import benches  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))


def main(names):
    results = {}
    for nm in names:
        try:
            f, meta, lint = benches.build(nm)
        except ValueError as e:
            results[nm] = dict(status='rejected-by-checker', detail=str(e)[:300]); print(nm, 'rejected'); continue
        path = os.path.join(benches.OUT, nm + '.schem')
        r = subprocess.run(['node', os.path.join(HERE, 'route_check.mjs'), path, '--all-pairs', '--trials', '32'],
                           capture_output=True, text=True, cwd=ROOT)
        try: sim = json.loads(r.stdout)
        except Exception: results[nm] = dict(status='sim-crash', detail=r.stderr[-400:]); continue
        nets = {}
        for n in f.nets:
            over = 2 if n.kind == 'hex' else 1
            pred = {t: d + over for t, d in n.arrival.items()}
            meas = {k: v for k, v in sim['latency_rt'].items() if k.startswith(f'snk:{n.name}:')}
            nets[n.name] = dict(predicted_rt=sorted(pred.values()), measured_rt=meas, meta=meta.get(n.name))
            nets[n.name]['meta'] = {k: (list(v) if isinstance(v, tuple) else v) for k, v in (meta.get(n.name) or {}).items()}
        ok = sim['errors'] == 0 and not lint
        mism = [(n, x) for n, d in nets.items() for x in d['measured_rt'].values() if x > max(d['predicted_rt'])]
        results[nm] = dict(status='PASS' if ok and not mism else 'FAIL', sim_errors=sim['errors'],
                           first_errors=sim['firstErrors'][:3], lint=len(lint), slower_than_predicted=mism,
                           transitions_per_hex_net=256, blocks=len(f.w.blocks), nets=nets, pulse=sim.get('pulse'))
        print(f"{nm:20s} {results[nm]['status']}  sim errors {sim['errors']}  lint {len(lint)}  "
              + '  '.join(f"{n}: pred {max(d['predicted_rt'])} meas {max(d['measured_rt'].values()) if d['measured_rt'] else '-'}"
                          for n, d in nets.items()), flush=True)
    out = os.path.join(HERE, 'results.json')
    old = json.load(open(out)) if os.path.exists(out) else {}
    old.update(results)
    json.dump(old, open(out, 'w'), indent=1, default=str)
    return all(v.get('status') in ('PASS', 'rejected-by-checker') for v in results.values())


if __name__ == '__main__':
    sys.exit(0 if main(sys.argv[1:] or list(benches.BENCHES)) else 1)

"""Ablation: turn off one candidate family at a time and see which proofs break.

    python -m meq.ablate results/basic.json results/extended.json -o results/ablation.json
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from . import lang, prove, traces
from .houdini import FAMILIES
from .mutate import mutants

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def one(path, i, family, iters):
    orig = lang.load(path)
    m = mutants(orig)[i]
    info = traces.from_json(json.loads(iters)) if iters != 'null' else None
    h = prove.houdini(orig, m, budget=25, minimise_budget=0, info=info, exclude=(family,))
    return h['status']


def _run(job):
    _, path, i, fam, iters = job
    try:
        p = subprocess.run([sys.executable, '-m', 'meq.ablate', '--one', path, str(i), fam, json.dumps(iters)],
                           capture_output=True, text=True, timeout=90, cwd=ROOT)
        return job, (p.stdout.strip() or f'exit {p.returncode}')
    except subprocess.TimeoutExpired:
        return job, 'timeout'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('results', nargs='*')
    ap.add_argument('-o', '--out')
    ap.add_argument('-j', '--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--one', nargs=4, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.one:
        print(one(a.one[0], int(a.one[1]), a.one[2], a.one[3]))
        return 0
    from .pipeline import load_results
    jobs, sets = [], {}
    for rf in a.results:
        name = os.path.splitext(os.path.basename(rf))[0]
        records, bench = load_results(rf)
        proved = [r for r in records if not r['killed'] and r['houdini']['status'] == 'proved']
        sets[name] = len(proved)
        for r in proved:
            jobs += [(name, os.path.join(bench, r['fn'] + '.py'), r['i'], f, r['iters']) for f in FAMILIES]
    print(f'{len(jobs)} runs', flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(_run, jobs))
    lost = {f: {} for f in FAMILIES}
    for (name, path, i, f, _), st in res:
        if st != 'proved':
            lost[f].setdefault(name, []).append(f'{os.path.basename(path)[:-3]}#{i}')
    for f in FAMILIES:
        print(f'{f:8s} ' + ', '.join(f'{k}: {len(lost[f].get(k, []))} of {v}' for k, v in sets.items()))
    if a.out:
        json.dump(dict(proved=sets, lost=lost), open(a.out, 'w'), indent=1)

if __name__ == '__main__':
    sys.exit(main())

"""Baseline without pairing: run the original to the end, then the mutant.

    python -m meq.seqbase results/basic.json results/extended.json -o results/sequential.json
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from . import chc, lang
from .houdini import Houdini, Problem, Timeout
from .mutate import mutants
from .product import VC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def one(path, i, full):
    orig = lang.load(path)
    m = mutants(orig)[i]
    out = {}
    t = time.time()
    b = chc.CHC()
    vc = VC(orig, m.prog, b, use_sorted=False, sequential=True)
    out['spacer'], _ = chc.solve(vc, b, 60000 if full else 6000)
    out['t_spacer'] = round(time.time() - t, 2)
    t = time.time()
    try:
        hb = Houdini(m)
        vh = VC(orig, m.prog, hb, sequential=True)
        p = Problem(vh, hb, 2000)
        kept = p.fixpoint(p.full(), time.time() + (25 if full else 10))
        out['houdini'] = 'unknown' if kept is None or p.failed_goal(kept) else 'proved'
    except Timeout:
        out['houdini'] = 'timeout'
    out['t_houdini'] = round(time.time() - t, 2)
    return out


def _run(job):
    name, path, fn, i, full = job
    try:
        p = subprocess.run([sys.executable, '-m', 'meq.seqbase', '--one', path, str(i), str(int(full))],
                           capture_output=True, text=True, timeout=150, cwd=ROOT)
        r = json.loads(p.stdout) if p.returncode == 0 else dict(error=f'exit {p.returncode}')
    except subprocess.TimeoutExpired:
        r = dict(error='timeout')
    return dict(set=name, fn=fn, i=i, full=full, **r)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('results', nargs='*')
    ap.add_argument('-o', '--out')
    ap.add_argument('-j', '--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--one', nargs=3, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.one:
        print(json.dumps(one(a.one[0], int(a.one[1]), a.one[2] == '1')))
        return 0
    from .pipeline import load_results
    jobs = []
    for rf in a.results:
        name = os.path.splitext(os.path.basename(rf))[0]
        records, bench = load_results(rf)
        for r in records:
            possibly_equivalent = not r['killed'] and not (r['bmc'] == 'sat' and r['bmc_valid']) and not r.get('wide')
            if possibly_equivalent or r['killed']:
                jobs.append((name, os.path.join(bench, r['fn'] + '.py'), r['fn'], r['i'], possibly_equivalent))
    print(f'{len(jobs)} mutants', flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(_run, jobs))
    eq = [r for r in res if r['full']]
    for tool in ('spacer', 'houdini'):
        print(f'{tool:8s} proves {sum(r.get(tool) == "proved" for r in eq)} of {len(eq)} possibly equivalent mutants')
    if a.out:
        json.dump(dict(results=res), open(a.out, 'w'), indent=0)

if __name__ == '__main__':
    sys.exit(main())

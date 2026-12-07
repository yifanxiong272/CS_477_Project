"""Run all stages on every mutant of a benchmark and write one JSON record per mutant.

    python -m meq.pipeline bench/basic -o results/basic.json
"""
import argparse
import json
import os
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

from . import bmc, concrete, lang, prove, stress, tce, traces
from .mutate import mutants


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_results(path):
    d = json.load(open(path))
    return [r for r in d['results'] if 'error' not in r], os.path.join(ROOT, d['meta']['paths'][0])
MINIMISE = 10.0


def stage(name, path, i, cfg, full, info=None):
    """One Z3 stage. Runs in a child process, since Z3 sometimes ignores its own timeout."""
    orig = lang.load(path)
    m = mutants(orig)[i]
    t = time.time()
    if name == 'bmc':
        r, args = bmc.bmc(orig, m.prog)
        valid = concrete.runner(orig)(args) != concrete.runner(m.prog)(args) if r == 'sat' else None
        return dict(bmc=r, bmc_valid=valid, t_bmc=round(time.time() - t, 3))
    if name == 'houdini':
        return dict(houdini=prove.houdini(orig, m, budget=cfg['budget'] if full else 10, minimise_budget=MINIMISE,
                                          info=info))
    raise ValueError(name)


def isolated(name, path, i, cfg, full, limit, info=None):
    cmd = [sys.executable, '-m', 'meq.pipeline', '--stage', name, path, str(i), '--full', str(int(full)),
           '--budget', str(cfg['budget']), '--spacer-budget', str(cfg['spacer_budget']), '-o', '-']
    if info:
        cmd += ['--info', json.dumps(traces.to_json(info))]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=limit, cwd=ROOT)
    except subprocess.TimeoutExpired:
        return None
    if p.returncode != 0:
        return None
    return json.loads(p.stdout)


def analyze(job):
    path, i, cfg = job
    orig = lang.load(path)
    m = mutants(orig)[i]
    mut = m.prog
    res = dict(fn=orig.name, i=i, desc=m.desc, loops=len(lang.loops(orig.tree)), nested=lang.nested(orig))
    t = time.time()
    it = traces.Iterations()
    w = concrete.differ(orig, mut, zlib.crc32(f'{orig.name}:{i}'.encode()), iterations=it)
    res['killed'] = w is not None
    res['witness'] = w
    res['t_random'] = round(time.time() - t, 3)
    # reuse the same runs later to pick alignments
    info = it.offsets(orig) if w is None else None
    res['iters'] = traces.to_json(info) if info else None

    t = time.time()
    res['tce'] = tce.tce(orig, mut)
    res['t_tce'] = round(time.time() - t, 3)

    full = not res['killed']  # killed mutants: just a quick sanity check
    res.update(isolated('bmc', path, i, cfg, full, 30)
               or dict(bmc='timeout', bmc_valid=None, t_bmc=30.0))
    hl = (cfg['budget'] if full else 10) + MINIMISE + 30
    res.update(isolated('houdini', path, i, cfg, full, hl, info)
               or dict(houdini=dict(status='timeout', align=None, stop='hard time limit', inv=None, time=hl)))
    # Spacer gets the full offset list: retrying a slightly different problem sometimes saves
    # a timeout
    res['spacer'] = prove.spacer(orig, m, budget=cfg['spacer_budget'] if full else 5,
                                 timeout_ms=15000 if full else 5000, search=full)
    # last stage: nothing decided it yet, so try a much wider random search
    res['wide'] = None
    if full and res['houdini']['status'] != 'proved' and not (res['bmc'] == 'sat' and res['bmc_valid']):
        w, _, _ = stress.wide_search(orig, mut, i)
        res['wide'] = w
    return res


def _one(job, py=sys.executable):
    path, i, cfg, limit = job
    cmd = [py, '-m', 'meq.pipeline', '--one', path, str(i), '--budget', str(cfg['budget']),
           '--spacer-budget', str(cfg['spacer_budget']), '-o', '-']
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=limit,
                           cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    except subprocess.TimeoutExpired:
        return dict(path=path, i=i, error='timeout')
    if p.returncode != 0:
        return dict(path=path, i=i, error=f'exit {p.returncode}', stderr=p.stderr[-2000:])
    return json.loads(p.stdout)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('paths', nargs='*')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('-j', '--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--only', action='append', help='function name(s) to run')
    ap.add_argument('--budget', type=float, default=25.0, help='Houdini seconds per surviving mutant')
    ap.add_argument('--spacer-budget', type=float, default=60.0, help='Spacer seconds per surviving mutant')
    ap.add_argument('--limit', type=float, default=400.0, help='hard wall-clock limit per mutant')
    ap.add_argument('--one', nargs=2, metavar=('PATH', 'INDEX'), help=argparse.SUPPRESS)
    ap.add_argument('--stage', nargs=3, metavar=('NAME', 'PATH', 'INDEX'), help=argparse.SUPPRESS)
    ap.add_argument('--full', type=int, default=1, help=argparse.SUPPRESS)
    ap.add_argument('--info', help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    cfg = dict(budget=a.budget, spacer_budget=a.spacer_budget)
    if a.stage:
        info = traces.from_json(json.loads(a.info)) if a.info else None
        print(json.dumps(stage(a.stage[0], a.stage[1], int(a.stage[2]), cfg, bool(a.full), info)))
        return 0
    if a.one:
        print(json.dumps(analyze((a.one[0], int(a.one[1]), cfg))))
        return 0
    files = []
    for p in a.paths:
        files += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.endswith('.py')] if os.path.isdir(p) else [p]
    jobs = []
    for f in files:
        prog = lang.load(f)
        if a.only and prog.name not in a.only:
            continue
        jobs += [(os.path.abspath(f), i, cfg, a.limit) for i in range(len(mutants(prog)))]
    print(f'{len(files)} files, {len(jobs)} mutants', flush=True)
    t0 = time.time()
    out = []
    # one process per mutant, so a Z3 crash only loses that one
    with ThreadPoolExecutor(a.jobs) as ex:
        for k, r in enumerate(ex.map(_one, jobs), 1):
            out.append(r)
            if 'error' in r:
                print('  !', r['path'], r['i'], r['error'], flush=True)
            if k % 50 == 0:
                print(f'  {k}/{len(jobs)}  {time.time() - t0:.0f}s', flush=True)
    out.sort(key=lambda r: (r.get('fn', ''), r['i']))
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    json.dump(dict(meta=dict(paths=a.paths, cfg=cfg, seconds=round(time.time() - t0, 1)), results=out),
              open(a.out, 'w'), indent=0)
    print(f'wrote {a.out} in {time.time() - t0:.0f}s')


if __name__ == '__main__':
    sys.exit(main())

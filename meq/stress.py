"""Wide random testing: the last stage of the pipeline, and a stress test for every proof.

    python -m meq.stress results/basic.json results/extended.json -o results/stress.json
"""
import argparse
import json
import multiprocessing as mp
import os
import random
import sys
import time
import zlib

from . import concrete, lang
from .mutate import mutants

BOUNDARY = [0, 1, -1, 2, -2]


def wide_int(rng):
    r = rng.random()
    if r < 0.1:
        return rng.choice(BOUNDARY)
    if r < 0.4:
        return rng.randint(-8, 8)
    if r < 0.7:
        return rng.randint(-100, 100)
    return rng.randint(-2000, 2000)


def wide_input(prog, rng):
    ps = prog.params
    for _ in range(100000):
        lens = {prog.arrays[a]: rng.randint(0, 20) for a in ps if a in prog.arrays}
        env, args = {}, []
        for p in ps:
            if p in prog.arrays:
                small = rng.random() < 0.5
                xs = [rng.randint(-4, 4) if small else rng.randint(-50, 50) for _ in range(lens[prog.arrays[p]])]
                if p in prog.sorted:
                    xs.sort()
                args.append(xs)
            elif p in lens:
                args.append(lens[p])
                env[p] = lens[p]
            else:
                v = wide_int(rng)
                args.append(v)
                env[p] = v
        if prog.pre is None or eval(prog.pre, {}, env):
            return args
    raise RuntimeError(f'{prog.name}: precondition too hard to sample')


WIDE_TRIALS = 100000


def wide_search(orig, mut, index, trials=WIDE_TRIALS):
    """Returns (input or None, outcomes, number of runs that hit the fuel limit)."""
    old_fuel = concrete.FUEL
    concrete.FUEL = 20000
    try:
        ro, rm = concrete.runner(orig), concrete.runner(mut)
        rng = random.Random(zlib.crc32(f'stress:{orig.name}:{index}'.encode()))
        hangs = 0
        for _ in range(trials):
            args = wide_input(orig, rng)
            a, b = ro(args), rm(args)
            if a != b:
                return args, (a, b), hangs
            hangs += a == ('hang',)
        return None, None, hangs
    finally:
        concrete.FUEL = old_fuel


def check(job):
    path, i, trials = job
    orig = lang.load(path)
    m = mutants(orig)[i]
    t0 = time.time()
    w, outs, hangs = wide_search(orig, m.prog, i, trials)
    if w is not None:
        return dict(fn=orig.name, i=i, desc=m.desc, differ=w, outcomes=[str(outs[0]), str(outs[1])])
    return dict(fn=orig.name, i=i, desc=m.desc, differ=None, hangs=hangs, seconds=round(time.time() - t0, 1))


def main(argv=None):
    from .pipeline import load_results
    ap = argparse.ArgumentParser()
    ap.add_argument('results', nargs='+')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('-n', '--trials', type=int, default=20000)
    ap.add_argument('-j', '--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    a = ap.parse_args(argv)
    jobs = []
    for rf in a.results:
        records, bench = load_results(rf)
        for r in records:
            if not r['killed'] and (r['houdini']['status'] == 'proved' or r['spacer']['status'] == 'proved' or r['tce']):
                jobs.append((os.path.join(bench, r['fn'] + '.py'), r['i'], a.trials))
    print(f'{len(jobs)} proved mutants, {a.trials} inputs each', flush=True)
    with mp.Pool(a.jobs) as pool:
        res = pool.map(check, jobs, chunksize=1)
    print(f'differences found: {sum(r["differ"] is not None for r in res)}')
    json.dump(dict(trials=a.trials, results=res), open(a.out, 'w'), indent=0)


if __name__ == '__main__':
    sys.exit(main())

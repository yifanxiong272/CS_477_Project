"""Check one mutant from the command line.

    python -m meq.check bench/extended/second_max.py              # list the mutants
    python -m meq.check bench/extended/second_max.py 18           # check mutant 18
    python -m meq.check bench/extended/second_max.py --mutant my_version.py
"""
import argparse
import ast
import re
import sys
import time
import zlib
from types import SimpleNamespace

from . import bmc, concrete, lang, prove, stress, traces
from .mutate import mutants


def describe_alignment(text):
    m = re.fullmatch(r'L(\d+):head=(\d+),(\d+) tail=(\d+)', text)
    line, h1, h2, t = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    it = lambda k: f'{k} iteration' + ('s' if k > 1 else '')
    if h2:
        return f'the mutant first runs {it(h2)} of the loop on line {line} alone'
    if h1:
        return f'the original first runs {it(h1)} of the loop on line {line} alone'
    return (f'after one loop on line {line} stops, the other may run up to {it(t)} more '
            f'and must then stop')


def changed_lines(orig, mut):
    a = ast.unparse(orig.fn).splitlines()
    b = ast.unparse(mut.fn).splitlines()
    return [(x, y) for x, y in zip(a, b) if x != y]


def describe_outcome(o):
    if o[0] == 'err':
        return 'crashes'
    if o[0] == 'hang':
        return 'does not terminate'
    text = f'returns {o[1]}'
    if o[2]:
        text += ' and leaves ' + ', '.join(str(list(x)) for x in o[2])
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('program')
    ap.add_argument('index', nargs='?', type=int, help='mutant number, as listed without this argument')
    ap.add_argument('--mutant', help='a file with your own mutated version of the function')
    a = ap.parse_args(argv)
    orig = lang.load(a.program)
    ms = mutants(orig)

    if a.mutant:
        mprog = lang.load(a.mutant)
        mprog = orig.with_tree(mprog.tree)
        m = SimpleNamespace(index=-1, desc='your mutant', prog=mprog, orig_node=None, mut_node=None)
    elif a.index is None:
        print(f'{orig.name} has {len(ms)} mutants:')
        for m in ms:
            print(f'  {m.index:3d}  {m.desc}')
        return 0
    else:
        m = ms[a.index]
    mut = m.prog

    print(f'{orig.name}, {m.desc}')
    for x, y in changed_lines(orig, mut):
        print(f'  original:  {x.strip()}')
        print(f'  mutant:    {y.strip()}')
    print()

    seed = zlib.crc32(f'{orig.name}:{m.index}'.encode())
    t = time.time()
    it = traces.Iterations()
    w = concrete.differ(orig, mut, seed, iterations=it)
    if w is not None:
        print(f'NOT EQUIVALENT: random testing found a difference ({time.time() - t:.1f}s).')
        print(f'  input {w}: the original {describe_outcome(concrete.runner(orig)(w))}, '
              f'the mutant {describe_outcome(concrete.runner(mut)(w))}.')
        return 0
    print(f'Random testing: no difference on 2500 inputs ({time.time() - t:.1f}s).')

    t = time.time()
    r, args = bmc.bmc(orig, mut)
    if r == 'sat' and concrete.runner(orig)(args) != concrete.runner(mut)(args):
        print(f'NOT EQUIVALENT: bounded model checking found a difference ({time.time() - t:.1f}s).')
        print(f'  input {args}: the original {describe_outcome(concrete.runner(orig)(args))}, '
              f'the mutant {describe_outcome(concrete.runner(mut)(args))}.')
        return 0
    print(f'Bounded model checking: no difference within 8 loop iterations ({time.time() - t:.1f}s).')

    info = it.offsets(orig)
    t = time.time()
    h = prove.houdini(orig, m, info=info)
    if h['status'] == 'proved':
        how = 'the two programs run in lockstep' if not h['align'] else describe_alignment(h['align'])
        print(f'EQUIVALENT: proved, {how} ({time.time() - t:.1f}s).')
        if h['inv']:
            print('Reason: these facts hold at the head of each loop in every iteration, and together they')
            print('imply that both programs stop at the same time with the same result (primed names belong')
            print('to the mutant):')
            for lid, facts in h['inv'].items():
                print(f'  loop on line {lid[1:]} of the original:')
                for f in facts:
                    print(f'    {f}')
        else:
            print('Reason: the programs have no loops, and the solver shows that their results always agree.')
        return 0

    print(f'Proof: not found ({time.time() - t:.1f}s).')
    t = time.time()
    w, outs, _ = stress.wide_search(orig, mut, m.index)
    if w is not None:
        print(f'NOT EQUIVALENT: a second random search with much wider inputs found a difference '
              f'({time.time() - t:.1f}s).')
        print(f'  input {w}: the original {describe_outcome(outs[0])}, the mutant {describe_outcome(outs[1])}.')
        return 0
    print(f'Wide random search: no difference on {stress.WIDE_TRIALS} inputs ({time.time() - t:.1f}s).')
    print('UNKNOWN: no difference was found and no proof succeeded.')
    stop = h.get('stop') or ''
    mm = re.match(r'(sync|tail|bound|branch) L(\d+)', stop)
    if stop.startswith('outcome'):
        print('  The loops stay in step, but the facts found are too weak to show that the results agree.')
    elif mm and mm.group(1) == 'branch':
        print(f'  The proof could not show that both programs take the same branch on line {mm.group(2)}.')
    elif mm:
        line = int(mm.group(2))
        print(f'  The proof could not show that the two loops on line {line} stop together.')
        v = info.get(line)
        if isinstance(v, tuple) and v[0] == 'none':
            print(f'  During random testing, the {v[1]}, so no bounded alignment fits.')
        elif v == 'sync':
            print('  During random testing they always stopped together, so the candidate facts are too weak.')
        elif isinstance(v, tuple):
            print(f'  During random testing the iteration counts differed by at most {v[1]}, but no alignment '
                  'within this bound led to a proof.')
    else:
        print(f'  The proof stopped at: {stop}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

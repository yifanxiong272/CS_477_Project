"""The Z3 encoding should agree with just running the code.

    python -m pytest -q tests
"""
import os
import random
import sys

import z3

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meq import concrete, lang  # noqa: E402
from meq.mutate import mutants  # noqa: E402
from meq.sym import enc_block, init_state  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH = [os.path.join(ROOT, 'bench', d) for d in sorted(os.listdir(os.path.join(ROOT, 'bench')))]


def symbolic_outcome(prog, args, k=12):
    st, _ = init_state(prog, prog)
    for p, v in zip(prog.params, args):
        if p in prog.arrays:
            arr = z3.K(z3.IntSort(), z3.IntVal(0))
            for i, x in enumerate(v):
                arr = z3.Store(arr, i, x)
            st[p] = arr
        else:
            st[p] = z3.IntVal(v)
    for a, n in prog.arrays.items():
        st['__len_' + a] = z3.IntVal(args[prog.params.index(n)])
    out = enc_block(prog.fn.body, st, k)
    ev = lambda t: z3.simplify(t)
    if z3.is_true(ev(out['__cut'])):
        return None
    if z3.is_true(ev(out['__err'])):
        return ('err',)
    ret = ev(out['__ret']).as_long() if z3.is_true(ev(out['__done'])) else None
    arrs = tuple(tuple(ev(z3.Select(out[p], i)).as_long() for i in range(len(v)))
                 for p, v in zip(prog.params, args) if p in prog.arrays)
    return ('ret', ret, arrs)


def check_program(prog, trials=15, seed=0):
    rng = random.Random(seed)
    run = concrete.runner(prog)
    compared = 0
    for t in range(trials):
        args = concrete.gen_input(prog, rng, t % 2 == 1)
        c = run(args)
        if c == ('hang',):
            continue
        s = symbolic_outcome(prog, args)
        if s is None:
            continue
        assert c == s, f'{prog.name}: input {args}: concrete {c} vs symbolic {s}\n{lang.ast.unparse(prog.tree)}'
        compared += 1
    return compared


def test_encoding_matches_concrete():
    total = 0
    for prog in lang.load_dir(*BENCH):
        total += check_program(prog)
        ms = mutants(prog)
        for m in random.Random(prog.name).sample(ms, min(8, len(ms))):
            total += check_program(m.prog, trials=8, seed=m.index)
    assert total > 500


if __name__ == '__main__':
    test_encoding_matches_concrete()
    print('ok')

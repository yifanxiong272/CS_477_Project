"""BMC: unroll both programs a few times and ask Z3 for an input where they differ."""
import z3

from .sym import enc_block, init_state, pre_term, same_outcome


def bmc(orig, mut, k=8, timeout=4000, max_len=8):
    st, syms = init_state(orig, mut)
    a = enc_block(orig.fn.body, dict(st), k)
    b = enc_block(mut.fn.body, dict(st), k)
    sv = z3.Solver()
    sv.set('timeout', timeout)
    sv.add(pre_term(orig, syms))
    for n in orig.arrays.values():
        sv.add(syms[n] <= max_len)
    sv.add(z3.Not(a['__cut']), z3.Not(b['__cut']))
    sv.add(z3.Not(same_outcome(a, b, list(orig.arrays))))
    r = sv.check()
    if r != z3.sat:
        return ('unsat' if r == z3.unsat else 'unknown'), None
    m = sv.model()
    args = []
    for p in orig.params:
        if p in orig.arrays:
            n = m.eval(syms[orig.arrays[p]], model_completion=True).as_long()
            args.append([m.eval(z3.Select(syms[p], i), model_completion=True).as_long() for i in range(n)])
        else:
            args.append(m.eval(syms[p], model_completion=True).as_long())
    return 'sat', args

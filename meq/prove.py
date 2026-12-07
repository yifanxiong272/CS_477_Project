"""Proofs on the product: try lockstep first, then alignment offsets one loop at a time."""
import time

from . import chc, lang, traces
from .houdini import Houdini, Problem, Timeout
from .product import VC, Unsupported

# (head iterations of the original, head iterations of the mutant, tail iterations)
OFFSETS = [(0, 1, 0), (1, 0, 0), (0, 0, 1), (0, 2, 0), (2, 0, 0), (0, 0, 2)]


def alignments(orig, info=None):
    """Lockstep first, then the offsets suggested by random testing (or a fixed list if we have no counts)."""
    yield {}
    if info is None:
        for w in lang.loops(orig.tree):
            for o in OFFSETS:
                yield {f'L{w.lineno}': o}
        return
    yield from traces.alignments_from(info)
    for line, v in info.items():
        if v == 'unseen':
            for o in OFFSETS:
                yield {f'L{line}': o}


def _fmt(align):
    return ' '.join(f'{lid}:head={o[0]},{o[1]} tail={o[2]}' for lid, o in align.items()) or None


def houdini(orig, mutant, budget=25.0, minimise_budget=10.0, timeout_ms=2000, search=True, info=None,
            exclude=()):
    t0 = time.time()
    deadline = t0 + budget
    first_stop = None
    res = dict(status='unknown', align=None, stop=None, inv=None, kept=None)
    for align in alignments(orig, info):
        if align and not search:
            break
        if time.time() > deadline:
            res['status'] = 'timeout'
            break
        try:
            b = Houdini(mutant, exclude)
            vc = VC(orig, mutant.prog, b, align)
            p = Problem(vc, b, timeout_ms)
            kept = p.fixpoint(p.full(), deadline)
        except Unsupported as e:
            res.update(status='unsupported', stop=str(e))
            break
        except Timeout:
            res['status'] = 'timeout'
            break
        if kept is None:
            stop = 'solver gave up during Houdini'
        else:
            stop = p.failed_goal(kept)
            if stop is None:
                small = p.minimise(kept, time.time() + minimise_budget)
                res.update(status='proved', align=_fmt(align), stop=None, inv=p.explain(small),
                           kept=sum(map(len, kept.values())), small=sum(map(len, small.values())))
                break
        if first_stop is None:
            first_stop = stop
    if res['status'] != 'proved':
        res['stop'] = res['stop'] or first_stop
    res['time'] = round(time.time() - t0, 3)
    return res


def spacer(orig, mutant, budget=60.0, timeout_ms=15000, search=True, info=None):
    t0 = time.time()
    deadline = t0 + budget
    res = dict(status='unknown', align=None, first=None)
    for align in alignments(orig, info):
        if align and not search:
            break
        left = deadline - time.time()
        if left <= 0:
            break
        try:
            b = chc.CHC()
            vc = VC(orig, mutant.prog, b, align, use_sorted=False)
        except Unsupported:
            res['status'] = 'unsupported'
            break
        r, cfg = chc.solve(vc, b, int(min(timeout_ms, left * 1000)))
        if res['first'] is None:
            res['first'] = r
        if r == 'proved':
            res.update(status='proved', align=_fmt(align), config=cfg)
            break
        res['status'] = r
    res['time'] = round(time.time() - t0, 3)
    return res

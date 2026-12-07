"""Spacer baseline: same product clauses as Houdini, but Spacer has to find the invariants itself.

We drop the sortedness precondition here because Spacer can't handle the quantifier.
"""
import subprocess

import z3


def free_consts(f):
    seen, out = set(), {}
    stack = [f]
    while stack:
        e = stack.pop()
        if e.get_id() in seen:
            continue
        seen.add(e.get_id())
        if z3.is_const(e) and e.decl().kind() == z3.Z3_OP_UNINTERPRETED:
            out[e.get_id()] = e
        else:
            stack.extend(e.children())
    return list(out.values())


class CHC:
    def __init__(self):
        self.preds, self.keys = {}, {}

    def start(self, vc):
        self.vc = vc
        self.ghosts = [vc.syms[p] for p in vc.orig.params]

    def declare(self, info, V, W):
        keys = [x for x in sorted(V) if x != '__cut' and not x.startswith('__len_')]
        sorts = [V[x].sort() for x in keys] * 2 + [g.sort() for g in self.ghosts]
        self.keys[info.lid] = keys
        self.preds[info.lid] = z3.Function(f'inv_{info.lid}', *sorts, z3.BoolSort())

    def inv(self, lid, V, W):
        keys = self.keys[lid]
        return self.preds[lid](*[V[x] for x in keys], *[W[x] for x in keys], *self.ghosts)


def clause_formulas(vc, backend):
    out = []
    for body, head in vc.clauses:
        if head[0] == 'inv':
            f = z3.Implies(z3.And(body), backend.inv(head[1], head[2], head[3]))
        else:
            f = z3.Implies(z3.And(body + [z3.Not(head[1])]), z3.BoolVal(False))
        fv = free_consts(f)
        out.append(z3.ForAll(fv, f) if fv else f)
    return out


def to_smt2(vc, backend):
    s = z3.SolverFor('HORN')
    for f in clause_formulas(vc, backend):
        s.add(f)
    return '(set-logic HORN)\n' + s.sexpr() + '(check-sat)\n'


# Spacer is weirdly sensitive to things like term order (0.1 s with one config, timeout with
# another), so we just try a few configs.
CONFIGS = [
    ('global', ['fp.spacer.global=true']),
    ('default', []),
    ('qgen', ['fp.spacer.q3.use_qgen=true']),
]


def _z3(text, sec, opts=()):
    try:
        p = subprocess.run(['z3', f'-T:{sec}', *opts, '-in'], input=text, capture_output=True, text=True,
                           timeout=sec + 10)
    except subprocess.TimeoutExpired:
        return ''
    return p.stdout


def model_is_valid(model, clauses, sec=10):
    """Spacer sometimes says sat with a model that is actually wrong, so double-check every clause."""
    for f in clauses:
        q = model + '\n(assert (not ' + f.sexpr() + '))\n(check-sat)\n'
        lines = _z3(q, sec).strip().splitlines()
        if not lines or lines[-1] != 'unsat':
            return False
    return True


def run_z3(text, sec, opts, clauses):
    out = _z3(text + '(get-model)\n', sec, opts)
    lines = out.strip().splitlines()
    first = lines[0].strip() if lines else ''
    if first == 'sat':
        model = out[out.index('\n') + 1:].strip()
        if model.startswith('(') and model.endswith(')'):
            model = model[1:-1]
        return 'proved' if model_is_valid(model, clauses) else 'invalid'
    if first == 'unsat':
        return 'refuted'
    if first in ('unknown', 'timeout', ''):
        return 'unknown'
    return 'crash'


def solve(vc, backend, timeout_ms=15000, save=None):
    """Try the configs one by one. Returns (status, config), status is proved/refuted/invalid/unknown/crash."""
    text = to_smt2(vc, backend)
    if save:
        open(save, 'w').write(text)
    clauses = clause_formulas(vc, backend)
    sec = max(1, int(timeout_ms / 1000 / len(CONFIGS)))
    seen = []
    for name, opts in CONFIGS:
        r = run_z3(text, sec, opts, clauses)
        if r in ('proved', 'refuted'):
            return r, name
        seen.append(r)
    if 'invalid' in seen:
        return 'invalid', None
    return ('crash' if all(r == 'crash' for r in seen) else 'unknown'), None

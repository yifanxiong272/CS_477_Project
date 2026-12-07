"""Houdini on the product program.

Start with all candidate facts and keep throwing out the ones that are not inductive. If what is
left implies the goals, the mutant is equivalent, and a minimised subset is the explanation.

Candidate families:
  eq     x == x'
  eqrun  (g or g') ==> x == x'    equal while either loop still runs
  flag   not crashed, not returned
  bound  x <= c, x >= c
  pair   s <= t + d, d in -1,0,1
  agree  cond == cond'
  cond   cond or not cond, on one side
  mut    the mutated expression has the same value in both runs
"""
import ast
import itertools
import time

import z3

from . import lang
from .sym import enc

FLAG_TEXT = {'__err': 'crashed', '__done': 'returned', '__ret': 'ret'}


def _name(x, side):
    base = FLAG_TEXT.get(x, x)
    return base + ("'" if side == 'm' else '')


class _Prime(ast.NodeTransformer):
    def visit_Name(self, n):
        return ast.Name(id=n.id + "'", ctx=n.ctx)


def _text(e, side):
    import copy
    e = copy.deepcopy(e)
    if side == 'm':
        e = _Prime().visit(e)
    return ast.unparse(e)


class Cand:
    __slots__ = ('kind', 'args', 'cost', 'text')

    def __init__(self, kind, args, cost, text):
        self.kind, self.args, self.cost, self.text = kind, args, cost, text

    @property
    def family(self):
        if self.kind == 'le':
            return 'bound' if 'k' in (self.args[0][0], self.args[1][0]) else 'pair'
        return self.kind

    def inst(self, V, W, syms):
        k, a = self.kind, self.args
        if k == 'eq':
            return V[a] == W[a]
        if k == 'eqrun':
            x, to, tm = a
            return z3.Implies(z3.Or(enc(to, V)[0], enc(tm, W)[0]), V[x] == W[x])
        if k == 'flag':
            side, f = a
            return z3.Not((V if side == 'o' else W)[f])
        if k == 'le':
            t1, t2, d = a
            return _term(t1, V, W, syms) <= _term(t2, V, W, syms) + d
        if k == 'cond':
            side, e, pol = a
            t, _ = enc(e, V if side == 'o' else W)
            return t if pol else z3.Not(t)
        if k in ('mut', 'agree'):
            eo, em = a
            x, _ = enc(eo, V)
            y, _ = enc(em, W)
            return x == y
        raise ValueError(k)


def _term(t, V, W, syms):
    if t[0] == 'v':
        return (V if t[1] == 'o' else W)[t[2]]
    if t[0] == 'in':
        return syms[t[1]]
    return z3.IntVal(t[1])


def _term_text(t):
    if t[0] == 'v':
        return _name(t[2], t[1])
    if t[0] == 'in':
        return f'old({t[1]})'
    return str(t[1])


def _le_text(t1, t2, d):
    a, b = _term_text(t1), _term_text(t2)
    if d == 0:
        return f'{a} <= {b}'
    if d == -1:
        return f'{a} < {b}'
    return f'{a} <= {b} + {d}'


def _names(e):
    return {n.id for n in ast.walk(e) if isinstance(n, ast.Name)}


def candidates(info, V, orig, mut, mutant):
    mod = set(info.modified)
    ints = [x for x in V if not x.startswith('__') and z3.is_int(V[x])]
    ghosts = [('in', p) for p in orig.int_params]
    out = []
    for x in info.modified:
        out.append(Cand('eq', x, 0, f'{_name(x, "o")} == {_name(x, "m")}'))
    run = f'({_text(info.test_o, "o")} or {_text(info.test_m, "m")})'
    for x in info.modified:
        if not x.startswith('__'):
            out.append(Cand('eqrun', (x, info.test_o, info.test_m), 1,
                            f'{run} ==> {_name(x, "o")} == {_name(x, "m")}'))
    for side in 'om':
        for f in ('__err', '__done'):
            if f in mod:
                out.append(Cand('flag', (side, f), 1, f'not {_name(f, side)}'))
    consts = sorted(set(lang.int_constants(orig.tree)) | set(lang.int_constants(mut.tree)) | {0, 1})
    for side in 'om':
        for x in ints:
            if x not in mod:
                continue
            t = ('v', side, x)
            for c in consts:
                out.append(Cand('le', (t, ('k', c), 0), 2, _le_text(t, ('k', c), 0)))
                out.append(Cand('le', (('k', c), t, 0), 2, f'{_term_text(t)} >= {c}'))
        terms = [('v', side, x) for x in ints] + ghosts
        for t1, t2 in itertools.permutations(terms, 2):
            if not ((t1[0] == 'v' and t1[2] in mod) or (t2[0] == 'v' and t2[2] in mod)):
                continue
            for d in (-1, 0, 1):
                cost = 3 + (d != 0) + (t1[0] == 'in' or t2[0] == 'in')
                out.append(Cand('le', (t1, t2, d), cost, _le_text(t1, t2, d)))
    co, cm = lang.conditions(orig.tree), lang.conditions(mut.tree)
    if len(co) == len(cm):
        seen = set()
        for x, y in zip(co, cm):
            src = ast.unparse(x) + '|' + ast.unparse(y)
            if src in seen or not ((_names(x) | _names(y)) & mod):
                continue
            seen.add(src)
            out.append(Cand('agree', (x, y), 4, f'({_text(x, "o")}) == ({_text(y, "m")})'))
    for side, prog in (('o', orig), ('m', mut)):
        seen = set()
        for c in lang.conditions(prog.tree):
            src = ast.unparse(c)
            if src in seen or not (_names(c) & mod):
                continue
            seen.add(src)
            out.append(Cand('cond', (side, c, True), 5, _text(c, side)))
            out.append(Cand('cond', (side, c, False), 5, f'not ({_text(c, side)})'))
    if mutant is not None:
        eo, em = mutant.orig_node, mutant.mut_node
        if isinstance(eo, ast.expr) and (_names(eo) | _names(em)) & mod:
            out.append(Cand('mut', (eo, em), 5, f'{_text(eo, "o")} == {_text(em, "m")}'))
    return out


FAMILIES = ('eq', 'eqrun', 'flag', 'bound', 'pair', 'agree', 'cond', 'mut')


class Houdini:
    """Backend for product.VC: Inv_L is the conjunction of the selected candidates."""

    def __init__(self, mutant=None, exclude=()):
        self.mutant = mutant
        self.exclude = frozenset(exclude)
        self.cands = {}
        self.sel = {}
        self.info = {}

    def start(self, vc):
        self.vc = vc

    def declare(self, info, V, W):
        cs = [c for c in candidates(info, V, self.vc.orig, self.vc.mut, self.mutant) if c.family not in self.exclude]
        self.cands[info.lid] = cs
        self.sel[info.lid] = [z3.Bool(f'sel_{info.lid}_{i}') for i in range(len(cs))]
        self.info[info.lid] = info

    def inv(self, lid, V, W):
        syms = self.vc.syms
        return z3.And([z3.Implies(s, c.inst(V, W, syms)) for s, c in zip(self.sel[lid], self.cands[lid])])


class Timeout(Exception):
    pass


class Problem:

    def __init__(self, vc, backend, timeout_ms=2000):
        self.b = backend
        self.inv_cl, self.goal_cl = [], []
        syms = vc.syms
        for body, head in vc.clauses:
            s = z3.Solver()
            s.set('timeout', timeout_ms)
            s.add(*body)
            if head[0] == 'inv':
                lid, V, W = head[1:]
                self.inv_cl.append((s, lid, [c.inst(V, W, syms) for c in backend.cands[lid]]))
            else:
                s.add(z3.Not(head[1]))
                self.goal_cl.append((s, head[2]))
        self.lit = {}
        for lid, sels in backend.sel.items():
            for i, s in enumerate(sels):
                self.lit[s.get_id()] = (lid, i)

    def full(self):
        return {lid: set(range(len(cs))) for lid, cs in self.b.cands.items()}

    def assumptions(self, kept):
        out = []
        for lid, sels in self.b.sel.items():
            ks = kept[lid]
            out += [s if i in ks else z3.Not(s) for i, s in enumerate(sels)]
        return out

    def fixpoint(self, kept, deadline):
        """Largest inductive subset of `kept` (None if Z3 gives up)."""
        kept = {l: set(v) for l, v in kept.items()}
        while True:
            changed = False
            for s, lid, inst in self.inv_cl:
                while kept[lid]:
                    if deadline and time.time() > deadline:
                        raise Timeout()
                    s.push()
                    s.add(z3.Not(z3.And([inst[i] for i in sorted(kept[lid])])))
                    r = s.check(*self.assumptions(kept))
                    if r == z3.unsat:
                        s.pop()
                        break
                    if r == z3.unknown:
                        s.pop()
                        return None
                    m = s.model()
                    drop = {i for i in kept[lid] if not z3.is_true(m.eval(inst[i], model_completion=True))}
                    s.pop()
                    if not drop:
                        return None
                    kept[lid] -= drop
                    changed = True
            if not changed:
                return kept

    def failed_goal(self, kept):
        a = self.assumptions(kept)
        for s, tag in self.goal_cl:
            r = s.check(*a)
            if r != z3.unsat:
                return tag if r == z3.sat else f'{tag} (solver gave up)'
        return None

    def core(self, kept):
        a = self.assumptions(kept)
        out = {l: set() for l in kept}
        for s, _ in self.goal_cl:
            if s.check(*a) != z3.unsat:
                return None
            for lit in s.unsat_core():
                if lit.get_id() in self.lit:
                    lid, i = self.lit[lit.get_id()]
                    if i in kept[lid]:
                        out[lid].add(i)
        return out

    def minimise(self, kept, deadline):
        """Keep dropping candidates as long as the rest still proves everything."""
        try:
            c = self.core(kept)
            if c is not None:
                k2 = self.fixpoint(c, deadline)
                if k2 is not None and self.failed_goal(k2) is None:
                    kept = k2
            order = sorted(((lid, i) for lid, ks in kept.items() for i in ks),
                           key=lambda p: -self.b.cands[p[0]][p[1]].cost)
            for lid, i in order:
                if i not in kept[lid]:
                    continue
                trial = {l: set(v) for l, v in kept.items()}
                trial[lid].discard(i)
                k2 = self.fixpoint(trial, deadline)
                if k2 is not None and self.failed_goal(k2) is None:
                    kept = k2
        except Timeout:
            pass
        return kept

    def explain(self, kept):
        return {lid: [self.b.cands[lid][i].text for i in sorted(ks, key=lambda i: (self.b.cands[lid][i].cost, i))]
                for lid, ks in kept.items()}

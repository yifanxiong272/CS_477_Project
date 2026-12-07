"""VCs for the lockstep product of a program and its mutant.

Both programs have the same statement structure, so we walk them side by side. Loop-free code
runs on each side, ifs with loops inside are split on the branch, and each pair of loops becomes
one product loop with an unknown invariant Inv(V, W) and a goal that both loops stop together.
Bounded alignment lets one side run a few iterations alone at the start (head) or the end (tail).
"""
import ast
from dataclasses import dataclass

import z3

from . import lang
from .sym import active, crash, enc, enc_block, enc_stmt, guard, init_state, merge, pre_term, same_outcome


class Unsupported(Exception):
    pass


@dataclass
class LoopInfo:
    lid: str
    lineno: int
    modified: list  # state keys that the loop may change (havocked at its head)
    depth: int
    test_o: ast.expr  # loop condition in the original
    test_m: ast.expr  # loop condition in the mutant


class VC:
    def __init__(self, orig, mut, backend, align=None, use_sorted=True, k=4, sequential=False):
        if not sequential and not lang.same_shape(orig.fn.body, mut.fn.body):
            raise Unsupported('statement structure differs')
        self.orig, self.mut = orig, mut
        self.backend = backend
        self.align = align or {}
        self.k = k
        self.clauses = []
        self.loops = {}
        self.count = 0
        st, self.syms = init_state(orig, mut)
        self.pc = [pre_term(orig, self.syms, use_sorted)]
        backend.start(self)
        true = z3.BoolVal(True)
        if sequential:
            V, W = self.single(orig.fn.body, 'o', dict(st), dict(st), true)
            V, W = self.single(mut.fn.body, 'm', V, W, true)
        else:
            V, W = self.run(orig.fn.body, mut.fn.body, dict(st), dict(st), true, 0)
        self.goal(true, same_outcome(V, W, list(orig.arrays)), 'outcome')

    # -- clause bookkeeping --
    def oblig(self, pg, lid, V, W):
        self.clauses.append((self.pc + [pg], ('inv', lid, V, W)))

    def goal(self, pg, f, tag):
        self.clauses.append((self.pc + [pg], ('goal', f, tag)))

    def assume(self, pg, f):
        self.pc = self.pc + [z3.Implies(pg, f)]

    def havoc(self, S, names, lid, side):
        S = dict(S)
        self.count += 1
        for x in names:
            S[x] = z3.Const(f'{lid}{side}{self.count}_{x}', S[x].sort())
        return S

    # -- structure --
    def run(self, s1, s2, V, W, pg, depth):
        for a, b in zip(s1, s2):
            if not lang.has_loop(a):
                V = enc_stmt(a, V, 0)
                W = enc_stmt(b, W, 0)
            elif isinstance(a, ast.While):
                V, W = self.loop(a, b, V, W, pg, depth)
            elif isinstance(a, ast.If):
                V, W = self.branch(a, b, V, W, pg, depth)
            else:
                raise Unsupported(type(a).__name__)
        return V, W

    def branch(self, a, b, V, W, pg, depth):
        c1, b1 = enc(a.test, V)
        c2, b2 = enc(b.test, W)
        V, W = crash(V, b1), crash(W, b2)
        act1, act2 = active(V), active(W)
        self.goal(pg, z3.And(act1 == act2, z3.Implies(act1, c1 == c2)), f'branch L{a.lineno}')
        Vt, Wt = self.run(a.body, b.body, V, W, z3.And(pg, act1, act2, c1, c2), depth)
        Ve, We = self.run(a.orelse, b.orelse, V, W, z3.And(pg, act1, act2, z3.Not(c1), z3.Not(c2)), depth)
        return merge(act1, merge(c1, Vt, Ve), V), merge(act2, merge(c2, Wt, We), W)

    def iterate(self, loop, S, pg):
        g, S2 = guard(loop, S)
        S3 = dict(S2)
        S3['__cut'] = z3.BoolVal(False)
        S3 = enc_block(loop.body, S3, self.k)
        self.goal(pg, z3.Not(z3.And(g, S3['__cut'])), f'bound L{loop.lineno}')
        S3['__cut'] = S2['__cut']
        return merge(g, S3, S2)

    def loop(self, a, b, V, W, pg, depth):
        lid = f'L{a.lineno}'
        if lid in self.loops:
            raise Unsupported('two loops on one line')
        h1, h2, tail = self.align.get(lid, (0, 0, 0))
        skip = z3.Not(z3.Or(active(V), active(W)))  # neither side reaches the loop
        pgl = z3.And(pg, z3.Not(skip))
        V0, W0 = V, W
        for _ in range(h1):
            V0 = self.iterate(a, V0, pgl)
        for _ in range(h2):
            W0 = self.iterate(b, W0, pgl)
        mod = sorted(lang.assigned(a) | lang.assigned(b)) + sorted(lang.written_arrays(a) | lang.written_arrays(b))
        if lang.may_crash(a) or lang.may_crash(b):
            mod.append('__err')
        if lang.has_return(a):
            mod += ['__done', '__ret']
        info = LoopInfo(lid, a.lineno, mod, depth, a.test, b.test)
        self.loops[lid] = info
        self.backend.declare(info, V0, W0)

        self.oblig(pgl, lid, V0, W0)
        H1, H2 = self.havoc(V0, mod, lid, 'o'), self.havoc(W0, mod, lid, 'm')
        self.assume(pgl, self.backend.inv(lid, H1, H2))
        g1, H1 = guard(a, H1)
        g2, H2 = guard(b, H2)
        both = z3.And(g1, g2)
        pgb = z3.And(pgl, both)
        B1, B2 = self.run(a.body, b.body, H1, H2, pgb, depth + 1)
        self.oblig(pgb, lid, B1, B2)

        # exit: from here on, the havocked state is one where the product loop has stopped
        self.assume(pgl, z3.Not(both))
        pge = z3.And(pgl, z3.Not(both))
        X1, X2 = H1, H2
        if tail:
            for _ in range(tail):
                X1 = self.iterate(a, X1, pge)
                X2 = self.iterate(b, X2, pge)
            f1, X1 = guard(a, X1)
            f2, X2 = guard(b, X2)
            self.goal(pge, z3.And(z3.Not(f1), z3.Not(f2)), f'tail {lid}')
        else:
            self.goal(pge, g1 == g2, f'sync {lid}')
        return merge(skip, V, X1), merge(skip, W, X2)

    # -- sequential composition (baseline): run the original to the end, then the mutant --
    @staticmethod
    def _put(side, V, W, S):
        return (S, W) if side == 'o' else (V, S)

    def single(self, stmts, side, V, W, pg):
        """Sequential baseline: run one program while the other one's state stays fixed (no exit goal)."""
        for s in stmts:
            S = V if side == 'o' else W
            if not lang.has_loop(s):
                S = enc_stmt(s, S, 0)
            elif isinstance(s, ast.While):
                S = self.loop1(s, side, V, W, pg)
            elif isinstance(s, ast.If):
                c, bad = enc(s.test, S)
                S = crash(S, bad)
                act = active(S)
                Vt, Wt = self.single(s.body, side, *self._put(side, V, W, S), z3.And(pg, act, c))
                Ve, We = self.single(s.orelse, side, *self._put(side, V, W, S), z3.And(pg, act, z3.Not(c)))
                St, Se = (Vt, Ve) if side == 'o' else (Wt, We)
                S = merge(act, merge(c, St, Se), S)
            else:
                raise Unsupported(type(s).__name__)
            V, W = self._put(side, V, W, S)
        return V, W

    def loop1(self, a, side, V, W, pg):
        lid = f'L{a.lineno}{side}'
        S = V if side == 'o' else W
        skip = z3.Not(active(S))
        pgl = z3.And(pg, active(S))
        mod = sorted(lang.assigned(a)) + sorted(lang.written_arrays(a))
        if lang.may_crash(a):
            mod.append('__err')
        if lang.has_return(a):
            mod += ['__done', '__ret']
        info = LoopInfo(lid, a.lineno, mod, 0, a.test, a.test)
        self.loops[lid] = info
        self.backend.declare(info, V, W)
        self.oblig(pgl, lid, V, W)
        H = self.havoc(S, mod, lid, side)
        self.assume(pgl, self.backend.inv(lid, *self._put(side, V, W, H)))
        g, H = guard(a, H)
        Vb, Wb = self.single(a.body, side, *self._put(side, V, W, H), z3.And(pgl, g))
        self.oblig(z3.And(pgl, g), lid, Vb, Wb)
        self.assume(pgl, z3.Not(g))
        return merge(skip, S, H)

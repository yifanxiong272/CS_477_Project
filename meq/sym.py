"""Z3 encoding of program states and loop-free code.

A state maps variables to Z3 terms, plus the flags __err (crashed), __done (returned), __ret and
__cut (an unrolling ran out). A statement only has an effect while the state is still active.
"""
import ast

import z3

from .lang import assigned

FLAGS = ('__err', '__done', '__ret', '__cut')


def fdiv(a, b):
    """Python floor division for b != 0."""
    return z3.If(b > 0, a / b, (-a) / (-b))


def enc(e, st):
    """Returns (value, crash condition)."""
    if isinstance(e, ast.Name):
        return st[e.id], z3.BoolVal(False)
    if isinstance(e, ast.Constant):
        return z3.IntVal(int(e.value)), z3.BoolVal(False)
    if isinstance(e, ast.UnaryOp):
        t, b = enc(e.operand, st)
        return (-t if isinstance(e.op, ast.USub) else z3.Not(t)), b
    if isinstance(e, ast.BinOp):
        x, b1 = enc(e.left, st)
        y, b2 = enc(e.right, st)
        bad = z3.Or(b1, b2)
        if isinstance(e.op, ast.Add):
            return x + y, bad
        if isinstance(e.op, ast.Sub):
            return x - y, bad
        if isinstance(e.op, ast.Mult):
            return x * y, bad
        q = fdiv(x, y)
        return (q if isinstance(e.op, ast.FloorDiv) else x - y * q), z3.Or(bad, y == 0)
    if isinstance(e, ast.Compare):
        x, b1 = enc(e.left, st)
        y, b2 = enc(e.comparators[0], st)
        op = type(e.ops[0])
        t = {ast.Lt: x < y, ast.LtE: x <= y, ast.Gt: x > y, ast.GtE: x >= y, ast.Eq: x == y, ast.NotEq: x != y}[op]
        return t, z3.Or(b1, b2)
    if isinstance(e, ast.BoolOp):
        t, b = enc(e.values[0], st)
        for v in e.values[1:]:
            t2, b2 = enc(v, st)
            if isinstance(e.op, ast.And):
                b = z3.Or(b, z3.And(t, b2))
                t = z3.And(t, t2)
            else:
                b = z3.Or(b, z3.And(z3.Not(t), b2))
                t = z3.Or(t, t2)
        return t, b
    if isinstance(e, ast.Subscript):
        arr = e.value.id
        i, b = enc(e.slice, st)
        return z3.Select(st[arr], i), z3.Or(b, i < 0, i >= st['__len_' + arr])
    raise ValueError(ast.dump(e))


def active(st):
    return z3.And(z3.Not(st['__done']), z3.Not(st['__err']))


def crash(st, bad):
    st = dict(st)
    st['__err'] = z3.Or(st['__err'], z3.And(active(st), bad))
    return st


def merge(c, a, b):
    return {x: (a[x] if a[x] is b[x] else z3.If(c, a[x], b[x])) for x in a}


def guard(loop, st):
    c, bad = enc(loop.test, st)
    st2 = crash(st, bad)
    return z3.And(c, active(st2)), st2


def enc_block(stmts, st, k):
    for s in stmts:
        st = enc_stmt(s, st, k)
    return st


def enc_stmt(s, st, k):
    """Loops get unrolled k times (__cut is set if that isn't enough)."""
    ac = active(st)
    st = dict(st)
    if isinstance(s, ast.AugAssign):
        tgt = s.target
        load = ast.Name(tgt.id) if isinstance(tgt, ast.Name) else tgt
        s = ast.Assign(targets=[tgt], value=ast.BinOp(load, s.op, s.value))
    if isinstance(s, ast.Assign):
        tgt = s.targets[0]
        t, b = enc(s.value, st)
        if isinstance(tgt, ast.Name):
            st[tgt.id] = z3.If(ac, t, st[tgt.id])
        else:
            arr = tgt.value.id
            i, bi = enc(tgt.slice, st)
            b = z3.Or(b, bi, i < 0, i >= st['__len_' + arr])
            st[arr] = z3.If(z3.And(ac, z3.Not(b)), z3.Store(st[arr], i, t), st[arr])
        st['__err'] = z3.Or(st['__err'], z3.And(ac, b))
        return st
    if isinstance(s, ast.Return):
        t, b = enc(s.value, st)
        st['__ret'] = z3.If(ac, t, st['__ret'])
        st['__err'] = z3.Or(st['__err'], z3.And(ac, b))
        st['__done'] = z3.Or(st['__done'], z3.And(ac, z3.Not(b)))
        return st
    if isinstance(s, ast.If):
        c, b = enc(s.test, st)
        st['__err'] = z3.Or(st['__err'], z3.And(ac, b))
        return merge(c, enc_block(s.body, st, k), enc_block(s.orelse, st, k))
    if isinstance(s, ast.While):
        return unroll(s, st, k, k)
    if isinstance(s, (ast.Pass, ast.Expr)):
        return st
    raise ValueError(ast.dump(s))


def unroll(loop, st, left, k):
    go, st = guard(loop, st)
    if left == 0:
        st = dict(st)
        st['__cut'] = z3.Or(st['__cut'], go)
        return st
    return merge(go, unroll(loop, enc_block(loop.body, st, k), left - 1, k), st)


def init_state(orig, mut):
    st = {'__err': z3.BoolVal(False), '__done': z3.BoolVal(False), '__cut': z3.BoolVal(False),
          '__ret': z3.IntVal(0)}
    syms = {}
    for p in orig.params:
        if p in orig.arrays:
            syms[p] = z3.Array('in_' + p, z3.IntSort(), z3.IntSort())
        else:
            syms[p] = z3.Int('in_' + p)
        st[p] = syms[p]
    for x in sorted(assigned(orig.tree) | assigned(mut.tree)):
        st.setdefault(x, z3.IntVal(0))
    for a, n in orig.arrays.items():
        st['__len_' + a] = syms[n]
    return st, syms


def pre_term(prog, syms, use_sorted=True):
    cs = []
    if prog.pre:
        t, _ = enc(ast.parse(prog.pre, mode='eval').body, dict(syms))
        cs.append(t)
    for a, n in prog.arrays.items():
        cs.append(syms[n] >= 0)
        if use_sorted and a in prog.sorted:
            i, j = z3.Ints('qi qj')
            cs.append(z3.ForAll([i, j], z3.Implies(z3.And(0 <= i, i <= j, j < syms[n]),
                                                   z3.Select(syms[a], i) <= z3.Select(syms[a], j))))
    return z3.And(cs) if cs else z3.BoolVal(True)


def same_outcome(s, m, arrays):
    """Same observable outcome: crash, return value and final arrays."""
    ok = [s['__done'] == m['__done'], z3.Implies(s['__done'], s['__ret'] == m['__ret'])]
    ok += [s[a] == m[a] for a in arrays]
    return z3.And(s['__err'] == m['__err'], z3.Implies(z3.Not(s['__err']), z3.And(ok)))

"""TCE baseline: compile both programs to C with clang -O2 and compare the assembly.

Not exact (C has undefined behaviour and overflow where we have crashes and big ints), but that
is how TCE is normally used, and random testing would catch a wrong answer.
"""
import ast
import subprocess

C_HDR = '''static inline long fdiv(long a,long b){long q=a/b;return ((a%b!=0)&&((a<0)!=(b<0)))?q-1:q;}
static inline long fmod_(long a,long b){long r=a%b;return (r!=0&&((r<0)!=(b<0)))?r+b:r;}
'''
OPS = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*'}
CMPS = {ast.Lt: '<', ast.LtE: '<=', ast.Gt: '>', ast.GtE: '>=', ast.Eq: '==', ast.NotEq: '!='}


def c_expr(e):
    if isinstance(e, ast.Name):
        return e.id
    if isinstance(e, ast.Constant):
        return f'{int(e.value)}L'
    if isinstance(e, ast.UnaryOp):
        return f'(-{c_expr(e.operand)})' if isinstance(e.op, ast.USub) else f'(!{c_expr(e.operand)})'
    if isinstance(e, ast.BinOp):
        x, y = c_expr(e.left), c_expr(e.right)
        if isinstance(e.op, ast.FloorDiv):
            return f'fdiv({x},{y})'
        if isinstance(e.op, ast.Mod):
            return f'fmod_({x},{y})'
        return f'({x}{OPS[type(e.op)]}{y})'
    if isinstance(e, ast.Compare):
        return f'({c_expr(e.left)}{CMPS[type(e.ops[0])]}{c_expr(e.comparators[0])})'
    if isinstance(e, ast.BoolOp):
        return '(' + ('&&' if isinstance(e.op, ast.And) else '||').join(c_expr(v) for v in e.values) + ')'
    if isinstance(e, ast.Subscript):
        return f'{e.value.id}[{c_expr(e.slice)}]'
    raise ValueError(ast.dump(e))


def c_stmt(s):
    if isinstance(s, ast.AugAssign):
        load = ast.Name(s.target.id) if isinstance(s.target, ast.Name) else s.target
        s = ast.Assign(targets=[s.target], value=ast.BinOp(load, s.op, s.value))
    if isinstance(s, ast.Assign):
        t = s.targets[0]
        lhs = t.id if isinstance(t, ast.Name) else c_expr(t)
        return f'{lhs}={c_expr(s.value)};'
    if isinstance(s, ast.Return):
        return f'return {c_expr(s.value)};'
    if isinstance(s, ast.If):
        return f'if({c_expr(s.test)}){{{"".join(map(c_stmt, s.body))}}}else{{{"".join(map(c_stmt, s.orelse))}}}'
    if isinstance(s, ast.While):
        return f'while({c_expr(s.test)}){{{"".join(map(c_stmt, s.body))}}}'
    if isinstance(s, ast.Pass):
        return ';'
    raise ValueError(ast.dump(s))


def c_source(prog):
    from .lang import assigned
    ps = prog.params
    sig = ','.join(f'long *{p}' if p in prog.arrays else f'long {p}' for p in ps)
    locs = sorted(assigned(prog.tree) - set(ps))
    decl = f'long {",".join(x + "=0" for x in locs)};' if locs else ''
    return f'{C_HDR}long f({sig}){{{decl}{"".join(map(c_stmt, prog.fn.body))}return 0;}}\n'


def asm(prog):
    src = c_source(prog)
    p = subprocess.run(['clang', '-O2', '-S', '-x', 'c', '-', '-o', '-', '-w'], input=src,
                       capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr + src)
    return '\n'.join(l for l in p.stdout.splitlines()
                     if not l.strip().startswith(('.', ';')) or l.strip().endswith(':'))


def tce(orig, mut):
    return asm(orig) == asm(mut)

"""The input language: one Python function with ints, arrays and while loops.

Header comments:  # pre: n >= 0    # array: a[n]    # sorted: a
Anything outside the small subset we support is rejected by the static check.
"""
import ast
import copy
import os
import re
from dataclasses import dataclass, field

CMP_OPS = (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)
ARITH_OPS = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)


class LangError(Exception):
    pass


@dataclass
class Program:
    name: str
    src: str
    pre: str | None = None
    arrays: dict = field(default_factory=dict)  # array parameter -> length parameter
    sorted: tuple = ()
    tree: ast.Module | None = None

    def __post_init__(self):
        if self.tree is None:
            self.tree = ast.parse(self.src)
            check(self)

    @property
    def fn(self):
        return self.tree.body[0]

    @property
    def params(self):
        return [a.arg for a in self.fn.args.args]

    @property
    def int_params(self):
        return [p for p in self.params if p not in self.arrays]

    def with_tree(self, tree):
        return Program(self.name, self.src, self.pre, dict(self.arrays), tuple(self.sorted), tree)


def load(path):
    src = open(path).read()
    pre, arrays, srt = [], {}, []
    for line in src.splitlines():
        m = re.match(r'^#\s*(pre|array|sorted)\s*:\s*(.*?)\s*$', line)
        if not m:
            continue
        key, val = m.groups()
        if key == 'pre':
            pre.append(f'({val})')
        elif key == 'array':
            for part in val.split(','):
                am = re.fullmatch(r'\s*(\w+)\s*\[\s*(\w+)\s*\]\s*', part)
                if not am:
                    raise LangError(f'{path}: bad array header {part!r}')
                arrays[am.group(1)] = am.group(2)
        else:
            srt += [x.strip() for x in val.split(',') if x.strip()]
    name = os.path.splitext(os.path.basename(path))[0]
    return Program(name, src, ' and '.join(pre) or None, arrays, tuple(srt))


def load_dir(*paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += [load(os.path.join(p, f)) for f in sorted(os.listdir(p)) if f.endswith('.py')]
        else:
            out.append(load(p))
    return out


# --- static checks ---
def check(prog):
    t = prog.tree
    if len(t.body) != 1 or not isinstance(t.body[0], ast.FunctionDef):
        raise LangError(f'{prog.name}: expected exactly one function')
    fn = t.body[0]
    a = fn.args
    if a.vararg or a.kwarg or a.kwonlyargs or a.defaults or a.posonlyargs:
        raise LangError(f'{prog.name}: only plain positional parameters')
    ps = prog.params
    for arr, ln in prog.arrays.items():
        if arr not in ps or ln not in ps:
            raise LangError(f'{prog.name}: array header names unknown parameter')
    for s in prog.sorted:
        if s not in prog.arrays:
            raise LangError(f'{prog.name}: sorted names a non-array')
    defined = set(prog.int_params)
    _block(prog, fn.body, defined)


def _block(prog, stmts, d):
    for s in stmts:
        d = _stmt(prog, s, d)
    return d


def _stmt(prog, s, d):
    arrays = prog.arrays
    if isinstance(s, (ast.Assign, ast.AugAssign)):
        if isinstance(s, ast.Assign):
            if len(s.targets) != 1:
                raise LangError(f'{prog.name}: one assignment target only')
            tgt = s.targets[0]
        else:
            tgt = s.target
            if not isinstance(s.op, ARITH_OPS):
                raise LangError(f'{prog.name}: bad augmented operator')
        _expr(prog, s.value, d, 'int')
        if isinstance(tgt, ast.Name):
            if tgt.id in arrays:
                raise LangError(f'{prog.name}: cannot assign a whole array')
            if isinstance(s, ast.AugAssign) and tgt.id not in d:
                raise LangError(f'{prog.name}: {tgt.id} read before assignment')
            return d | {tgt.id}
        if isinstance(tgt, ast.Subscript):
            _expr(prog, tgt, d, 'int')
            return d
        raise LangError(f'{prog.name}: bad assignment target')
    if isinstance(s, ast.If):
        _expr(prog, s.test, d, 'bool')
        return _block(prog, s.body, d) & _block(prog, s.orelse, d)
    if isinstance(s, ast.While):
        if s.orelse:
            raise LangError(f'{prog.name}: while/else not supported')
        _expr(prog, s.test, d, 'bool')
        _block(prog, s.body, d)
        return d
    if isinstance(s, ast.Return):
        if s.value is None:
            raise LangError(f'{prog.name}: return needs a value')
        _expr(prog, s.value, d, 'int')
        return d
    if isinstance(s, ast.Pass):
        return d
    raise LangError(f'{prog.name}: unsupported statement {type(s).__name__}')


def _expr(prog, e, d, want):
    got = _type(prog, e, d)
    if got != want:
        raise LangError(f'{prog.name}: expected {want} expression, got {ast.unparse(e)}')


def _type(prog, e, d):
    if isinstance(e, ast.Name):
        if e.id in prog.arrays:
            raise LangError(f'{prog.name}: array {e.id} used without index')
        if e.id not in d:
            raise LangError(f'{prog.name}: {e.id} may be read before assignment')
        return 'int'
    if isinstance(e, ast.Constant):
        if type(e.value) is not int:
            raise LangError(f'{prog.name}: only integer constants')
        return 'int'
    if isinstance(e, ast.UnaryOp):
        if isinstance(e.op, ast.USub):
            _expr(prog, e.operand, d, 'int')
            return 'int'
        if isinstance(e.op, ast.Not):
            _expr(prog, e.operand, d, 'bool')
            return 'bool'
    if isinstance(e, ast.BinOp) and isinstance(e.op, ARITH_OPS):
        _expr(prog, e.left, d, 'int')
        _expr(prog, e.right, d, 'int')
        return 'int'
    if isinstance(e, ast.Compare) and len(e.ops) == 1 and isinstance(e.ops[0], CMP_OPS):
        _expr(prog, e.left, d, 'int')
        _expr(prog, e.comparators[0], d, 'int')
        return 'bool'
    if isinstance(e, ast.BoolOp):
        for v in e.values:
            _expr(prog, v, d, 'bool')
        return 'bool'
    if isinstance(e, ast.Subscript):
        if not (isinstance(e.value, ast.Name) and e.value.id in prog.arrays):
            raise LangError(f'{prog.name}: only array parameters can be indexed')
        _expr(prog, e.slice, d, 'int')
        return 'int'
    raise LangError(f'{prog.name}: unsupported expression {ast.unparse(e)}')


# --- helpers ---
def assigned(node):
    out = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.Assign, ast.AugAssign)):
            t = n.targets[0] if isinstance(n, ast.Assign) else n.target
            if isinstance(t, ast.Name):
                out.add(t.id)
    return out


def written_arrays(node):
    out = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.Assign, ast.AugAssign)):
            t = n.targets[0] if isinstance(n, ast.Assign) else n.target
            if isinstance(t, ast.Subscript):
                out.add(t.value.id)
    return out


def has_loop(node):
    return any(isinstance(n, ast.While) for n in ast.walk(node))


def has_return(node):
    return any(isinstance(n, ast.Return) for n in ast.walk(node))


def may_crash(node):
    return any(isinstance(n, ast.Subscript) or (isinstance(n, ast.BinOp) and isinstance(n.op, (ast.FloorDiv, ast.Mod)))
               for n in ast.walk(node))


def loops(node):
    return [n for n in ast.walk(node) if isinstance(n, ast.While)]


def nested(prog):
    return any(has_loop(ast.Module(body=w.body, type_ignores=[])) for w in loops(prog.tree))


def int_constants(node):
    return sorted({n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and type(n.value) is int})


def conditions(node):
    return [n for n in ast.walk(node) if isinstance(n, ast.Compare)]


def same_shape(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(same_shape(x, y) for x, y in zip(a, b))
    if isinstance(a, ast.If):
        return same_shape(a.body, b.body) and same_shape(a.orelse, b.orelse)
    if isinstance(a, ast.While):
        return same_shape(a.body, b.body)
    return True


def clone(prog):
    return prog.with_tree(copy.deepcopy(prog.tree))

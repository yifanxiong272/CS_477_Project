"""First-order mutants: each one changes exactly one expression (ROR, AOR, and/or, constant +-1, unary minus)."""
import ast
import copy
from dataclasses import dataclass

from .lang import Program

CMP = [ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq]
BIN = {ast.Add: [ast.Sub], ast.Sub: [ast.Add], ast.Mult: [ast.Add], ast.FloorDiv: [ast.Mult], ast.Mod: [ast.FloorDiv]}


@dataclass
class Mutant:
    index: int
    desc: str
    prog: Program
    orig_node: ast.AST  # the changed expression in the original tree
    mut_node: ast.AST   # the expression that replaces it in the mutant tree


def mutants(prog):
    base = prog.tree
    nodes = list(ast.walk(base))
    out = []

    def fresh(i):
        t = copy.deepcopy(base)
        return t, list(ast.walk(t))[i]

    def add(desc, t, i, m):
        out.append(Mutant(len(out), desc, prog.with_tree(t), nodes[i], m))

    for i, n in enumerate(nodes):
        ln = getattr(n, 'lineno', 0)
        if isinstance(n, ast.Compare):
            for op in CMP:
                if not isinstance(n.ops[0], op):
                    t, m = fresh(i)
                    m.ops[0] = op()
                    add(f'L{ln} cmp {type(n.ops[0]).__name__}->{op.__name__}', t, i, m)
        elif isinstance(n, ast.BinOp) and type(n.op) in BIN:
            for op in BIN[type(n.op)]:
                t, m = fresh(i)
                m.op = op()
                add(f'L{ln} bin {type(n.op).__name__}->{op.__name__}', t, i, m)
        elif isinstance(n, ast.BoolOp):
            t, m = fresh(i)
            m.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
            add(f'L{ln} bool', t, i, m)
        elif isinstance(n, ast.Constant) and type(n.value) is int:
            for d in (1, -1):
                t, m = fresh(i)
                m.value = n.value + d
                add(f'L{ln} const {n.value}->{n.value + d}', t, i, m)
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and not isinstance(n.operand, ast.Constant):
            t, m = fresh(i)
            _replace(t, m, m.operand)
            add(f'L{ln} neg-del', t, i, m.operand)
    return out


def _replace(tree, old, new):
    for parent in ast.walk(tree):
        for f, v in ast.iter_fields(parent):
            if v is old:
                setattr(parent, f, new)
            elif isinstance(v, list):
                for j, x in enumerate(v):
                    if x is old:
                        v[j] = new

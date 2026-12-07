"""Run the programs for real, plus random differential testing."""
import ast
import copy
import random

# give up after this many loop iterations, or once an integer gets this big
FUEL = 3000
MAX_BITS = 200000


class Bad(Exception):
    pass


class Fuel(Exception):
    pass


class Arr:
    def __init__(self, xs):
        self.xs = list(xs)

    def _check(self, i):
        if not 0 <= i < len(self.xs):
            raise Bad()

    def __getitem__(self, i):
        self._check(i)
        return self.xs[i]

    def __setitem__(self, i, v):
        self._check(i)
        self.xs[i] = v


def _instrument(tree):
    t = copy.deepcopy(tree)
    for parent in ast.walk(t):
        for field in ('body', 'orelse'):
            stmts = getattr(parent, field, None)
            if not isinstance(stmts, list):
                continue
            out = []
            for s in stmts:
                if isinstance(s, ast.While):
                    out.append(ast.parse(f'__enter({s.lineno})').body[0])
                    s.body.insert(0, ast.parse(f'__tick({s.lineno}, locals())').body[0])
                out.append(s)
            setattr(parent, field, out)
    ast.fix_missing_locations(t)
    return t


def runner(prog):
    """Returns run(args) -> outcome. After a run, run.counts has the iteration counts of each loop."""
    env, state = {}, {'c': 0}

    def enter(line):
        run.counts.setdefault(line, []).append(0)

    def tick(line, loc):
        state['c'] += 1
        if state['c'] > FUEL:
            raise Fuel()
        for v in loc.values():
            if type(v) is int and v.bit_length() > MAX_BITS:
                raise Fuel()
        run.counts[line][-1] += 1

    env['__enter'], env['__tick'] = enter, tick
    exec(compile(_instrument(prog.tree), prog.name, 'exec'), env)
    f = env[prog.fn.name]
    arr_pos = [i for i, p in enumerate(prog.params) if p in prog.arrays]

    def run(args):
        state['c'] = 0
        run.counts = {}
        real = list(args)
        for i in arr_pos:
            real[i] = Arr(args[i])
        try:
            r = f(*real)
            return ('ret', r, tuple(tuple(real[i].xs) for i in arr_pos))
        except (Bad, ZeroDivisionError, OverflowError):
            return ('err',)
        except Fuel:
            return ('hang',)
    run.counts = {}
    return run


def gen_input(prog, rng, wide):
    r = 60 if wide else 8
    ps = prog.params
    for _ in range(100000):
        lens = {prog.arrays[a]: rng.randint(0, 8 if wide else 6) for a in ps if a in prog.arrays}
        env, args = {}, []
        for p in ps:
            if p in prog.arrays:
                xs = [rng.randint(-4, 4) for _ in range(lens[prog.arrays[p]])]
                if p in prog.sorted:
                    xs.sort()
                args.append(xs)
            elif p in lens:
                args.append(lens[p])
                env[p] = lens[p]
            else:
                v = rng.randint(-r, r)
                args.append(v)
                env[p] = v
        if prog.pre is None or eval(prog.pre, {}, env):
            return args
    raise RuntimeError(f'{prog.name}: precondition too hard to sample')


def differ(orig, mut, seed, trials=2500, iterations=None):
    """Random testing. If `iterations` is given, the loop counts of all runs go there too (used later to pick alignments)."""
    rng = random.Random(seed)
    ro, rm = runner(orig), runner(mut)
    for t in range(trials):
        args = gen_input(orig, rng, t % 2 == 1)
        if ro(args) != rm(args):
            return args
        if iterations is not None:
            iterations.add(ro.counts, rm.counts)
    return None

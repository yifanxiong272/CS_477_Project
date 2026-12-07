"""Print all summary tables and numbers from the raw results.

    python -m meq.tables results
"""
import ast
import json
import os
import statistics
import sys
from collections import Counter

from . import concrete, lang
from .houdini import FAMILIES, Houdini
from .mutate import mutants
from .pipeline import load_results
from .product import VC, Unsupported

SETS = ('basic', 'extended')


def killed_by_bmc(r):
    return r['bmc'] == 'sat' and r['bmc_valid']


def possibly_equivalent(r):
    return not r['killed'] and not killed_by_bmc(r) and not r.get('wide')


def proved_by_any(r):
    return r['tce'] or r['houdini']['status'] == 'proved' or r['spacer']['status'] == 'proved'


def pct(a, b):
    return f'{100 * a / b:.0f}%' if b else '-'


def p90(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(0.9 * (len(xs) - 1))))]


def variable_divisor(prog):
    return any(isinstance(n, ast.BinOp) and isinstance(n.op, (ast.FloorDiv, ast.Mod))
               and not isinstance(n.right, ast.Constant) for n in ast.walk(prog.tree))


def candidate_counts(data):
    out = []
    for s, (R, bench) in data.items():
        for r in R:
            if not possibly_equivalent(r) or not r['loops']:
                continue
            prog = lang.load(os.path.join(bench, r['fn'] + '.py'))
            b = Houdini(mutants(prog)[r['i']])
            try:
                VC(prog, b.mutant.prog, b)
            except Unsupported:
                continue
            out += [len(c) for c in b.cands.values()]
    return out


def row(cells, widths):
    return '  '.join(str(c).rjust(w) if i else str(c).ljust(w) for i, (c, w) in enumerate(zip(cells, widths)))


def main(argv=None):
    d = (argv or sys.argv[1:] or ['results'])[0]
    data = {s: load_results(os.path.join(d, s + '.json')) for s in SETS}
    seq = {(r['set'], r['fn'], r['i']): r for r in json.load(open(os.path.join(d, 'sequential.json')))['results']}
    seq_ok = lambda s, r, tool: seq.get((s, r['fn'], r['i']), {}).get(tool) == 'proved'

    print('Table: benchmarks')
    w = (9, 9, 7, 7, 9, 5, 5, 9)
    print(row(('set', 'functions', 'mutants', 'killed', 'survivors', 'BMC', 'wide', 'possibly'), w))
    tot = Counter()
    for s, (R, _) in data.items():
        S = [r for r in R if not r['killed']]
        c = dict(functions=len({r['fn'] for r in R}), mutants=len(R), killed=len(R) - len(S), survivors=len(S),
                 bmc=sum(map(killed_by_bmc, S)), wide=sum(bool(r.get('wide')) for r in S),
                 possibly=sum(map(possibly_equivalent, R)))
        tot.update(c)
        print(row((s, *c.values()), w))
    print(row(('total', *[tot[k] for k in c]), w))

    print('\nTable: possibly equivalent mutants proved')
    w = (9, 8, 4, 9, 9, 9, 9, 7, 7, 9)
    print(row(('set', 'possibly', 'TCE', 'H lock', 'H align', 'S lock', 'S align', 'seq S', 'seq H', 'undecided'), w))
    tot = Counter()
    for s, (R, _) in data.items():
        O = [r for r in R if possibly_equivalent(r)]
        c = dict(possibly=len(O), tce=sum(r['tce'] for r in O),
                 hl=sum(r['houdini']['status'] == 'proved' and not r['houdini']['align'] for r in O),
                 ha=sum(r['houdini']['status'] == 'proved' for r in O),
                 sl=sum(r['spacer']['status'] == 'proved' and not r['spacer']['align'] for r in O),
                 sa=sum(r['spacer']['status'] == 'proved' for r in O),
                 seqs=sum(seq_ok(s, r, 'spacer') for r in O), seqh=sum(seq_ok(s, r, 'houdini') for r in O),
                 undecided=sum(not proved_by_any(r) for r in O))
        tot.update(c)
        print(row((s, *c.values()), w))
    print(row(('total', *[tot[k] for k in c]), w))
    n = tot['possibly']
    print(f'Houdini {pct(tot["ha"], n)}, Spacer {pct(tot["sa"], n)}, TCE {pct(tot["tce"], n)}')

    O = [(s, r) for s, (R, _) in data.items() for r in R if possibly_equivalent(r)]
    H = [(s, r) for s, r in O if r['houdini']['status'] == 'proved']
    print('\nOverlap: Houdini only', sum(r['spacer']['status'] != 'proved' for _, r in H),
          '| Spacer only', [f'{r["fn"]}#{r["i"]}' for _, r in O if r['spacer']['status'] == 'proved' and r['houdini']['status'] != 'proved'],
          '| TCE only', [f'{r["fn"]}#{r["i"]}' for _, r in O if r['tce'] and r['houdini']['status'] != 'proved'])
    groups = Counter()
    for s, r in H:
        if r['spacer']['status'] != 'proved':
            prog = lang.load(os.path.join(data[s][1], r['fn'] + '.py'))
            if variable_divisor(prog):
                groups['variable divisor'] += 1
            elif r['houdini']['align']:
                groups['needs alignment'] += 1
            else:
                groups['lockstep suffices' + (', mutant uses !=' if '->NotEq' in r['desc'] else '')] += 1
    print('Proved by Houdini, missed by Spacer:', dict(groups))
    off = [r for _, r in O if r['spacer']['status'] == 'proved' and r['spacer']['align']]
    sync = [r for r in off if r['iters'] and all(v == 'sync' for v in r['iters'].values())]
    print(f'Spacer proofs with an offset: {len(off)}, on loops that always run in lockstep: {len(sync)}'
          f' (lockstep attempt {dict(Counter(r["spacer"]["first"] for r in sync))},'
          f' Houdini proves {sum(r["houdini"]["status"] == "proved" and not r["houdini"]["align"] for r in sync)}'
          f' of them in plain lockstep)')
    print('Sequential baseline proves exactly the loop-free mutants:',
          all((seq_ok(s, r, 'spacer') or seq_ok(s, r, 'houdini')) == (r['loops'] == 0) for s, r in O),
          f'({sum(r["loops"] == 0 for _, r in O)} loop-free)')

    print('\nNon-equivalent survivors: BMC', dict(Counter(r['fn'] for s, (R, _) in data.items() for r in R
                                                    if not r['killed'] and killed_by_bmc(r))),
          '| wide search', dict(Counter(r['fn'] for s, (R, _) in data.items() for r in R if not r['killed'] and r.get('wide'))))

    K = [(s, r) for s, (R, _) in data.items() for r in R if r['killed']]
    print('\nCross-checks on', len(K), 'killed mutants: proofs by Houdini',
          sum(r['houdini']['status'] == 'proved' for _, r in K), 'Spacer', sum(r['spacer']['status'] == 'proved' for _, r in K),
          'TCE', sum(r['tce'] for _, r in K), '| BMC witnesses that do not replay',
          sum(r['bmc'] == 'sat' and not r['bmc_valid'] for s, (R, _) in data.items() for r in R))
    concrete.FUEL = 2_000_000
    seqk = Counter()
    for s, r in K:
        if seq_ok(s, r, 'spacer') or seq_ok(s, r, 'houdini'):
            prog = lang.load(os.path.join(data[s][1], r['fn'] + '.py'))
            m = mutants(prog)[r['i']]
            outs = (concrete.runner(prog)(r['witness']), concrete.runner(m.prog)(r['witness']))
            seqk['mutant or original runs past 2,000,000 iterations' if ('hang',) in outs else 'terminating difference'] += 1
    concrete.FUEL = 3000
    print('Sequential baseline proofs on killed mutants:', dict(seqk))
    inv = [r for r in seq.values() if r.get('spacer') == 'invalid']
    print('Spacer models rejected by the clause check (sequential):', len(inv), 'of which on killed mutants',
          sum(not r['full'] for r in inv))
    st = json.load(open(os.path.join(d, 'stress.json')))
    print('Stress test:', len(st['results']), 'proved mutants x', st['trials'], 'inputs, differences',
          sum(r['differ'] is not None for r in st['results']), ', runs hitting the iteration limit',
          sum(r.get('hangs', 0) for r in st['results']))

    ht = [r['houdini']['time'] for _, r in H]
    sp = [r['spacer']['time'] for _, r in O if r['spacer']['status'] == 'proved']
    print(f'\nTime per proof: Houdini median {statistics.median(ht):.2f}s p90 {p90(ht):.1f}s max {max(ht):.1f}s'
          f' | Spacer median {statistics.median(sp):.2f}s p90 {p90(sp):.1f}s max {max(sp):.1f}s')
    und = [(s, r) for s, r in O if not proved_by_any(r)]
    print(f'Houdini time on undecided mutants: max {max((r["houdini"]["time"] for _, r in und), default=0):.1f}s')
    loops = [r for _, r in H if r['loops']]
    sizes = [r['houdini']['small'] for r in loops]
    print(f'Explanations (mutants with loops): {len(sizes)}, median {statistics.median(sizes)} facts,'
          f' {sum(x <= 5 for x in sizes)} with at most 5, max {max(sizes)}')
    for s, (R, _) in data.items():
        kept = [r['houdini']['kept'] for r in R if possibly_equivalent(r) and r['houdini']['status'] == 'proved' and r['loops']]
        print(f'  {s}: median size of the inductive subset before minimisation {statistics.median(kept)}')
    counts = sorted(candidate_counts(data))
    dec = statistics.quantiles(counts, n=10)
    print(f'Candidates per loop (possibly equivalent mutants, lockstep): {len(counts)} loops,'
          f' median {statistics.median(counts)}, 10th-90th percentile {dec[0]:.0f}-{dec[-1]:.0f},'
          f' range {counts[0]}-{counts[-1]}')

    print('\nTable: mutants by operator')
    names = {'cmp': 'relational operator', 'bin': 'arithmetic operator', 'bool': 'and/or swap',
             'const': 'constant +1/-1', 'neg-del': 'unary minus deletion'}
    w = (22, 8, 10, 9, 8, 10)
    print(row(('operator', 'mutants', 'survivors', 'possibly', 'Houdini', 'undecided'), w))
    allr = [r for R, _ in data.values() for r in R]
    for op, label in names.items():
        rs = [r for r in allr if r['desc'].split()[1] == op]
        po = [r for r in rs if possibly_equivalent(r)]
        print(row((label, len(rs), sum(not r['killed'] for r in rs), len(po),
                   sum(r['houdini']['status'] == 'proved' for r in po), sum(not proved_by_any(r) for r in po)), w))

    ab = json.load(open(os.path.join(d, 'ablation.json')))
    print('\nTable: proofs lost when one candidate family is removed')
    w = (8, *[10] * len(ab['proved']), 7)
    print(row(('family', *[f'{k}({v})' for k, v in ab['proved'].items()], 'total'), w))
    for f in FAMILIES:
        lost = [len(ab['lost'].get(f, {}).get(k, [])) for k in ab['proved']]
        print(row((f, *lost, sum(lost)), w))

    print('\nUndecided mutants')
    for s, r in und:
        print(f'  {r["fn"]}#{r["i"]} {r["desc"]}: stopped at {r["houdini"]["stop"]}, iterations {r.get("iters")}')


if __name__ == '__main__':
    main()

# Detecting Equivalent Mutants Using Local Reasoning

Given a program and a mutant, this tool either finds an input that tells them apart or proves
that they are equivalent and says why. The two programs run side by side, and Houdini picks a
loop invariant from simple facts about the two runs, such as `i == i'` or `m2' <= m1'`.

## Setup

Python 3.10+ and `clang` (used by the TCE baseline).

```sh
pip install -r requirements.txt
```

## Example

```
$ python -m meq.check bench/extended/second_max.py 18
second_max, L12 cmp Gt->GtE
  original:  if a[i] > m1:
  mutant:    if a[i] >= m1:

Random testing: no difference on 2500 inputs (0.0s).
Bounded model checking: no difference within 8 loop iterations (0.2s).
EQUIVALENT: proved, the two programs run in lockstep (0.3s).
Reason: these facts hold at the head of each loop in every iteration, and together they
imply that both programs stop at the same time with the same result (primed names belong
to the mutant):
  loop on line 11 of the original:
    i == i'
    m1 == m1'
    m2 == m2'
    crashed == crashed'
    m2' <= m1'
```

Leave out the number to list the mutants of a function, or pass `--mutant my_version.py` to
check your own variant. Programs are single Python functions over integers and arrays, with
optional header comments:

```python
# pre: n >= 2      precondition
# array: a[n]      a is an array of length n
# sorted: a        a is sorted
```

## Reproducing the results

```sh
scripts/run_all.sh              # reruns everything (about half an hour) and rewrites results/
python -m meq.tables results    # prints all summary tables and numbers from results/
```

`bench/` has the 85 benchmark functions and `results/` the raw record of every mutant. Counts
close to a time limit can differ slightly on another machine.

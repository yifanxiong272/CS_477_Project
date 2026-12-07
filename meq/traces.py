"""Pick alignment offsets from the loop counts we saw during random testing.

Same count every time: plain lockstep. Always off by the same d: try a head offset, then a tail
offset. Off by varying amounts, but at most 2: only a tail offset can work. More than that: no
alignment fits. This only decides what to try, the proof is still checked.
"""
import ast

MAX_OFFSET = 2


class Iterations:
    """Collects the iteration differences between the two programs over many runs."""

    def __init__(self):
        self.diffs, self.broken = {}, {}

    def add(self, co, cm):
        for line in set(co) | set(cm):
            a, b = co.get(line, []), cm.get(line, [])
            if len(a) != len(b):
                self.broken[line] = 'loop entered a different number of times'
            self.diffs.setdefault(line, set()).update(y - x for x, y in zip(a, b))

    def offsets(self, orig):
        """Per loop line: 'sync', ('const', d), ('bounded', D[, sign]), ('none', reason) or 'unseen'."""
        out = {}
        for w in ast.walk(orig.tree):
            if not isinstance(w, ast.While):
                continue
            line = w.lineno
            ds = self.diffs.get(line)
            if line in self.broken:
                out[line] = ('none', self.broken[line])
            elif not ds:
                out[line] = 'unseen'
            elif ds == {0}:
                out[line] = 'sync'
            elif len(ds) == 1 and abs(next(iter(ds))) <= MAX_OFFSET:
                out[line] = ('const', next(iter(ds)))
            elif max(map(abs, ds)) <= MAX_OFFSET:
                # ('bounded', D, sign): sign is +1 or -1 if one side never runs fewer iterations
                if min(ds) >= 0:
                    out[line] = ('bounded', max(ds), 1)
                elif max(ds) <= 0:
                    out[line] = ('bounded', -min(ds), -1)
                else:
                    out[line] = ('bounded', max(map(abs, ds)))
            else:
                out[line] = ('none', f'iteration difference ranges over {min(ds)}..{max(ds)}')
        return out


def to_json(info):
    return {str(k): list(v) if isinstance(v, tuple) else v for k, v in info.items()}


def from_json(d):
    return {int(k): tuple(v) if isinstance(v, list) else v for k, v in d.items()}


def alignments_from(info):
    """Offsets to try after lockstep. A head offset only makes sense if one side never runs fewer iterations."""
    tries = []
    for line, v in info.items():
        lid = f'L{line}'
        if not isinstance(v, tuple) or v[0] not in ('const', 'bounded'):
            continue
        d = v[2] if len(v) > 2 else None
        D = abs(v[1])
        if v[0] == 'const':
            d = v[1]
        if d is not None:  # one side always runs at least as many iterations
            tries.append({lid: (0, D, 0) if d > 0 else (D, 0, 0)})
        tries.append({lid: (0, 0, D)})
    return tries

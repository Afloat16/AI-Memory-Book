"""Paired sensitivity to resampling document sets within each category."""
from collections import defaultdict
import gzip
import json
import random

import sys


def read(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        return json.load(f)['results']


def compare(new, reference):
    units = defaultdict(list)
    for a, b in zip(read(new), read(reference), strict=True):
        for key in ['query_id', 'query', 'gold_answers']:
            if a[key] != b[key]:
                raise ValueError('mismatched rows')
        units[a['meta']['group'], tuple(a['gold_answers'])].append(a['score'] - b['score'])
    groups = defaultdict(list)
    for (group, _), diffs in units.items():
        groups[group].append((sum(diffs), len(diffs)))
    if len(groups) != 4 or any(sum(n for _, n in group) != 194 for group in groups.values()):
        raise ValueError('unexpected coverage')
    rng = random.Random(20261218)
    def draw():
        scores = []
        for group in groups.values():
            delta, count = map(sum, zip(*rng.choices(group, k=len(group))))
            scores.append(delta / count)
        return sum(scores) / len(scores)
    trials = sorted(draw() for _ in range(10000))
    return dict(groups=len(groups), units=len(units), max_unit_size=max(map(len, units.values())),
                seed=20261218, trials=len(trials), positive=sum(v > 0 for v in trials),
                percentiles_in_points=[100*trials[i] for i in (249, 9749)])


if __name__ == '__main__':
    print(json.dumps(compare(*sys.argv[1:]), indent=2))

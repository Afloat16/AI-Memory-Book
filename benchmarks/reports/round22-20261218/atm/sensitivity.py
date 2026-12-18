"""Aggregate leave-one-question-out diagnostics for the fixed public rankings."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import evaluate22


def analyze(data, raw):
    expected = json.loads(Path(__file__).with_name('results.json').read_text())['raw_ranks_sha256']
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('rank digest mismatch')
    ids, _ = evaluate22.replay.evaluate.materialize(data)
    rankings = json.loads(raw)
    result = {}
    cursor = 0
    for split in ('main', 'hard'):
        size = []
        hits = []
        for row in data[split]:
            relevant = set(row['evidence_ids'])
            size.append(len(relevant))
            hits.append([len(relevant.intersection(ids[j] for j in rankings[arm][cursor][:10]))
                         for arm in ('round21', 'candidate')])
            cursor += 1
        n = len(size)
        size = np.asarray(size)
        hits = np.asarray(hits)
        best = np.minimum(size, 10)
        rec = hits / size[:, None]
        omit = (rec.sum(axis=0) - rec) / (n - 1)
        delta = omit[:, 1] - omit[:, 0]
        result[split] = {
            'n': n,
            'ceiling': float((best / size).mean()),
            'at_ceiling': dict(zip(('round21', 'candidate'),
                                   (hits == best[:, None]).sum(axis=0).tolist(), strict=True)),
            'candidate_omit_one': [float(omit[:, 1].min()), float(omit[:, 1].max())],
            'delta_omit_one': [float(delta.min()), float(delta.max())],
        }
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('ranks', type=Path)
    parser.add_argument('--cache', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(evaluate22.replay.inputs(args.cache), args.ranks.read_bytes()),
                     indent=2, sort_keys=True))

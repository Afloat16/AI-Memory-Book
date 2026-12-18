"""Check that the two disjoint jobs form one complete public QA submission."""
import json
import sys
from pathlib import Path

from verify17 import score


def combine(raw, first, rest, target):
    rows = [json.loads(line) for line in Path(raw).read_bytes().splitlines() if line.strip()]
    expected = {str(row['episode_id']): row['domain'].upper() in ('GAME', 'SOFTWARE') for row in rows}
    assert len(rows) == len(expected) == 208 and sum(expected.values()) == 66
    predictions = {}
    for name, split in [(first, True), (rest, False)]:
        for line in Path(name).read_bytes().splitlines():
            row = json.loads(line)
            key = row['episode_id']
            if key in predictions or expected[key] != split:
                raise ValueError('unexpected episode or overlapping jobs')
            predictions[key] = line
    if set(predictions) != set(expected):
        raise ValueError('missing episode')
    # Preserve all answer bytes. No prior model outputs or reference-based selection.
    with Path(target).open('xb') as f:
        for key in expected:
            f.write(predictions[key] + b'\n')
    return score(str(target), rows)


if __name__ == '__main__':
    print(json.dumps(combine(*sys.argv[1:]), indent=2, sort_keys=True))

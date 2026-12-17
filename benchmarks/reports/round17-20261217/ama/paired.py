"""Pair two self-judged prediction files on two public development domains."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import statistics
import sys


def read(path, expected):
    rows = [json.loads(line) for line in Path(path).read_bytes().splitlines() if line.strip()]
    by_id = {str(r['episode_id']):r for r in rows}
    if len(rows) != expected or len(by_id) != expected:
        raise ValueError('unexpected episode count or duplicate')
    return by_id


def compare(source, previous, candidate):
    if hashlib.sha256(Path(source).read_bytes()).hexdigest() != '45c36052e1520d87ad9de4114f71c9df42d4aac9cf158c0c353e800b653d65ff':
        raise ValueError('wrong public release')
    episodes = read(source, 208)
    base, new = read(previous, 208), read(candidate, 66)
    stats = defaultdict(Counter)
    scores = defaultdict(lambda: defaultdict(list))
    wanted = {k for k,v in episodes.items() if v['domain'].upper() in {'GAME','SOFTWARE'}}
    if set(new) != wanted or set(base) != set(episodes):
        raise ValueError('episode mismatch')
    for key, row in new.items():
        ref = episodes[key]
        domain = ref['domain'].upper()
        qa = ref['qa_pairs']
        for sub in (row, base[key]):
            if sub['question_uuid_list'] != [x['question_uuid'] for x in qa]:
                raise ValueError('ID mismatch')
            if len(sub['answer_list']) != 12 or not all(type(x) is str and x.strip() for x in sub['answer_list']):
                raise ValueError('invalid answer')
        for q,a,b in zip(qa,base[key]['llm_as_judge_score_list'],row['llm_as_judge_score_list'],strict=True):
            if type(a) is not bool or type(b) is not bool:
                raise ValueError('invalid judgment')
            s = stats[domain]
            s['questions'] += 1
            s['previous_passes'] += a
            s['candidate_passes'] += b
            s['improved'] += b and not a
            s['regressed'] += a and not b
            scores[domain][q['type']].append((a,b))
    for d,groups in scores.items():
        if len(groups) != 4:
            raise ValueError('missing capability')
        for i,tag in enumerate(('previous','candidate')):
            stats[d][tag+'_mean'] = statistics.mean(round(statistics.mean(x[i] for x in rows),4) for rows in groups.values())
    return dict(self_judged_only=True,domains=stats)


if __name__ == '__main__':
    print(json.dumps(compare(*sys.argv[1:]), indent=2))

"""Offline comparison. Use with private before/after files and pinned public metadata."""
import collections
import hashlib
import json
import random
import statistics
import sys
from pathlib import Path


def load(p, digest=None):
    raw = Path(p).read_bytes()
    if digest and hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("wrong predictions")
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def unpack(row):
    return {(d, c): v for d, cells in row['Score'].items() for cell in cells for c, v in cell.items()}


def check(before, after, rows, leaderboard, mode='judge'):
    if mode not in ('judge', 'index'):
        raise ValueError('unknown comparison')
    indexed = mode == 'index'
    baseline = '871cfd95debbf61a8c1aec08e5bff9eca6486dfb0ff548644d67df92bf016dd7'
    final = '733e9311e94c27924e979eaf0ae0cebb357a8fc59d3d8d33ef32e576ee528462'
    original = load(before, baseline if indexed else 'd79e3ec8ee93c339cd41a213052fc2f3a65184cbff7dab1324fdebfbf9e3c40a')
    revised = load(after, final if indexed else baseline)
    full = load(rows)
    board = [r for r in load(leaderboard) if r['verified']]
    leader = max(board, key=lambda r: statistics.mean(unpack(r).values()))
    reference = unpack(leader)
    samples = collections.defaultdict(list)
    diff = collections.Counter()
    counts = collections.Counter()
    totals = collections.Counter()
    seen = set()
    for left, right, src in zip(original, revised, full, strict=True):
        old = left.pop('llm_as_judge_score_list')
        new = right.pop('llm_as_judge_score_list')
        if indexed and src['domain'].upper() == 'EMBODIED_AI':
            if len(left.pop('answer_list')) != 12 or len(right.pop('answer_list')) != 12:
                raise ValueError('incomplete answer list')
        elif indexed and old != new:
            raise ValueError('changed verdict outside selected domain')
        if left != right or str(src['episode_id']) != left['episode_id']:
            raise ValueError("episode or predictions changed")
        domain = src['domain'].upper()
        episode = [0] * 8
        for key, o, n, q in zip(left['question_uuid_list'], old, new, src['qa_pairs'], strict=True):
            if key in seen or q['question_uuid'] != key or type(o) != bool or type(n) != bool:
                raise ValueError("invalid question or judgment")
            seen.add(key)
            cap = q['type']
            pos = "ABCD".index(cap)
            diff[f'{int(o)}_to_{int(n)}'] += 1
            episode[pos] += n
            episode[pos+4] += 1
            counts[domain, cap] += n
            totals[domain, cap] += 1
        samples[domain].append(episode)
    if len(full) != 208 or len(seen) != 2496 or set(totals) != set(reference) or len(reference) != 24:
        raise ValueError("incomplete coverage")
    current = {k: round(counts[k]/v, 4) for k, v in totals.items()}
    mean = statistics.mean(current.values())
    benchmark = statistics.mean(reference.values())
    def by_domain(data, domain):
        return statistics.mean(data[domain, c] for c in 'ABCD')
    changes = {d: round(100*(by_domain(current, d)-by_domain(reference, d)), 6) for d in sorted(samples)}
    # Diagnostic only. Keep all questions in an episode together, preserve domain sizes.
    rng = random.Random(20261218)
    draws = []
    for _ in range(10000):
        cells = []
        for d in sorted(samples):
            batch = samples[d]
            stats = list(map(sum, zip(*rng.choices(batch, k=len(batch)))))
            cells.extend(round(stats[i]/stats[4+i], 4) if stats[4+i] else 0 for i in range(4))
        draws.append(statistics.mean(cells))
    draws.sort()
    return dict(episodes=len(full), questions=len(seen), score=mean,
                answers_unchanged=not indexed, judgment_pairs=dict(diff),
                verified_rows=len(board), reference=leader['agent_name'], reference_score=benchmark,
                delta_points=round((mean-benchmark)*100, 6), domain_gaps_points=changes,
                cells_higher=sum(current[k] > v for k,v in reference.items()),
                cells_equal=sum(current[k] == v for k,v in reference.items()),
                cells_lower=sum(current[k] < v for k,v in reference.items()),
                bootstrap_seed=20261218, draws=len(draws),
                development_percentage_percentiles=[round(100*draws[i], 5) for i in [249, 9749]],
                draws_above_fixed_reference=sum(x > benchmark for x in draws))


if __name__ == "__main__":
    print(json.dumps(check(*sys.argv[1:]), indent=2, sort_keys=True))
